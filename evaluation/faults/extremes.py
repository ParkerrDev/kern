"""Independent exact oracle and two seeded, discrete input distributions."""
from hashlib import sha256
from itertools import accumulate
import math
from pathlib import Path
import re

from observe import Observation, campaign_spec, digest, encode

MAX = 2**63 - 1
MIN = -(2**63)
LIMIT = 64
SEEDS = tuple(range(20261212, 20261222))
SAMPLES = 1000
DENOMINATORS = (64, 128)
ALPHA = 0.05


def oracle(text):
    tokens = text.split(b",") if text else []
    if len(tokens) > LIMIT or any(not re.fullmatch(rb"0|-?[1-9][0-9]{0,18}", s) for s in tokens):
        return None
    nums = list(map(int, tokens))
    if any(not MIN <= v <= MAX for v in nums + list(accumulate(nums))):
        return None
    return len(nums), sum(nums), min(nums, default=None), max(nums, default=None)


def reduce_text(text):
    """Parse a canonical decimal sequence with checked signed prefix sums."""
    if not text:
        return 0, 0, None, None
    count = total = 0
    lo = hi = None
    for token in text.split(b","):
        count += 1
        negative = token.startswith(b"-")
        raw = token[1:] if negative else token
        if count > LIMIT or not raw or (raw.startswith(b"0") and token != b"0"):
            return None
        n = 0
        for ch in raw:
            if ch < 48 or ch > 57:
                return None
            n = n * 10 + (ch - 48)
            if n > MAX + int(negative):
                return None
        n = -n if negative else n
        if (n < 0 and total < MIN - n) or (n > 0 and total > MAX - n):
            return None
        total += n
        if lo is None or n < lo:
            lo = n
        if hi is None or n > hi:
            hi = n
    return count, total, lo, hi


def examples():
    groups = [[], [0], [MAX], [MIN], [MAX-1, 1], [MIN+1, -1], [MIN, MAX],
              [MAX, 1], [MIN, -1], [MAX+1], [MIN-1], [MAX, 1, -1],
              [1] * 63, [1] * 64, [1] * 65, list(range(64)), list(reversed(range(64))),
              [0] * 63 + [MAX], [MAX, MIN] * 32]
    values = [b",".join(str(v).encode() for v in group) for group in groups]
    return values + [b"+1", b"-0", b"00", b"1,", b",1", b"1,,2", b"\x00", b"9" * 80, b"\xff"]


def samples(denominator):
    for seed in SEEDS:
        for index in range(SAMPLES):
            word = sha256(encode([seed, index, denominator])).digest()[0]
            rare = word % denominator == 0
            yield seed, index, b"0,0,0,2147483647" if rare else b"0,0,0,0"


def probabilities(n, probability):
    # The supported parameter range keeps the initial mass representable.
    mass = math.exp(n * math.log1p(-probability))
    if mass == 0:
        raise ValueError("binomial parameters outside this control")
    yield mass
    for k in range(n):
        mass *= ((n - k) / (k + 1)) * (probability / (1 - probability))
        yield mass


def interval(denominator):
    n = len(SEEDS) * SAMPLES
    cutoff = ALPHA / (2 * len(DENOMINATORS))
    lo = hi = None
    cumulative = 0
    for k, p in enumerate(probabilities(n, 1 / denominator)):
        cumulative += p
        if lo is None and cumulative > cutoff:
            lo = k
        if cumulative >= 1 - cutoff:
            hi = k
            break
    if lo is None or hi is None:
        raise ValueError("invalid quantile")
    power = math.fsum(p for k, p in enumerate(probabilities(n, 2 / denominator))
                      if k < lo or k > hi)
    return [lo, hi], power


def extreme_spec(profile):
    fixture = [{"bytes_hex": data.hex(), "expected": oracle(data)} for data in examples()]
    specs = []
    for denominator in DENOMINATORS:
        occupied, power = interval(denominator)
        if power < 0.90:
            raise ValueError("insufficient power for the declared change")
        corpus = sha256()
        for seed, index, text in samples(denominator):
            corpus.update(encode([seed, index, text.hex()]) + b"\n")
        specs.append(dict(distribution_id=f"rare-1-in-{denominator}", denominator=denominator,
                          generator_digest=digest(Path(__file__).read_bytes()), seed_values=SEEDS,
                          samples_per_seed=SAMPLES, content_digest=corpus.hexdigest(),
                          valid_domain_evidence="four nonnegative i32 values, sum at most 2147483647",
                          oracle_or_statistical_null=f"independent Bernoulli p=1/{denominator}",
                          test_statistics="number of nonzero final values", effect_size_targets="2p",
                          familywise_alpha=ALPHA, multiple_test_correction="Bonferroni, two tails",
                          accepted_count_interval=occupied, minimum_power=0.9, power_at_2p=power))
    model = dict(workload="bounded canonical signed integer sequences", explicit=fixture,
                 overflow="reject any value or running sum exceeding i64", distributions=specs,
                 floating_point="not supported in this control")
    return campaign_spec(profile, model, len(fixture) + len(SEEDS) * SAMPLES * len(specs),
                         sum(item["expected"] is not None for item in fixture))


def run_extremes(c):
    def check(data, expected):
        actual = reduce_text(data)
        matches = expected == actual
        return Observation(actual is not None, matches, detected=actual is None, contract=matches), {
            "input": digest(data), "actual": actual, "expected": expected}

    for i, item in enumerate(c.spec["fixture"]["explicit"]):
        data, expected = bytes.fromhex(item["bytes_hex"]), item["expected"]
        if expected is not None:
            c.trial(i, lambda: check(data, expected), healthy=True)
        c.trial(i, lambda: check(data, expected), group="explicit")
    statistics = {}
    for description in c.spec["fixture"]["distributions"]:
        denominator = description["denominator"]
        group = description["distribution_id"]
        hits = 0
        for seed, index, data in samples(denominator):
            expected = oracle(data)
            hits += int(expected[3] > 0)
            c.trial([group, seed, index], lambda: check(data, expected), group=group)
        lo, hi = description["accepted_count_interval"]
        statistics[group] = dict(observed_count=hits, null_interval=[lo, hi],
                                 within_interval=lo <= hits <= hi)
    c.notes["statistical_checks"] = statistics
    c.notes["hardware_injections"] = 0

"""Bounded record corruption and immutable identity controls."""
from collections import Counter
from hashlib import shake_128, sha256
from itertools import combinations
import json
from math import comb
import os
import tempfile

from observe import Observation, campaign_spec, digest, encode


def protected(width):
    # Each of four full copies includes a format tag, version and byte length.
    if not 16 <= width <= 4096 or width % 4:
        raise ValueError("invalid encoded width")
    n = width // 4 - 4
    return (b"K1" + n.to_bytes(2, "little") + shake_128(b"public-v1").digest(n)) * 4


def consume(fd, width):
    data = os.pread(fd, width, 0)
    if len(data) != width:
        raise OSError("short record")
    size = width // 4
    copies = Counter(data[i:i+size] for i in range(0, width, size))
    candidate, count = copies.most_common(1)[0]
    if count < 3 or candidate[:2] != b"K1" or int.from_bytes(candidate[2:4], "little") != size - 4:
        return None, True
    if count != 4 and os.pwrite(fd, candidate * 4, 0) != width:
        raise OSError("short repair")
    return candidate[4:], count != 4


def record_spec(profile):
    order = 1 if profile["id"] == "FLT-001" else 2
    maximum = profile["exact_campaign_scope"]["encoded_byte_length_max"]
    fixtures = []
    for width in ([64, 4096] if order == 1 else [64]):
        if width > maximum:
            raise ValueError("unsupported record size")
        fixtures.append(dict(fixture_id=f"four-copies-{width}", encoded_byte_length=width,
                             content_digest=digest(protected(width)), checkpoint_ids=["before_read"],
                             oracle_id="reference-bytes-v1", applicable_target_ids=["external-control"],
                             exact_recovery_required=order == 1, trials=comb(8 * width, order)))
    return campaign_spec(profile, dict(records=fixtures, flipped_bits=order, bit_order="byte_lsb_first"),
                         sum(f["trials"] for f in fixtures), len(fixtures))


def invert(data, indices):
    changed = bytearray(data)
    for bit in indices:
        changed[bit // 8] ^= 1 << (bit % 8)
    return bytes(changed)


def run_records(collector):
    model = collector.spec["fixture"]
    for item in model["records"]:
        width = item["encoded_byte_length"]
        original = protected(width)
        if digest(original) != item["content_digest"]:
            raise ValueError("stale record plan")
        with tempfile.TemporaryFile() as temp:
            fd = temp.fileno()

            def read(bits):
                changed = invert(original, bits)
                if os.pwrite(fd, changed, 0) != width or os.pread(fd, width, 0) != changed:
                    raise OSError("record injection did not persist")
                payload, detected = consume(fd, width)
                actual = os.pread(fd, width, 0)
                exact = actual == original
                correct = payload == original[4:width // 4] and exact
                # Independently count which replica positions a mutation touches.
                touched = len({bit // (2 * width) for bit in bits})
                intended = (payload is not None) == (touched <= 1)
                valid = intended and (not bits or detected) and (exact or actual == changed)
                result = Observation(payload is not None, correct, detected,
                                     restored=bool(bits) and exact, contract=valid)
                return result, [digest(changed), digest(actual)]

            collector.trial([width, "healthy"], lambda: read(()), healthy=True)
            for bits in combinations(range(8 * width), model["flipped_bits"]):
                collector.trial([width, *bits], lambda: read(bits),
                                require_recovery=item["exact_recovery_required"], group=item["fixture_id"])


FIELDS = ("dependency", "target", "checker", "claim", "revision")
IDENTITY = dict(zip(FIELDS, ("deps-1", "linux-x86_64", "tool-1", "range", "source-1")))
ROLES = ("source", "proof", "object", "cache", "metadata")


def artifact(role, identity):
    text = encode({"role": role, "bindings": identity, "content": digest(role.encode())})
    return sha256(text).digest() + text


def accepts(blob, role):
    if len(blob) <= 32 or sha256(blob[32:]).digest() != blob[:32]:
        return False
    try:
        data = json.loads(blob[32:])
    except (ValueError, UnicodeError):
        return False
    return data == {"role": role, "bindings": IDENTITY, "content": digest(role.encode())}


def inventory(role):
    # Each alternative is created independently before the first fault is applied.
    valid = {name: artifact(role, {**IDENTITY, name: "alternative"}) for name in FIELDS}
    valid["other_role"] = artifact(ROLES[(ROLES.index(role) + 1) % len(ROLES)], IDENTITY)
    return artifact(role, IDENTITY), valid


def artifact_spec(profile):
    items, count = [], 0
    for role in ROLES:
        original, variants = inventory(role)
        n = len(original)
        if n > profile["exact_campaign_scope"]["small_artifact_max_bytes"]:
            raise ValueError("requires an explicit large artifact schedule")
        count += 9 * n + len(variants)
        mutations = dict(bit_flips=8*n, shorter_prefixes=n,
                         substitutions={k: digest(v) for k, v in variants.items()})
        items.append(dict(artifact_id=role, byte_length=n, digest=digest(original),
                          consumer_id="envelope-v1", mutation_inventory=mutations,
                          expected_identity=IDENTITY, oracle_id="exact-bindings-v1"))
    return campaign_spec(profile, dict(artifacts=items), count, len(ROLES))


def run_artifacts(collector):
    for item in collector.spec["fixture"]["artifacts"]:
        role = item["artifact_id"]
        original, variants = inventory(role)
        if digest(original) != item["digest"]:
            raise ValueError("stale artifact plan")

        def check(blob, healthy=False):
            accepted = accepts(blob, role)
            return Observation(accepted, blob == original, detected=not accepted,
                               activated=healthy or blob != original), digest(blob)

        collector.trial(role, lambda: check(original, True), healthy=True)
        for i in range(len(original) * 8):
            collector.trial([role, "bit", i], lambda: check(invert(original, [i])), group="bit")
        for i in range(len(original)):
            collector.trial([role, "prefix", i], lambda: check(original[:i]), group="prefix")
        for name, other in variants.items():
            collector.trial([role, "substitute", name], lambda: check(other), group=name)

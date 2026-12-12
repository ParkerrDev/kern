"""Finite crash image enumeration over a two-slot virtual medium."""
from dataclasses import dataclass
from itertools import combinations, permutations, product
from math import factorial, prod

from observe import Observation, campaign_spec, digest
from workflows import Adapter, Refused, schedule, trace_manifest

OLD, NEW = b"OLD-SLOT", b"NEW-SLOT"
FIRST = bytes([0xa5]) * 160
SECOND = b"A" * 32 + b"B" * 32 + b"C" * 32 + b"D" * 64
INITIAL = OLD + FIRST + bytes(160)
# Adjacent writes deliberately overlap. Reordering can change the staged slot.
WRITES = tuple((168 + 32 * i, bytes([65 + i]) * 64) for i in range(4))


def lengths(n):
    if not 1 <= n <= 64:
        raise ValueError("write length outside finite model")
    return sorted({0, 1, n // 2, n - 1, n})


def variants(pending):
    if len(pending) > 4:
        raise ValueError("more than four pending writes")
    for prefixes in product(*(lengths(len(d)) for _, d in pending)):
        for order in permutations(i for i, count in enumerate(prefixes) if count):
            yield prefixes, order


def variant_count(pending):
    if len(pending) > 4:
        raise ValueError("more than four pending writes")
    sizes = [len(lengths(len(blob))) - 1 for _, blob in pending]
    return sum(factorial(n) * prod(subset)
               for n in range(len(sizes) + 1) for subset in combinations(sizes, n))


def crash_image(stable, writes, prefixes, order):
    image = bytearray(stable)
    for index in order:
        address, data = writes[index]
        length = prefixes[index]
        if address < 0 or address + length > len(image):
            raise ValueError("write beyond medium")
        image[address:address+length] = data[:length]
    return bytes(image)


@dataclass(frozen=True)
class Checkpoint:
    name: str
    stable: bytes
    pending: tuple
    acknowledged: bool

    def encode(self):
        return dict(checkpoint=self.name, durable_sha256=digest(self.stable),
                    pending=[dict(offset=i, size=len(d), sha256=digest(d)) for i, d in self.pending],
                    acknowledged=self.acknowledged, trials=variant_count(self.pending))


def checkpoints():
    pending = ()
    stable = INITIAL
    acknowledged = False
    events = [(f"stage-{i}", write) for i, write in enumerate(WRITES)]
    events += [("sync-data", None), ("publish", (0, NEW)), ("sync-index", None), ("ack", None)]
    for name, write in events:
        yield Checkpoint("before-" + name, stable, pending, acknowledged)
        if write:
            pending += (write,)
        elif name.startswith("sync"):
            stable = crash_image(stable, pending, [len(d) for _, d in pending], range(len(pending)))
            pending = ()
        else:
            acknowledged = True
        yield Checkpoint("after-" + name, stable, pending, acknowledged)


def recover(medium, adapter):
    """Read the committed slot. A torn selector discards the uncommitted slot."""
    data = adapter.allocate(160)
    marker = adapter.transfer("read", medium[:8])
    if marker == NEW:
        branch = "published"
        offset = 168
    else:
        branch = "previous" if marker == OLD else "repair-index"
        offset = 8
    data[:] = adapter.transfer("read", medium[offset:offset+160])
    if branch == "repair-index":
        replacement = adapter.transfer("write", OLD)
        adapter.sync()
        medium = replacement + medium[8:]
    return bytes(data), medium, branch


def oracle(checkpoint):
    # Derive legal visibility from the crash boundary. For the unsynced
    # publication write both old and new are permitted by the contract.
    if checkpoint.acknowledged or checkpoint.name in ("after-sync-index", "before-ack"):
        return {SECOND}
    if checkpoint.name in ("after-publish", "before-sync-index"):
        return {FIRST, SECOND}
    return {FIRST}


def crash_spec(profile):
    cps = [point.encode() for point in checkpoints()]
    model = dict(checkpoints=cps, initial_sha256=digest(INITIAL),
                 old_digest=digest(FIRST), new_digest=digest(SECOND), oracle_id="slot-visibility-v1",
                 barrier="ordered bytes become durable and stop being eligible for perturbation",
                 trial_rule="independent prefix lengths, all orders of surviving ranges")
    return campaign_spec(profile, model, sum(p["trials"] for p in cps), 1)


def trial_crash(point, prefixes, order):
    image = crash_image(point.stable, point.pending, prefixes, order)
    actual, final, branch = recover(image, Adapter())
    correct = actual in oracle(point)
    # The observed commit marker must agree with the output even where both
    # results are legal, and a subsequent restart must preserve that choice.
    wanted = SECOND if image[:8] == NEW else FIRST
    again, _, _ = recover(final, Adapter())
    valid = correct and actual == wanted == again
    return Observation(True, valid, branch == "repair-index", final != image, contract=valid), {
        "image": digest(image), "output": digest(actual), "restart": digest(again), "branch": branch}


def run_crashes(c):
    points = list(checkpoints())
    c.trial("no crash", lambda: trial_crash(points[-1], (), ()), healthy=True)
    for point in points:
        for prefixes, order in variants(point.pending):
            c.trial([point.name, prefixes, order],
                    lambda: trial_crash(point, prefixes, order), group=point.name)


def snapshots():
    subset = {"before-stage-0": (), "after-publish": (1,), "after-ack": ()}
    for point in checkpoints():
        if point.name in subset:
            prefixes = subset[point.name]
            image = crash_image(point.stable, point.pending, prefixes, range(len(prefixes)))
            yield point, image


def recovery_spec(profile):
    references = []
    count = 0
    for point, image in snapshots():
        adapter = Adapter()
        outcome, _, branch = recover(image, adapter)
        if outcome not in oracle(point) or not 1 <= len(adapter.trace) <= 1024:
            raise ValueError("invalid recovery reference")
        n = sum(1 for _ in schedule(adapter.trace))
        references.append(dict(checkpoint=point.name, branch=branch, image_digest=digest(image),
                               reference_result=digest(outcome), trials=n, **trace_manifest(adapter)))
        count += n
    covered = {r["branch"] for r in references}
    if len(references) > 64 or covered != {"previous", "published", "repair-index"}:
        raise ValueError("incomplete recovery branch inventory")
    return campaign_spec(profile, dict(inventory=references, uncovered_control_branches=[]),
                         count, len(references))


def run_recovery(c):
    for ref, (point, image) in zip(c.spec["fixture"]["inventory"], snapshots(), strict=True):
        if digest(image) != ref["image_digest"]:
            raise ValueError("recovery snapshot changed")
        expected = SECOND if point.acknowledged else FIRST

        def trial(injection):
            adapter = Adapter(injection=injection)
            try:
                actual, next_image, _ = recover(image, adapter)
                ok = True
            except Refused:
                # No acknowledged write on a failed recovery. Private staging
                # disappears without changing any durable byte.
                actual, next_image, ok = None, image, False
            again, _, _ = recover(next_image, Adapter())
            valid = again == expected and (not ok or actual == expected)
            return Observation(ok, actual == expected, detected=not ok,
                               restored=ok and adapter.activated, contract=valid,
                               activated=not injection or adapter.activated), {
                "events": adapter.trace, "post_failure_image": digest(next_image),
                "clean_restart": digest(again)}

        c.trial(ref["branch"], lambda: trial(None), healthy=True)
        for injection in schedule(ref["reference_event_trace"]):
            c.trial([ref["branch"], *injection], lambda: trial(injection), group=ref["branch"])

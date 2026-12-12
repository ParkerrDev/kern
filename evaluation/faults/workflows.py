"""Counter-based failure injection into a synthetic transactional copy."""
from observe import Observation, campaign_spec, digest, encode

MODES = ("ONE_FAILURE", "FAIL_FROM_N_ONWARD")
SOURCE = b"a\0bc\xffxyz"
PREVIOUS = b"old"


def choices(kind, length):
    if kind == "allocate":
        return ["ENOMEM"]
    if kind == "sync":
        return ["EIO", "EINTR"]
    if kind not in ("read", "write") or not 1 <= length <= 256:
        raise ValueError("unsupported I/O operation")
    errors = ["EIO", "EINTR"]
    if kind == "write":
        errors.append("ENOSPC")
    return errors + [f"short:{n}" for n in range(1, length)]


class Refused(Exception):
    pass


class Adapter:
    def __init__(self, selected=None, injection=None):
        self.selected = selected
        self.injection = injection
        self.trace = []
        self.activated = False

    def event(self, kind, amount):
        if self.selected and kind not in self.selected:
            return amount
        i = len(self.trace) + 1
        code = "OK"
        if self.injection:
            index, desired, mode = self.injection
            if i == index or (i > index and mode == MODES[1]):
                legal = choices(kind, amount)
                if i == index and desired not in legal:
                    raise ValueError("unsupported starting outcome")
                # The suffix continues to refuse every eligible event. A short
                # transfer cannot transfer zero, so a one-byte tail gets EIO.
                code = desired if desired in legal else legal[0]
                self.activated = True
        self.trace.append((kind, amount, code))
        if code == "OK":
            return amount
        if code.startswith("short:"):
            return int(code[6:])
        if code == "EINTR":
            return 0
        raise Refused(code)

    def allocate(self, size):
        self.event("allocate", size)
        return bytearray(size)

    def transfer(self, kind, source):
        dest = bytearray()
        interrupts = 0
        while len(dest) < len(source):
            transferred = self.event(kind, len(source) - len(dest))
            if not transferred:
                interrupts += 1
                if interrupts > 1:
                    raise Refused("EINTR")
            start = len(dest)
            dest.extend(source[start:start+transferred])
        return bytes(dest)

    def sync(self):
        if not self.event("sync", 1) and not self.event("sync", 1):
            raise Refused("EINTR")


def schedule(trace):
    for i, (operation, amount, outcome) in enumerate(trace, 1):
        if outcome != "OK":
            raise ValueError("only a successful reference trace may define a sweep")
        for code in choices(operation, amount):
            for variant in MODES:
                yield (i, code, variant)


def trace_manifest(adapter):
    return dict(reference_event_trace=adapter.trace,
                reference_trace_digest=digest(encode(adapter.trace)),
                operation_specific_outcome_sets=[choices(k, length) for k, length, _ in adapter.trace],
                partial_effect_semantics="advance by the returned positive byte count, maximum one EINTR retry",
                suffix_policy="same outcome while legal, then first legal error at each later event")


def copy(adapter):
    committed = PREVIOUS
    try:
        scratch = adapter.allocate(len(SOURCE))
        for start, end in [(0, 5), (5, len(SOURCE))]:
            block = adapter.allocate(end - start)
            block[:] = adapter.transfer("read", SOURCE[start:end])
            scratch[start:end] = adapter.transfer("write", block)
        adapter.sync()
        committed = bytes(scratch)
        return True, committed
    except Refused:
        # This error-path allocation is outside the healthy reference trace.
        try:
            adapter.allocate(2)
        except Refused:
            pass
        return False, committed


def workflow_spec(profile):
    selected = ["allocate"] if profile["id"] == "FLT-003" else ["read", "write", "sync"]
    model = Adapter(selected)
    if copy(model) != (True, SOURCE):
        raise ValueError("unhealthy copy")
    if not 1 <= len(model.trace) <= (4096 if selected == ["allocate"] else 1024):
        raise ValueError("outside event envelope")
    workflow = dict(workflow_id="staged-copy-v1", input_digest=digest(SOURCE),
                    previous_digest=digest(PREVIOUS), events=selected,
                    oracle_id="copy-state-v1", deadline="1s", postcondition_oracle_id="copy-state-v1",
                    eligible_allocation_count=3, **trace_manifest(model))
    return campaign_spec(profile, workflow, sum(1 for _ in schedule(model.trace)), 1)


def run_workflow(c):
    model = c.spec["fixture"]

    def trial(injection):
        adapter = Adapter(model["events"], injection)
        ok, actual = copy(adapter)
        valid = actual == (SOURCE if ok else PREVIOUS)
        return Observation(ok, actual == SOURCE, detected=not ok, contract=valid,
                           restored=ok and adapter.activated,
                           activated=not injection or adapter.activated), adapter.trace

    c.trial("copy", lambda: trial(None), healthy=True)
    for injection in schedule(model["reference_event_trace"]):
        c.trial(injection, lambda: trial(injection), group=injection[-1])

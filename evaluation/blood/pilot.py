"""Unscored public CLI pilot. Neither candidate runs outside a fresh bubblewrap sandbox."""
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import sys
import time


def post_exec_hwm(pid, target):
    """One preflight sample only after the kernel reports the new image."""
    try:
        if os.readlink(f"/proc/{pid}/exe") == target:
            with open(f"/proc/{pid}/status", "rb") as status:
                for line in status:
                    if line.startswith(b"VmHWM:"):
                        return int(line.split()[1])
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
    return None


def measure(argv, timeout, preflight):
    """Linux worker. Drain both streams, wait for the child and report wait4 usage."""
    outputs = [bytearray(), bytearray()]
    pipes = [os.pipe(), os.pipe()]
    dup = [(os.POSIX_SPAWN_DUP2, write, fd) for fd, (_, write) in enumerate(pipes, 1)]
    with selectors.DefaultSelector() as ready:
        for i, (read, _) in enumerate(pipes):
            ready.register(read, selectors.EVENT_READ, i)
        start = time.monotonic_ns()
        pid = os.posix_spawn(argv[0], argv, {"LC_ALL": "C", "TZ": "UTC"},
                             file_actions=dup, setpgroup=0, setsigdef=(signal.SIGPIPE,))
        for _, write in pipes:
            os.close(write)
        ready.register(os.pidfd_open(pid), selectors.EVENT_READ, None)
        failure, peak, count = None, None, 0
        sample_at = start
        while ready.get_map() and not failure:
            now = time.monotonic_ns()
            left = timeout - (now - start) * 1e-9
            if left <= 0:
                failure = "timeout"
                break
            if preflight:
                if now >= sample_at:
                    sample_at = now + 1_000_000
                    rss = post_exec_hwm(pid, argv[0])
                    if rss is not None:
                        peak = max(peak or 0, rss)
                        count += 1
                left = min(left, (sample_at - now) * 1e-9)
            for key, _ in ready.select(left):
                data = os.read(key.fd, 65536) if key.data is not None else b""
                if not data:
                    ready.unregister(key.fd)
                    os.close(key.fd)
                    continue
                outputs[key.data].extend(data)
                if len(outputs[key.data]) > (32 << 20 if key.data == 0 else 65536):
                    failure = "output limit"
                    break
        if failure:
            os.killpg(pid, signal.SIGKILL)
            for fd in ready.get_map():
                os.close(fd)
        _, status, usage = os.wait4(pid, 0)
        elapsed = time.monotonic_ns() - start
    return {"exit": os.waitstatus_to_exitcode(status), "failure": failure,
            "vmhwm_samples": count, "post_exec_vmhwm_kib": peak,
            "wall_ns": elapsed, "user_us": round(usage.ru_utime * 1e6),
            "cpu_us": round((usage.ru_utime + usage.ru_stime) * 1e6),
            "system_us": round(usage.ru_stime * 1e6), "maxrss_kib": usage.ru_maxrss,
            "stdout_size": len(outputs[0]), "stderr_size": len(outputs[1])}, outputs


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    target = sys.argv[5:]
    if (Path(__file__) != Path("/worker.py") or Path.cwd() != Path("/fixture")
            or target[0] not in ("/lgrep", "/lfind", "/bgrep", "/bfd")
            or fingerprint(target[0]) != sys.argv[3]):
        raise SystemExit("worker environment or binary digest mismatch")
    result, streams = measure(target, float(sys.argv[2]), sys.argv[4] == "preflight")
    sys.stdout.buffer.write(json.dumps(result).encode() + b"\n")
    for stream in streams:
        sys.stdout.buffer.write(stream)
    raise SystemExit(0)


import argparse
from collections import Counter
import math
import random
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "evaluation/fixtures"))
try:
    import cli as fixtures
    from common import Unavailable, canonical, paths, summary
finally:
    sys.path.pop(0)

BLOOD = {
    "bgrep": ("0.1.7", "e1aa45f3da3e555dc3f527d966c91f3a3d182172fea065641beec6cd7240e8a7"),
    "bfd": ("0.1.2", "0ee3bdedaef794642d69afd244cf4ba4f55e15acea6372eda062b005024899ac"),
}
SANDBOX = ["--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--setenv", "LC_ALL", "C", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib",
           "/lib64", "--symlink", "usr/lib", "/lib", "--dev", "/dev", "--proc", "/proc"]
SIDES = ("kern", "blood")
ROOT_GAP = "bfd omits the starting directory and adds trailing slashes to directory names"


def core():
    cases = fixtures.load_catalog(ROOT / "evaluation/catalog/benchmark_suites.json")
    cases = [c for c in cases if c["suite_id"] in ("BS-GREP", "BS-FIND") and c["core_performance_case"]]
    if Counter(c["suite_id"] for c in cases) != {"BS-GREP": 6, "BS-FIND": 9}:
        raise ValueError("unexpected public core suite")
    return cases


def commands(case, plan):
    p = case["parameters"]
    if plan.tool == "lgrep":
        mode = {"emit": [], "count": ["-c", "--include-zero"]}[p["mode"]]
        if plan.argv != ["-F", *(["-c"] if mode else []), "--", plan.argv[-2], "input"]:
            raise ValueError("unexpected grep arguments")
        blood = ["/bgrep", "--no-config", "-F", "-a", "--no-unicode", "--encoding", "none",
                 "--color", "never", "-j", "1", "-I", "-N", *mode, "--", *plan.argv[-2:]]
    else:
        # bfd +N is inclusive. The fixture selects files strictly larger than 15 bytes.
        kern, args = {
            "all": ([], [""]),
            "name": (["-name", "*.txt"], ["-g", "*.txt"]),
            "type_and_size": (["-type", "f", "-size", "+15c"], ["-t", "f", "-S", "+16b", ""]),
        }[p["predicate"]]
        depth = str(p["max_depth"])
        if plan.argv != ["-P", "tree", "-maxdepth", depth, *kern, "-print0"]:
            raise ValueError("unexpected find arguments")
        blood = ["/bfd", "--hidden", "--no-ignore", "--no-follow", "--show-errors",
                 "--color", "never", "-s", "-j", "1", "-0", "--max-depth", depth, *args, "tree"]
    return {"kern": ["/" + plan.tool, *plan.argv], "blood": blood}


def binary(path, tool):
    source = path.resolve(strict=True)
    if not source.is_file() or not os.access(source, os.X_OK):
        raise ValueError(f"expected executable {tool}")
    data = source.read_bytes()
    if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\x3e\0":
        raise ValueError(f"expected a Linux x86_64 ELF for {tool}")
    info = summary(data)
    if tool in BLOOD:
        version, expected = BLOOD[tool]
        if info["sha256"] != expected:
            raise ValueError(f"unexpected external digest for {tool}")
        info.update(version=version, isa="x86-64-v3")
    info["path"] = str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else str(source)
    return info


def launch(directory, argv, tool, timeout, preflight):
    cmd = ["/usr/bin/bwrap", *SANDBOX, "--ro-bind", str(directory), "/fixture",
           "--ro-bind", str(ROOT / tool["path"]), argv[0], "--ro-bind", str(HERE), "/worker.py",
           "--chdir", "/fixture", "/usr/bin/python3", "-I", "/worker.py", "--worker",
           str(timeout), tool["sha256"], "preflight" if preflight else "trial", *argv]
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout + 5)
    if result.returncode or result.stderr:
        raise RuntimeError(f"sandbox exited {result.returncode}: {result.stderr[:512]!r}")
    header, _, data = result.stdout.partition(b"\n")
    meta = json.loads(header)
    size = meta.pop("stdout_size")
    if len(data) != size + meta.pop("stderr_size"):
        raise ValueError("incomplete worker response")
    return meta, data[:size], data[size:]


def check(plan, meta, out, err):
    """The oracle stays in the parent. Order may vary only for the traversal multiset."""
    failure = meta.pop("failure")
    if plan.compare == "paths":
        try:
            observed = summary(paths(out))
        except ValueError as exc:
            observed = None
            failure = failure or str(exc)
    elif plan.compare == "bytes":
        observed = summary(out)
    else:
        raise ValueError("unexpected comparison rule")
    if meta["exit"] != plan.status:
        failure = failure or "wrong exit status"
    if err:
        failure = failure or "unexpected diagnostic"
    if observed != plan.output:
        failure = failure or "wrong output"
    return dict(meta, matched=failure is None, reason=failure, observed=observed,
                stdout=summary(out), stderr=summary(err), stderr_prefix_hex=err[:256].hex())


def sample(directory, argv, tool, timeout, plan, preflight):
    try:
        return check(plan, *launch(directory, argv, tool, timeout, preflight))
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        return {"matched": False, "blocked": True, "reason": str(exc)}


def ordered(seed, case_id, index):
    order = list(SIDES)
    random.Random(f"{seed}/{case_id}/{index}").shuffle(order)
    return order


def summarize(samples):
    return {name: statistics.median(row[name] for row in samples)
            for name in ("wall_ns", "cpu_us", "user_us", "system_us", "maxrss_kib")}


def exercise(case, directory, args, binaries, emit):
    ident = case["id"]
    plan = fixtures.expand(case, directory)
    binding = fixtures.manifest(case, plan)
    argv = commands(case, plan)
    tools = {side: binaries[cmd[0][1:]] for side, cmd in argv.items()}
    gap = ROOT_GAP if case["parameters"].get("predicate") == "all" else None
    emit({"kind": "fixture", "argv": argv, "semantic_gap": gap, **binding})
    report = {"kind": "case_summary", "id": ident, "parameters": case["parameters"],
              "argv": argv, "tools": tools, "fixture_digest": binding["fixture_digest"],
              "eligible": False, "paired_blocks": 0, "measurements": {}, "preflight": {}}
    trials = {side: [] for side in SIDES}
    for index in range(args.blocks + 1):
        pair = {}
        for position, side in enumerate(ordered(args.seed, ident, index)):
            row = sample(directory, argv[side], tools[side], args.timeout, plan, index == 0)
            emit(dict(row, id=ident, kind="trial" if index else "preflight", side=side,
                      block=index, position=position, argv=argv[side], binary_sha256=tools[side]["sha256"],
                      fixture_digest=binding["fixture_digest"]))
            pair[side] = row
        mismatch = [s for s in SIDES if not pair[s]["matched"]]
        if not index:
            report["preflight"] = {s: pair[s]["matched"] for s in SIDES}
            report["post_exec_vmhwm_kib"] = {s: pair[s].get("post_exec_vmhwm_kib") for s in SIDES}
        if any(pair[s].get("blocked") for s in mismatch):
            return dict(report, outcome="blocked", reason=str({s: pair[s]["reason"] for s in mismatch}))
        if gap and pair["kern"]["matched"] and pair["blood"]["reason"] == "wrong output":
            return dict(report, outcome="non_comparable", reason=gap)
        if mismatch:
            return dict(report, outcome="mismatch", reason=str({s: pair[s]["reason"] for s in mismatch}))
        if gap:
            return dict(report, outcome="non_comparable", reason=gap)
        if index:
            report["paired_blocks"] += 1
            for side in SIDES:
                trials[side].append(pair[side])
    medians = {s: summarize(trials[s]) for s in SIDES}
    return dict(report, eligible=True, outcome="matched", reason=None, measurements=medians)


class Receipt:
    def __init__(self, log):
        self.log = log
        self.checksum = hashlib.sha256()

    def emit(self, row):
        data = canonical(dict(row, purpose="public-development", scored=False, status="NOT_RUN")) + b"\n"
        self.log.write(data)
        self.log.flush()
        self.checksum.update(data)


def run(args, cases, log):
    receipt = Receipt(log)
    binaries = {name: binary(getattr(args, name), name) for name in ("lgrep", "lfind", *BLOOD)}
    cpu = next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")), None)
    receipt.emit({"kind": "header", "cases": [c["id"] for c in cases], "tools": binaries,
                  "seed": args.seed, "blocks": args.blocks, "timeout_seconds": args.timeout,
                  "catalog_sha256": fixtures.CATALOG, "pilot_sha256": fingerprint(HERE),
                  "kernel": os.uname().release, "machine": os.uname().machine, "cpu": cpu,
                  "python": sys.version, "bwrap_sha256": fingerprint("/usr/bin/bwrap"),
                  "worker_python_sha256": fingerprint("/usr/bin/python3"), "sandbox": SANDBOX,
                  "clock": "monotonic_ns", "cache": "uncontrolled, fixture written before preflight",
                  "maxrss_kib_scope": "wait4 includes pre-exec launcher pages",
                  "post_exec_vmhwm_kib_scope": "sampled preflight process HWM, 1 ms target interval",
                  "sink": "drained pipes", "aggregation": "per-side median of complete verified blocks"})
    outcomes = Counter()
    for case in cases:
        try:
            with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="blood-") as work:
                report = exercise(case, Path(work), args, binaries, receipt.emit)
        except (OSError, Unavailable, ValueError) as exc:
            report = {"kind": "case_summary", "id": case["id"], "eligible": False,
                      "parameters": case["parameters"], "reason": str(exc), "outcome": "blocked",
                      "measurements": {}, "paired_blocks": 0, "preflight": {}}
        outcomes[report["outcome"]] += 1
        receipt.emit(report)
        print(canonical(dict(report, scored=False, status="NOT_RUN")).decode(), flush=True)
    summary_row = {"kind": "summary", "cases": len(cases), "outcomes": dict(outcomes),
                   "preceding_bytes_sha256": receipt.checksum.hexdigest()}
    receipt.emit(summary_row)
    print(canonical(summary_row).decode(), file=sys.stderr)
    return int(bool(outcomes["blocked"] or outcomes["mismatch"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--blocks", type=int, default=1)
    parser.add_argument("--seed", type=int, default=4819)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--case", action="append", default=[])
    for name in ("lgrep", "lfind"):
        parser.add_argument("--" + name, type=Path, default=ROOT / "build" / name)
    for name in BLOOD:
        parser.add_argument("--" + name, type=Path,
                            default=ROOT / ".research/blood" / (name + "-files") / name)
    args = parser.parse_args()
    if args.blocks < 1 or not (math.isfinite(args.timeout) and args.timeout > 0):
        parser.error("expected positive block count and finite positive timeout")
    cases = core()
    if set(args.case) - {case["id"] for case in cases}:
        parser.error("unknown public core case")
    cases = [case for case in cases if not args.case or case["id"] in args.case]
    try:
        with args.log.open("xb") as log:
            return run(args, cases, log)
    except (ValueError, OSError, Unavailable) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())

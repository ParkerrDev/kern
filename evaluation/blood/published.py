"""Rerun Blood's published bgrep and bfd benchmark rows against Kern, Blood and Rust.

Blood's pages compare bgrep 0.1.7 with ripgrep 16.0.0 and bfd with fd 10.5.2,
warm cache, stdout piped, medians. This repeats those rows on one pinned local
corpus. Every tool runs in the same bubblewrap sandbox and is timed from inside
it, alternating run by run. A row counts only when every tool's normalized
output has the same SHA-256.
Unscored development evidence: not an acceptance result.
"""
import hashlib
import json
import os
from pathlib import Path
import random
import signal
import sys
import threading
import time


def run_once(argv, sink):
    """Stream stdout to sink. Held output would be charged to the next child's peak."""
    read, write = os.pipe()
    start = time.monotonic_ns()
    pid = os.posix_spawn(argv[0], argv, {"LC_ALL": "C", "TZ": "UTC"},
                         file_actions=[(os.POSIX_SPAWN_DUP2, write, 1)],
                         setsigdef=(signal.SIGPIPE,))
    os.close(write)
    while chunk := os.read(read, 1 << 20):
        sink(chunk)
    os.close(read)
    _, status, usage = os.wait4(pid, 0)
    wall = time.monotonic_ns() - start
    return {"exit": os.waitstatus_to_exitcode(status), "wall_ns": wall,
            "cpu_us": round((usage.ru_utime + usage.ru_stime) * 1e6)}


def peak(argv):
    """Sampled post-exec VmHWM. wait4's ru_maxrss inherits this launcher's pages."""
    read, write = os.pipe()
    pid = os.posix_spawn(argv[0], argv, {"LC_ALL": "C", "TZ": "UTC"},
                         file_actions=[(os.POSIX_SPAWN_DUP2, write, 1)],
                         setsigdef=(signal.SIGPIPE,))
    os.close(write)

    def drain():
        while os.read(read, 1 << 20):
            pass
    reader = threading.Thread(target=drain)
    reader.start()
    best, target = None, os.path.realpath(argv[0])
    try:
        with open(f"/proc/{pid}/status", "rb") as status:
            while True:
                status.seek(0)
                text = status.read()
                if os.readlink(f"/proc/{pid}/exe") != target:
                    continue
                at = text.find(b"VmHWM:")
                if at < 0:
                    break
                best = max(best or 0, int(text[at + 6:].split()[0]))
    except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
        pass
    reader.join()
    os.close(read)
    os.waitpid(pid, 0)
    return best


def normal(kind, out):
    lines = out.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    if kind == "paths":
        lines = [line.rstrip(b"/").removeprefix(b"./") for line in lines]
    return hashlib.sha256(b"\n".join(sorted(lines))).hexdigest(), len(lines)


def footprint(argv, kind, expected):
    """Untimed snapshots of proportional and resident pages across the group."""
    import subprocess
    values = []
    exe = os.path.realpath(argv[0])
    with subprocess.Popen(argv, stdout=subprocess.PIPE, env={"LC_ALL": "C", "TZ": "UTC"},
                          restore_signals=True) as proc:
        pid = proc.pid
        out = []
        reader = threading.Thread(target=lambda: out.append(proc.stdout.read()))
        reader.start()
        children = Path(f"/proc/{pid}/task/{pid}/children")
        while proc.poll() is None:
            try:
                group = children.read_text().split()
                rss = pss = 0
                for member in [str(pid), *group]:
                    task = Path("/proc")/member
                    if os.readlink(task/"exe") != exe:
                        raise ProcessLookupError
                    row = {parts[0]:int(parts[1]) for parts in
                           (line.split() for line in (task/"smaps_rollup").read_text().splitlines())
                           if parts[0] in ("Rss:", "Pss:")}
                    rss += row["Rss:"]
                    pss += row["Pss:"]
                if group == children.read_text().split():
                    values.append((rss, pss, 1+len(group)))
            except (OSError, KeyError):
                pass
            time.sleep(0.0005)
        reader.join()
        if proc.wait() or normal(kind, out[0]) != expected:
            raise RuntimeError(("memory check", argv[0]))
    return dict(samples=len(values),rss_kib=max((v[0] for v in values),default=None),
                pss_kib=max((v[1] for v in values),default=None),
                processes=max((v[2] for v in values),default=None))


if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    # Sides alternate inside every block in a seeded order, so host load is shared.
    spec = json.load(sys.stdin)
    sides = spec["sides"]
    report = {name: {"rows": [], "digests": set()} for name in sides}
    for index in range(spec["warmup"] + spec["runs"]):
        order = sorted(sides)
        random.Random(f"{spec['seed']}/{index}").shuffle(order)
        for position, name in enumerate(order):
            state, kept = hashlib.sha256(), []

            def sink(chunk):
                state.update(chunk)
                kept.append(chunk)
            row = run_once(sides[name], sink)
            if row["exit"] != 0:
                raise RuntimeError((name, index, row))
            row["stdout_sha256"] = state.hexdigest()
            entry = report[name]
            # Compare reordered parallel output after the timed region.
            # Identical byte streams reuse their first normalized digest.
            if index == 0:
                entry["output"] = normal(spec["kind"], b"".join(kept))
            elif row["stdout_sha256"] not in entry["digests"]:
                if normal(spec["kind"], b"".join(kept)) != entry["output"]:
                    raise RuntimeError(("output changed", name, index))
            entry["digests"].add(row["stdout_sha256"])
            if index >= spec["warmup"]:
                row.update(block=index-spec["warmup"], position=position, normalized=entry["output"])
                entry["rows"].append(row)
    del kept
    for name, entry in report.items():
        peaks = [value for value in (peak(sides[name]) for _ in range(5)) if value is not None]
        entry.update(stable=len(entry.pop("digests")) == 1, vmhwm_kib=max(peaks, default=None))
        if spec.get("tree_memory"):
            entry["tree_memory"] = [footprint(sides[name], spec["kind"], entry["output"]) for _ in range(5)]
    json.dump(report, sys.stdout)
    raise SystemExit(0)


import argparse
import shutil
import statistics
import subprocess

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
WORK = ROOT / "build/bench-blood"
BLOOD = {
    "bgrep": ("0.1.7", "e1aa45f3da3e555dc3f527d966c91f3a3d182172fea065641beec6cd7240e8a7"),
    "bfd": ("0.1.2", "0ee3bdedaef794642d69afd244cf4ba4f55e15acea6372eda062b005024899ac"),
}
TOOLS = {
    "lgrep": ROOT / "build/lgrep", "lfind": ROOT / "build/lfind",
    "bgrep": ROOT / ".research/blood/bgrep-files/bgrep", "bfd": ROOT / ".research/blood/bfd-files/bfd",
    "rg": Path("/usr/bin/rg"), "fd": Path("/usr/bin/fd"),
}
SANDBOX = ["--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--setenv", "LC_ALL", "C", "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib",
           "/lib64", "--symlink", "usr/lib", "/lib", "--dev", "/dev", "--proc", "/proc"]
GREP = ["--no-config", "-a", "--color", "never", "--no-heading", "-H"]
FIND = ["-H", "-I", "--no-follow", "--color", "never"]
ALT = ["-e", "struct ", "-e", "enum ", "-e", "trait "]
# library/ of rust-src for rustc 1.101.0-nightly (41089d07a 2026-10-27).
CORPUS = ("011597d594ae31102fe085dd4668d3dd68da4504d88105315f8d3fe42f283202", 3725)
COPIES = 80


def grep_cases(files):
    # Blood's 2,530-file tree is unnamed. Every grep row gets the same explicit
    # file list because lgrep does not recurse. --files is a traversal row.
    rows = [("literal `fn `", ["-F", "fn "], ["-F", "--", "fn "]),
            ("`-l fn`", ["-F", "-l", "fn"], ["-F", "-l", "--", "fn"]),
            ("`-c fn`", ["-F", "-c", "--include-zero", "fn"], ["-F", "-c", "--", "fn"]),
            ("3-way alternation", ["-F", *ALT], ["-F", *ALT])]
    for label, rust, kern in rows:
        yield label, "lines", {
            "kern": ["/lgrep", *kern, *files],
            "blood": ["/bgrep", *GREP, *rust, *files], "blood -j1": ["/bgrep", *GREP, "-j", "1", *rust, *files],
            "rust": ["/rg", *GREP[1:], *rust, *files], "rust -j1": ["/rg", *GREP[1:], "-j", "1", *rust, *files]}
    files_flags = ["--files", "--no-ignore", "--hidden"]
    yield "`--files`", "paths", {
        "kern": ["/lfind", "-P", "tree", "-type", "f"],
        "blood": ["/bgrep", "--no-config", *files_flags, "tree"],
        "blood -j1": ["/bgrep", "--no-config", "-j", "1", *files_flags, "tree"],
        "rust": ["/rg", *files_flags, "tree"], "rust -j1": ["/rg", "-j", "1", *files_flags, "tree"]}


def find_cases():
    rows = [("default `''` (-H -I)", [], ["-mindepth", "1"]),
            ("`-e jpg`", ["-e", "jpg"], ["-name", "*.jpg"]),
            ("`-t l`", ["-t", "l"], ["-type", "l"])]
    for label, rust, kern in rows:
        yield label, "paths", {
            "kern": ["/lfind", "-P", "big", *kern],
            "blood": ["/bfd", *FIND, *rust, "", "big"], "blood -j1": ["/bfd", *FIND, "-j", "1", *rust, "", "big"],
            "rust": ["/fd", *FIND, *rust, "", "big"], "rust -j1": ["/fd", *FIND, "-j", "1", *rust, "", "big"]}


def launch(kind, sides, args):
    cmd = ["/usr/bin/bwrap", *SANDBOX, "--ro-bind", str(WORK), "/fixture", "--ro-bind", str(HERE), "/worker.py"]
    for tool in sorted({argv[0] for argv in sides.values()}):
        cmd += ["--ro-bind", str(TOOLS[tool[1:]]), tool]
    cmd += ["--chdir", "/fixture", "/usr/bin/python3", "-I", "/worker.py", "--worker"]
    spec = {"kind": kind, "sides": sides, "warmup": args.warmup, "runs": args.runs, "seed": args.seed}
    if getattr(args, "workers", False):
        spec["tree_memory"] = True
    result = subprocess.run(cmd, input=json.dumps(spec).encode(), capture_output=True, timeout=1800)
    if result.returncode or result.stderr:
        raise RuntimeError(f"sandbox exited {result.returncode}: {result.stderr[:300]!r}")
    return json.loads(result.stdout)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_digest(root):
    """Paths and contents of every regular file, ordered by path bytes."""
    state = hashlib.sha256()
    names = sorted(os.fsencode(path.relative_to(root)) for path in root.rglob("*")
                   if path.is_file() and not path.is_symlink())
    for name in names:
        state.update(name + b"\0" + digest(root / os.fsdecode(name)).encode() + b"\n")
    return state.hexdigest(), len(names)


def prepare(source):
    """tree: a copy of the source. big: COPIES hard-linked copies plus empty jpg files and dangling links."""
    if tree_digest(source) != CORPUS:
        raise ValueError("source tree differs from the pinned corpus")
    for name in ("tree", "big"):
        shutil.rmtree(WORK / name, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, WORK / "tree", symlinks=True)
    files = sorted(os.fsencode(path.relative_to(WORK)) for path in (WORK / "tree").rglob("*") if path.is_file())
    (WORK / "files.txt").write_bytes(b"\n".join(files) + b"\n")
    for copy in range(COPIES):
        base = WORK / "big" / f"c{copy:02}"
        shutil.copytree(WORK / "tree", base, copy_function=os.link)
        (base / "media").mkdir()
        for index in range(200):
            (base / "media" / f"p{index}.jpg").touch()
        for index in range(50):
            (base / "media" / f"l{index}").symlink_to(f"../tree-link{index}")


def measure(args, label, kind, sides, emit):
    report = {"case": label, "sides": {}}
    if getattr(args, "workers", False) and sides["kern"][0] == "/lfind":
        sides = {**sides, "kern -j1": ["/lfind", "-j1", *sides["kern"][1:]]}
    if getattr(args, "workers", False):
        report["commands"] = {k:hashlib.sha256(json.dumps(v).encode()).hexdigest() for k,v in sides.items()}
    for side, meta in launch(kind, sides, args).items():
        walls = [row["wall_ns"] / 1e6 for row in meta["rows"]]
        report["sides"][side] = {
            "median_ms": statistics.median(walls), "min_ms": min(walls),
            "cpu_ms": statistics.median(row["cpu_us"] for row in meta["rows"]) / 1e3,
            "vmhwm_kib": meta["vmhwm_kib"], "exit": sorted({row["exit"] for row in meta["rows"]}),
            "stable": meta["stable"], "output": meta["output"], "samples": meta["rows"]}
        if "tree_memory" in meta:
            report["sides"][side]["tree_memory"] = meta["tree_memory"]
    report["matched"] = len({tuple(side["output"]) for side in report["sides"].values()}) == 1
    emit(report)
    return report


def fixture_files():
    if tree_digest(WORK / "tree") != CORPUS:
        raise ValueError("corpus missing or changed, run --prepare")
    files = (WORK / "files.txt").read_text().splitlines()
    expected = sorted(os.fsencode(path.relative_to(WORK)) for path in (WORK / "tree").rglob("*")
                      if path.is_file() and not path.is_symlink())
    if list(map(os.fsencode, files)) != expected:
        raise ValueError("file list differs from pinned tree")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", action="store_true",
                        help="include serial Kern traversal controls and separate process tree memory runs")
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--runs", type=int, default=15)
    parser.add_argument("--seed", type=int, default=4819)
    parser.add_argument("--out", type=Path, default=WORK / "results.jsonl")
    parser.add_argument("--prepare", type=Path, metavar="LIBRARY",
                        help="build the corpus from a rust-src library directory and exit")
    args = parser.parse_args()
    if args.runs < 1 or args.warmup < 0:
        parser.error("need a positive run count and nonnegative warmup")
    if args.prepare:
        prepare(args.prepare)
        return 0
    files = fixture_files()
    for name, (version, expected) in BLOOD.items():
        if digest(TOOLS[name]) != expected:
            parser.error(f"unexpected digest for {name} {version}")
    header = {"cpu": next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                          if s.startswith("model name")),
              "kernel": os.uname().release, "cores": len(os.sched_getaffinity(0)),
              "sizes": {name: path.stat().st_size for name, path in TOOLS.items()},
              "binaries": {name: digest(path) for name, path in TOOLS.items()},
              "versions": {name: subprocess.run([TOOLS[name], "--version"], capture_output=True,
                                                 text=True).stdout.splitlines()[0] for name in ("rg", "fd")},
              "corpus_sha256": CORPUS[0], "tree_files": len(files),
              "big_entries": sum(len(dirs) + len(names) for _, dirs, names in os.walk(WORK / "big")),
              "warmup": args.warmup, "runs": args.runs, "seed": args.seed}
    if args.workers:
        sources = [HERE, ROOT/"utilities/lfind.kn", ROOT/"utilities/lgrep.kn",
                   ROOT/"native/task/workers-x86_64.s", ROOT/"src/task_workers.s", ROOT/"kern"]
        header.update(scored=False, workers=16, affinity=sorted(os.sched_getaffinity(0)),
                      filelist=digest(WORK/"files.txt"),
                      inputs={str(p.relative_to(ROOT)):digest(p) for p in sources})
    with args.out.open("w") as log:
        def emit(row):
            log.write(json.dumps(row) + "\n")
            log.flush()
            print(json.dumps(row), flush=True)
        emit(header)
        for label, kind, sides in [*grep_cases(files), *find_cases()]:
            if not measure(args, label, kind, sides, emit)["matched"]:
                raise RuntimeError(("different outputs", label))
        if args.workers:
            if any(digest(p) != header["inputs"][str(p.relative_to(ROOT))] for p in sources):
                raise RuntimeError("source changed during measurement")
            if any(digest(p) != header["binaries"][name] for name, p in TOOLS.items()):
                raise RuntimeError("binary changed during measurement")


if __name__ == "__main__":
    raise SystemExit(main())

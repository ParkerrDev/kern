"""Paired local builds and launches of the exact source-token submissions."""
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import signal
from statistics import median
import subprocess
import tempfile
from time import perf_counter_ns

NAMES = ("Kern", "Strict", "C", "Clang", "C++", "Rust", "Go", "ASM x86-64", "Python", "Ruby", "Lua")
SCRIPTS = {"Python": "python3", "Ruby": "ruby", "Lua": "lua"}
CASES = {"clamp": (["42"], 42), "median": (["73", "9", "42"], 42), "between": (["9", "42", "73"], 1)}
BLOCKS = 31
WARMUP = 2
SEED = 178735
REPORT = Path("bench/matched.json")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    scores = {}
    for path in ("bench/tokens.json", "bench/peer-tokens.json"):
        scores.update(json.loads(Path(path).read_bytes())["scores"])
    files = {}
    for name in NAMES:
        tasks = scores["C" if name == "Clang" else name]["tasks"]
        for case in CASES:
            row = tasks[case]
            if not row["passed"] or any(digest(Path(f).read_bytes()) != h for f, h in row["files"].items()):
                raise ValueError(f"stale source for {name} {case}")
            files[case, name] = row["files"]
    return files


def commands(rlib):
    return {
        "Kern": ["./kern", "build", "{source}"],
        "Strict": ["./kern", "build", "{source}", "--strict", "--laws", "{law}", "--order", "--no-solver"],
        "C": ["gcc", "-O2", "-s", "{source}"],
        "Clang": ["clang", "-O2", "-s", "{source}"],
        "C++": ["g++", "-std=c++20", "-O2", "-s", "{source}"],
        "Rust": ["rustc", "--edition=2024", "-O", "-Cstrip=symbols", "--extern", f"anyhow={rlib}", "{source}"],
        "Go": ["go", "build", "-ldflags=-s -w", "-o", "{dest}", "{source}"],
        "ASM x86-64": ["gcc", "-s", "{source}"],
        **{name: [tool, "{source}"] for name, tool in SCRIPTS.items()},
    }


def tools(cmds):
    paths, versions = {}, {}
    for spec in cmds.values():
        tool = spec[0]
        if tool in paths:
            continue
        if tool == "rustc":
            path = subprocess.check_output(["rustup", "which", tool], text=True).strip()
        else:
            path = shutil.which(tool)
        if not path:
            raise ValueError(f"missing {tool}")
        paths[tool] = path
        version = {"go": "version", "lua": "-v", "./kern": "version"}.get(tool, "--version")
        if tool == "./kern":
            versions[tool] = digest(Path(path).read_bytes())
        else:
            versions[tool] = subprocess.check_output([path, version], text=True, stderr=subprocess.STDOUT).splitlines()[0]
    return paths, versions


def order():
    rng = random.Random(SEED)
    for block in range(-WARMUP, BLOCKS):
        jobs = [(case, name) for case in CASES for name in NAMES]
        rng.shuffle(jobs)
        yield block, jobs


def deadline(*_):
    raise TimeoutError("build or launch exceeded 45 seconds")


def timed(command, expected):
    # Polling for a timed subprocess wait can dominate a very short process.
    # Collect the complete reply outside the timed region, after a blocking wait.
    with tempfile.TemporaryFile(dir="build") as output:
        actions = [(os.POSIX_SPAWN_DUP2, output.fileno(), fd) for fd in (1, 2)]
        signal.alarm(45)
        try:
            start = perf_counter_ns()
            pid = os.posix_spawn(command[0], command, os.environ, file_actions=actions)
            try:
                _, status = os.waitpid(pid, 0)
            except TimeoutError:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                raise
            elapsed = perf_counter_ns() - start
        finally:
            signal.alarm(0)
        output.seek(0)
        reply = output.read()
        if status or reply != expected:
            raise ValueError((command, status, reply))
        return elapsed


def collect():
    from tokens import vectors
    from resident import at_output
    signal.signal(signal.SIGALRM, deadline)
    rlib, = Path("bench/rust/target/release/deps").glob("libanyhow-*.rlib")
    cmds = commands(rlib)
    paths, versions = tools(cmds)
    files = sources()
    observations = []
    images = {case: {} for case in CASES}
    validated = set()
    if len(os.sched_getaffinity(0)) != 1 or platform.machine() != "x86_64":
        raise ValueError("pin to one Linux x86-64 CPU")
    os.environ["GOMAXPROCS"] = "1"
    for block, jobs in order():
        for case, name in jobs:
            with tempfile.TemporaryDirectory(dir="build") as folder:
                dest = Path(folder)/"program"
                paths_in = list(files[case, name])
                spec = cmds[name]
                command = [paths[spec[0]]] + [s.format(source=paths_in[0], law=paths_in[-1], dest=dest)
                                              for s in spec[1:]]
                build = None
                if name not in SCRIPTS:
                    if name != "Go":
                        command.extend(["-o", str(dest)])
                    build = timed(command, b"")
                    data = dest.read_bytes()
                    image = dict(bytes=len(data), sha256=digest(data))
                    if images[case].setdefault(name, image) != image:
                        raise ValueError(f"binary changed during trials for {case} {name}")
                    command = [str(dest)]
                if (case, name) not in validated:
                    for xs, answer in vectors(case):
                        timed([*command, *map(str, xs)], f"{answer}\n".encode())
                    validated.add((case, name))
                args, result = CASES[case]
                expected = f"{result}\n".encode()
                runtime = timed(command + args, expected)
                rss = at_output(command + args, expected) if 0 <= block < 7 else None
                observations.append([block, case, name, build, runtime, rss])
    if (versions != tools(cmds)[1] or sources() != files):
        raise ValueError("changed toolchain or inputs")
    return dict(scored=False, system=platform.system(), machine=platform.machine(),
                cpu=next(iter(os.sched_getaffinity(0))), timer="posix_spawn through waitpid",
                model=next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                           if s.startswith("model name")), versions=versions, commands=cmds, library=digest(rlib.read_bytes()),
                sources={c: {n: files[c, n] for n in NAMES} for c in CASES},
                images=images, columns=["block", "case", "tool", "build_ns", "process_ns", "rss_kib"], runs=observations)


def summarize(data):
    files = sources()
    wanted = {c: {n: files[c, n] for n in NAMES} for c in CASES}
    require(data["sources"] == wanted and data["scored"] is False, "wrong cohort")
    require(data["timer"] == "posix_spawn through waitpid", "wrong timer")
    require(data["system"] == "Linux" and data["machine"] == "x86_64", "wrong target")
    require(data["columns"] == ["block", "case", "tool", "build_ns", "process_ns", "rss_kib"],
            "changed trial columns")
    require(set(data["images"]) == set(CASES), "incomplete program list")
    rlib = data["commands"]["Rust"][-2].removeprefix("anyhow=")
    if not re.fullmatch(r"bench/rust/target/release/deps/libanyhow-[a-f0-9]+\.rlib", rlib):
        raise ValueError("unknown Rust library")
    require(data["commands"] == commands(rlib), "changed build settings")
    require(set(data["versions"]) == {cmd[0] for cmd in commands(rlib).values()}, "missing version")
    for h in (data["library"], data["versions"]["./kern"]):
        require(re.fullmatch("[a-f0-9]{64}", h), "missing tool digest")
    groups = {key: [] for key in files}
    expected = ((b, c, n) for b, jobs in order() for c, n in jobs)
    for key, row in zip(expected, data["runs"], strict=True):
        block, case, name, build, launch, rss = row
        require(key == (block, case, name), "changed order or assignment")
        require(positive(launch) and (build is None if name in SCRIPTS else positive(build)),
                "invalid build or launch")
        require(positive(rss) if 0 <= block < 7 else rss is None, "invalid memory reading")
        if block >= 0:
            groups[case, name].append((build, launch, rss))
    out = {}
    for case in CASES:
        out[case] = {}
        images = data["images"][case]
        require(set(images) == set(NAMES) - SCRIPTS.keys(), "changed executable list")
        for name in NAMES:
            build, launch, rss = zip(*groups[case, name])
            scores = dict(process=median(launch)/1000, rss=median(rss[:7]))
            if name not in SCRIPTS:
                image = images[name]
                require(positive(image["bytes"]) and re.fullmatch("[a-f0-9]{64}", image["sha256"]),
                        "missing executable identity")
                scores.update(build=median(build)/1e6, bytes=image["bytes"])
            out[case][name] = scores
    return out


def build_intervals(data):
    """Compiler duration divided by strict Kern duration within each block."""
    from evaluation.stats.timings import ratios
    summarize(data)
    builds = {(task, block, tool): (index, duration)
              for index, (block, task, tool, duration, _, _) in enumerate(data["runs"]) if block >= 0}
    cells = {}
    for task in CASES:
        for tool in ("C", "Clang", "Rust"):
            values = []
            for block in range(BLOCKS):
                first, candidate = builds[task, block, tool]
                second, baseline = builds[task, block, "Strict"]
                values.append(dict(block=str(block), first="candidate" if first < second else "baseline",
                                   candidate=candidate, baseline=baseline, candidate_ok=True, baseline_ok=True))
            cells[task + "/" + tool] = values
    return ratios(cells, list(cells), False)


def positive(value):
    return type(value) is int and value > 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


if __name__ == "__main__":
    result = collect()
    summarize(result)
    Path("build/matched.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")

"""Paired public compiler-process observations. No linking or acceptance score."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import select
import statistics
import subprocess
import tempfile
import time

from evaluation.builds.archive import recorded_input
from evaluation.conformance.cache import frame
from evaluation.conformance.offline import validate as validate_image
from evaluation.contract import canonical, digest, require

ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "lfetch": ("utilities/lfetch.kn", "--io", "--net"),
    "lls": ("utilities/lls.kn", "--io"),
    "lgrep": ("utilities/lgrep.kn", "--io", "--workers"),
    "lfind": ("utilities/lfind.kn", "--io", "--workers"),
    "clamp": ("examples/clamp.kn", "--strict", "--laws", "examples/laws.kn"),
    "sum": ("examples/sum.kn",),
}
QUERIES = dict(lfetch=8, lls=0, lgrep=0, lfind=0, clamp=12, sum=7)
SEED = 6301
BLOCKS = 30
TIMER = time.monotonic_ns
ENV = {"PATH": os.defpath, "LC_ALL": "C"}


def plan():
    rng = random.Random(SEED)
    for block in range(BLOCKS):
        order = list(CASES)
        rng.shuffle(order)
        for name in order:
            yield block, name, rng.choice(["session", "standalone"])


def identity(compiler):
    paths = {str(s): digest((ROOT/s).read_bytes()) for args in CASES.values() for s in args if s.endswith(".kn")}
    paths.update(compiler=digest(compiler.read_bytes()),
                 solver=digest((compiler.parent/".venv/bin/z3").read_bytes()),
                 runner=digest(Path(__file__).read_bytes()), cache=digest((ROOT/"evaluation/conformance/cache.py").read_bytes()))
    return paths


def process(tool, args, output):
    times = {}
    start = TIMER()
    for verb, options in (("check", ()), ("build", ("-o", output))):
        before = TIMER()
        completed = subprocess.run([tool, "--json", verb, *args, *options], cwd=ROOT, env=ENV,
                                   stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True)
        times[verb+"_ns"] = TIMER()-before
        expected = b'{"level":"info","action":"check","success":true}\n' if verb == "check" else b""
        require(completed.stdout == b"" and completed.stderr == expected, "standalone streams")
    times["pair_ns"] = TIMER()-start
    return times


def request(proc, batch, expected):
    start = TIMER()
    proc.stdin.write(batch)
    proc.stdin.flush()
    require(select.select([proc.stdout], [], [], 15)[0], "missing session reply")
    line = proc.stdout.readline()
    elapsed = TIMER()-start
    require(line == json.dumps(expected, separators=(",", ":")).encode()+b"\n", "session result")
    return elapsed


def resident(proc):
    lines = Path(f"/proc/{proc.pid}/smaps_rollup").read_text().splitlines()
    return {l.split(":")[0]:int(l.split()[1]) for l in lines if l.startswith(("Rss:", "Pss:", "Private_Dirty:"))}


def session(tool, args, output, queries):
    check = frame("check", *args)
    build = frame("build", *args, "-o", str(output))
    start = TIMER()
    with subprocess.Popen([tool, "session"], cwd=ROOT, env=ENV, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            launch = TIMER()-start
            first = dict(status=0, proof="miss" if queries else "none", queries=queries)
            second = dict(status=0, proof="hit" if queries else "none", queries=queries)
            a = request(proc, check, first)
            b = request(proc, build, second)
            pair = TIMER()-start
            memory = resident(proc)
            before_exit = TIMER()
            proc.stdin.close()
            require(proc.wait(timeout=10) == 0 and proc.stdout.read() == proc.stderr.read() == b"", "session exit")
            shutdown = TIMER()-before_exit
        finally:
            if proc.poll() is None:
                proc.kill()
    return dict(launch_ns=launch, check_ns=a, build_ns=b, pair_ns=pair, shutdown_ns=shutdown,
                supervisor_kib=memory, queries=queries, proof=[first["proof"], second["proof"]])


def collect(compiler):
    tools = identity(compiler)
    rows = []
    with tempfile.TemporaryDirectory(prefix="kern-session-") as tmp:
        for index, (block, name, first) in enumerate(plan()):
            row = dict(block=block, name=name, first=first)
            output = Path(tmp)/f"sample-{index}"
            for side in (first, "session" if first == "standalone" else "standalone"):
                args = CASES[name]
                if side == "session":
                    result = session(compiler, args, output, QUERIES[name])
                else:
                    result = process(compiler, args, output)
                image = output.read_bytes()
                validate_image(image, "x86_64", name == "lfetch")
                row[side] = dict(result, image=digest(image))
                output.unlink()
            rows.append(row)
    require(identity(compiler)==tools, "tool or input changed")
    return dict(scored=False, status="NOT_RUN", schema="kern.session.pairs.v1", seed=SEED,
                host=platform.platform(), affinity=sorted(os.sched_getaffinity(0)), inputs=tools,
                arguments=CASES, os_page_cache="uncontrolled", compiler_cache="none",
                proof_cache="empty before each pair, private to session", observations=rows)


def validate(report):
    require(report["status"]=="NOT_RUN" and report["scored"] is False
            and report["schema"]=="kern.session.pairs.v1" and report["seed"]==SEED, "scope")
    require(canonical(report["arguments"])==canonical(CASES) and report["os_page_cache"]=="uncontrolled"
            and report["proof_cache"]=="empty before each pair, private to session"
            and report["compiler_cache"]=="none", "workload or cache state")
    # The original check and build experiment predates subtree scheduling.
    # Keep that runner and its exact traversal source bound to each other.
    old = report["inputs"]["runner"] == "13199589fd827c2777cf0477eb297c4ab48ce99e73c9e324302d38a804f1e69f"
    runner = Path(__file__)
    if old:
        runner = runner.parent/"history/session-original.py"
    require(report["inputs"]["runner"] == digest(runner.read_bytes()), "runner identity")
    for path in {p for case in CASES.values() for p in case if p.endswith(".kn")}:
        source = path
        if old and path == "utilities/lfind.kn":
            source = "evaluation/blood/archive/lfind-root.kn"
        elif old and path == "utilities/lfetch.kn":
            source = "evaluation/builds/history/lanes-lfetch.kn"
        content = recorded_input(source) if old else (ROOT/source).read_bytes()
        require(report["inputs"][path] == digest(content), "source identity")
    images = {}
    for row, (block, name, first) in zip(report["observations"], plan(), strict=True):
        require((row["block"],row["name"],row["first"])==(block,name,first), "order")
        standalone, shared = row["standalone"], row["session"]
        n = QUERIES[name]
        require(shared["queries"]==n and shared["proof"]==(["miss","hit"] if n else ["none","none"]), "reuse")
        memory = shared["supervisor_kib"]
        require(0 < memory["Pss"] <= memory["Rss"] and 0 <= memory["Private_Dirty"] <= memory["Rss"], "memory")
        for result in (standalone,shared):
            require(all(type(result[k]) is int and result[k] > 0
                        for k in ("check_ns","build_ns","pair_ns")), "timing")
            require(result["pair_ns"] >= result["check_ns"]+result["build_ns"]+result.get("launch_ns",0), "total")
            require(len(bytes.fromhex(result["image"]))==32
                    and images.setdefault(name, result["image"]) == result["image"], "changed image")
        require(shared["launch_ns"]>0 and shared["shutdown_ns"]>0, "supervisor timing")


def medians(report):
    for name in CASES:
        rows = [r for r in report["observations"] if r["name"] == name]
        print(name, *(round(statistics.median(r[side][field+"_ns"] for r in rows)/1e6,3)
                      for field in ("check","build","pair") for side in ("standalone","session")),
              int(statistics.median(r["session"]["supervisor_kib"]["Rss"] for r in rows)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("./kern"))
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        report = json.loads(args.verify.read_bytes())
        validate(report)
        medians(report)
    else:
        report = collect(args.compiler.resolve(strict=True))
        validate(report)
        print(canonical(report).decode())

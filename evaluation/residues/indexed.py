"""Replay the indexed sum experiment on the archived CLI suite."""
import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile
import zipfile

from evaluation.matched.cases import TASKS, cases
from evaluation.observe import Capture, write_report

STUDY = Path("docs/matched-runs/20261216T221432688031Z.json.gz")
SOURCES = Path("docs/matched-sources.zip")
PEERS = {"C": "c/suite", "Go": "go/suite", "ZeroLang": "0/suite", "Blood (bawk)": "bawk/bawk"}
NAMES = ("before", "after", *PEERS)
WORK = (("partition", 4), ("partition", 32), ("unique", 4), ("totient", 4))
COLUMNS = "session task batch block name answer elapsed_ns cpu_us rss_kib".split()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(ok, what):
    if not ok:
        raise ValueError(what)


def archived():
    return json.loads(gzip.decompress(STUDY.read_bytes()))


def build(folder, previous, current, peers):
    ref = archived()
    with zipfile.ZipFile(SOURCES) as z:
        for name, ext in (("Metal", "kn"), ("Blood (bawk)", "bawk")):
            for filename, expected in ref["entries"][name]["sources"].items():
                data = z.read(f"{ext}/{filename}")
                require(sha256(data).hexdigest() == expected, filename)
                (folder / filename).write_bytes(data)
    commands = {}
    for name, tool in (("before", previous), ("after", current)):
        out = folder / name
        subprocess.run([tool.resolve(), "build", "Suite.kn", "--io", "--opt", "-o", out],
                       cwd=folder, check=True)
        commands[name] = [out]
    for name, path in PEERS.items():
        commands[name] = [(peers / path).resolve()]
    commands["Blood (bawk)"] += ["-f", "Suite.awk", "--"]
    meter = folder / "meter"
    subprocess.run(["gcc", "-O2", "evaluation/observe/meter.c", "-o", meter], check=True)
    require(digest(meter) == ref["meter"], "meter")
    tools = {k: digest(cmd[0]) for k, cmd in commands.items()}
    verify_tools(tools, ref)
    return meter, commands, tools


def verify_tools(tools, ref):
    for name in ("before", *PEERS):
        key = "Metal" if name == "before" else name
        require(tools[name] == ref["entries"][key]["tool"], name)
    require(tools["before"] != tools["after"], "unchanged candidate")


def schedule():
    for session in range(1, 3):
        rng = random.Random(f"indexed-{session}")
        for task, copies in rng.sample(WORK, len(WORK)):
            for block in range(-1, 12):
                if block < 0 or block % 2 == 0:
                    order = rng.sample(NAMES, len(NAMES))
                else:
                    order = order[::-1]
                batch = cases(task) * copies
                random.Random(f"inputs-1/{session}/{task}/{block}").shuffle(batch)
                args = [str(list(TASKS).index(task)), *(s for s, _ in batch)]
                answer = "".join(f"{x}\n" for _, x in batch).encode()
                for name in order:
                    yield [session, task, len(batch), block, name, sha256(answer).hexdigest()], args, answer


def collect(args):
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp).resolve()
        meter, commands, tools = build(folder, args.before, args.after, args.peers)
        sizes = {k: commands[k][0].stat().st_size for k in ("before", "after")}
        # Check the complete suite before measuring the selected cases.
        for name in ("before", "after"):
            for i, task in enumerate(TASKS):
                batch = cases(task)
                p = subprocess.run([*commands[name], str(i), *(s for s, _ in batch)],
                                   capture_output=True, check=True, timeout=15, cwd=folder)
                expected = "".join(f"{x}\n" for _, x in batch).encode()
                require(not p.stderr and p.stdout == expected, (name, task))
        with Capture(args.conditions, exclude=[args.cpu]) as host:
            os.sched_setaffinity(0, {args.cpu})
            for key, inputs, expected in schedule():
                session, task, size, block, name, _ = key
                with host.trial(name, f"{session}/{task}/{size}", block):
                    p = subprocess.run([meter, *commands[name], *inputs], cwd=folder,
                                       capture_output=True, timeout=30, check=True)
                warning, sep, stats = p.stderr.rpartition(b"\nKERN_TIME ")
                require(not warning and sep and p.stdout == expected, key)
                start, stop, _, user, system, peak, _, _, _, status = map(int, stats.split())
                require(stop > start and status == 0, key)
                rows.append(key + [stop-start, user+system, peak])
        result = dict(columns=COLUMNS, tools=tools, sizes=sizes, cpu=args.cpu, nice=os.nice(0),
                      compilers=[digest(args.before), digest(args.after)], study=digest(STUDY),
                      sources=digest(SOURCES), runner=digest(Path(__file__)), rows=rows,
                      host={k: host.report[k] for k in ("samples", "risks", "gaps", "review")})
        verify(result)
        write_report(args.output, result)


def verify(data):
    require(data["columns"] == COLUMNS and data["study"] == digest(STUDY), "study")
    require(data["sources"] == digest(SOURCES) and data["runner"] == digest(Path(__file__)), "sources")
    verify_tools(data["tools"], archived())
    for (key, _, _), row in zip(schedule(), data["rows"], strict=True):
        require(key == row[:6] and len(row) == 9, key)
        require(all(type(x) is int and x > 0 for x in row[6:]), row)
    print("Validated", len(data["rows"]), "launch records", data["sizes"], data["host"]["risks"])
    for task, copies in WORK:
        size = copies * len(cases(task))
        subset = [r for r in data["rows"] if r[1:3] == [task, size] and r[3] >= 0]
        for name in NAMES:
            own = sorted(r for r in subset if r[4] == name)
            new = sorted(r for r in subset if r[4] == "after")
            m = [median(r[i] for r in own)/scale for i, scale in ((6, 1e6), (7, 1e3), (8, 1))]
            ratios = [[a[i]/b[i] for a,b in zip(new, own, strict=True)] for i in (6, 7)]
            paired = ["%.3f (%.3f, %.3f)" % (median(v), median(v[:12]), median(v[12:]))
                      for v in ratios]
            print(task, size, name, *(f"{x:.4f}" for x in m), *paired)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    run = actions.add_parser("collect")
    for field in ("before", "after", "peers", "conditions", "output"):
        run.add_argument(field, type=Path)
    run.add_argument("--cpu", type=int, required=True)
    actions.add_parser("check").add_argument("result", type=Path)
    options = parser.parse_args()
    if options.action == "collect":
        collect(options)
    else:
        verify(json.loads(options.result.read_bytes()))

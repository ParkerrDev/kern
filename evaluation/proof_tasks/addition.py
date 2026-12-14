"""Unscored fresh-process proof checks of recursive addition on a shared host."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import subprocess
import tempfile

from evaluation.stats import positive, require
from evaluation.stats.timings import ratios
from . import ROOT, canonical, digest, fixtures
from .naturals import EXAMPLE, verify

REPORT = ROOT.parents[1]/"bench/proof-addition.json"
LAUNCHER = ROOT.parent/"distance/measure.c"
FIRST_NATIVE = ROOT.parents[1]/"bench/proof-addition-native.json"
INITIAL = ROOT.parents[1]/"bench/proof-addition-initial.json"
SEED = 173912
TOOLS = ("Kern", "Lean", "Bend")
COMMANDS = {
    "Kern": ["check", "Addition.kn", "--no-solver"],
    "Lean": ["Addition.lean"],
    "Bend": ["Addition.bend", "--verdict"],
}
OK = {"Kern": (b"", b"checked\n"), "Lean": (b"", b""), "Bend": (b"ALL PROOFS CHECK\n", b"")}
BEND = "277a7fb5fc7a4920d97e3c5483411938b56ee1d70a5c4da52bfffa065ea1f809"
MUTATE = {
    "Kern": ("== x by", "== plus(x,plus(y,z))", "== succ(plus(x,y))", "== plus(y,x)"),
    "Lean": ("plus x 0 = x", "z = plus x (plus y z)", "= (plus x y).succ", "y = plus y x"),
    "Bend": ("{plus(x, 0n) == x : Nat", "== plus(x, plus(y, z))", "== 1n+plus(x, y)", "== plus(y, x)"),
}


def modules():
    model, reference, _ = fixtures()
    # Include the definition, all statements and the proof bodies. No
    # precompiled Tasks or Reference module is used for the measured check.
    lean = (model.split("def join ")[0] +
            reference.split("namespace ProofTasks\n\n")[1].split("theorem revLast")[0] +
            "end ProofTasks\n")
    bend = (ROOT/"Addition.bend").read_bytes()
    require(digest(bend) == BEND, "unreviewed Bend source")
    return {"Kern":EXAMPLE.read_bytes(), "Lean":lean.encode(), "Bend":bend}


def mutations(tool, raw):
    for match in MUTATE[tool]:
        # Replace the right side by its successor at this statement only.
        op = "=" if tool == "Lean" else "=="
        left, rhs = match.split(op+" ")
        value, sep, tail = rhs.partition({"Kern":" by","Lean":"\n","Bend":" : Nat"}[tool])
        change = {"Kern":f"succ({value})", "Lean":f"Nat.succ ({value})", "Bend":f"1n+{value}"}[tool]
        require(raw.count(match.encode()) == 1, f"ambiguous mutation {match}")
        yield raw.replace(match.encode(), (left+op+" "+change+sep+tail).encode())


def schedule():
    rng = random.Random(SEED)
    for i in range(-2,30):
        yield i, rng.sample(TOOLS, len(TOOLS))


def valid_hash(value):
    return re.fullmatch("[0-9a-f]{64}", value) is not None


def refutation(tool, source, result):
    expected = {"Kern":"E55 induction base case failed", "Bend":"SOME PROOFS FAIL",
                "Lean":"error:"}
    require(result["source"] == digest(source) and result["status"] == 1
            and expected[tool] in result["out"]+result["err"], f"invalid refutation for {tool}")


def source_path(directory, name):
    return directory/next(arg for arg in COMMANDS[name] if arg.startswith("Addition."))


def analyze(data, initial=False):
    require(data["scored"] is False and data["status"] == "NOT_RUN" and data["seed"] == SEED,
            "changed proof scope")
    require(data["commands"] == COMMANDS and set(data["images"]) == set(TOOLS), "checker substitution")
    if not initial:
        require(data["launcher"]["source"] == digest(LAUNCHER.read_bytes())
                and valid_hash(data["launcher"]["binary"]), "unrecognized measurement launcher")
    for tool, raw in modules().items():
        image = data["images"][tool]
        require(image["source"] == digest(raw) and image["bytes"] == len(raw)
                and valid_hash(image["binary"]), "source or executable drift")
        positive(image["tokens"])
        probes = image["mutations"]
        for source, row in zip(mutations(tool, raw), probes, strict=True):
            refutation(tool, source, row)
    require(data["kernel"]["source_sha256"] == data["images"]["Kern"]["source"]
            and data["kernel"]["audit"]["lean_sha256"] == data["images"]["Lean"]["binary"],
            "unbound proof replay")
    require(len({entry["binary"] for entry in data["images"].values()}) == 3, "aliased checkers")
    cells = {peer:[] for peer in TOOLS[1:]}
    for (i, order), block in zip(schedule(), data["blocks"], strict=True):
        trials = block["trials"]
        require(block["index"] == i and [row["name"] for row in trials] == order, "changed order")
        elapsed = {}
        for row in trials:
            tool = row["name"]
            out, err = OK[tool]
            require(row["status"] == 0 and row["out"] == out.decode() and row["err"] == err.decode(),
                    "incomplete proof check")
            if not initial:
                positive(row["cpu_ms"])
                positive(row["peak_kib"])
            elapsed[tool] = positive(row["ns"])/1e6
        if i >= 0:
            for peer in cells:
                first = "candidate" if order.index("Kern")<order.index(peer) else "baseline"
                cells[peer].append(dict(block=str(i), first=first, candidate_ok=True, baseline_ok=True,
                                        candidate=elapsed["Kern"], baseline=elapsed[peer]))
    return ratios(cells, tuple(cells), core=False)


def check(data):
    initial = json.loads(INITIAL.read_bytes())
    require(data["initial"] == digest(INITIAL.read_bytes())
            and initial["wall_ms"] == analyze(initial, initial=True), "unbound initial run")
    first = json.loads(FIRST_NATIVE.read_bytes())
    require(data["first_native"] == digest(FIRST_NATIVE.read_bytes())
            and first["wall_ms"] == analyze(first) and first["launcher"] == data["launcher"],
            "changed first native timing run")
    for field in ("commands","images","seed","affinity","cpu","system","tokenizer"):
        require(data[field] == initial[field] == first[field], f"changed between runs: {field}")
    require(initial["kernel"] == first["kernel"], "inconsistent initial replay")
    # Only the untimed Lean replay program changed. All checker binaries,
    # measured inputs, statements, declarations and axiom reports must match.
    earlier = first["kernel"]
    audit = dict(earlier["audit"], proof_sha256=data["kernel"]["audit"]["proof_sha256"])
    require(data["kernel"] == dict(earlier, audit=audit), "changed statements between runs")
    require(data["wall_ms"] == analyze(data), "stale proof timings")
    require(data["kernel"] == verify(EXAMPLE.read_text()), "changed proof replay")


def launch(work, env, checker, name):
    # Stop the clock at wait4 in the same launcher as the distance suite.
    # Python waiting for the launcher and parsing its reply is untimed.
    command = [work/"measure", checker, *COMMANDS[name]]
    run = subprocess.run(command, cwd=work, timeout=30, env=env, capture_output=True)
    out, err = OK[name]
    require(run.returncode == 0 and run.stdout == out and run.stderr.startswith(err),
            f"failed check in {name}: {run.stdout[:180]} {run.stderr[:180]}")
    tail = run.stderr[len(err):]
    require(re.fullmatch(rb"[0-9]+[.][0-9]{6} [0-9]+[.][0-9]{3} [0-9]+\n", tail), "invalid timing")
    wall, cpu, rss = tail.split()
    return dict(name=name, status=run.returncode, out=run.stdout.decode(), err=err.decode(),
                ns=int(wall.replace(b".",b"")), cpu_ms=float(cpu), peak_kib=int(rss))


def collect():
    import tiktoken
    encoding = tiktoken.get_encoding("o200k_base")
    paths = {"Kern":ROOT.parents[1]/"kern", "Lean":Path(shutil.which("lean")).resolve(),
             "Bend":Path(shutil.which("bend")).resolve()}
    source = modules()
    proof = verify(source["Kern"].decode())
    images = {}
    blocks = []
    runner = Path(__file__)
    harness = {p.name:digest(p.read_bytes()) for p in (runner, ROOT/"naturals.py")}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        subprocess.run(["cc","-O2","-Wall","-Werror",LAUNCHER,"-o",work/"measure"],
                       check=True, timeout=30)
        launcher = dict(source=digest(LAUNCHER.read_bytes()), binary=digest((work/"measure").read_bytes()))
        env = dict(os.environ, BEND_NO_TELEMETRY="1")
        for key in ("LEAN_PATH", "LEAN_SRC_PATH"):
            env.pop(key, None)
        def invoke(name):
            return subprocess.run([paths[name], *COMMANDS[name]], cwd=work, timeout=30,
                                  env=env, capture_output=True)
        for tool, raw in source.items():
            file = source_path(work, tool)
            probes = []
            images[tool] = dict(source=digest(raw), bytes=len(raw), tokens=len(encoding.encode(raw.decode())),
                                binary=digest(paths[tool].read_bytes()), mutations=probes)
            for invalid in mutations(tool, raw):
                file.write_bytes(invalid)
                result = invoke(tool)
                row = dict(source=digest(invalid), status=result.returncode,
                           out=result.stdout.decode(), err=result.stderr.decode())
                refutation(tool, invalid, row)
                probes.append(row)
            file.write_bytes(raw)
        for i, order in schedule():
            trials = []
            for tool in order:
                trials.append(launch(work, env, paths[tool], tool))
            blocks.append(dict(index=i, trials=trials))
        for tool, raw in source.items():
            file = source_path(work, tool)
            require(digest(paths[tool].read_bytes()) == images[tool]["binary"] and file.read_bytes() == raw,
                    "checker or source changed")
    model = next(l.split(": ")[1] for l in Path("/proc/cpuinfo").read_text().splitlines()
                 if l.startswith("model name"))
    data = dict(harness=harness, launcher=launcher, initial=digest(INITIAL.read_bytes()),
                first_native=digest(FIRST_NATIVE.read_bytes()),
                status="NOT_RUN",scored=False,seed=SEED,commands=COMMANDS,images=images,blocks=blocks,
                kernel=proof, cpu=model, system=platform.release(), affinity=sorted(os.sched_getaffinity(0)),
                tokenizer=f"o200k_base (tiktoken {tiktoken.__version__})")
    data["wall_ms"] = analyze(data)
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", type=Path)
    args = cli.parse_args()
    if args.collect:
        data = collect()
        with args.collect.open("xb") as f:
            f.write(canonical(data)+b"\n")
    else:
        data = json.loads(REPORT.read_bytes())
        check(data)
    print(canonical(data["wall_ms"]).decode())

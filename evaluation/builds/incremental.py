"""Compare a full proof session and scoped reuse after the same edit."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
from time import monotonic_ns

from evaluation.builds.session import ENV, frame, request
from evaluation.stats import require
from evaluation.stats.timings import ratios

ARCHIVE = Path("bench/incremental.json")
REVISION = "bd17bd710b7bc779943cc5cfe82690eb9ceff1c3"
BASE = Path("evaluation/distance/oriented.kn")
SEED, WARMUP, ROUNDS = 630192, 2, 30
CASES = {
    "same": ("No edit", "", ""),
    "buffer": ("Output buffer", "results[8192]", "results[4096]"),
    "law": ("Tie rule", "a,a)==(i<j)", "a,a)==(j>i)"),
    "append": ("Extra law", "layout Distance",
               "law spare(i,j)=pair_slot(i,j)<8128\nlayout Distance"),
    "slot": ("Slot formula", "j*(j-1)/2+i", "i+j*(j-1)/2"),
    "owner": ("Pair selection", "a==b && i<j", "a==b && j>i"),
    "wrong": ("False law", "a,a)==(i<j)", "a,a)==(i>j)"),
}
WORDS = ["", "a", "abc", "ba", "a"*63, "b"*64, "ab"*33, "x"*129]
OPTIONS = ["--io", "--opt"]
PINS = {
    "compiler_image": "7929c3ab71cf6d881e47e4d993e98d98feaed72df4dc8225a27fcb20ebf96bcc",
    "solver": "da6ff4e0768c4deb4fff02b9feb77d7f0a300fcef85dccb96dff896330e874fa",
    "inputs": {
        "same": "928e0268e4e3e8f914602d31d5e0ae7c2a3df82fa3f70bd400bbc5728460021c",
        "buffer": "5b8e951d6be80aad46d98dbc3561385b3412ad8f5b89ad295b6a8d99f7a95cdd",
        "law": "9c8cecedd886f3f039b2f9e1ca3df89a85c80711751c091e93d8ed12fe23cad6",
        "append": "8a08274b7f1ff146b8c8939973ad7529923f70b4736e1ac152a841cc1b4f4ca1",
        "slot": "104ce89c727741104dbd3079f7123129609ad9271dbf43cf7c3ef5e9f0ad16a3",
        "owner": "b9475fb52ed0ea367a3208b89718f54fff4eea18f24c126f9e4ce7befe0c672c",
        "wrong": "da8c02c6dbc3811a17605d697d428e1c1652b4701f6dfb7df1e59eafde647739"
    },
    "output": "58ef13bd3d0fc80e53e281d66e29490b072c2c9206f1d552ce0019344319193c",
    "flags": [
        "--io",
        "--opt"
    ],
    "words": [
        "",
        "a",
        "abc",
        "ba",
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        "ababababababababababababababababababababababababababababababababab",
        "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
    ]
}
REUSED = dict(same=30, buffer=30, law=28, append=30, slot=12, owner=2)
ORIGINAL = "4283b8acc9168e8871a395715fb5d08d126fe0a9149e6346b112fa81175b222e"
ARTIFACTS = dict(same=ORIGINAL, law=ORIGINAL, append=ORIGINAL, wrong="E34",
                 buffer="b2adfc5fa1abfe6449d328838b7116ce2acbff540a9711dd54816b0898e50f6d",
                 slot="dfd45281d5f9b06a8c4b34ead94bfa7f8d6ffa63f580d11cec63e8bf67d48bd2",
                 owner="8c110b3a32f936671f3748edbb00ce1b4fe9224f3adf4471a23dcc62ef91f846")


def edited(key):
    text = BASE.read_text()
    _, before, after = CASES[key]
    if not before:
        return text.encode()
    require(text.count(before) == 1, "edit target changed")
    return text.replace(before, after).encode()


def distance(a, b):
    row = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        next_row = [i]
        for j, y in enumerate(b, 1):
            next_row.append(min(row[j]+1, next_row[-1]+1, row[j-1]+(x != y)))
        row = next_row
    return row[-1]


def digest(data):
    return sha256(data).hexdigest()


def image(path):
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        out = Path(tmp)/"image.bin"
        subprocess.run(["objcopy", "-O", "binary", path, out], check=True)
        return digest(out.read_bytes())


def inputs(tool):
    expected = "".join(f"{distance(a, b)}\n" for a, b in combinations(WORDS, 2)).encode()
    return dict(compiler_image=image(tool), solver=digest((tool.parent/".venv/bin/z3").read_bytes()),
                inputs={key: digest(edited(key)) for key in CASES}, output=digest(expected),
                flags=OPTIONS, words=WORDS)


def schedule():
    rng = random.Random(SEED)
    for n in range(WARMUP+ROUNDS):
        keys = list(CASES)
        rng.shuffle(keys)
        for key in keys:
            yield n, key, rng.choice(["candidate", "baseline"])


def requests(tool, work, initial, update, options, queries, reuse):
    """One supervisor per pair of requests, changing the source between them."""
    src = work/"file.kn"
    out = work/"run"
    src.write_bytes(initial)
    out.write_bytes(b"unpublished")
    args = [tool, "session"] + (["--incremental"] if reuse else [])
    prior = dict(status=0, proof="miss", queries=queries)
    if reuse:
        prior.update(reused=0)
    start = monotonic_ns()
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          cwd=work, env=ENV, bufsize=0) as proc:
        try:
            request(proc, frame("check", src.name, *options), prior)
            prime = monotonic_ns()-start
            src.write_bytes(update)
            cmd = frame("build", src.name, *options, "-o", out.name)
            begin = monotonic_ns()
            proc.stdin.write(cmd)
            stdout, stderr = proc.communicate(timeout=15)
            elapsed = monotonic_ns()-begin
            require(proc.returncode == 0 and stdout.count(b"\n")==1, "bad session stream")
        finally:
            if proc.poll() is None:
                proc.kill()
    reply = json.loads(stdout)
    return src, out, reply, stderr, prime, elapsed


def invocation(tool, work, key, reuse):
    src, out, reply, stderr, prime, elapsed = requests(
        tool, work, edited("same"), edited(key), OPTIONS, 30, reuse)
    if key == "wrong":
        error = json.loads(stderr)
        require((error["code"], error["line"], error["path"]) == ("E34", 12, src.name)
                and out.read_bytes() == b"unpublished", "wrong failure or stale output")
        artifact = "E34"
    else:
        require(not stderr, "unexpected diagnostic")
        result = subprocess.run([out, *WORDS], cwd=work, env=ENV, capture_output=True, check=True, timeout=5)
        require(not result.stderr and digest(result.stdout)==PINS["output"], "distance mismatch")
        artifact = digest(out.read_bytes())
    return dict(reply=reply, artifact=artifact, prime_ns=prime, edit_ns=elapsed)


def expected(key, reuse):
    if key == "wrong":
        return dict(status=1, proof="rejected", queries=0)
    count = 32 if key == "append" else 30
    if reuse:
        return dict(status=0, proof="hit" if REUSED[key] == count else "partial",
                    queries=count, reused=REUSED[key])
    return dict(status=0, proof="hit" if key == "same" else "miss", queries=count)


def validate_trial(key, mode, trial):
    require(trial["artifact"] == ARTIFACTS[key] and trial["reply"] == expected(key, mode=="candidate"),
            "wrong artifact or proof disposition")
    for field in ("prime_ns", "edit_ns"):
        require(type(trial[field]) is int and trial[field]>0, "missing elapsed time")


def compute(data):
    require(data["revision"] == REVISION and data["acceptance"] == "NOT_RUN" and data["pins"] == PINS
            and data["warmup"] == WARMUP and data["rounds"] == ROUNDS and data["seed"] == SEED,
            "changed incremental experiment")
    return paired(data, CASES, schedule(), validate_trial)


def paired(data, cases, ordering, validate):
    cells = {f"{key}/{phase}":[] for key in cases for phase in ("edit", "pair")}
    for (n, key, first), item in zip(ordering, data["samples"], strict=True):
        require((n, key, first) == (item["block"], item["case"], item["first"]), "changed schedule")
        for mode in ("baseline", "candidate"):
            validate(key, mode, item[mode])
        if n < WARMUP:
            continue
        for phase in ("edit", "pair"):
            record = dict(block=str(n), first=first, candidate_ok=True, baseline_ok=True)
            for mode in ("baseline", "candidate"):
                duration = item[mode]["edit_ns"]
                if phase == "pair":
                    duration += item[mode]["prime_ns"]
                record[mode] = duration/1e6
            cells[f"{key}/{phase}"].append(record)
    return ratios(cells, list(cells), False)


def export():
    data = json.loads(ARCHIVE.read_bytes())
    stats = compute(data)
    require(stats == data["intervals"], "incorrect incremental intervals")
    rows = {"edit": [], "combined": []}
    out = StringIO()
    sheet = csv.writer(out, lineterminator="\n")
    sheet.writerow(["change", "phase", "rounds", "ordinary_ms", "incremental_ms", "paired_ratio",
                    "simultaneous95_low", "simultaneous95_high", "queries", "reused", "outcome"])
    for key, (label, _, _) in CASES.items():
        reply = expected(key, True)
        for phase in ("edit", "pair"):
            cell = stats["cells"][f"{key}/{phase}"]
            times = [cell[side]["median"] for side in ("baseline", "candidate")]
            rows["combined" if phase == "pair" else phase].append([label, *[round(x, 3) for x in times]])
            sheet.writerow([key, phase, ROUNDS, *times, cell["ratio"], *cell["simultaneous95"],
                            reply["queries"] or "", reply.get("reused", ""), reply["proof"]])
    return rows, out.getvalue()


def collect(tool, dest):
    cpus = sorted(os.sched_getaffinity(0))
    require(len(cpus)==1, "pin to one logical CPU")
    require(not dest.exists() and inputs(tool)==PINS, "choose a new path and the pinned compiler and inputs")
    data = dict(revision=REVISION, pins=PINS, acceptance="NOT_RUN", seed=SEED, warmup=WARMUP,
                rounds=ROUNDS, cpu=cpus[0], nice=os.nice(0), compiler=digest(tool.read_bytes()), samples=[])
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        for n, key, first in schedule():
            sample = dict(block=n, case=key, first=first)
            for mode in [first, "baseline" if first=="candidate" else "candidate"]:
                sample[mode] = invocation(tool, Path(tmp).resolve(), key, mode=="candidate")
                validate_trial(key, mode, sample[mode])
            data["samples"].append(sample)
            if len(data["samples"]) % len(CASES) == 0:
                print("Checked block", n+1, flush=True)
    require(inputs(tool) == PINS and data["compiler"] == digest(tool.read_bytes()), "inputs changed")
    data["intervals"] = compute(data)
    with dest.open("x") as out:
        print(json.dumps(data, separators=(",", ":")), file=out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("compiler", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    collect(args.compiler.resolve(), args.output)

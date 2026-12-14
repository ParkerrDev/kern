"""Join immutable outputs to exhaustive checks. Recompute all paired development estimates."""
import argparse
import json
from pathlib import Path
import re

from evaluation.stats import load, require
from evaluation.stats.timings import ratios
from . import replay
from . import chain_oracle as oracle, chains, scale, scale_verify as prior, sha


def warning(message, case, engine):
    if not message:
        require(message == "", "expected an empty diagnostic")
        return
    require((case, engine) == (chains.LARGE, "Clang"), "unexpected diagnostic")
    lines = message.splitlines()
    require(len(lines) == 4 and lines[3] == "1 warning generated." and message.endswith("\n"),
            "unexpected compiler output")
    match = re.fullmatch(r"chain100000\.c:(\d+):(\d+): warning: stack nearly exhausted.*"
                         r" \[-Wstack-exhausted\]", lines[0])
    require(match, "unexpected warning")
    line, column = map(int, match.groups())
    require(1 < line <= 100000 and 1 <= column <= 160, "warning position")
    src = scale.sources(100000)["c"].splitlines()[line-1].decode()
    require(lines[1].strip() == f"{line} | {src}" and
            lines[2].strip() == "|" + " "*column + "^", "changed warning context")


def environment(data):
    require(data["plan"] == chains.PLAN, "changed trial scope")
    require(data["capacity"] == prior.CAPACITY[chains.LARGE]["stderr"], "prior rejection changed")
    drivers = dict(scale=scale, chains=chains, oracle=oracle)
    require(data["drivers"] == {k: sha(Path(mod.__file__).read_bytes()) for k, mod in drivers.items()},
            "driver changed")
    require(all(data["machine"][k].strip() for k in ("model", "kernel")), "host incomplete")
    return prior.inputs(data, chains.workloads)


def validate(data, jobs):
    # The saved timing run used the compiler before startup dispatch.
    # Bind that exact trace and still verify all unchanged utility outputs.
    trace = (chains.HERE / "history/tails-development.json").read_bytes()
    require(sha(trace) == "a6e2254bc09816f1994a10c5210448621701698268a7b3323e8596ee1557f227",
            "chain compiler trace changed")
    refs = chains.references()
    refs["Kern"] = json.loads(trace)["compiler_sha256"]
    for engine in ("Kern", "Previous"):
        require(data["tools"][engine]["sha256"] == refs[engine], "compiler mismatch")
    require(set(data["receipts"]) == set(scale.COUNTS.values()), "missing oracle set")
    for case, job in jobs.items():
        rows = data["images"][case]
        require(set(rows) == set(job), "missing image")
        n = data["projects"].get(case, {}).get("units")
        if n:
            checks = data["receipts"][case]
            require(set(checks) == set(job), "incomplete program checks")
        for engine, value in rows.items():
            prior.artifact(value["image"])
            if not n:
                require(value == dict(image=refs[case], diagnostic=""), "utility changed")
                continue
            require(value == dict(image=value["image"], probe=scale.oracle(n, False),
                                  diagnostic=value["diagnostic"]), "wrong matched probes")
            receipt = checks[engine]
            expected = dict(image=value["image"], **oracle.expected(n, engine))
            if "stream" in expected:
                address = receipt["main"]
                require(type(address) is int and 176 <= address < value["image"]["bytes"]-4,
                        "invalid function offset")
                expected["main"] = address
            require(receipt == expected, "wrong image or incomplete exhaustive check")
            warning(value["diagnostic"], case, engine)
    require(data["projects"] == replay.projects(), "source or graph changed")


def analyze(data):
    jobs = environment(data)
    samples = prior.pairs(data, jobs)
    validate(data, jobs)
    return ratios(samples, list(samples), False)


def collect(work):
    data = load(work/"timed.json")[0]
    require(data == load(work/"progress.json")[0], "inconsistent trial logs")
    checks = {}
    for n, key in scale.COUNTS.items():
        checks[key] = {}
        for engine in data["jobs"][key]:
            program = work/f"image-{n}-{engine}"
            record = load(work/f"verified-{n}-{engine}.json")[0]
            require(scale.describe(program.read_bytes()) == record["image"], "program changed after checking")
            checks[key][engine] = record
    data["receipts"] = checks
    data["drivers"]["oracle"] = sha(Path(oracle.__file__).read_bytes())
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--out", type=Path, default=chains.REPORT,
                        help="archive to create when collecting, otherwise the archive to verify")
    args = parser.parse_args()
    raw = collect(args.collect) if args.collect else load(args.out)[0]
    result = analyze(raw)
    if args.collect:
        with args.out.open("x") as stream:
            json.dump(raw, stream, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
    print(json.dumps(dict(result, scored=False, status="NOT_RUN"), sort_keys=True))

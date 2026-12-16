#!/usr/bin/env -S python3 -IB
"""Filesystem and compiler driver. Dispatch Metal Lang synthesis and checked graph experiments."""

import argparse
from hashlib import sha256
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __package__:
    from . import data as kn, lab, policy
    from .encoding import LIMIT, MAX_LENGTH, Program
    from .legacy import packet, real
else:
    sys.path.insert(0, str(HERE))
    import data as kn, lab, policy
    from encoding import LIMIT, MAX_LENGTH, Program
    from legacy import packet, real

KERN, run, read, require = kn.KERN, kn.run, kn.read, kn.require
METRICS = ("absolute", "squared", "mismatch", "custom")
COUNTERS = ("attempts", "evaluations", "duplicates", "mutations", "crossovers",
            "immigrants", "replacements", "best_at", "best_cell", "rng")


def digest(data):
    return sha256(data).digest()


def row_digest(rows):
    return digest("".join(kn.words(row)+"\n" for row in rows).encode())


def examples(path):
    rows = kn.samples(read(path))
    require(1 <= len(rows) <= 4096, f"{path} needs 1 to 4096 rows")
    require(2 <= len(rows[0]) <= 9, "expected inputs followed by one target")
    seen = set()
    for i, row in enumerate(rows, 1):
        require(all(abs(x) <= LIMIT for x in row), f"{path} row {i} outside +/-{LIMIT}")
        require(row[:-1] not in seen, f"{path} row {i} duplicate input")
        seen.add(row[:-1])
    return rows


def replay_legacy(path):
    declarations = kn.load(read(path))
    scale, = declarations.pop("scale", (1,))
    require(type(scale) is int and scale > 0, "expected a positive scale")
    genes = declarations.pop("genes", [])
    require(all(tuple(row) == ("op", "dst", "a", "b", "c") for row in genes),
            "expected op dst a b c")
    rows = declarations.pop("inputs")
    require(len(declarations) == 1, "expected one profile with program lengths")
    profile, lengths = next(iter(declarations.items()))
    require(isinstance(lengths, tuple) and min(lengths) >= 0 and sum(lengths) == len(genes),
            "program lengths disagree with genes")
    programs, i = [], 0
    for n in lengths:
        programs.append([list(row.values()) for row in genes[i:i+n]])
        i += n
    require(isinstance(rows, list), "expected inputs table")
    data = packet(profile, programs, [[x / scale for x in row.values()] for row in rows])
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / "replay"
        run(KERN, "build", HERE / "legacy.kn", "--io", "--opt", "-o", exe)
        results = list(map(int, run(exe, data=data).split()))
    width = len(programs)
    require(len(results) == len(rows) * width and all(math.isfinite(real(v)) for v in results),
            "incomplete or nonfinite replay")
    signed = lambda x: x if x < 2**63 else x - 2**64
    output = []
    for i in range(0, len(results), width):
        row = results[i:i+width]
        print("#", kn.words(real(v) for v in row))
        output.append([signed(v) for v in row])
    print(kn.table("binary64", [f"p{i}" for i in range(width)], output), end="")
    return 0


def build_engine(work, loss, settings=None, metric="absolute"):
    source = read(HERE / "engine.kn")
    if settings:
        source = policy.apply(source, settings)
        require(b"fn loss(" in source or (loss is None and metric == "absolute"),
                "this engine policy requires absolute loss")
    if loss is not None:
        # Check the prefix alone, without I/O, raw instructions or a task body.
        prefix = work / "loss.kn"
        prefix.write_bytes(loss)
        run(KERN, "check", prefix)
        source = source.split(b"fn loss(", 1)[0] + loss + b"\n\ntask {" + source.split(b"\ntask {", 1)[1]
    path = work / "search.kn"
    path.write_bytes(source)
    exe = work / "search"
    run(KERN, "build", path, "--io", "--opt", "-o", exe)
    return exe, digest(source)


def execute(exe, rows, metric, mode, state, budget=0, limit=MAX_LENGTH, rng=1):
    words = [len(rows[0])-1, len(rows), limit, budget, mode, METRICS.index(metric), rng]
    words.extend(x + LIMIT for row in rows for x in row)
    words.extend(state)
    data = struct.pack(f"<{len(words)}Q", *words)
    return run(exe, data=data, timeout=None).decode("ascii")


def genome(program):
    return [len(program.tokens), *program.tokens]


def replay(exe, binary, program, rows, metric):
    output = execute(exe, rows, metric, 2, genome(program))
    score, *predictions = map(int, output.split())
    require(len(predictions) == len(rows), "missing predictions")
    failures = []
    for row, predicted in zip(rows, predictions):
        actual = run(binary, *map(str, row[:-1]))
        require(actual == f"{predicted}\n".encode(), f"native and token outputs differ on {row[:-1]}")
        if predicted != row[-1]:
            failures.append({"inputs": row[:-1], "expected": row[-1], "actual": predicted})
    return {"rows": len(rows), "loss": score, "mismatches": len(failures),
            "first_mismatch": failures[0] if failures else None}


def fingerprint(name, value):
    return kn.vector(name + "_sha256", struct.unpack(">8I", value))


def split(name, value):
    return {name+"_hi": value >> 32, name+"_lo": value & 0xffffffff}


def settings(protocol):
    return (kn.record("protocol", dict(version=1, inputs=protocol["inputs"], length=protocol["length"],
                                      metric=METRICS.index(protocol["metric"]),
                                      random=int(protocol["mode"]=="random"), **split("seed", protocol["seed"])))
            + "".join(fingerprint(k, protocol[k]) for k in ("engine", "compiler", "training")))


def progress(stats):
    return kn.record("counters", {k:stats[k] for k in COUNTERS[:-1]} | split("rng", stats["rng"]))


def checkpoint_text(record):
    text = settings(record["protocol"]) + progress(record["counters"])
    if record["initial"] is not None:
        text += kn.vector("initial", [record["protocol"]["inputs"], *record["initial"]])
    for i, tokens in enumerate(record["archive"]):
        text += kn.vector(f"elite{i}", [len(tokens), *tokens])
    return text + fingerprint("checkpoint", digest(text.encode()))


def restore(path, protocol, budget):
    raw = read(path).decode("ascii")
    text, separator, trailer = raw.rpartition("list checkpoint_sha256")
    require(separator and separator+trailer == fingerprint("checkpoint", digest(text.encode())),
            "checkpoint checksum mismatch")
    header = settings(protocol)
    require(text.startswith(header), "checkpoint protocol mismatch")
    record = kn.load(text[len(header):].encode())
    counters = kn.single(record, "counters")
    del record["counters"]
    require(tuple(counters) == (*COUNTERS[:-1], "rng_hi", "rng_lo"), "invalid counters")
    values = [counters[k] for k in COUNTERS[:-1]]
    hi, lo = counters["rng_hi"], counters["rng_lo"]
    require(all(v >= 0 for v in values) and 0 <= hi < 2**32 and 0 <= lo < 2**32, "bad counters")
    require(values[0] <= budget, "budget is cumulative and cannot decrease")
    initial = None
    if "initial" in record:
        width, *seed = record.pop("initial")
        require(width == protocol["inputs"] and len(seed) <= protocol["length"], "bad initial genome")
        initial = Program(width, tuple(seed)).tokens
    require(1 <= len(record) <= 385, "bad archive size")
    state = [1, *values, len(record)]
    for i in range(len(record)):
        n, *tokens = record[f"elite{i}"]
        require(n == len(tokens), "bad archive length")
        state.extend(genome(Program(protocol["inputs"], tuple(tokens))))
    return hi*2**32+lo, state, initial


def report_text(report):
    proof = report["spec"]
    text = kn.record("result", dict(accepted=int(report["accepted"]), exact=int(report["exact_on_examples"]),
                     proof=-1 if proof is None else int(proof["passed"]),
                     approximate=int(report["approximate_allowed"]), cells=report["cells"],
                     binary_bytes=report["binary_bytes"]))
    text += kn.vector("kgp1", [report["protocol"]["inputs"], *report["tokens"]])
    for name in ("train", "holdout"):
        part = report[name]
        if part is not None:
            text += kn.record(name, dict(samples=part["rows"], loss=part["loss"], mismatches=part["mismatches"]))
            failure = part["first_mismatch"]
            if failure:
                text += kn.vector(name+"_miss", [*failure["inputs"], failure["expected"], failure["actual"]])
    text += progress(report["counters"]) + settings(report["protocol"])
    if report["initial"] is not None:
        text += kn.vector("initial", [report["protocol"]["inputs"], *report["initial"]])
    for key in ("program", "holdout", "loss"):
        if report[key+"_sha256"] is not None:
            text += fingerprint(key, report[key+"_sha256"])
    if proof:
        text += fingerprint("spec", proof["sha256"])
        if not proof["passed"]:
            diagnostic = proof["diagnostic"].encode("ascii", "backslashreplace").decode()
            text += "".join("# " + line + "\n" for line in diagnostic.splitlines())
    return text


def token_source(raw):
    if raw.startswith(b"KGP1"):
        return Program.unpack(raw)
    declarations = kn.load(raw)
    require(set(declarations)=={"kgp1"} and isinstance(declarations["kgp1"], tuple),
            "expected list kgp1 { input_count tokens... }")
    width, *tokens = declarations["kgp1"]
    return Program(width, tuple(tokens))


def select(exe, rows, args, protocol):
    width = protocol["inputs"]
    rng, state, initial = args.seed, [0, 0], None
    if args.resume:
        rng, state, initial = restore(args.resume, protocol, args.budget)
    elif args.start:
        seed = token_source(read(args.start))
        require(seed.inputs == width and len(seed.tokens) <= args.length, "seed shape mismatch")
        state = [0, 1, *genome(seed)]
        initial = seed.tokens
    text = execute(exe, rows, protocol["metric"], int(args.random), state, args.budget,
                   args.length, rng)
    header, *cells = text.splitlines()
    stats = dict(zip(COUNTERS, map(int, header.split()), strict=True))
    require(stats["attempts"] == args.budget, "incomplete search")
    archive = {}
    for line in cells:
        slot, score, *tokens = map(int, line.split())
        program = Program(width, tuple(tokens))
        require(slot not in archive, "duplicate cell")
        archive[slot] = (program, score)
    record = {"protocol": protocol, "counters": stats, "initial": initial,
              "archive": [p.tokens for p, _ in archive.values()]}
    winner, score = archive[stats["best_cell"]]
    require((score, len(winner.tokens)) == min((s, len(p.tokens)) for p, s in archive.values()),
            "archive winner mismatch")
    return winner, score, record


def search(args, work):
    require(1 <= args.seed < 2**64, "seed must be a positive u64")
    require(1 <= args.length <= MAX_LENGTH, "length must be 1 to 24")
    require(1 <= args.budget <= 10_000_000, "budget must be 1 to 10000000")
    rows = examples(args.train)
    holdout = examples(args.holdout) if args.holdout else []
    if holdout:
        require(len(rows[0]) == len(holdout[0]), "holdout width mismatch")
        train_inputs = {row[:-1] for row in rows}
        require(all(row[:-1] not in train_inputs for row in holdout), "holdout overlaps training")
    loss = read(args.loss) if args.loss else None
    metric = "custom" if loss is not None else args.metric
    spec = read(args.spec) if args.spec else None
    exe, engine_hash = build_engine(work, loss, args.policy, metric)
    protocol = {"profile": "KGP1", "engine": engine_hash, "compiler": digest(KERN.read_bytes()),
                "training": row_digest(rows), "inputs": len(rows[0])-1, "seed": args.seed,
                "length": args.length, "metric": metric, "mode": "random" if args.random else "genetic"}
    program, score, checkpoint = select(exe, rows, args, protocol)
    source = work / "winner.kn"
    source.write_text(program.source())
    require(Program.parse(source.read_text()) == program, "program round trip failed")
    binary = work / "winner"
    run(KERN, "build", source, "-o", binary)
    train = replay(exe, binary, program, rows, metric)
    require(train["loss"] == score, "stored loss changed on replay")
    test = replay(exe, binary, program, holdout, metric) if holdout else None
    exact = train["mismatches"] == 0 and (test is None or test["mismatches"] == 0)
    proof = None
    if spec is not None:
        path = work / "spec.kn"
        path.write_bytes(spec)
        try:
            verified = work / "verified"
            run(KERN, "build", source, "--spec", path, "--order", "-o", verified)
            require(verified.read_bytes() == binary.read_bytes(), "spec build changed executable")
            proof = {"sha256": digest(spec), "passed": True}
        except (ValueError, subprocess.TimeoutExpired) as exc:
            proof = {"sha256": digest(spec), "passed": False, "diagnostic": str(exc)}
    accepted = (exact or args.approximate) and (proof is None or proof["passed"])
    report = {"accepted": accepted, "exact_on_examples": exact, "spec": proof,
              "approximate_allowed": args.approximate, "initial": checkpoint["initial"],
              "loss_sha256": digest(loss) if loss is not None else None,
              "protocol": protocol, "counters": checkpoint["counters"], "cells": len(checkpoint["archive"]),
              "tokens": program.tokens, "train": train, "holdout": test,
              "holdout_sha256": row_digest(holdout) if test else None,
              "program_sha256": digest(program.binary()), "binary_bytes": binary.stat().st_size}
    # A failed gate leaves a resumable search record, never a deployable winner.
    publish = work / "publish"
    publish.mkdir()
    text = report_text(report)
    (publish / "checkpoint.kn").write_text(checkpoint_text(checkpoint))
    (publish / "run.kn").write_text(text)
    for data_file in ("checkpoint.kn", "run.kn"):
        run(KERN, "check", publish / data_file, "--no-solver")
    if accepted:
        tokens = kn.vector("kgp1", [program.inputs, *program.tokens])
        require(token_source(tokens.encode()) == program, "Metal Lang list round trip failed")
        (publish / "tokens.kn").write_text(tokens)
        source.rename(publish / "winner.kn")
        binary.rename(publish / "winner")
    publish.rename(args.output)
    print(text, end="")
    return 0 if accepted else 1


def convert(args):
    data = read(args.file)
    if args.command == "decode":
        return token_source(data).source().encode()
    p = Program.parse(data.decode("ascii")) if data.startswith(b"fn main(") else token_source(data)
    return p.binary() if args.binary else kn.vector("kgp1", [p.inputs, *p.tokens]).encode()


def main():
    parser = argparse.ArgumentParser(prog="metallang synth", description="Synthesize programs, experiments and 3D shapes.")
    commands = parser.add_subparsers(dest="command", required=True)
    evolve = commands.add_parser("search", help="fit examples, then check the compiled winner")
    evolve.add_argument("train", type=Path, help="Metal Lang table or sample function")
    evolve.add_argument("-o", "--output", type=Path, required=True, help="new run directory")
    evolve.add_argument("--policy", type=Path, help="optional Metal Lang engine and sampling settings")
    evolve.add_argument("--holdout", type=Path, help="independent rows for final replay")
    evolve.add_argument("--spec", type=Path, help="require an independent Metal Lang proof")
    evolve.add_argument("--budget", type=int, default=10000, help="cumulative attempts including seeds")
    evolve.add_argument("--seed", type=int, default=1)
    evolve.add_argument("--length", type=int, default=12, help="maximum tokens, 1 to 24")
    evolve.add_argument("--random", action="store_true", help="equal-budget random search control")
    evolve.add_argument("--approximate", action="store_true", help="permit mismatched rows")
    objective = evolve.add_mutually_exclusive_group()
    objective.add_argument("--metric", choices=METRICS[:-1], default="absolute")
    objective.add_argument("--loss", type=Path, help="pure Metal Lang fn loss(predicted,expected)")
    start = evolve.add_mutually_exclusive_group()
    start.add_argument("--resume", type=Path, help="checkpoint.kn from an earlier budget")
    start.add_argument("--start", type=Path, help="score this KGP1 seed after the identity")
    replay = commands.add_parser("replay", help="evaluate five-field floating point programs")
    replay.add_argument("file", type=Path, help="Metal Lang profile, gene table and inputs")
    for name, help_text in (("encode", "encode canonical source as a Metal Lang list"),
                            ("decode", "turn a token list into standalone Metal Lang source")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("file", type=Path)
        if name == "encode":
            command.add_argument("--binary", action="store_true", help="pack tokens into 16-bit words")
        command.add_argument("-o", "--output", type=Path)
    profile = commands.add_parser("profile", help="measure KGP1 redundancy and operator outcomes")
    profile.add_argument("train", type=Path)
    profile.add_argument("--variant", type=int, choices=range(8), default=0)
    profile.add_argument("--seed", type=int, default=1)
    profile.add_argument("--budget", type=int, default=10000)
    profile.add_argument("-o", "--output", type=Path, required=True)
    graph = commands.add_parser("evolve", help="evolve a typed expression under an independent spec")
    graph.add_argument("train", type=Path)
    graph.add_argument("--spec", type=Path, required=True)
    graph.add_argument("--holdout", type=Path)
    graph.add_argument("--laws", type=Path)
    graph.add_argument("--sketch", type=Path, help="pure expression with ?name:i64 or ?name:bool holes")
    graph.add_argument("--fragment", action="append", default=[], type=Path, help="prior verified run")
    graph.add_argument("--policy", type=Path, help="frozen policy from synth learn")
    graph.add_argument("--full", action="store_true", help="keep searching for a smaller proved graph")
    learn = commands.add_parser("learn", help="select a graph search policy on development tasks")
    learn.add_argument("directory", type=Path)
    learn.add_argument("--seeds", type=int, default=2)
    for sub in (graph,learn):
        sub.add_argument("--seed", type=int, default=1)
        sub.add_argument("--budget", type=int, default=2048 if sub is graph else 256)
        sub.add_argument("-o", "--output", type=Path, required=True)
    if __package__:
        from . import shape
    else:
        import shape
    shape.arguments(commands)
    lab.arguments(commands)
    args = parser.parse_args()
    if args.command == "mesh":
        shape.export(args)
        return 0
    if args.command == "profile":
        if __package__:
            from . import telemetry
        else:
            import telemetry
        result = telemetry.profile(examples(args.train), args.variant, args.seed, args.budget)
        with args.output.open("x") as output:
            output.write(result)
        print(result, end="")
        return 0
    if args.command == "replay":
        return replay_legacy(args.file)
    if args.command in ("shape", "evolve", "learn", "search", "refine", "solve", "improve", "design", "laws", "benchmark"):
        require(not os.path.lexists(args.output), f"{args.output} already exists")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent.resolve()) as work:
            if args.command != "search":
                return lab.experiment(args, Path(work))
            return search(args, Path(work))
    data = convert(args)
    if args.output:
        with args.output.open("xb") as f:
            f.write(data)
    else:
        sys.stdout.buffer.write(data)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OverflowError, OSError, RecursionError,
            subprocess.TimeoutExpired) as error:
        sys.exit(f"metallang synth: {error}")

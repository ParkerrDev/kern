"""Fresh tasks. Compare a full search with a proof gate at the first exact training fit."""

import argparse
import struct
from pathlib import Path
from random import Random
from time import perf_counter_ns

from synthesis import data as kn
from synthesis.instrument import build, champion, packet, timed, variant

from .repair import prove, wide
from .study import BUDGET, TRAIN, rows, save

FRESH = {
    "product_minus": (3, lambda x, y, z: x * y - z, "clamp(x*y-z,-1000000,1000000)"),
    "weighted_sum": (2, lambda x, y: 2 * x + y, "clamp(x+x+y,-1000000,1000000)"),
    "absolute_sum": (2, lambda x, y: abs(x + y), "min(max(x+y,-x-y),1000000)"),
    "bounded_max": (3, lambda x, y, z: min(max(x, y), z), "min(max(x,y),z)"),
}


def build_pause(folder, policy):
    source = variant(policy)
    hook = "while attempts<budget {"
    kn.require(source.count(hook) == 1, "changed budget hook")
    path = folder / f"pause{policy}.kn"
    path.write_text(source.replace(hook, "while attempts<budget && scores[best]!=0 {"))
    kn.run(kn.KERN, "build", path, "--io", "--opt", "-o", path.with_suffix(""))
    return path.with_suffix("")


def resume(request, reply):
    header, *lines = reply.splitlines()
    *stats, rng = map(int, header.split())
    state = [1, *stats, len(lines)]
    for line in lines:
        _, _, *tokens = map(int, line.split())
        state.extend((len(tokens), *tokens))
    # Replace the RNG and the two zero words denoting a cold start.
    return (
        request[:48] + struct.pack("<Q", rng) + request[56:-16] + struct.pack(f"<{len(state)}Q", *state)
    )


def trial(folder, engines, request, width, early, spec):
    folder.mkdir()
    start = perf_counter_ns()
    full, pause = engines
    reply, ns = timed(pause if early else full, request)
    proofs = retries = 0
    for stage in (0, 1):
        stats, score, program = champion(reply, width)
        passed = 0
        if score == 0:
            for mode, (source, changes) in enumerate(((program.source(), 1), wide(program))):
                if not changes:
                    break
                candidate = folder / f"candidate{stage}_{mode}.kn"
                candidate.write_text(source)
                proofs += 1
                result, _ = prove(candidate, spec, [])
                if result == 1:
                    passed = mode + 1
                    break
                if mode and result == -4:
                    # An unbounded intermediate could overflow i64. Reject this mutation.
                    break
                if result != 0:
                    raise ValueError(f"unresolved check {result} at {candidate}")
        if passed or stats[0] == BUDGET:
            break
        kn.require(early and stage == 0 and not score, "unexpected short search")
        reply, additional = timed(full, resume(request, reply))
        ns += additional
        retries = 1
    elapsed = perf_counter_ns() - start
    return (stats[0], score, len(program.tokens), passed, proofs, retries, ns, elapsed), reply


def confirm(out):
    out.mkdir()
    engines = {p: (build(out, p), build_pause(out, p)) for p in (0, 1)}
    results = []
    for i, (name, (width, fn, expr)) in enumerate(FRESH.items()):
        folder = out / name
        folder.mkdir()
        data = rows(width, fn, TRAIN)
        args = list("xyz"[:width])
        guard = " && ".join(f"-1000000<={x}<=1000000" for x in args)
        spec = folder / "spec.kn"
        spec.write_text(f"spec({','.join(args)}) = out == if {guard} {{ {expr} }} else {{ 0 }}\n")
        save(folder / "train.kn", kn.table("samples", (*args, "expected"), data))
        for seed in range(4001, 4017):
            request = packet(data, seed, BUDGET)
            order = [(p, e) for p in engines for e in (0, 1)]
            Random(10000 * i + seed).shuffle(order)
            archives = {}
            for p, e in order:
                dest = folder / f"s{seed}p{p}e{e}"
                measurements, reply = trial(dest, engines[p], request, width, e, spec)
                if measurements[0] == BUDGET:
                    kn.require(archives.setdefault(p, reply) == reply, "resumed archive drift")
                results.append((i, seed, p, e, *measurements))
                attempts, _, _, passed, _, retries, _, _ = measurements
                kn.require(attempts == BUDGET or passed, "unproved early stop")
                if passed:
                    # Independent boundary replay outside the clock.
                    exe = dest / f"candidate{retries}_{passed - 1}.bin"
                    for *xs, want in rows(width, fn, (-1000000, 0, 1000000)):
                        expected = max(-1000000, min(1000000, want))
                        kn.require(
                            kn.run(exe, *map(str, xs)) == f"{expected}\n".encode(), "boundary failure"
                        )
        print(name, "complete", flush=True)
    columns = (
        "task",
        "seed",
        "policy",
        "early",
        "attempts",
        "loss",
        "tokens",
        "passed",
        "proofs",
        "resumed",
        "search_ns",
        "elapsed_ns",
    )
    save(out / "results.kn", kn.chunks("runs", columns, results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    confirm(parser.parse_args().output.resolve())

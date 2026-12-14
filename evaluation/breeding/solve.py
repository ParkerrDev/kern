"""Try the experimental proof gate on a Kern training table and independent specification."""

import argparse
import tempfile
from pathlib import Path

from synthesis import cli
from synthesis import data as kn
from synthesis.instrument import build, packet

from .confirm import build_pause, trial
from .study import BUDGET, save


def solve(train, spec, output, holdout=None, seed=1, policy=1, early=True):
    kn.require(1 <= seed < 2**63 and 0 <= policy < 8, "invalid seed or policy")
    kn.require(not output.exists(), "choose a new output folder")
    rows = cli.examples(train)
    test = cli.examples(holdout) if holdout else []
    width = len(rows[0]) - 1
    inputs = {r[:-1] for r in rows}
    kn.require(
        all(len(r) == width + 1 and r[:-1] not in inputs for r in test), "holdout shape or overlap"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        root = Path(work)
        publish = root / "publish"
        publish.mkdir()
        rule = publish / "spec.kn"
        rule.write_bytes(kn.read(spec))
        engines = build(root, policy), build_pause(root, policy)
        values, _ = trial(root / "attempts", engines, packet(rows, seed, BUDGET), width, early, rule)
        attempts, loss, length, passed, proofs, resumed, search_ns, total_ns = values
        misses = -1
        if passed:
            path = root / "attempts" / f"candidate{resumed}_{passed - 1}.kn"
            binary = path.with_suffix(".bin")

            def mismatch(row):
                return kn.run(binary, *map(str, row[:-1])) != f"{row[-1]}\n".encode()

            kn.require(not any(map(mismatch, rows)), "spec disagrees with training examples")
            misses = sum(map(mismatch, test))
            if not misses:
                path.rename(publish / "winner.kn")
                binary.rename(publish / "winner")
        fields = {
            "policy": policy,
            "seed": seed,
            "early": int(early),
            "budget": BUDGET,
            "attempts": attempts,
            "loss": loss,
            "genes": length,
            "proof_mode": passed,
            "checks": proofs,
            "resumed": resumed,
            "holdout": len(test),
            "misses": misses,
            "accepted": int(misses == 0),
            "search_ns": search_ns,
            "elapsed_ns": total_ns,
        }
        data = kn.record("experiment", fields)
        for name, blob in [
            ("compiler", kn.KERN.read_bytes()),
            ("spec", rule.read_bytes()),
            ("engine", engines[0].with_suffix(".kn").read_bytes()),
            ("pause", engines[1].with_suffix(".kn").read_bytes()),
        ]:
            data += cli.fingerprint(name, cli.digest(blob))
        data += cli.fingerprint("train", cli.row_digest(rows))
        if test:
            data += cli.fingerprint("holdout", cli.row_digest(test))
        save(publish / "run.kn", data)
        publish.rename(output)
        return misses == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--holdout", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--policy", type=int, choices=range(8), default=1)
    parser.add_argument(
        "--full", action="store_true", help="spend the entire budget before verification"
    )
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    ok = solve(args.train, args.spec, args.output, args.holdout, args.seed, args.policy, not args.full)
    print((args.output / "run.kn").read_text(), end="")
    raise SystemExit(0 if ok else 1)

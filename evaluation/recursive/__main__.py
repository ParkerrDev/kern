"""Train an experimental optimizer or apply a frozen one to a pure integer program."""

import argparse
from pathlib import Path

from synthesis import cli, data as kn, graph as g
from . import loop, search, study


def apply(args):
    rows = cli.examples(args.train)
    rule = loop.Policy.read(args.policy)
    out = args.output.resolve()
    out.mkdir()
    worker = g.build(out)
    priority = search.compile_rule(out / "rule", rule.root, kn.KERN)
    folder = out / "program"
    winner, counts = search.solve(folder, worker, rows, kn.read(args.spec).decode("ascii"),
                                  args.seed, priority, rule.ops, args.budget)
    (out / "result.kn").write_text(kn.table("trial", loop.FIELDS[2:], [counts]))
    if winner is None:
        raise SystemExit("No proved program in this budget.")
    kn.run(kn.KERN, "build", folder / "winner.kn", "--spec", args.spec, "-o", out / "winner")
    print(folder / "winner.kn")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    run = commands.add_parser("study")
    run.add_argument("--rounds", default=3, type=int)
    run.set_defaults(action=lambda a: study.study(a.output.resolve(), a.rounds))
    use = commands.add_parser("apply")
    use.add_argument("train", type=Path)
    use.add_argument("--spec", type=Path, required=True)
    use.add_argument("--policy", type=Path, required=True)
    use.add_argument("--seed", type=int, default=1)
    use.add_argument("--budget", type=int, default=search.CAP)
    use.set_defaults(action=apply)
    for sub in (run, use):
        sub.add_argument("-o", "--output", required=True, type=Path)
    args = parser.parse_args()
    args.action(args)


if __name__ == "__main__":
    main()

"""Profile a KGP1 run and export the operator and behavior tables."""

import argparse
from pathlib import Path

from synthesis import cli
from synthesis.telemetry import FIELDS, STEPS, analyze, profile

__all__ = ["FIELDS", "STEPS", "analyze", "profile"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("--policy", type=int, choices=range(8), default=0)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--budget", type=int, default=10000)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    result = profile(cli.examples(args.train), args.policy, args.seed, args.budget)
    with args.output.open("x") as output:
        output.write(result)

"""Compare two-worker directory reports with bdu on the same ten trees and modes."""
from contextlib import contextmanager
from pathlib import Path

from evaluation.cli import paired, scale, subtree_inputs as source

ARCHIVE = Path("bench/cli-branches.json")
NAMES = paired.NAMES
JOBS = source.JOBS
REVISION = "2cd81eece40afd53a4621a8f8124a79d3b090943"
PINS = {**source.PINS,
        "compiler_image": "1e6d3a109c7fa3a04b85349fbce2d5d70070b6e410896908bfabf11f55c01899",
        "sources": "c03d0d015aa2e9893bd2f0a4418bf513b8f8b99d392183f15a35a165b38849d9",
        "binaries": "968d19239d13751d7a03e2867a4ff3aeed35bb8aa5ca36a0bec2eeb46341e044",
        "commands": "da627cab17c57849a0325ead14bd7066d0657e91fd615a8253c8738b857460e1"}


def commands():
    result = source.commands()
    for pair in result.values():
        for name in NAMES:
            if pair[name][1:3] != ["-j", "1"]:
                raise ValueError("unexpected one-worker command")
            pair[name][2] = "2"
    return result


class Branches(scale.Scale):
    sampler = Path("evaluation/cli/group_memory.py")
    # Small commands finish before the sampler can see ten full groups.
    memory_workers = {key: 2 for key, (tree, _, _) in JOBS.items() if tree == "big"}

    @contextmanager
    def prepare(self, work, tools, cpus):
        roots, files, fixture, snapshots = self.inputs(work)
        boxes = {}
        for key, (tree, _, _) in self.jobs.items():
            box = paired.sandbox(tools, ",".join(map(str, cpus)))
            box[-1:-1] = ["--ro-bind", str(roots[tree]), "/w/tree", "--chdir", "/w"]
            boxes[key] = box
        yield files, fixture, boxes
        if source.inspect(roots) != (files, snapshots):
            raise ValueError("directory fixtures changed during measurement")


study = Branches(ARCHIVE, REVISION, PINS, "ldu", "bdu", JOBS, commands, source.inputs)
checked = study.checked
export = study.export


if __name__ == "__main__":
    study.run(__doc__)

"""Compare one-worker directory reports with the published bdu binary."""
from contextlib import contextmanager
from pathlib import Path

from evaluation.cli import paired, space, subtree_inputs as source

ARCHIVE = Path("bench/cli-subtrees.json")
NAMES = paired.NAMES
JOBS = source.JOBS
commands = source.commands
REVISION = "2c5e1a17c0dc38378ab7f38fd424d84c51e36ba3"
PINS = {**source.PINS,
        "compiler_image": "11b7e38fdc126643644efa860a02c98126dcef1fc3ae9ab272488d21077a798f",
        "sources": "dd72013165231e15ca328d1b17e19260d005c46782d29de57b2d666c75ef3c45",
        "binaries": "223f481b9ef37043a6f398f3b61ad1cf1c71684956c2f2df1c0380ba61c18392"}


class Subtrees(space.Space):
    @contextmanager
    def prepare(self, work, tools, cpus):
        roots, files, fixture, snapshots = self.inputs(work)
        boxes = {}
        for key, (tree, _, _) in self.jobs.items():
            box = paired.sandbox(tools, cpus[0])
            box[-1:-1] = ["--ro-bind", str(roots[tree]), "/w/tree", "--chdir", "/w"]
            boxes[key] = box
        yield files, fixture, boxes
        if source.inspect(roots) != (files, snapshots):
            raise ValueError("directory fixtures changed during measurement")


study = Subtrees(ARCHIVE, REVISION, PINS, "ldu", "bdu", JOBS, commands, source.inputs)
checked = study.checked
export = study.export


if __name__ == "__main__":
    study.run(__doc__)

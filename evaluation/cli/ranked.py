"""Compare complete ranked JSON reports from ldu and bdu on three pinned trees."""
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from evaluation.cli import paired, ranked_inputs as source, scale, subtree_inputs

ARCHIVE = Path("bench/cli-ranked.json")
NAMES = paired.NAMES
JOBS = source.JOBS
commands = source.commands
REVISION = "fcec14bc12f731e0ac4a1f7eb3ba88c00e2a2426"
PINS = {**source.PINS,
        "compiler_image": "ba94bdb7ba2471ae35a0c8ea3675c15fe2a9d8b66d837240bdbf3a82c736faf9",
        "sources": "556cc9651defd73834e029e2b8b11d05884902758b9c9004e1464c7ba4b6d2ea",
        "binaries": "b0e62c6aa581f405aef1ab25219abe486b2d5e8480c0d686f4f82fb6c758590e"}


class Ranked(scale.Scale):
    verify = staticmethod(source.verify)
    trial = staticmethod(partial(paired.sample, check=source.verify))
    # A serial ranked walk runs in the parent. Two workers add two children.
    # Only the large tree runs long enough to sample the complete group.
    memory_workers = {k: width if width > 1 else 0
                      for k, (tree, width, *_) in JOBS.items() if tree == "big"}

    def export(self):
        report, table = super().export()
        for key, (_, cpus, *_) in self.jobs.items():
            report["detail"][key]["cpus"] = cpus
        return report, table

    @contextmanager
    def prepare(self, work, tools, cpus):
        roots, files, fixture, snapshots = self.inputs(work)
        boxes = {}
        for key, (tree, width, *_) in self.jobs.items():
            box = paired.sandbox(tools, ",".join(map(str, cpus[:width])))
            box[-1:-1] = ["--ro-bind", str(roots[tree]), "/w/tree", "--chdir", "/w"]
            boxes[key] = box
        yield files, fixture, boxes
        if subtree_inputs.inspect(roots) != (files, snapshots):
            raise ValueError("ranked fixtures changed during measurement")


study = Ranked(ARCHIVE, REVISION, PINS, "ldu", "bdu", JOBS, commands, source.inputs)
checked = study.checked
export = study.export


if __name__ == "__main__":
    study.run(__doc__)

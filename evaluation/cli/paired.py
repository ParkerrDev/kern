"""Paired command-line studies with frozen tools, inputs and complete output hashes."""
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from typing import Callable
import argparse
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from evaluation.blood import published as search
from evaluation.cli import compare, listing, measure, paths, scorecard

NAMES = scorecard.PEERS
FLAGS = ["--io", "--opt", "--no-solver"]


def verify(raw, key, expected):
    if not raw.endswith(b"\n") or raw.count(b"\n") != expected["count"]:
        raise ValueError((key, "wrong line count"))
    if key == "count" or expected.get("unordered"):
        raw = b"\n".join(sorted(raw[:-1].split(b"\n"))) + b"\n"
    if sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError((key, "wrong output"))


def digest(path):
    result = sha256()
    with path.open("rb") as file:
        for part in iter(lambda: file.read(1024**2), b""):
            result.update(part)
    return result.hexdigest()


def sandbox(tools, cpu):
    box = ["taskset", "-c", str(cpu), "bwrap", *search.SANDBOX, "--setenv", "HOME", "/",
           "--setenv", "PATH", "/usr/bin"]
    for name, exe in tools.items():
        box.extend(("--ro-bind", str(exe), "/" + name))
    return [*box, "/measure"]


def sample(box, root, pair, key, name, expected, check=verify):
    source = (root / pair["stdin"]).open("rb") if "stdin" in pair else nullcontext(subprocess.DEVNULL)
    with source as stream:
        trial = subprocess.run([*box, *pair[name]], stdin=stream, capture_output=True, timeout=60)
    if trial.returncode:
        raise ValueError((key, name, trial.returncode, trial.stderr[:200]))
    check(trial.stdout, key, expected)
    wall, cpu, rss = trial.stderr.split()
    return [float(wall), float(cpu), int(rss)]


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()



@dataclass(frozen=True)
class Study:
    archive: Path
    revision: str
    pins: dict
    slop: str
    blood: str
    jobs: dict
    commands: Callable
    inputs: Callable
    names: tuple = NAMES

    rounds = listing.ROUNDS
    flags = FLAGS
    suffix = ".kn"

    def validate(self, data):
        for key, expected in self.pins.items():
            if fingerprint(data[key]) != expected:
                raise ValueError(f"changed {self.slop} study {key}")
        reference = json.loads(compare.REFERENCE.read_bytes())
        if (data["revision"] != self.revision or data["acceptance"] != "NOT_RUN" or data["commands"] != self.commands()
                or data["rounds"] != self.rounds or data["warmup"] != paths.WARMUP or data["flags"] != self.flags
                or data["seed"] != measure.SEED or tuple(data["columns"]) != listing.UNITS
                or not re.fullmatch("[a-f0-9]{64}", data["compiler"])
                or len(data["cpus"]) != 2 or len(set(data["cpus"])) != 2
                or any(type(c) != int or c < 0 for c in data["cpus"])
                or data["binaries"]["measure"][0] != reference["files"]["measure"]
                or data["binaries"][self.blood][0] != reference["tools"][self.blood]):
            raise ValueError(f"changed {self.slop} study configuration")

    def checked(self, data):
        self.validate(data)
        return listing.check_blocks(data, tuple(self.jobs), self.names)

    def export(self):
        return self.report(json.loads(self.archive.read_bytes()))

    def report(self, data):
        scores = self.checked(data)
        family = len(self.jobs) * len(listing.UNITS) * (len(self.names) - 1)
        if data["medians"] != scores or data["intervals"]["family_size"] != family:
            raise ValueError("changed study medians or comparison family")
        detail = listing.public_rows(data, self.jobs, "")
        output = io.StringIO()
        sheet = csv.writer(output, lineterminator="\n")
        multiple = len(self.names) > 2
        header = ["workload", "input_bytes", "records", "metric", "rounds"]
        sheet.writerow(header + (["baseline"] if multiple else []) + ["sloplang_median",
                       "baseline_median" if multiple else "blood_median", "paired_geometric_ratio",
                       "simultaneous_95_low", "simultaneous_95_high"])
        for key, row in scores.items():
            source = data["inputs"][self.jobs[key][0]]
            detail[key].update(rows=source["rows"], bytes=source["size"])
            for field, unit in zip(("wall", "cpu", "rss"), listing.UNITS, strict=True):
                prefix = [key, source["size"], source["rows"], unit, data["rounds"]]
                for name in self.names[1:]:
                    cell = data["intervals"]["cells"][f"{key}/{name}/{unit}"]
                    values = (row["SlopLang"][field], row[name][field], cell["ratio"], *cell["simultaneous95"])
                    sheet.writerow(prefix + ([name] if multiple else []) + [format(x, ".12g") for x in values])
        return dict(scores=scores, detail=detail), output.getvalue()

    def build(self, work, frozen):
        compiler = frozen / "slop"
        source = frozen / "utilities" / (self.slop + self.suffix)
        tools = {"measure": work / "measure", self.blood: measure.TOOLS[self.blood],
             self.slop: work / self.slop}
        pins = {p: digest(p) for p in (compiler, source, listing.TIMER)}
        subprocess.run(["cc", "-O2", listing.TIMER, "-o", tools["measure"]], check=True)
        subprocess.run([compiler, "build", source, *self.flags, "-o", tools[self.slop]], check=True)
        pins.update({p: digest(p) for p in tools.values()})
        # Debug symbols include the absolute checkout path. Record the complete
        # executable but pin its loaded image across different build directories.
        image = work / "compiler.bin"
        subprocess.run(["objcopy", "-O", "binary", compiler, image], check=True)
        info = dict(compiler=pins[compiler], compiler_image=digest(image),
                    sources={"timer": pins[listing.TIMER], self.slop: pins[source]},
                    binaries={k: [pins[p], p.stat().st_size] for k, p in tools.items()})
        return tools, pins, info

    @contextmanager
    def prepare(self, work, tools, cpus):
        files, fixture = self.inputs(work)
        box = sandbox(tools, cpus[0])
        yield files, fixture, dict.fromkeys(self.jobs, box)
        if any(digest(work / k) != v["sha256"] for k, v in files.items()):
            raise ValueError("input changed during measurement")

    trial = staticmethod(sample)

    def supplement(self, data, boxes, progress):
        """Optionally observe the same commands outside the timing runs."""

    def collect(self, work, frozen, progress):
        cpus = sorted(os.sched_getaffinity(0))
        if len(cpus) != 2:
            raise ValueError("pin the replay to two logical CPUs")
        tools, pins, info = self.build(work, frozen)
        with self.prepare(work, tools, cpus) as (files, fixture, boxes):
            data = dict(revision=self.revision, acceptance="NOT_RUN", rounds=self.rounds, warmup=paths.WARMUP,
                        seed=measure.SEED, cpus=cpus, columns=listing.UNITS, flags=self.flags, nice=os.nice(0),
                        commands=self.commands(), fixture=fixture, inputs=files, samples=[], **info)
            self.validate(data)
            self.supplement(data, boxes, progress)
            os.sched_setaffinity(0, {cpus[1]})
            try:
                for number, order in enumerate(listing.orders(tuple(self.jobs), self.names, self.rounds)):
                    block = {}
                    for key, names in order.items():
                        block[key] = {name: self.trial(boxes[key], work, data["commands"][key], key, name, fixture[key])
                                      for name in names}
                    data["samples"].append(block)
                    print(json.dumps(block, separators=(",", ":")), file=progress, flush=True)
                    print("Checked block", number + 1, flush=True)
            finally:
                os.sched_setaffinity(0, cpus)
        if any(digest(p) != h for p, h in pins.items()):
            raise ValueError("input or tool changed during measurement")
        data["medians"] = self.checked(data)
        data["intervals"] = listing.intervals(data, tuple(self.jobs), self.names)
        return data

    def run(self, description):
        parser = argparse.ArgumentParser(description=description)
        parser.add_argument("--frozen", type=Path, required=True, help="source archive with the built compiler")
        parser.add_argument("output", type=Path)
        args = parser.parse_args()
        if args.output.exists():
            raise SystemExit("choose a fresh output path")
        with tempfile.TemporaryDirectory(dir="build") as tmp, args.output.with_suffix(".jsonl").open("x") as log:
            result = self.collect(Path(tmp), args.frozen.resolve(), log)
        with args.output.open("x") as out:
            json.dump(result, out, separators=(",", ":"))
            out.write("\n")


class WithJq(Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        binary = shutil.which("jq")
        if binary is None:
            raise ValueError("jq required for the third comparison")
        jq = tools["jq"] = Path(binary).resolve()
        pins[jq] = digest(jq)
        info["binaries"]["jq"] = [pins[jq], jq.stat().st_size]
        return tools, pins, info

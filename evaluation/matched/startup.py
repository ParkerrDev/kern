"""Measure a separate fresh-process probe using the matched drivers."""

import argparse
import gzip
import json
import os
import platform
import random
import shlex
import shutil
import subprocess
import sys
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

from evaluation.observe import Capture

from .build import sha
from .run import ENV, LANGS, field_for, resident
from .ports import CATALOGUE
from .toolchains import channel, plan
from . import catalogue

BLOCKS = 20
ARGS = ["0", "123"]
ANSWER = b"28\n"
PROTOCOL = {"version": 1, "blocks": BLOCKS, "args": ARGS, "answer": ANSWER.decode()}


def schedule(names, field=LANGS):
    """Keep the full permutation even when running a local subset."""
    for session in (1, 2):
        rng = random.Random(f"startup-1/{session}")
        for block in range(-1, BLOCKS):
            if block < 0 or block % 2 == 0:
                order = rng.sample(list(field), len(field))
            else:
                order = order[::-1]
            for name in order:
                if name in names:
                    yield session, block, name


def summarize(rows, names, field=LANGS):
    samples = {n: {1: [], 2: []} for n in names}
    for (session, block, name), row in zip(schedule(names, field), rows, strict=True):
        if (
            len(row) != 5
            or row[:3] != [session, block, name]
            or type(row[3]) is not int
            or row[3] <= 0
            or row[4] != sha(ANSWER)
        ):
            raise ValueError("invalid startup trial")
        if block >= 0:
            samples[name][session].append(row[3])
    return {
        n: mean(median(v) for v in sessions.values()) / 1e6
        for n, sessions in samples.items()
    }


def validate(raw, batch, archive_sha):
    result = json.loads(gzip.decompress(raw))
    if (
        result["protocol"] != PROTOCOL
        or result["archive"] != archive_sha
        or any(
            result[k] != batch[k] for k in ("meter", "cpu", "model", "system", "env", "nice")
        )
        or "observer_shares_target_cpu" in result["host"]["risks"]
        or result["host"]["samples"] < 1
    ):
        raise ValueError("startup probe does not match the batch")
    start, stop = (datetime.fromisoformat(result[k]) for k in ("started", "finished"))
    if not (
        start.tzinfo == stop.tzinfo == timezone.utc
        and datetime.fromisoformat(batch["finished"]) <= start < stop
    ):
        raise ValueError("invalid startup time window")
    field = field_for(batch["protocol"]["edition"])
    if set(field) != set(batch["entries"]):
        raise ValueError("incomplete startup field")
    values = summarize(result["rows"], field, field)
    return {
        "ms": values,
        "finished": result["finished"],
        "blocks": BLOCKS,
        "host": result["host"],
        "sha256": sha(raw),
    }


def measure(meter, cmd, folder, args, wanted, *, timeout=20, name=None, peak=None):
    argv, options = channel(name, args)
    process = subprocess.run(
        [meter, *cmd, *argv],
        cwd=folder,
        capture_output=True,
        timeout=timeout,
        check=True,
        **options,
    )
    warning, sep, stats = process.stderr.rpartition(b"\nKERN_TIME ")
    if warning or not sep or process.stdout != wanted:
        raise ValueError("Output mismatch or unexpected diagnostics")
    start, stop, _, user, system, memory, minor, major, switches, status = map(
        int, stats.split()
    )
    if status or stop <= start:
        raise ValueError("Invalid timing or exit status")
    if peak:
        # Edition 8 reads memory from a second launch that is not timed.
        memory = resident(peak, [*cmd, *argv], wanted, cwd=folder, **options)
    elif sys.platform == "darwin":
        memory = (memory + 1023) // 1024
    return [stop - start, user + system, memory, minor, major, switches, sha(wanted)]


def collect(root, out, meter, tools, cpu, archive=None):
    """Archive only launch timings, result digests and aggregate host conditions."""
    rows = []
    info = {
        "protocol": PROTOCOL,
        "cpu": cpu,
        "env": ENV,
        "system": platform.platform(),
        "meter": sha(meter.read_bytes()),
        "started": datetime.now(timezone.utc).isoformat(),
    }
    context = nullcontext()
    if archive:
        info.update(
            archive=sha(archive.read_bytes()),
            nice=os.nice(0),
            model=next(
                line.split(":")[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
        )
        context = Capture(root / "startup-conditions.json", exclude=[cpu])
    with context as observer:
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})
        for session, block, name in schedule(tools):
            with observer.trial(name, "startup", block) if observer else nullcontext():
                values = measure(
                    meter, tools[name][1], root / LANGS[name], ARGS, ANSWER, name=name
                )
            rows.append([session, block, name, values[0], values[-1]])
    if observer:
        info["host"] = {
            k: observer.report[k] for k in ("samples", "risks", "gaps", "review")
        }
    info.update(finished=datetime.now(timezone.utc).isoformat(), rows=rows)
    values = summarize(rows, tools)
    raw = gzip.compress(json.dumps(info, separators=(",", ":")).encode(), mtime=0)
    if archive:
        validate(
            raw, json.loads(gzip.decompress(archive.read_bytes())), info["archive"]
        )
    with (out / "startup.json.gz").open("xb") as handle:
        handle.write(raw)
    return values


def existing(root, entries):
    """Reopen a retained full build only if it matches the archived plans and hashes."""
    artifacts = {
        "java": "Suite.class",
        "kt": "suite.jar",
        "cs": "out/Suite.dll",
        "rs": "target/release/suite",
        "bawk": "Suite.awk",
        "scala": "Suite$.class",
        "vb": "out/Suite.dll",
        "fs": "out/Suite.dll",
        "scm": "suite.go",
    }
    tools = {}
    for name, ext in LANGS.items():
        folder = root / ext
        info = entries[name]
        spec = plan(name)
        if any(info[k] != v for k, v in spec.items()):
            raise ValueError(f"startup build plan changed for {name}")
        module = CATALOGUE.get(name)
        if module:
            cmd = catalogue.command(module, folder, catalogue.tools(module))
        else:
            cmd = shlex.split(spec["run"])
            if cmd[0].startswith("./"):
                cmd[0] = str(folder / cmd[0])
            else:
                cmd[0] = shutil.which(cmd[0])
        artifact = module.ARTIFACT if module else artifacts.get(ext, "suite" if spec["build"] else "Suite." + ext)
        files = {**spec["sources"], artifact: info["artifact"]}
        if name == "Scala":
            files["scala-library.jar"] = info["library"]
        if (
            not cmd[0]
            or sha(Path(cmd[0]).read_bytes()) != info["tool"]
            or any(sha((folder / f).read_bytes()) != h for f, h in files.items())
        ):
            raise ValueError(f"startup build changed for {name}")
        tools[name] = info, cmd
    return tools


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    root = args.folder.resolve()
    archive = root / "trial.json.gz"
    data = json.loads(gzip.decompress(archive.read_bytes()))
    if (
        data["protocol"].get("edition") not in (2, 3, 4, 5, 6, 7, 8)
        or sha((root / "meter").read_bytes()) != data["meter"]
    ):
        raise ValueError("expected the original edition 2 to 8 meter and drivers")
    os.environ.update(ENV)
    tools = existing(root, data["entries"])
    print("Verified", len(tools), "builds for startup", flush=True)
    collect(root, args.out or root, root / "meter", tools, data["cpu"], archive)
    print("Verified", len(tools) * 2 * BLOCKS, "timed startup probes", flush=True)


if __name__ == "__main__":
    main()

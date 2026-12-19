"""Collect the complete local study. Run as a module from the repository root."""

import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import time

from evaluation.observe import Capture
from .build import sha, HERE, LANGS as ORIGINAL
from .ports import CATALOGUE
from .toolchains import LANGS, build, channel, plan
from .cases import TASKS, cases

TIMER = Path("evaluation/observe/meter.c")
PEAK = Path("evaluation/observe/peak.c")
PEAK_BUILD = "gcc -O2 -static -nostdlib -fno-stack-protector -fno-pie -no-pie".split()
ENV = {
    "GOMAXPROCS": "1",
    "GOFLAGS": "-p=1",
    "DOTNET_PROCESSOR_COUNT": "1",
    "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
    "DOTNET_NOLOGO": "1",
}
FIELDS = "session task block language elapsed_ns cpu_us rss_kib minor major involuntary output_sha256".split()
BLOCKS = 4
COPIES = 4


EDITION = 8
SIXTH = {k: v for k, v in LANGS.items() if k != "Rattle"}
FIFTH = {k: v for k, v in LANGS.items() if k not in CATALOGUE}
FOURTH = {k: v for k, v in FIFTH.items() if k not in ("Omega", "Koru")}
THIRD = {k: v for k, v in FOURTH.items() if k != "Fire"}
SECOND = {k: v for k, v in THIRD.items() if k not in ("Alien", "Gig")}


def field_for(edition):
    if type(edition) is not int or edition not in (1, 2, 3, 4, 5, 6, 7, EDITION):
        raise ValueError("unknown edition")
    # Edition 8 keeps the edition 7 field and changes the Metal port and the memory reading.
    return {1: ORIGINAL, 2: SECOND, 3: THIRD, 4: FOURTH, 5: FIFTH, 6: SIXTH, 7: LANGS, EDITION: LANGS}[edition]


def schedule(edition=EDITION):
    field = field_for(edition)
    for session in (1, 2):
        rng = random.Random(f"balanced-1/{session}")
        for task in rng.sample(list(TASKS), len(TASKS)):
            for block in range(-1, BLOCKS):
                if block == -1 or block % 2 == 0:
                    order = rng.sample(list(field), len(field))
                else:
                    order = order[::-1]
                data = cases(task) * COPIES
                random.Random(f"inputs-1/{session}/{task}/{block}").shuffle(data)
                args = [str(list(TASKS).index(task)), *(s for s, v in data)]
                wanted = "".join(f"{v}\n" for s, v in data).encode()
                yield session, task, block, order, args, wanted


def protocol(edition=EDITION):
    # The original collector is preserved in release 18bbad82. Its task and
    # fixture sources are shared. Replay each edition in its original order.
    field_for(edition)
    manifest = dict(
        columns=FIELDS,
        blocks=BLOCKS,
        copies=COPIES,
        scripts={
            p.name: sha(p.read_bytes())
            for p in [
                HERE / name
                for name in (
                    "design.md",
                    "build.py",
                    "emit.py",
                    "cases.py",
                    "programs.py",
                    "run.py",
                )
            ]
            + [TIMER]
        },
        fixtures={t: sha(json.dumps(cases(t)).encode()) for t in TASKS},
        families=TASKS,
    )
    if edition == 1:
        manifest["scripts"]["run.py"] = (
            "4738f79c549515e3357e56ea9fd484d5845b9c3c71ca5143662c5e84f0ac9354"
        )
    else:
        manifest["edition"] = edition
        for name in (
            "expanded.md",
            "ports.py",
            "toolchains.py",
            "drivers.py",
            "formatted.kova",
        ):
            manifest["scripts"][name] = sha((HERE / name).read_bytes())
    if edition == 2:
        # Edition 2 collector at c23b8e61. Regenerate and check all sources too.
        manifest["scripts"].update({
            "run.py": "259e507a5c5360484b8e02479fbd8a1b540031fa645bc601e5a9941550709085",
            "ports.py": "7db13289cd6817e73ae5102de928ae0050a54375e123103be8bab5d08661d219",
            "toolchains.py": "dd4cbf546d855c660d262c81d6d6ae8ef2e3b8a8a442855ca8d682f9c7f43ce8",
        })
    if edition >= 3:
        for name in ("edition3.md", "functional.py", "functional_build.py"):
            manifest["scripts"][name] = sha((HERE / name).read_bytes())
    if edition == 3:
        # Edition 3 collector at 2e2de866.
        manifest["scripts"].update({
            "run.py": "d863cdb82b75564222d7cbc776606b06c3a501754d25057fb2efb82c1ee15903",
            "ports.py": "9ee95aadaf7d61ee85bbae7bc9903ded5bb1b6b497a469ce59eeea4f02e8dbc4",
            "toolchains.py": "d62095b3c88b95e40993c668dcbdfe70fc50e3fb884f119edc924605a6de3b17",
        })
    if edition >= 4:
        for name in ("edition4.md", "fire.py"):
            manifest["scripts"][name] = sha((HERE / name).read_bytes())
    if edition == 4:
        # Edition 4 collector at 3c756270.
        manifest["scripts"].update({
            "run.py": "afcffdd2f87fbd08053d7d317be9fc6aa6fc15cfc360462d94d03cb41e4b264a",
            "ports.py": "5539fb7ae6bf57b2ea7453d4f30f65ee7b29a744aa334e1e5d47dfa3206a4a27",
            "toolchains.py": "78cc38ef422f3b8ab1fe2c71843df0b797f3666013db53155c7537459ac7b024",
        })
    if edition >= 5:
        for name in ("edition5.md", "omega.py", "koru.py"):
            manifest["scripts"][name] = sha((HERE / name).read_bytes())
    if edition == 5:
        # Edition 5 collector at ae0a064e.
        manifest["scripts"].update({
            "run.py": "8958f5f3839b5ccf0bf97ea441588b57bdb78b4c0feb51e0ec3e2380f8815b3e",
            "ports.py": "f03affd0600bffca7924c842e4632b081c44ab7c3d9e6106b8f4e1e3ee23af3b",
            "toolchains.py": "327b258dadcb445951605cadb625bb971af324fd29df2cc61968b19fd70d37d0",
        })
    if edition >= 6:
        listed = HERE / "catalogue"
        for path in [HERE / "edition6.md", listed / "__init__.py"] + [
            listed / (module.__name__.rsplit(".", 1)[1] + ".py")
            for name, module in CATALOGUE.items() if name in field_for(edition)
        ]:
            manifest["scripts"][str(path.relative_to(HERE))] = sha(path.read_bytes())
    if edition == 6:
        # Edition 6 collector at cdb83e57.
        manifest["scripts"].update({
            "run.py": "660c9b8373b1a7b1d0f4ffe7b24487aa34cd32334fff341eb0e3da546b362cda",
            "ports.py": "62fada669d194a1593a0f9399d56232a1d3a58a9ab73d1523a67cdae97e48271",
            "toolchains.py": "d792331dee011c6c28f1961c6a4a52273c9c8a76f18a28b568c44b74e50b7a55",
            "catalogue/__init__.py": "bcedccba78a871ee4cf70ea56dd2f839895954341614c784dc1e2f04171b988f",
        })
    if edition >= 7:
        manifest["scripts"]["edition7.md"] = sha((HERE / "edition7.md").read_bytes())
    if edition == 7:
        # Edition 7 collector at a99b633b.
        manifest["scripts"].update({
            "run.py": "4486c01480665a709677f7c1f6618faef69a58bb52940cb7c2b7d79eafa1a413",
            "ports.py": "62fada669d194a1593a0f9399d56232a1d3a58a9ab73d1523a67cdae97e48271",
            "toolchains.py": "d792331dee011c6c28f1961c6a4a52273c9c8a76f18a28b568c44b74e50b7a55",
        })
    if edition >= 8:
        for name in ("edition8.md", "short.py"):
            manifest["scripts"][name] = sha((HERE / name).read_bytes())
        manifest["scripts"][PEAK.name] = sha(PEAK.read_bytes())
        manifest["memory"] = "exact peak from VmHWM at exit, one untimed launch per trial"
    return manifest


def launcher(root):
    """Build the peak-memory launcher beside the timer."""
    peak = root / "peak"
    subprocess.run([*PEAK_BUILD, PEAK, "-o", peak], check=True)
    return peak


def resident(peak, command, wanted, **options):
    """Peak resident KiB of one more launch with the same arguments, outside the timing."""
    proc = subprocess.run([peak, *command], capture_output=True, timeout=60, check=True, **options)
    warning, sep, stats = proc.stderr.rpartition(b"\nKERN_PEAK ")
    if not sep or warning or proc.stdout != wanted:
        raise ValueError(("memory launch", command[0], proc.stdout[:90], proc.stderr[:300]))
    value, exact, _, status = map(int, stats.split())
    if status or exact <= 0:
        raise ValueError(("memory launch", command[0], status, exact))
    return value


def collect(root, cpu, revision, tools):
    if set(tools) != set(LANGS):
        raise ValueError("incomplete toolchain set")
    for lang, (info, cmd) in tools.items():
        folder = root / LANGS[lang]
        spec = plan(lang)
        if any(info[key] != v for key, v in spec.items()):
            raise ValueError(lang)
        for file, digest in info["sources"].items():
            if sha((folder / file).read_bytes()) != digest:
                raise ValueError(file)
        if (
            lang == "Scala"
            and sha((folder / "scala-library.jar").read_bytes()) != info["library"]
        ):
            raise ValueError("Scala library changed")
        if sha(Path(cmd[0]).read_bytes()) != info["tool"]:
            raise ValueError("executable changed")
    meta = dict(
        protocol=protocol(),
        revision=revision,
        env=ENV,
        system=platform.platform(),
        cpu=cpu,
        model=next(
            l.split(":")[1].strip()
            for l in Path("/proc/cpuinfo").read_text().splitlines()
            if l.startswith("model name")
        ),
        nice=os.nice(0),
        entries={lang: tool[0] for lang, tool in tools.items()},
    )
    meter = root / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True)
    meta["meter"] = sha(meter.read_bytes())
    peak = launcher(root)
    meta["peak"] = sha(peak.read_bytes())
    host = root / "conditions.json"
    rows = []
    meta["started"] = datetime.now(timezone.utc).isoformat()
    with (
        (root / "trials.jsonl").open("x") as log,
        Capture(host, exclude=[cpu]) as observer,
    ):
        os.sched_setaffinity(0, {cpu})
        for session, task, block, order, args, wanted in schedule():
            for lang in order:
                argv, options = channel(lang, args)
                with observer.trial(lang, task, block):
                    proc = subprocess.run(
                        [meter, *tools[lang][1], *argv],
                        cwd=root / LANGS[lang],
                        capture_output=True,
                        timeout=20,
                        check=True,
                        **options,
                    )
                warning, sep, stats = proc.stderr.rpartition(b"\nKERN_TIME ")
                if not sep or warning or proc.stdout != wanted:
                    raise ValueError(
                        (lang, task, block, proc.stdout[:90], proc.stderr[:300])
                    )
                start, stop, _, user, system, _, minor, major, switches, status = (
                    map(int, stats.split())
                )
                if status or stop <= start:
                    raise ValueError((lang, task, status))
                # The timer's ru_maxrss cannot resolve a small program. Read
                # the exact peak from a second launch that is not timed.
                memory = resident(
                    peak, [*tools[lang][1], *argv], wanted, cwd=root / LANGS[lang], **options
                )
                row = [
                    session,
                    task,
                    block,
                    lang,
                    stop - start,
                    user + system,
                    memory,
                    minor,
                    major,
                    switches,
                    sha(proc.stdout),
                ]
                rows.append(row)
                log.write(json.dumps(row) + "\n")
            log.flush()
            if block == BLOCKS - 1:
                print(session, task, len(rows), time.strftime("%T"), flush=True)
    meta["host"] = {
        k: observer.report[k] for k in ("samples", "risks", "gaps", "review")
    }
    meta["host"]["sha256"] = sha(host.read_bytes())
    meta["finished"] = datetime.now(timezone.utc).isoformat()
    meta["rows"] = rows
    with (root / "trial.json.gz").open("xb") as f:
        f.write(
            gzip.compress(json.dumps(meta, separators=(",", ":")).encode(), mtime=0)
        )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--revision", required=True)
    opt = cli.parse_args()
    root = opt.folder.resolve()
    root.mkdir(parents=True, exist_ok=False)
    os.environ.update(ENV)
    tools = {lang: build(root, lang) for lang in LANGS}
    collect(root, opt.cpu, opt.revision, tools)


if __name__ == "__main__":
    main()

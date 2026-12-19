"""Reproduce the published workloads locally, with no uploads or system changes."""

import argparse
import csv
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
import tempfile

from . import correctness, robustness, score, startup, volume
from .analysis import fold
from .tokens import ENCODINGS, extend
from .build import sha
from .run import EDITION, BLOCKS, ENV, FIELDS, TASKS, TIMER, collect, launcher, schedule
from .toolchains import LANGS, build, channel, files

NATIVE = Path("native")
BLOOD = "Blood (bawk)"


def executable(name, digest):
    path = (NATIVE / name).resolve()
    if sha(path.read_bytes()) != digest:
        raise ValueError(f"Broken download for {name}")
    path.chmod(0o700)
    return path


def bundled(root, name, info):
    folder = root / LANGS[name]
    folder.mkdir()
    for path, text in files(name).items():
        if sha(text.encode()) != info["sources"][path]:
            raise ValueError(f"Changed source for {name}")
        (folder / path).write_text(text)
    command = shlex.split(info["run"])
    command[0] = str(executable(LANGS[name], info["tool"]))
    return info, command


def glibc_version():
    libc, version = platform.libc_ver()
    return tuple(map(int, version.split(".")[:2])) if libc == "glibc" else ()


def bundled_names(flags, glibc):
    names = ["C", "Metal", "Go", "ZeroLang", "Alien", "Omega"]
    if glibc >= (2, 34):
        names.append("Fire")
    for name, feature in (("Gig", "avx"), (BLOOD, "avx2")):
        if feature in flags:
            names.append(name)
    return names


def prepare(root, meta, names, full):
    os.environ.update(ENV)
    available = meta.get("entries", {}).copy()
    glibc = glibc_version()
    if glibc < (2, 38):
        available.pop("C", None)
    if full:
        available.pop("Go", None)  # Compile without -trimpath under the published plan.
    if full or glibc < (2, 34) or not meta:
        meter = root / "meter"
        subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True)
    else:
        meter = executable("meter", meta["meter"])
    # The exact memory reading needs Linux x86-64. Elsewhere the timer's own
    # ru_maxrss stands in, which cannot tell small programs apart.
    peak = None
    if sys.platform == "linux" and platform.machine() == "x86_64":
        peak = executable("peak", meta["peak"]) if "peak" in meta else launcher(root)
    else:
        print("Memory uses ru_maxrss here. The published reading needs Linux x86-64.")
    tools = {}
    for name in names:
        print("Preparing", name, flush=True)
        if name in available:
            tools[name] = bundled(root, name, available[name])
        else:
            tools[name] = build(root, name)
        info, cmd = tools[name]
        if not cmd[0]:
            raise ValueError(f"Missing runtime for {name}")
        if name == "Gig" and "unstripped" in info:
            print("  Packaged Gig build omits debug information.")
        if name == "Go" and name in available:
            print("  Packaged Go build uses -trimpath to omit build paths.")
        argv, options = channel(name, ["0", "123"])
        smoke = subprocess.run(
            [*cmd, *argv], cwd=root / LANGS[name], capture_output=True, timeout=20, **options
        )
        if smoke.returncode or smoke.stdout != b"28\n" or smoke.stderr:
            raise ValueError(
                f"{name} failed its startup check. {smoke.stderr.decode(errors='replace')[:200]}"
            )
    return meter, peak, tools


def run_subset(root, out, meter, peak, tools, cpu):
    if cpu is not None:
        os.sched_setaffinity(0, {cpu})
    rows = []
    with (out / "trials.jsonl").open("x") as stream:
        for session, task, block, order, args, wanted in schedule():
            for name in order:
                if name not in tools:
                    continue
                try:
                    values = startup.measure(
                        meter, tools[name][1], root / LANGS[name], args, wanted,
                        name=name, peak=peak,
                    )
                except (ValueError, subprocess.SubprocessError, OSError) as exc:
                    raise ValueError(
                        f"Session {session}, {task}, {name}. {exc}"
                    ) from exc
                row = [session, task, block, name, *values]
                stream.write(json.dumps(row) + "\n")
                rows.append(row)
            done = len(rows) // (len(tools) * (BLOCKS + 1))
            if block == BLOCKS - 1 and done % 12 == 0:
                print(f"{done}/{2 * len(TASKS)} program passes verified", flush=True)
    return rows


def summarize(out, rows, tools, launches):
    if len(rows) != len(tools) * len(TASKS) * 2 * (BLOCKS + 1):
        raise ValueError("Incomplete run")
    data = fold(rows, tools)
    extend(data)
    data["startup_ms"] = launches
    data["index"] = score.index(data["tasks"])
    data["ranks"] = score.positions(data["index"]["overall"])
    data["robustness"] = robustness.ranks(rows, data["tasks"])
    (out / "sensitivity.csv").write_bytes(robustness.spreadsheet(data["ranks"], data["robustness"]))
    print(
        f"\nLanguage Index v{score.VERSION} · Higher is better. C = 50. Time, memory and source each count one third."
    )
    print(
        "Rank   Implementation         Index    Elapsed ms      CPU ms    Peak KiB  Startup ms"
    )
    with (out / "overall.csv").open("x") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "rank",
                "implementation",
                "version",
                *score.HEADERS,
                "elapsed_ms",
                "cpu_ms",
                "rss_kib",
                *ENCODINGS,
                "startup_ms",
            ]
        )
        for n, rank in data["ranks"].items():
            costs = data["overall"][n]
            points = score.cells(data["index"], n)
            writer.writerow(
                [rank, n, tools[n][0]["version"], *points, *costs, launches[n]]
            )
            values = "".join(
                f"{v:12.3f}" if v is not None else "         n/a" for v in costs[:3]
            )
            total = f"{points[0]:.2f}" if rank else "n/a"
            print(
                f"{rank or 'n/a':>4}   {n:20} {total:>6}  {values}{launches[n]:12.3f}"
            )
    (out / "results.json").write_text(json.dumps(data, indent=2) + "\n")
    print(
        "Descriptive local results only. Keep hardware and implementation sets separate."
    )
    print("Saved", out / "overall.csv", flush=True)


def full_run(root, cpu, revision, tools):
    # The batch collector pins its own process. Give the startup monitor
    # a different CPU before measuring the next set of launches.
    allowed = os.sched_getaffinity(0)
    if not allowed - {cpu}:
        raise ValueError("Allow a second logical CPU for the host monitor.")
    try:
        collect(root, cpu, revision, tools)
    finally:
        os.sched_setaffinity(0, allowed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results",
        type=Path,
        default=Path.cwd(),
        help="Parent directory for the new run",
    )
    parser.add_argument("--cpu", type=int, help="Allowed Linux logical CPU")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--add", nargs="+", choices=LANGS, help="Also run these installed toolchains"
    )
    mode.add_argument(
        "--all",
        action="store_true",
        help=f"Run the full {len(LANGS)}-entry Linux study. Requires the remaining toolchains.",
    )
    parser.add_argument(
        "--list", action="store_true", help="List supported implementations"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify startup and fresh inputs on every selected program without timing",
    )
    parser.add_argument(
        "--volume", action="store_true",
        help="Compare 160 and 1,280 inputs on a fixed 24-program panel, separately from the index",
    )
    opt = parser.parse_args()
    if opt.volume and opt.check:
        parser.error("Use --check and --volume in separate runs.")
    if opt.list:
        print(", ".join(LANGS))
        return
    meta = json.loads((NATIVE / "manifest.json").read_text()) if NATIVE.exists() else {}
    if opt.all and not meta:
        parser.error("Full collection requires Linux x86-64 and the native kit.")
    cpu = opt.cpu
    if hasattr(os, "sched_getaffinity"):
        allowed = sorted(os.sched_getaffinity(0))
        if cpu is None:
            cpu = allowed[-1]
        if cpu not in allowed:
            parser.error("Choose a logical CPU allowed by this system.")
    elif cpu is not None:
        parser.error("CPU affinity requires Linux.")
    names = ["C", "Python"]
    if meta:
        flags = Path("/proc/cpuinfo").read_text().split()
        names = bundled_names(flags, glibc_version())
        for name, feature in (
            ("Gig", "AVX"),
            (BLOOD, "AVX2"),
            ("Fire", "glibc 2.34"),
        ):
            if name not in names:
                if opt.all or name in (opt.add or []):
                    parser.error(f"The packaged {name} requires {feature}.")
                print(f"Skipping {name}, which requires {feature}.")
    if opt.all:
        names = list(LANGS)
    else:
        names.extend(n for n in opt.add or [] if n not in names)
    program_count = len(volume.panel()) if opt.volume else len(TASKS)
    mode_label = "Answer checks" if opt.check else "2 sessions"
    print(
        f"Edition {EDITION} · {program_count} programs · {len(names)} implementations · {mode_label} · CPU {cpu if cpu is not None else 'unbound'}",
        flush=True,
    )
    out = Path(
        tempfile.mkdtemp(
            prefix="language-index-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-"),
            dir=opt.results,
        )
    ).resolve()
    print("Local files", out, flush=True)
    root = Path.cwd() / "build"
    root.mkdir()
    meter, peak, tools = prepare(root, meta, names, opt.all)
    data = dict(
        started=datetime.now(timezone.utc).isoformat(),
        system=platform.platform(),
        cpu=cpu,
        columns=FIELDS,
        entries={n: t[0] for n, t in tools.items()},
        edition=EDITION,
        revision=meta.get("revision"),
        meter=sha(meter.read_bytes()),
        full=opt.all,
    )
    manifest = out / "run.json"
    manifest.write_text(json.dumps(data, indent=2) + "\n")
    if opt.check:
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})
        data.pop("columns")
        checks = correctness.run(root, tools)
        raw = gzip.compress(json.dumps(checks).encode())
        summary = correctness.validate(raw, data, None)
        data.update(study="correctness", **summary)
        (out / "correctness.json.gz").write_bytes(raw)
        manifest.write_text(json.dumps(data, indent=2) + "\n")
        print(f"Verified startup and {summary['outputs']:,} additional answers. No timing results.")
        return
    if opt.volume:
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})
        rows = volume.run(root, meter, tools)
        data.update(study=volume.VERSION, panel=volume.panel(), sizes=volume.SIZES)
        data["columns"] = ["session", "task", "block", "language", "size", *FIELDS[4:]]
        data["finished"] = datetime.now(timezone.utc).isoformat()
        (out / "volume.json.gz").write_bytes(gzip.compress(json.dumps(data | {"rows": rows}).encode()))
        costs = volume.summarize(rows, tools)
        (out / "volume.csv").write_bytes(volume.spreadsheet(costs))
        manifest.write_text(json.dumps(data, indent=2) + "\n")
        print("Median microseconds per input across 24 programs, including process launch.")
        for name, pair in costs.items():
            print(f"{name:22} {pair[0]:12.3f} {pair[1]:12.3f}")
        print("Saved", out / "volume.csv")
        return
    if opt.all:
        full_run(root, cpu, meta["revision"], tools)
        shutil.copyfile(root / "trial.json.gz", out / "trial.json.gz")
        with gzip.open(out / "trial.json.gz") as f:
            rows = json.load(f)["rows"]
    else:
        rows = run_subset(root, out, meter, peak, tools, cpu)
    print("Measuring startup with one checked input", flush=True)
    archive = out / "trial.json.gz" if opt.all else None
    launches = startup.collect(root, out, meter, tools, cpu, archive)
    summarize(out, rows, tools, launches)
    data["finished"] = datetime.now(timezone.utc).isoformat()
    manifest.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Stopped without a valid ranking. {exc}") from None

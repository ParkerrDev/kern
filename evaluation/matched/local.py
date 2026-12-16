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

from . import score
from .analysis import fold
from .tokens import ENCODINGS, extend
from .build import sha
from .run import BLOCKS, ENV, FIELDS, TASKS, TIMER, collect, schedule
from .toolchains import LANGS, build, files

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


def prepare(root, meta, names, full):
    os.environ.update(ENV)
    available = meta.get("entries", {}).copy()
    libc, version = platform.libc_ver()
    glibc = tuple(map(int, version.split(".")[:2])) if libc == "glibc" else ()
    if glibc < (2, 38):
        available.pop("C", None)
    if full:
        available.pop("Go", None)  # Compile without -trimpath under the published plan.
    if full or glibc < (2, 34) or not meta:
        meter = root / "meter"
        subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True)
    else:
        meter = executable("meter", meta["meter"])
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
        if name == "Go" and name in available:
            print("  Packaged Go build uses -trimpath to omit build paths.")
        smoke = subprocess.run(
            [*cmd, "0", "123"], cwd=root / LANGS[name], capture_output=True, timeout=20
        )
        if smoke.returncode or smoke.stdout != b"28\n" or smoke.stderr:
            raise ValueError(
                f"{name} failed its startup check. {smoke.stderr.decode(errors='replace')[:200]}"
            )
    return meter, tools


def measure(meter, cmd, folder, args, wanted):
    process = subprocess.run(
        [meter, *cmd, *args],
        cwd=folder,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=20,
        check=True,
    )
    warning, sep, stats = process.stderr.rpartition(b"\nKERN_TIME ")
    if warning or not sep or process.stdout != wanted:
        raise ValueError("Output mismatch or unexpected diagnostics")
    start, stop, _, user, system, peak, minor, major, switches, status = map(
        int, stats.split()
    )
    if status or stop <= start:
        raise ValueError("Invalid timing or exit status")
    if sys.platform == "darwin":
        peak = (peak + 1023) // 1024
    return [stop - start, user + system, peak, minor, major, switches, sha(wanted)]


def run_subset(root, out, meter, tools, cpu):
    if cpu is not None:
        os.sched_setaffinity(0, {cpu})
    rows = []
    with (out / "trials.jsonl").open("x") as stream:
        for session, task, block, order, args, wanted in schedule():
            for name in order:
                if name not in tools:
                    continue
                try:
                    values = measure(
                        meter, tools[name][1], root / LANGS[name], args, wanted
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


def summarize(out, rows, tools):
    if len(rows) != len(tools) * len(TASKS) * 2 * (BLOCKS + 1):
        raise ValueError("Incomplete run")
    data = fold(rows, tools)
    extend(data)
    data["index"] = score.index(data["tasks"])
    data["ranks"] = score.positions(data["index"]["overall"])
    print(
        f"\nLanguage Index v{score.VERSION} · Higher is better. C = 50. Time, memory and source each count one third."
    )
    print("Rank   Implementation         Index    Elapsed ms      CPU ms    Peak KiB")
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
            ]
        )
        for n, rank in data["ranks"].items():
            costs = data["overall"][n]
            points = score.cells(data["index"], n)
            writer.writerow([rank, n, tools[n][0]["version"], *points, *costs])
            values = "".join(
                f"{v:12.3f}" if v is not None else "         n/a" for v in costs[:3]
            )
            total = f"{points[0]:.2f}" if rank else "n/a"
            print(f"{rank or 'n/a':>4}   {n:20} {total:>6}  {values}")
    (out / "results.json").write_text(json.dumps(data, indent=2) + "\n")
    print(
        "Descriptive local results only. Keep hardware and implementation sets separate."
    )
    print("Saved", out / "overall.csv", flush=True)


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
        help="Run the full 42-entry Linux study. Requires the remaining toolchains.",
    )
    parser.add_argument(
        "--list", action="store_true", help="List supported implementations"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Build and check startup for every selected entry without timing",
    )
    opt = parser.parse_args()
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
    names = ["C", "Metal", "Go", "ZeroLang", BLOOD] if meta else ["C", "Python"]
    if meta and "avx2" not in Path("/proc/cpuinfo").read_text().split():
        names.remove(BLOOD)
        print("Blood’s packaged bawk requires AVX2 and is unavailable here.")
    if opt.all:
        names = list(LANGS)
    else:
        names.extend(n for n in opt.add or [] if n not in names)
    print(
        f"Edition 2 · {len(TASKS)} programs · {len(names)} implementations · 2 sessions · CPU {cpu if cpu is not None else 'unbound'}",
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
    meter, tools = prepare(root, meta, names, opt.all)
    data = dict(
        started=datetime.now(timezone.utc).isoformat(),
        system=platform.platform(),
        cpu=cpu,
        columns=FIELDS,
        entries={n: t[0] for n, t in tools.items()},
        edition=2,
        revision=meta.get("revision"),
        meter=sha(meter.read_bytes()),
        full=opt.all,
    )
    manifest = out / "run.json"
    manifest.write_text(json.dumps(data, indent=2) + "\n")
    if opt.check:
        print(f"Verified startup for {len(tools)} implementations. No timing results.")
        return
    if opt.all:
        collect(root, cpu, meta["revision"], tools)
        shutil.copyfile(root / "trial.json.gz", out / "trial.json.gz")
        with gzip.open(out / "trial.json.gz") as f:
            rows = json.load(f)["rows"]
    else:
        rows = run_subset(root, out, meter, tools, cpu)
    summarize(out, rows, tools)
    data["finished"] = datetime.now(timezone.utc).isoformat()
    manifest.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Stopped without a valid ranking. {exc}") from None

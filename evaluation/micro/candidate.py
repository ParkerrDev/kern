"""Run the unscored public CPU operations through a compiled Kern task."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import subprocess

from . import ROOT, catalog, check, digest, fixture, manifest, summary

PROJECT = ROOT.parents[1]
SOURCE = ROOT / "kernels.kn"
MARKERS = dict(scored=False, purpose="public-development", status="NOT_RUN")


def invoke(command, operation, packet):
    run = subprocess.run([*command, operation], input=packet, capture_output=True, timeout=30)
    if run.returncode or run.stderr:
        raise ValueError((operation, digest(packet), run.returncode, run.stderr[:320]))
    return run.stdout


def compile_task(work, target, emulate, opt=False):
    host = platform.machine()
    if emulate and target == "aarch64" and host == "x86_64":
        runner = [Path(shutil.which("qemu-aarch64-static")).resolve()]
    elif host == target and not emulate:
        runner = []
    else:
        raise ValueError("cross execution requires explicit AArch64 emulation on x86-64")
    compiler = PROJECT / "kern-cross"
    image = work/"kernels"
    args = ["build", str(SOURCE.relative_to(PROJECT)), "--io", "--no-solver", "--target", target]
    if opt:
        args.append("--opt")
    subprocess.run([compiler, *args, "-o", image], check=True, cwd=PROJECT, timeout=30)
    raw = image.read_bytes()
    if raw[:6] != b"\x7fELF\2\1" or int.from_bytes(raw[18:20],"little") != {"x86_64":62,"aarch64":183}[target]:
        raise ValueError("target mismatch")
    subprocess.run([compiler, "audit", image], check=True, capture_output=True, timeout=30)
    tools = [compiler, *runner, SOURCE, image, Path(__file__)]
    info = dict(host=host, target=target, emulated=bool(runner), args=args,
                hashes={f.name:digest(f.read_bytes()) for f in tools}, bytes=len(raw))
    return [*runner, image], info, tools


def collect(work, target, emulate, opt=False):
    work.mkdir(parents=True)
    command, info, tools = compile_task(work, target, emulate, opt)
    cases = []
    for case in catalog():
        if case["suite_id"] != "BS-MICRO":
            continue
        directory = work/case["id"]
        directory.mkdir()
        vectors = fixture(case)
        rows = []
        for vector, _ in vectors:
            result = invoke(command, vector.operation, vector.packet)
            (directory/(vector.label+".out")).write_bytes(result)
            rows.append(dict(label=vector.label, operation=vector.operation,
                             input=summary(vector.packet), output=summary(result), exit=0))
        check(directory, vectors)
        cases.append(dict(id=case["id"], recipe_sha256=manifest(case,vectors)["recipe_sha256"], rows=rows))
    if info["hashes"] != {f.name:digest(f.read_bytes()) for f in tools}:
        raise ValueError("candidate or runner changed during collection")
    return dict(**MARKERS, **info, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--opt", action="store_true", help="build with the optimized task profile")
    parser.add_argument("--emulate", action="store_true", help="add supplemental AArch64 execution")
    args = parser.parse_args()
    work = args.directory.resolve()
    work.mkdir(parents=True)
    runs = [collect(work/platform.machine(), platform.machine(), False, args.opt)]
    if args.emulate:
        runs.append(collect(work/"aarch64", "aarch64", True, args.opt))
    (work/"report.json").write_text(json.dumps(runs, indent=2)+"\n")
    for run in runs:
        print(run["target"], len(run["cases"]), "cases", sum(len(c["rows"]) for c in run["cases"]),
              "exact replies", "emulated" if run["emulated"] else "native")


if __name__ == "__main__":
    main()

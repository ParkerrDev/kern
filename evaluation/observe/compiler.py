"""End-to-end compiler probes. A repair fixture is not a measurement of an agent."""

import hashlib
import json
import os
import random
import subprocess
import tempfile
from pathlib import Path

from .report import digest, stats

SOURCE = Path("bench/clamp.kn")
SPEC = Path("examples/specs/clamp.kn")
FLAGS = ["--spec", str(SPEC), "--order", "--no-solver"]
SEED = 28196


def probe(meter, row, argv, exit_ok, expected, error=None):
    p = subprocess.run([meter, *argv], capture_output=True, timeout=20, check=True)
    message, marker, values = p.stderr.rpartition(b"\nKERN_TIME ")
    keys = (
        "begin_ns",
        "end_ns",
        "resolution_ns",
        "user_us",
        "system_us",
        "peak_kib",
        "minor_faults",
        "major_faults",
        "involuntary_switches",
        "exit",
    )
    if not marker:
        raise ValueError("missing native time")
    row.update(zip(keys, map(int, values.split()), strict=True))
    row.update(
        wall_ns=row["end_ns"] - row["begin_ns"],
        cpu_us=row["user_us"] + row["system_us"],
        diagnostic_bytes=len(message),
        stdout_sha256=hashlib.sha256(p.stdout).hexdigest(),
    )
    if row["wall_ns"] <= 0 or p.stdout != expected or (row["exit"] == 0) != exit_ok:
        raise ValueError(f"unexpected result for {row['case']}")
    if error is not None:
        detail = json.loads(message)
        row.update(code=detail.get("code"), line=detail.get("line"), model=bool(detail.get("model")))
        if (row["code"], row["line"]) != (error, 1) or detail.get("level") != "error":
            raise ValueError("wrong rejection or source line")
    elif "--json" in argv and "check" in argv:
        if json.loads(message) != dict(level="info", action="check", success=True):
            raise ValueError("missing positive check receipt")
    elif message:
        raise ValueError("unexpected diagnostics")


def run(capture, rounds):
    compiler = Path("kern")
    native = Path(__file__).with_name("meter.c")
    pins = {str(p): digest(p) for p in (compiler, SOURCE, SPEC, native, Path(__file__))}
    git = (
        subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
        if Path(".git").exists()
        else None
    )
    dirty = (
        subprocess.run(
            ["git", "status", "--porcelain", "--", "src", "native", "Makefile"],
            capture_output=True,
            check=False,
        )
        if git
        else None
    )
    rng = random.Random(SEED)
    Path("build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        folder = Path(tmp)
        meter = folder / "meter"
        subprocess.run(
            ["cc", "-O2", "-Wall", "-Wextra", "-Werror", native, "-o", meter], check=True, timeout=30
        )
        broken = folder / "overflow.kn"
        broken.write_text("fn main(x) = x + 1\n")
        exe = folder / "clamp"
        build = ["./kern", "--json", "build", str(SOURCE), *FLAGS, "-o", str(exe)]
        check = ["./kern", "--json", "check"]
        subprocess.run(build, capture_output=True, check=True, timeout=20)
        expected_image = digest(exe)
        for x in (-(2**63), -1, 0, 42, 99, 100, 101, 2**63 - 1):
            if subprocess.check_output([exe, str(x)], timeout=10) != f"{min(max(x, 0), 100)}\n".encode():
                raise ValueError("output failed independent oracle")
        for block in range(-2, rounds):
            x = rng.randrange(-100, 201)
            cases = [
                ("launcher", ["/usr/bin/true"], True, b"", None),
                ("check", [*check, str(SOURCE), "--no-solver"], True, b"", None),
                ("spec_check", [*check, str(SOURCE), *FLAGS], True, b"", None),
                ("build", build, True, b"", None),
                ("run", [str(exe), str(x)], True, f"{min(max(x, 0), 100)}\n".encode(), None),
                ("open_obligation", [*check, str(broken), "--no-solver"], False, b"", "E47"),
            ]
            if Path(".venv/bin/z3").is_file() or Path("/usr/bin/z3").is_file():
                cases.append(("solver_counterexample", [*check, str(broken)], False, b"", "E30"))
            rng.shuffle(cases)
            for name, argv, ok, output, error in cases:
                with capture.trial("self", name, block) as row:
                    probe(meter, row, argv, ok, output, error)
                    if name == "build" and digest(exe) != expected_image:
                        raise ValueError("unstable build output")
                    if error == "E30" and not row["model"]:
                        raise ValueError("missing counterexample")
        if any(digest(Path(k)) != v for k, v in pins.items()):
            raise ValueError("pinned input changed while measuring")
        return dict(
            checkout_revision=git.stdout.strip() if git and not git.returncode else None,
            compiler_inputs_dirty=bool(dirty.stdout) if dirty and not dirty.returncode else None,
            flags=FLAGS,
            sha256=pins,
            seed=SEED,
            rounds=rounds,
            output_bytes=exe.stat().st_size,
            output_sha256=expected_image,
            solver_probe=any(c[0] == "solver_counterexample" for c in cases),
            measured="fork through wait4, including exec and exit",
            agent_effectiveness="NOT_RUN",
            target_cpus=sorted(os.sched_getaffinity(0)),
            warmups=2,
        )


def summarize(trials):
    result = {}
    for case in sorted(set(t["case"] for t in trials)):
        rows = [r for r in trials if r["case"] == case and r["block"] >= 0 and r["completed"]]
        result[case] = {
            k: stats([r[k] for r in rows])
            for k in ("wall_ns", "cpu_us", "peak_kib", "diagnostic_bytes", "involuntary_switches")
        }
    return result

"""Reproduce the six proof examples and summarize committed benchmark files."""
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile


def recorded_checks():
    base = Path("bench/clamp.kn").read_text().strip()
    laws = [Path("examples/ceiling.laws.kn"), Path("bench/clamp.laws.kn")]
    checks = []
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        source = Path(tmp) / "clamp.kn"
        exe = Path(tmp) / "clamp"
        for cap in (99, 100, 101):
            program = base.replace("100", str(cap))
            source.write_text(program + "\n")
            subprocess.run(["./kern", "build", source, "--no-solver", "-o", exe], check=True)
            output = int(subprocess.check_output([exe, "101"]))
            if output != cap:
                raise ValueError(program)
            for exact, path in enumerate(laws):
                result = subprocess.run(["./kern", "check", source, "--strict", "--laws", path],
                                        capture_output=True, text=True, timeout=10)
                code = "E34" if exact else "E35"
                passes = cap == 100 or (not exact and cap == 99)
                if passes:
                    if result.returncode or result.stderr.strip() != "checked":
                        raise ValueError(result)
                elif (result.returncode != 1 or code not in result.stderr or
                      not re.search(r"v_x \(\) Int\s+101\)", result.stderr)):
                    raise ValueError(result)
                checks.append(dict(cap=cap, exact=bool(exact), source=program, path=str(path),
                                   law=path.read_text().strip(), output=output,
                                   error=None if passes else code))
    return checks


def metrics():
    perf = json.loads(Path("bench/results.json").read_text())
    scores = json.loads(Path("bench/tokens.json").read_text())["scores"]
    rows = {}
    for name, score in scores.items():
        for task in score["tasks"].values():
            for path, digest in task["files"].items():
                if sha256(Path(path).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Rerun make tokens after editing {path}")
        case = perf[name]
        row = {k: score[k] for k in ("program", "task", "result")}
        row["bytes"] = case["elf_bytes"]
        for key, field in [("build", "build_ms"), ("process", "run_us"),
                           ("rss", "rss_at_output_kib")]:
            values = case[field]
            row[key] = median(values) if values and None not in values else None
        rows[name] = row
    return rows


def main():
    result = {"checks": recorded_checks(), "metrics": metrics()}
    content = "const kernData = " + json.dumps(result, indent=2) + ";\n"
    path = Path("docs/data.js")
    if "--check" in sys.argv:
        if path.read_text() != content:
            raise SystemExit("Stale site data. Run make site.")
    else:
        path.write_text(content)


if __name__ == "__main__":
    main()

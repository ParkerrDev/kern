"""Compare like methods on both public lists. Never pool scalar and Myers times."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import re
from statistics import median
import subprocess

from evaluation.observe import Capture
from . import control
from .inputs import FILES, SRC, OUT, digest, expected, fetch

REPORT = Path("bench/distance-methods.json")
MYERS = ("asm64", "kern", "c", "cpp", "rust", "kova", "pomar")
SCALAR = ("asm", "row")
KEYS = MYERS + SCALAR + ("split",)
LISTS = ("input.txt", "levenshtein-words.txt")
CYCLES = 2
ROUNDS = len(KEYS) * CYCLES * 2


def schedule():
    """Williams orders. Each position and ordered adjacent pair once per cycle."""
    rng = random.Random("distance-methods-1")
    n = len(KEYS)
    for session in (1, 2):
        for file in (LISTS if session == 1 else LISTS[::-1]):
            yield session, file, -1, rng.sample(KEYS, n)
            for cycle in range(CYCLES):
                keys = rng.sample(KEYS, n)
                for block, offset in enumerate(rng.sample(range(n), n)):
                    order = [keys[(offset + step) % n] for step in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5)]
                    yield session, file, cycle * n + block, order


def split_sources():
    """Move only the 64-column loop into a separate object. Keep the driver identical."""
    code = (SRC / "oriented.c").read_text()
    start = code.index("    for (size_t i = 0; i < m; i += 64)")
    end = code.index("    int score =", start)
    decl = ("void stripes(size_t m, const unsigned char *text, size_t n,\n"
            "             const uint64_t masks[][256], uint64_t *rise, uint64_t *fall)")
    driver = code[:start] + "    stripes(m, text, n, masks, rise, fall);\n" + code[end:]
    driver = driver.replace("static int distance(", decl + ";\n\nstatic int distance(")
    kernel = "#include <stddef.h>\n#include <stdint.h>\n" + decl + " {\n" + code[start:end] + "}\n"
    return driver, kernel


def build():
    driver, kernel = split_sources()
    (OUT / "driver.c").write_text(driver)
    (OUT / "stripe.c").write_text(kernel)
    subprocess.run(["clang", "-O3", "-c", "driver.c", "-o", "driver.o"], cwd=OUT, check=True)
    for key, src in (("asm64", (SRC / "stripe.s").resolve()), ("split", "stripe.c")):
        flags = ["-O3"] if key == "split" else []
        subprocess.run(["clang", *flags, "-c", src, "-o", key + ".o"], cwd=OUT, check=True)
        subprocess.run(["clang", "-O3", "-s", "driver.o", key + ".o", "-o", key], cwd=OUT, check=True)


def sources():
    driver, kernel = split_sources()
    return {
        "driver": digest(driver.encode()), "kernel": digest(kernel.encode()),
        "assembly": digest((SRC / "stripe.s").read_bytes()),
        "timer": digest((SRC / "measure.c").read_bytes()),
        "field": digest(control.FIELD.read_bytes()), "control": digest(control.REPORT.read_bytes()),
    }


def originals(field):
    return {**{k: field["cases"][k]["binary"] for k in KEYS if k in field["cases"]},
            "row": json.loads(control.REPORT.read_bytes())["binary"]}


def collect(cpu, output):
    from .run import run_case

    field = json.loads(control.FIELD.read_bytes())
    host = next(x.split(":")[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                if x.startswith("model name"))
    if host != field["model"]:
        raise ValueError("Use the original host for this companion study")
    build()
    subprocess.run(["cc", "-O2", "-Wall", "-Werror", SRC / "measure.c", "-o", OUT / "measure"], check=True)
    images = {k: OUT / (k if k in ("split", "asm64") else "field-" + k) for k in KEYS}
    images["kova"] /= "oriented"
    hashes = {k: digest(p.read_bytes()) for k, p in images.items()}
    if any(hashes[k] != h for k, h in originals(field).items()):
        raise ValueError("Rebuild the field and scalar controls first")
    rng = random.Random(20261217)
    checks = ["", "a", "b", "abc", "abc", "z" * 1024]
    for n in (2, 3, 5, 31, 32, 33, 63, 64, 65, 127, 128, 129, 191, 192, 193, 511, 512, 513, 1023, 1024):
        checks.append("".join(rng.choices("abcd", k=n)))
    known = expected(checks)
    for cmd in images.values():
        if subprocess.check_output([cmd, *checks], timeout=20) != known:
            raise ValueError(f"Boundary check failed for {cmd}")
    inputs = {}
    for file in LISTS:
        words = fetch(file).split()
        answer = expected(words)
        if digest(answer) != field["fixtures"][file]["output"]:
            raise ValueError(file)
        inputs[file] = words, answer
    rows = []
    record = dict(model=host, cpu=cpu, revision=field["revision"], sources=sources(), images=hashes,
                  driver=digest((OUT / "driver.o").read_bytes()), timer=digest((OUT / "measure").read_bytes()),
                  clang=subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
                  started=datetime.now(timezone.utc).isoformat(), rows=rows)
    with Capture(OUT / "methods-host.json", exclude=[cpu]) as observer:
        os.sched_setaffinity(0, {cpu})
        for session, file, block, order in schedule():
            words, answer = inputs[file]
            for k in order:
                with observer.trial(k, file, block):
                    result = run_case([images[k]], words, answer)
                rows.append([session, file, block, k, result["ms"], result["cpu"], result["rss"], digest(answer)])
    record["host"] = {k: observer.report[k] for k in ("samples", "risks", "gaps", "review")}
    record["finished"] = datetime.now(timezone.utc).isoformat()
    with output.open("x") as stream:
        json.dump(record, stream, separators=(",", ":"))
        stream.write("\n")


def summarize(record, field):
    start, stop = (datetime.fromisoformat(record[k]) for k in ("started", "finished"))
    hashes = [record["driver"], record["timer"], *record["images"].values()]
    if (record["sources"] != sources() or record["model"] != field["model"]
            or record["revision"] != field["revision"] or record["host"]["samples"] <= 0
            or "observer_shares_target_cpu" in record["host"]["risks"]
            or set(record["images"]) != set(KEYS)
            or any(record["images"][k] != h for k, h in originals(field).items())
            or type(record["cpu"]) is not int or record["cpu"] < 0
            or not record["clang"].strip()
            or any(not re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes)
            or any(field["fixtures"][f]["sha256"] != FILES[f][1] for f in LISTS)
            or start.tzinfo != timezone.utc or stop.tzinfo != timezone.utc or start >= stop):
        raise ValueError("Stale method study")
    samples = {(f, k): [] for f in LISTS for k in KEYS}
    rows = iter(record["rows"])
    for session, file, block, order in schedule():
        for k in order:
            row = next(rows, [])
            if (len(row) != 8 or row[:4] != [session, file, block, k]
                    or row[-1] != field["fixtures"][file]["output"]
                    or not all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in row[4:7])):
                raise ValueError(f"Invalid race trial for {session} {file} {block} {k}")
            if block >= 0:
                samples[file, k].append(row[4:7])
    if any(True for _ in rows):
        raise ValueError("Extra race trial")
    summary = {}
    for method, names in (("myers", MYERS), ("rows", SCALAR)):
        data = dict(rounds=ROUNDS, cases={}, model=field["model"], revision=field["revision"],
                    finished=record["finished"], host=record["host"])
        for key in names:
            name = {"asm64": "ASM x86-64", "kern": "Metal", "row": "Metal"}.get(key)
            label = key if key not in ("asm64", "row") else {"asm64": "asm", "row": "kern"}[key]
            data["cases"][label] = dict(name=name or field["cases"][key]["name"],
                                        tokens=None, bytes=None, build=None)
        for size, file in zip(("large", "small"), LISTS, strict=True):
            data[size] = dict(field["fixtures"][file])
            for key, row in zip(names, data["cases"].values(), strict=True):
                values = samples[file, key]
                row[size] = dict(zip(("ms", "cpu", "rss"), map(median, zip(*values)), strict=True))
                row[size]["sessions"] = [median(v[0] for v in values[i:i + ROUNDS // 2])
                                          for i in (0, ROUNDS // 2)]
            def paired(a, b):
                ratios = [x[0] / y[0] for x, y in zip(samples[file, a], samples[file, b], strict=True)]
                return dict(ratio=median(ratios), first=sum(v < 1 for v in ratios),
                            ties=ratios.count(1))
            data[size]["asmMetal"] = paired("asm64", "kern") if method == "myers" else paired("asm", "row")
            if method == "myers":
                data[size]["asmC"] = paired("asm64", "split")
                data[size]["split"] = median(v[0] for v in samples[file, "split"])
        summary[method] = data
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(args.cpu, args.output)

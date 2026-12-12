"""Count a fixed brief and a whole submission, then run the requested task."""
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

import tiktoken

BRIEFS = {
    "clamp": "Read one signed 64-bit integer. Print its value clamped to [0, 100].",
    "median": "Read three integers from 0 through 1000000000. Print the middle value after sorting.",
    "between": "Read integers a, b, c from 0 through 1000000000. Print 1 if a <= b <= c, otherwise 0.",
}
IO = " Use canonical decimal command-line arguments. Print a decimal integer and newline."
ENCODING = tiktoken.get_encoding("o200k_base")


def vectors(task):
    if task == "clamp":
        for x in [-2**63, -101, -1, 0, 1, 42, 99, 100, 101, 2**63 - 1]:
            yield (x,), min(100, max(x, 0))
        return
    rng = random.Random(518)
    triples = list(product([0, 1, 10**9], repeat=3))
    triples.extend(tuple(rng.randint(0, 10**9) for _ in range(3)) for _ in range(24))
    for a, b, c in triples:
        middle = sorted((a, b, c))[1]
        yield (a, b, c), middle if task == "median" else int(a <= b <= c)


def score(rows):
    source = sum(row["source"] for row in rows)
    total = source + sum(row["brief"] for row in rows)
    passed = sum(row["passed"] for row in rows)
    return dict(program=source / len(rows), task=total / len(rows),
                result=total / passed if passed else None,
                passed=passed, attempted=len(rows), total=total)


def execute(name, task, src):
    from toolchains import commands, scripts
    with tempfile.TemporaryDirectory(dir="build") as folder:
        if name in scripts:
            cmd = [scripts[name][0], src]
        else:
            cmd = [f"{folder}/program"]
            for step in commands(name, cmd[0], folder, task):
                subprocess.run(step, check=True, timeout=120, stdout=subprocess.DEVNULL)
        for inputs, expected in vectors(task):
            out = subprocess.check_output([*cmd, *map(str, inputs)], timeout=5)
            if out != f"{expected}\n".encode():
                raise ValueError(f"{name} {task} {inputs} expected {expected}, got {out!r}")


def submit(name, task):
    from toolchains import sources
    src, options = sources(name, task, separate_laws=True)
    files = [src] + ([options[-1]] if "--laws" in options else [])
    contents = {file: Path(file).read_bytes() for file in files}
    source = sum(len(ENCODING.encode(data.decode())) for data in contents.values())
    hashes = {f: hashlib.sha256(data).hexdigest() for f, data in contents.items()}
    row = dict(source=source, brief=len(ENCODING.encode(BRIEFS[task] + IO)),
               files=hashes, passed=False)
    try:
        execute(name, task, src)
        row["passed"] = True
    except (subprocess.SubprocessError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
    return row


def main():
    from toolchains import cases, scripts
    names = [n for n in [*cases, *scripts] if n not in {"Branches", "Kern+laws"}]
    briefs = {task: dict(text=text + IO, cases=len(list(vectors(task))))
              for task, text in BRIEFS.items()}
    scores = {}
    print("language    program     task   result  passed")
    for name in names:
        rows = {task: submit(name, task) for task in BRIEFS}
        stats = score(list(rows.values()))
        scores[name] = dict(**stats, tasks=rows)
        result = "n/a" if stats["result"] is None else f'{stats["result"]:.1f}'
        print(f'{name:10} {stats["program"]:8.1f} {stats["task"]:8.1f} {result:>8}'
              f'  {stats["passed"]}/{len(rows)}', flush=True)
    report = dict(encoding=ENCODING.name, tiktoken=tiktoken.__version__,
                  briefs=briefs, scores=scores)
    Path("build/tokens.json").write_text(json.dumps(report, indent=2) + "\n")
    if any(s["passed"] != s["attempted"] for s in scores.values()):
        raise SystemExit("At least one submission failed. See build/tokens.json.")


if __name__ == "__main__":
    main()

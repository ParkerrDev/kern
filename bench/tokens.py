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

import peer_tools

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


def table(scores):
    """Keep the published costs in the same order as the program chart."""
    def cost(value):
        return "n/a" if value is None else f"{value:.1f}"

    rows = []
    for name, row in sorted(scores.items(), key=lambda item: item[1]["program"]):
        path = next(iter(row["tasks"]["median"]["files"]))
        label = "Metal Lang" if name == "Kern" else name
        cells = [f"[{label}](../{path})"]
        cells.extend(str(row["tasks"][task]["source"]) for task in BRIEFS)
        cells.extend(cost(row[key]) for key in ("program", "task", "result"))
        cells.append(f'{row["passed"]}/{row["attempted"]}')
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows) + "\n"


def original_command(name, task, src, folder):
    from toolchains import commands, scripts
    if name in scripts:
        return [scripts[name][0], src]
    dest = f"{folder}/program"
    for step in commands(name, dest, folder, task):
        subprocess.run(step, check=True, timeout=120, stdout=subprocess.DEVNULL)
    return [dest]


def execute(name, task, src, tool):
    with tempfile.TemporaryDirectory(dir="build") as folder:
        cmd = (peer_tools.command(name, tool, src, folder) if tool
               else original_command(name, task, src, folder))
        for inputs, expected in vectors(task):
            out = subprocess.check_output([*cmd, *map(str, inputs)], timeout=5)
            if out != f"{expected}\n".encode():
                raise ValueError(f"{name} {task} {inputs} expected {expected}, got {out!r}")


def submit(name, task, tool=None):
    if tool:
        src, options = f"bench/{task}.{peer_tools.TOKEN_PEERS[name][1]}", []
    else:
        from toolchains import sources
        src, options = sources(name, task, separate_laws=True)
    files = [src] + ([options[-1]] if "--laws" in options else [])
    contents = {file: Path(file).read_bytes() for file in files}
    source = sum(len(ENCODING.encode(data.decode())) for data in contents.values())
    hashes = {f: hashlib.sha256(data).hexdigest() for f, data in contents.items()}
    row = dict(source=source, brief=len(ENCODING.encode(BRIEFS[task] + IO)),
               files=hashes, passed=False)
    try:
        execute(name, task, src, tool)
        row["passed"] = True
    except (subprocess.SubprocessError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
    return row


def main():
    tools = {}
    if "--peers" in sys.argv:
        tools = peer_tools.available()
        names = list(tools)
        if not names:
            raise SystemExit("No comparison tools found.")
        stem = "peer-tokens"
    else:
        from toolchains import cases, scripts
        names = [n for n in [*cases, *scripts] if n not in {"Branches", "Kern+laws"}]
        stem = "tokens"
    Path("build").mkdir(exist_ok=True)
    briefs = {task: dict(text=text + IO, cases=len(list(vectors(task))))
              for task, text in BRIEFS.items()}
    scores = {}
    print("language    program     task   result  passed")
    for name in names:
        rows = {task: submit(name, task, tools.get(name)) for task in BRIEFS}
        stats = score(list(rows.values()))
        scores[name] = dict(**stats, tasks=rows)
        result = "n/a" if stats["result"] is None else f'{stats["result"]:.1f}'
        print(f'{name:10} {stats["program"]:8.1f} {stats["task"]:8.1f} {result:>8}'
              f'  {stats["passed"]}/{len(rows)}', flush=True)
    report = dict(encoding=ENCODING.name, tiktoken=tiktoken.__version__,
                  briefs=briefs, scores=scores)
    Path(f"build/{stem}.json").write_text(json.dumps(report, indent=2) + "\n")
    Path(f"build/{stem}.md").write_text(table(scores))
    if any(s["passed"] != s["attempted"] for s in scores.values()):
        raise SystemExit(f"At least one submission failed. See build/{stem}.json.")


if __name__ == "__main__":
    main()

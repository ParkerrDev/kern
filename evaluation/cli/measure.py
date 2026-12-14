"""Matched Linux CLI workloads. Run from the root after preparing the search corpus."""

import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

from evaluation.blood import published as search

BASE = Path("build/cli")
TOOLS = {
    **search.TOOLS,
    **{name: Path(".research/blood", name + "-files", name) for name in ("bjq", "bawk", "bdu")},
}
TOOLS.update(
    {name: Path(".research/cli/usr/bin", name) for name in ("gdu", "diskus", "dust", "dua", "mawk")}
)
ROUNDS = 7
SEED = 14521
TEXT = {
    "sum": "{s+=$3} END {print s}",
    "first": "{print $1}",
    "count": "{a[$1]++} END {for(k in a) print k,a[k]}",
    "regex": "$2 ~ /^5[0-9][0-9]$/",
    "status404": '$2=="404"',
}
JSON = {
    "name": ["-r", ".user.name"],
    "sorted": ["-S", "-r", ".user.name"],
    "project": ["-c", "select(.status >= 400) | {id: .user.id, path, ms}"],
    "compact": ["-c", "."],
    "entries": ["-c", "from_entries"],
}


def prepare():
    BASE.mkdir(parents=True, exist_ok=True)
    (BASE / "big").mkdir(exist_ok=True)
    if not (BASE / "tree").exists():
        shutil.copytree(search.WORK / "tree", BASE / "tree")
    if search.tree_digest(BASE / "tree") != search.CORPUS:
        raise ValueError("Expected the pinned rust-src corpus")
    for name in ("records", "usage", "lgrep", "lfind"):
        src = "utilities" if name.startswith("l") else "evaluation/cli"
        TOOLS[name] = BASE / name
        workers = ["--workers"] if name.startswith("l") else []
        subprocess.run(
            ["./kern", "build", f"{src}/{name}.kn", "--io", *workers, "--opt", "-o", BASE / name],
            check=True,
        )
    records_fixtures(BASE)
    compressed_fixtures(BASE)


def compressed_fixtures(directory):
    for i in range(40):
        text = "".join(f"fn test{j}()\n" if j % 67 == 0 else f"let v{j} = {i};\n" for j in range(20000))
        subprocess.run(["zstd", "-qf", "-o", directory / f"{i:02}.zst"], input=text.encode(), check=True)


def records_fixtures(directory):
    with (directory / "rows").open("w") as csv:
        for i in range(1000000):
            csv.write(f"{i % 997},{[200, 201, 404, 503, 302][i % 5]},{i % 401}\n")
    with (directory / "logs").open("w") as log:
        for i in range(235000):
            print(
                json.dumps(
                    {
                        "user": {"id": i, "name": f"member {i}"},
                        "status": [200, 404, 503][i % 3],
                        "path": f"/p/{i % 1234}",
                        "ms": i % 500,
                    }
                ),
                file=log,
            )
    (directory / "entries").write_text(json.dumps([{"key": f"k{i}", "value": i} for i in range(5000)]) + "\n")


def cases():
    for i, (key, expr) in enumerate(TEXT.items()):
        args = ["-F,", expr]
        yield (
            "text",
            key,
            "rows",
            {"Kern": ["/records", str(i)], "Blood": ["/bawk", *args], "C": ["/mawk", *args]},
        )
    for i, (key, args) in enumerate(JSON.items()):
        yield (
            "json",
            key,
            "entries" if key == "entries" else "logs",
            {"Kern": ["/records", str(5 + max(0, i - 1))], "Blood": ["/bjq", *args], "C": ["jq", *args]},
        )
    yield (
        "disk",
        "apparent",
        None,
        {
            "Kern": ["/usage", "tree"],
            "Blood": ["/bdu", "-a", "--json", "tree"],
            "C": ["du", "-sb", "tree"],
            "Go": ["/gdu", "-npcs", "-a", "--no-prefix", "tree"],
            "dust": ["/dust", "-s", "-d", "0", "-P", "-b", "-o", "b", "tree"],
            "diskus": ["/diskus", "-b", "tree"],
            "dua": ["/dua", "aggregate", "-A", "-f", "bytes", "tree"],
        },
    )
    for key, flags, pred in [
        ("default", [], ["-mindepth", "1", "!", "-path", "*/.*"]),
        ("unrestricted", ["-u"], ["-mindepth", "1"]),
        ("suffix", [r"[0-9]\.rs$"], ["-name", "*[0-9].rs", "!", "-path", "*/.*"]),
        ("empty", ["-t", "f", "-t", "e"], ["-type", "f", "-size", "0c", "!", "-path", "*/.*"]),
    ]:
        args = flags + ([] if key == "suffix" else [""]) + ["big"]
        yield (
            "find",
            key,
            None,
            {"Kern": ["/lfind", "-P", "big", *pred], "Blood": ["/bfd", *args], "Rust": ["/fd", *args]},
        )
    files = [f"{i:02}.zst" for i in range(40)]
    yield (
        "search",
        "compressed",
        None,
        {
            "Kern": ["bash", "-o", "pipefail", "-c", "zstd -dc *.zst | /lgrep -F 'fn '"],
            "Blood": ["/bgrep", "-z", "--no-filename", "-F", "fn ", *files],
            "Rust": ["/rg", "-z", "--no-filename", "-F", "fn ", *files],
        },
    )


def normalize(group, key, output, name, directories):
    if group == "disk":
        if name == "Blood":
            return str(json.loads(output)["total_bytes"]).encode()
        # dust includes directory inode lengths and dua excludes the root.
        size = int(output.splitlines()[-1].split()[0].rstrip(b"B"))
        if name in ("dust", "dua"):
            size -= directories if name == "dust" else directories - (BASE / "tree").stat().st_size
        return str(size).encode()
    if group == "find":
        return b"\n".join(sorted(s.rstrip(b"/").removeprefix(b"./") for s in output.splitlines()))
    if key in ("count", "compressed"):
        return b"\n".join(sorted(output.splitlines()))
    return output


def collect(rounds):
    prepare()
    launcher = BASE / "measure"
    subprocess.run(["cc", "-O2", "evaluation/distance/measure.c", "-o", launcher], check=True)
    box = [
        "bwrap",
        *search.SANDBOX,
        "--setenv",
        "HOME",
        "/",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--ro-bind",
        str(BASE),
        "/fixture",
        "--ro-bind",
        str(search.WORK / "big"),
        "/fixture/big",
        "--chdir",
        "/fixture",
    ]
    for name, path in TOOLS.items():
        box.extend(["--ro-bind", str(path), "/" + name])
    directories = (BASE / "tree").stat().st_size + sum(
        p.stat().st_size for p in (BASE / "tree").rglob("*") if p.is_dir()
    )
    rng = random.Random(SEED)
    report = {
        "directory_bytes": directories,
        "rounds": rounds,
        "seed": SEED,
        "tree": search.CORPUS[0],
        "cases": {},
        "files": {k: search.digest(BASE / k) for k in ("rows", "logs", "entries", "measure")},
        "source": {
            k: search.digest(Path(k))
            for k in (
                "evaluation/cli/usage.kn",
                "evaluation/cli/records.kn",
                "utilities/lfind.kn",
                "utilities/lgrep.kn",
            )
        },
        "system": {k: search.digest(Path("/usr/bin", k)) for k in ("du", "jq", "zstd")},
        "tools": {k: search.digest(p) for k, p in TOOLS.items()},
    }
    for group, key, file, commands in cases():
        print(group, key, flush=True)
        samples = {name: [] for name in commands}
        expected = None
        for block in range(-1, rounds):
            for name in rng.sample(list(commands), len(commands)):
                with open(BASE / file if file else os.devnull, "rb") as stream:
                    proc = subprocess.run(
                        [*box, "./measure", *commands[name]],
                        check=False,
                        stdin=stream,
                        capture_output=True,
                        timeout=60,
                    )
                if proc.returncode:
                    raise ValueError((key, name, proc.stderr[:300]))
                output = normalize(group, key, proc.stdout, name, directories)
                digest = hashlib.sha256(output).hexdigest()
                if not output or expected and expected != digest:
                    raise ValueError((key, name, len(output), output[:100], expected, digest))
                expected = digest
                if block >= 0:
                    ms, cpu, rss = proc.stderr.split()
                    samples[name].append({"ms": float(ms), "cpu": float(cpu), "rss": int(rss)})
        report["cases"][key] = {
            "group": group,
            "file": file,
            "commands": commands,
            "sha256": expected,
            "samples": samples,
        }
    path = BASE / "smoke.json" if rounds == 1 else Path("bench/cli.json")
    path.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    collect(1 if "--smoke" in sys.argv else ROUNDS)

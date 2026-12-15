"""Count candidate checks on three repeated patterns outside the timed builds."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from evaluation.cli import paired, triples


def instrument(source):
    edits = {
        "  var uGap;": "  var uGap;\n  var uAttempts;",
        "      if uExact(hit,limit)!=0": "      uAttempts=uAttempts+1;\n      if uExact(hit,limit)!=0",
        "    let result=search(first,files);":
            "    let result=search(first,files);\n    number(2,uAttempts);",
    }
    for old, new in edits.items():
        if source.count(old) != 1:
            raise ValueError("unexpected lgrep source")
        source = source.replace(old, new)
    return source


def probe(root, frozen):
    _, fixture = triples.inputs(root, source=False)
    totals = {}
    for name, path in (("Previous", "previous.kn"), ("SlopLang", "utilities/lgrep.kn")):
        source = frozen / path
        code, exe = root / (name + ".kn"), root / name
        code.write_text(instrument(source.read_text()))
        subprocess.run([frozen / "slop", "build", code, *triples.study.flags, "-o", exe], check=True)
        for key in ("period", "bracket", "wide"):
            command = triples.commands()[key]
            with (root / command["stdin"]).open("rb") as stream:
                result = subprocess.run([exe, *command[name][1:]], stdin=stream, capture_output=True, check=True)
            paired.verify(result.stdout, key, fixture[key])
            totals.setdefault(key, []).append(int(result.stderr))
    if totals != {"period": [4096, 57], "bracket": [57, 57], "wide": [4096, 50]}:
        raise ValueError(f"verification counts changed: {totals}")
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as work:
        print("Previous and current full verifications", probe(Path(work), args.frozen.resolve()))

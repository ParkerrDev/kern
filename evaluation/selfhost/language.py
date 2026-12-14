"""Mine literal notation on training programs. Measure held-out expansions and existing rewrites."""
import argparse
from collections import Counter
from pathlib import Path
import re

import tiktoken

from synthesis import data as kn, lab
from synthesis.encoding import Program

ROOT = lab.HERE.parent
NUMBER = r"\b[0-9]{4,}\b"
TRAINING = (Program(2, (12424, 32768)), Program(1, (13 << 12,)), Program(2, (8200,)))
TEST = (Program(1, (9 << 12,)), Program(2, (6 << 12 | 8,)), Program(3, (12 << 12 | 10,)))
SPECS = (
    "spec(x) = out==if -1000000<=x<=1000000 { -x } else { 0 }",
    "spec(x,y) = out==if -1000000<=x<=1000000 && -1000000<=y<=1000000 { min(x,y) } else { 0 }",
    """spec(x,y,z) = out==if -1000000<=x<=1000000 && -1000000<=y<=1000000 &&
    -1000000<=z<=1000000 { if x==0 { z } else { y } } else { 0 }""",
)


def measure(out):
    out.mkdir()
    kn.require(tiktoken.__version__ == "0.14.0", "expected tiktoken 0.14.0")
    encoders = [tiktoken.get_encoding(s) for s in ("o200k_base", "cl100k_base")]

    def counts(text):
        return tuple(len(e.encode_ordinary(text)) for e in encoders)

    counts_train = Counter(literal for p in TRAINING for literal in re.findall(NUMBER, p.source()))
    literal, hits = counts_train.most_common(1)[0]
    choices = [str(int(literal)//scale)+suffix for scale, suffix in
               ((1000, "k"), (1000000, "m"), (1000000000, "g")) if int(literal) % scale == 0]
    alias = min(choices, key=lambda w: (sum(counts(w)), len(w)))
    scale = {"k": 1000, "m": 1000000, "g": 1000000000}[alias[-1]]
    text = lab.fingerprint("experiment", Path(__file__).read_bytes())
    text += lab.fingerprint("compiler", lab.CROSS.read_bytes())
    text += kn.record("proposal", {"literal": literal, "hits": hits, "factor": scale})
    records = []
    for i, (p, requirement) in enumerate(zip(TEST, SPECS, strict=True)):
        source = p.source()
        short = re.sub(rf"\b{literal}\b", alias, source)
        expansion = re.sub(rf"\b{alias}\b", str(int(alias[:-1])*scale), short)
        kn.require(expansion == source, "ambiguous abbreviation")
        path = out/f"test{i}.kn"
        path.write_text(expansion)
        spec = out/f"test{i}.spec.kn"
        spec.write_text(requirement+"\n")
        pair = lab.compile_pair(path, out, "--spec", spec)
        (out/f"test{i}.proposal").write_text(short)
        records.append((i, *counts(source), *counts(short), *(p.stat().st_size for p in pair)))
    text += kn.table("notation", ["id", "o200", "cl100", "new_o200", "new_cl100", "x86", "arm"], records)
    records = []
    for i, name in enumerate(("between", "median", "clamp")):
        path = ROOT/"bench"/(name+".kn")
        folder = out/name
        kn.run(kn.KERN, "synth", "improve", path, "--spec", ROOT/"examples/specs"/path.name,
               "--goal", "tokens", "--tokenizer", ROOT/".venv/bin/python", "-o", folder)
        results = kn.load((folder/"run.kn").read_bytes())
        decision = kn.single(results, "decision")
        winner = next(r for r in results["scores"] if r["id"] == decision["winner"])
        records.append((i, *counts(path.read_text()), *counts((folder/"winner.kn").read_text()),
                        results["scores"][0]["x86"], winner["x86"],
                        results["scores"][0]["arm"], winner["arm"]))
    text += kn.table("rewrites", ["id", "o200", "cl100", "new_o200", "new_cl100",
                                  "x86", "new_x86", "arm", "new_arm"], records)
    (out/"results.kn").write_text(text)
    kn.run(kn.KERN, "check", out/"results.kn", "--no-solver")
    print(text, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    measure(parser.parse_args().output)

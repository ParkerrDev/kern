"""Count indexed patterns, candidate hits and budget fallbacks outside the timing runs."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from evaluation.cli import index_inputs, paired, wide
from tests.lgrep import unicode_search


def instrument(source, indexed):
    fields = ["probeHits", "probeExact"]
    edits = {
        "      # Reject masked punctuation": "      probeHits=probeHits+1;\n      # Reject masked punctuation",
        "  proc uExact(id,hit,limit) {": "  proc uExact(id,hit,limit) {\n    probeExact=probeExact+1;",
    }
    if indexed:
        fields += ["probeLinks", "probeFallback", "probeIndexed"]
        edits.update({
            "  proc uIndex() {": "  proc uIndex() {\n    probeIndexed=uIndexed;",
            "        if fuel==0 { return -1; }": "        probeLinks=probeLinks+1;\n        if fuel==0 { return -1; }",
            "        uEnqueue(limit,1);": "        probeFallback=probeFallback+1;\n        uEnqueue(limit,1);",
        })
    edits["  var uLive;"] = "  var uLive;\n" + "".join(f"  var {field};\n" for field in fields)
    at = "    let result=search(first,files);"
    edits[at] = at + "".join(f"\n    number(2,{field});byte(2,10);" for field in fields)
    for old, new in edits.items():
        if source.count(old) != 1:
            raise ValueError(f"unexpected lgrep source at {old!r}")
        source = source.replace(old, new)
    return source, fields


def controls(root, exe, fields, shared, *, inverse=False, variants=False):
    """Check that output tests actually visit the last key and the fallback path."""
    expected = {"39": 0, "40": 40, "41": 41, "96": 96, "inverted": 0,
                "resume": shared, "exhausted": shared, "final-load": shared, "short-cut": shared}
    fallbacks = {"resume": 1, "exhausted": 1}
    if inverse:
        expected["inverted"] = shared
        fallbacks["inverted"] = 1
    expected = {"index-" + k: v for k, v in expected.items()}
    fallbacks = {"index-" + k: v for k, v in fallbacks.items()}
    if variants:
        expected.update({f"spellings-{n}-{flag}": n if n >= 40 else 0
                         for n in (39, 40, 41) for flag in ("n", "vn")})
        expected.update({"last-bucket": 4096, "prefix-restart": 49})
        fallbacks["prefix-restart"] = 2
    for case in unicode_search(root):
        key = case.name.removeprefix("unicode-")
        if key not in expected and (not key.startswith("index-") or key == "index-workers"):
            continue
        result = subprocess.run([exe.resolve(), *case.arguments], cwd=root, input=case.stdin,
                                capture_output=True, timeout=10)
        counts = dict(zip(fields, map(int, result.stderr.split()), strict=True))
        indexed = expected.pop(key)
        if (result.returncode != case.status or result.stdout != case.stdout
                or counts["probeIndexed"] != indexed or counts["probeFallback"] != fallbacks.get(key, 0)
                or (counts["probeLinks"] > 0) != bool(indexed)):
            raise ValueError(f"unexpected path in {case.name} with {counts}")
    if expected:
        raise ValueError(f"missing index tests {sorted(expected)}")


def probe(root, frozen):
    _, fixture = index_inputs.inputs(root)
    totals = {}
    for name, path in (("Previous", "previous.kn"), ("SlopLang", "utilities/lgrep.kn")):
        original = (frozen / path).read_text()
        text, fields = instrument(original, "  proc uIndex() {" in original)
        source, exe = root / (name + ".kn"), root / name
        source.write_text(text)
        subprocess.run([frozen / "slop", "build", source, *wide.study.flags, "-o", exe], check=True)
        if name == "SlopLang":
            controls(root, exe, fields, 65 if "  proc uSpread(" in original else 64,
                     inverse="  proc uInverse(" in original, variants="  proc uVariants(" in original)
        for key, command in index_inputs.commands().items():
            with (root / command["stdin"]).open("rb") as stream:
                result = subprocess.run([exe, *command[name][1:]], stdin=stream, capture_output=True,
                                        check=True, timeout=60)
            paired.verify(result.stdout, key, fixture[key])
            totals.setdefault(key, {})[name] = dict(zip(fields, map(int, result.stderr.split()), strict=True))
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as work:
        print(json.dumps(probe(Path(work), args.frozen.resolve()), indent=2))

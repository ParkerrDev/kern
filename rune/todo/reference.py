"""Compare the recorded Todo cases with an unmodified upstream Rune build."""
import argparse
import json
import os
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORD = HERE / "reference.json"
REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"
ADD = (36, 175)
MORE = (36, 208)
REMOVE = (300, 58)
CASES = {
    "initial": [],
    "toggle": [(44, 98)],
    "all checked": [(44, 98), (44, 138)],
    "clear checked": [(44, 58)],
    "box corner": [(36, 50)],
    "outside box": [(35, 50)],
    "remove left": [(277, 56)],
    "remove edge": [(278, 56)],
    "remove below": [(300, 65)],
    "remove unchecked": [(300, 98)],
    "add right": [(85, 174)],
    "add outside": [(86, 174)],
    "curves left": [(257, 174)],
    "curves edge": [(258, 174)],
    "replace first": [REMOVE, (36, 135)],
    "empty": [REMOVE]*3,
    "refill": [REMOVE]*3 + [(40, 57), (40, 98), (44, 58)],
    "overflow": [ADD, MORE, MORE, MORE],
    "last visible": [ADD, MORE, (44, 171)],
    "remove last": [ADD, MORE, (300, 171)],
    "remove middle": [ADD, MORE, (300, 91), (44, 91)],
    "change timing": [(280, 175), ADD, MORE, (280, 208), (44, 171)],
}


def snapshot(binary, root, taps, timed):
    events = [{"type": "tap", "t": 0.1+i, "x": x+.5, "y": y+.5, "hold": .03}
              for i, (x, y) in enumerate(taps)]
    script, result = root / "taps.json", root / "tree.json"
    script.write_text(json.dumps(events))
    env = dict(os.environ)
    for name in ("WAYLAND_DISPLAY", "DISPLAY"):
        env.pop(name, None)
    subprocess.run([binary, "--scene", "timed" if timed else "default",
                    "--script", script, "--frames", str(60*len(taps)+30),
                    "--tree", result, "--settle"], env=env, check=True,
                   timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    tree = json.loads(result.read_bytes())
    elements = tree["elements"]
    by_key = {item["key"]: item for item in elements if "key" in item}
    rows = [item for item in elements if item.get("key", "").startswith("todo-")]
    checks = [item for item in elements if item.get("key") == "check"]
    marks = []
    for row, check in zip(rows, checks, strict=True):
        serial = int(row["key"][5:])+1
        marks.append(serial if check["fill"] == "#4392f7ff" else -serial)
    return [marks, int(by_key["curves"]["color"] == "#4392f7ff"),
            round(by_key["bar"]["rect"][2]*1000), round(by_key["add"]["rect"][1]),
            round(40 - rows[0]["rect"][1]) if rows else 0]


def cases():
    saved = json.loads(RECORD.read_bytes())
    if saved["revision"] != REVISION:
        raise ValueError("wrong Rune revision")
    for timed in (0, 1):
        for name, taps in CASES.items():
            marks, mode, width, footer, scroll = saved["timed" if timed else "default"][name]
            values = [*marks, mode, width, footer, scroll]
            if len(marks) > 12 or len(taps) > 12 or any(type(v) is not int or abs(v) > 312000 for v in values):
                raise ValueError(f"invalid Todo fixture for {name}")
            points = ", ".join(f"{{{x},{y}}}" for x, y in taps) or "{0,0}"
            ids = ", ".join(map(str, marks)) or "0"
            yield (f"{{{timed}, {len(taps)}, {{{points}}}, {len(marks)}, {{{ids}}}, "
                   f"{mode}, {width}, {footer}, {scroll}}},\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    if revision != REVISION or subprocess.check_output(["git", "status", "--porcelain"], cwd=source):
        parser.error("use the clean pinned upstream checkout")
    digest = sha256((source / "examples/todo/src/main.rs").read_bytes()).hexdigest()
    record = {"revision": revision, "source_sha256": digest}
    with tempfile.TemporaryDirectory() as tmp:
        for key in ("default", "timed"):
            record[key] = {name: snapshot(args.binary.resolve(), Path(tmp), taps, key == "timed")
                           for name, taps in CASES.items()}
    text = json.dumps(record, indent=2) + "\n"
    if args.record:
        RECORD.write_text(text)
    elif RECORD.read_text() != text:
        parser.error("Todo differs from the recorded behavior")
    print(f"Replayed {2*len(CASES)} upstream Todo scenarios at {revision}.")


if __name__ == "__main__":
    main()

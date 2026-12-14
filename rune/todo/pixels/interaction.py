"""Capture Rune's interactive paths and the effects of pointer capture during list motion."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from . import animation, capture, snapshots

RECORD = Path(__file__).with_name("interaction.json")
COLUMNS = (23, 24, 35, 36, 44, 51, 52, 85, 86, 257, 258, 277, 278, 300, 323, 324, 335, 336)
AGES = 41
# Down and up at the same point, either before or after the control passes it.
# Include the old position of a removed row, a clipped row and both footer controls.
TAPS = {
    "remove": [(44, 58, 1), (44, 71, 1), (44, 71, 8), (300, 112, 1),
               (300, 112, 8), (36, 149, 1), (280, 149, 1)],
    "middle": [(44, 58, 1), (44, 98, 1), (44, 112, 1), (300, 112, 8)],
    "last": [(44, 71, 1), (300, 58, 1), (300, 72, 1), (280, 149, 8)],
    "add": [(44, 39, 1), (44, 42, 1), (44, 77, 1), (44, 77, 8), (300, 157, 1),
            (36, 197, 1), (280, 196, 1), (280, 196, 8)],
}
# Move onto the same row, outside it or across a sibling. A repeated
# position after a move checks whether Rune tracks a stationary pointer.
DRAGS = {
    "remove": [(44, 71, 8, 45, 71), (44, 71, 8, 44, 58), (44, 71, 8, 44, 98),
               (44, 71, 1, 44, 58), (44, 71, 1, 44, 70)],
    "middle": [(300, 112, 8, 300, 98), (300, 112, 8, 300, 58)],
    "last": [(280, 149, 8, 280, 135), (280, 149, 8, 281, 149)],
    "add": [(44, 77, 8, 45, 77), (44, 77, 8, 44, 90), (44, 42, 1, 44, 39)],
}
DELAY = 6


def gestures(name):
    for x, y, hold in TAPS[name]:
        yield [(0, "down", x, y), (hold, "up", x, y)]
    for x, y, when, end_x, end_y in DRAGS[name]:
        yield [(0, "down", x, y), (when, "move", end_x, end_y), (9, "up", end_x, end_y)]


def paths(name, point):
    ids = list(range(3))
    if name == "add":
        ids.append(3)
    else:
        ids.remove((point[1]-58)//40)
    result = {"": -1, "#0/#2/add": 2*len(ids), "#0/#2/curves": 2*len(ids)+1}
    for i, serial in enumerate(ids):
        base = f"#0/list/todo-{serial}/"
        result[base+"check"] = 2*i
        result[base+"#2"] = 2*i+1
    return result


def columns(binary, scale, timed, name, point):
    cmd = [binary, *map(str, (scale, timed, *point, *COLUMNS))]
    output = subprocess.check_output(cmd, timeout=45, env=snapshots.environment(), text=True)
    lines = output.splitlines()
    if len(lines) != AGES*len(COLUMNS):
        raise ValueError("incomplete Rune picks")
    slots = paths(name, point)
    for line in lines:
        changes = []
        for change in line.split():
            y, path = change.split("=")
            changes.extend((int(y), slots[path]))
        yield tuple(changes)


def state(binary, folder, scale, timed, point, gesture):
    # Put both edges strictly between frame boundaries. The first release
    # belongs to frame 15 and the second press to frame 15 + DELAY.
    events = animation.taps(point, 0.15)
    for tick, action, x, y in gesture:
        events.append(dict(type=action, t=(15+DELAY+tick-0.25)/60, x=x+0.5, y=y+0.5))
    (folder / "events.json").write_text(json.dumps(events))
    tree = folder / "tree.json"
    tree.unlink(missing_ok=True)
    cmd = [binary, "--scene", "timed" if timed else "default", "--scale", str(scale),
           "--script", "events.json", "--frames", "90", "--tree", tree, "--settle"]
    subprocess.run(cmd, cwd=folder, env=snapshots.environment(), check=True,
                   capture_output=True, timeout=45)
    elements = json.loads(tree.read_bytes())["elements"]
    rows = [e for e in elements if e.get("key", "").startswith("todo-")]
    checks = [e for e in elements if e.get("key") == "check"]
    curves, = [e for e in elements if e.get("key") == "curves"]
    marks = [(int(row["key"][5:])+1)*(1 if check["fill"] == "#4392f7ff" else -1)
             for row, check in zip(rows, checks, strict=True)]
    return [int(curves["color"] == "#4392f7ff"), *marks]


def cases():
    for scale in (1, 2):
        for timed in (0, 1):
            for name, point in animation.EDITS.items():
                yield f"{scale}-{timed}-{name}", scale, timed, name, point


def collect(root, deps, target):
    digest = snapshots.source_id(root)
    source = (root / "examples/todo/src/main.rs").read_text()
    target.mkdir(parents=True, exist_ok=True)
    view = target / "view.rs"
    view.write_text(source[source.index("struct Todo "):source.index("fn main()")])
    probe = capture.build(root, deps, target, view=view)
    app = (deps.parent / "todo").resolve(strict=True)
    lines, frames, traces = {}, {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for key, scale, timed, name, point in cases():
            picks = columns(probe, scale, timed, name, point)
            line_ids = [lines.setdefault(line, len(lines)) for line in picks]
            sequence = []
            for i in range(0, len(line_ids), len(COLUMNS)):
                frame = tuple(line_ids[i:i+len(COLUMNS)])
                sequence.append(frames.setdefault(frame, len(frames)))
            outcomes = [state(app, Path(tmp), scale, timed, point, g) for g in gestures(name)]
            traces[key] = dict(point=point, frames=sequence, states=outcomes)
    return dict(revision=snapshots.REVISION, source_sha256=digest, columns=COLUMNS,
                delay=DELAY, taps=TAPS, drags=DRAGS, lines=list(lines), frames=list(frames), traces=traces)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("rune", "deps", "target"):
        cli.add_argument(key, type=lambda s: Path(s).resolve())
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    data = collect(args.rune, args.deps, args.target)
    fields = [f'  "{key}": {json.dumps(value)}' for key, value in data.items()
              if key not in ("lines", "frames", "traces")]
    for key in ("lines", "frames"):
        fields.append(f'  "{key}": [\n' + ",\n".join("    "+json.dumps(row)
                      for row in data[key]) + "\n  ]")
    fields.append('  "traces": {\n' + ",\n".join(f'    "{key}": {json.dumps(value)}'
                  for key, value in data["traces"].items()) + "\n  }")
    output = "{\n"+",\n".join(fields)+"\n}\n"
    if args.record:
        RECORD.write_text(output)
    elif RECORD.read_text() != output:
        raise ValueError("Rune interaction fixture differs")
    print(len(data["traces"])*AGES*len(COLUMNS)*240, "picks and",
          sum(len(v["states"]) for v in data["traces"].values()), "follow-up gestures")


if __name__ == "__main__":
    main()

"""Take final offscreen frames directly from the pinned upstream Todo application."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

from PIL import Image

from rune.todo.reference import CASES, RECORD, REVISION

SNAPSHOTS = Path(__file__).with_name("snapshots.json")


def script(taps):
    return [{"type": "tap", "t": 0.1+i, "x": x+0.5, "y": y+0.5, "hold": 0.03}
            for i, (x, y) in enumerate(taps)]


def digest(path, scale):
    with Image.open(path) as image:
        if image.size != (360*scale, 240*scale):
            raise ValueError(f"unexpected snapshot dimensions {image.size}")
        return sha256(image.convert("RGBA").tobytes()).hexdigest()


def scenarios():
    for scale in (1, 2):
        for mode in ("default", "timed"):
            for name, taps in CASES.items():
                yield f'{scale}-{mode}-{name.replace(" ", "-")}', scale, mode, taps


def source_id(source):
    revision = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True)
    dirty = subprocess.check_output(["git", "-C", source, "status", "--porcelain", "--",
                                     "crates", "examples/todo", "Cargo.toml", "Cargo.lock"])
    if revision.strip() != REVISION or dirty:
        raise ValueError("wrong or modified Rune application sources")
    code = sha256((source / "examples/todo/src/main.rs").read_bytes()).hexdigest()
    if code != json.loads(RECORD.read_bytes())["source_sha256"]:
        raise ValueError("expected the same sources as the state captures")
    return code


def collect(source, render):
    code = source_id(source)
    inputs = json.dumps(CASES, separators=(",", ":")).encode()
    frames = {case: render(case, scale, mode, taps) for case, scale, mode, taps in scenarios()}
    return dict(revision=REVISION, source_sha256=code, taps_sha256=sha256(inputs).hexdigest(),
                rgba_sha256=frames)


def environment():
    env = dict(os.environ, RAYON_NUM_THREADS="1", LP_NUM_THREADS="1")
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET"):
        env.pop(name, None)
    return env


def capture(binary, work, case, scale, mode, taps):
    directory = work / case
    directory.mkdir()
    (directory / "events.json").write_text(json.dumps(script(taps)))
    cmd = [binary, "--scene", mode, "--scale", str(scale), "--script", "events.json",
           "--frames", str(60*len(taps)+30), "--settle", "--snap", "gpu.png"]
    # Only the upstream program generates the reference. Do not replay any
    # Kern lists or use the optional CPU preview as the final app snapshot.
    result = subprocess.run(cmd, cwd=directory, env=environment(), timeout=45, capture_output=True)
    if result.returncode:
        raise ValueError(f"{case}: {result.stderr[-600:]!r}")
    return digest(directory / "gpu.png", scale)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("binary", type=Path)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        binary = args.binary.resolve(strict=True)
        record = collect(args.source, lambda *args: capture(binary, Path(tmp), *args))
    if args.record:
        SNAPSHOTS.write_text(json.dumps(record, indent=2)+"\n")
    elif record != json.loads(SNAPSHOTS.read_bytes()):
        expected = json.loads(SNAPSHOTS.read_bytes())["rgba_sha256"]
        delta = [k for k, v in record["rgba_sha256"].items() if expected.get(k) != v]
        raise ValueError(f"upstream identity or snapshots changed: {delta}")
    print(len(record["rgba_sha256"]), "upstream Todo snapshots at", REVISION)


if __name__ == "__main__":
    main()

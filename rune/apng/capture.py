"""Capture APNG frame digests from Rune's locked decoder and timeline scanner.

Run python3 -B -m rune.apng.capture --check from the repository root.
Use --image for a trusted image 0.25.10 Cargo build with PNG enabled.
"""

import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated.capture import REVISION, capture
from rune.animated.gif_capture import record
from rune.apng.fixtures import REFERENCE, containers, invalid, overlap

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def compile_decoder(image, dest):
    deps = image.parent
    info = deps / (image.stem.removeprefix("lib") + ".d")
    if "/image-0.25.10/src/lib.rs" not in info.read_text():
        raise ValueError("expected Cargo output for image 0.25.10")
    png = list(deps.glob("png-*.d"))
    if len(png) != 1 or "/png-0.18.1/src/lib.rs" not in png[0].read_text():
        raise ValueError("expected a single png 0.18.1 dependency")
    subprocess.run(
        [
            "rustc",
            "+1.99.1",
            "--edition=2024",
            "-Dwarnings",
            "-Ccodegen-units=1",
            "-Coverflow-checks=yes",
            "-L",
            f"dependency={deps}",
            "--extern",
            f"image={image}",
            HERE / "capture.rs",
            "-o",
            dest,
        ],
        check=True,
        timeout=60,
    )


def check_invalid(decoder):
    rejected = {}
    for name, data in invalid():
        run = subprocess.run(
            [decoder], check=False, input=data, capture_output=True, timeout=10
        )
        if (
            run.returncode != 1
            or len(run.stdout) not in (0, 8)
            or not run.stderr.startswith((b"Error: Decoding(", b"Error: IoError("))
        ):
            raise ValueError(f"expected a first-frame decode error for {name}")
        rejected[name] = sha256(data).hexdigest()
    return rejected


def regenerate(image, upstream):
    inputs = [*containers(), overlap()]
    timelines = capture(((data, 0, ()) for _, data in inputs), upstream)
    with TemporaryDirectory() as folder:
        decoder = Path(folder) / "apng"
        compile_decoder(image, decoder)
        images = []
        for (name, data), timeline in zip(inputs, timelines, strict=True):
            if timeline is None:
                raise ValueError(f"Rune could not scan {name}")
            images.append(
                dict(record(decoder, name, data, timeline[0]), ends=timeline[0])
            )
        rejected = check_invalid(decoder)
    return {
        "rune": REVISION,
        "image": "0.25.10",
        "png": "0.18.1",
        "images": images[:-1],
        "overlap": images[-1],
        "rejected": rejected,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--upstream", type=Path, default=ROOT / ".research/rune")
    parser.add_argument("--image", type=Path)
    args = parser.parse_args()
    if args.image is None:
        libs = list((ROOT / "build/upstream-todo/debug/deps").glob("libimage-*.rlib"))
        if len(libs) != 1:
            parser.error("provide the image dependency with --image")
        args.image = libs[0]
    report = json.dumps(regenerate(args.image, args.upstream), indent=2) + "\n"
    if args.check:
        if report != REFERENCE.read_text():
            raise SystemExit("APNG references differ")
    else:
        REFERENCE.write_text(report)

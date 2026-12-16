"""Replay the frame search, disposal and blending proofs, checking their assumptions."""

import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from call_registers import replay_model
from loop_registers import ROOT

STANDARD = "propext, Classical.choice, Quot.sound"


def reject_variants(work, model, changes):
    code = (ROOT / f"proofs/{model}.lean").read_text()
    for old, new in changes:
        if code.count(old) != 1:
            raise AssertionError(f"missing mutation site {old}")
        (work / "Wrong.lean").write_text(code.replace(old, new))
        result = subprocess.run(
            [shutil.which("lean"), "-j1", "Wrong.lean"],
            cwd=work,
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if (
            result.returncode != 1
            or "unsolved goals" not in result.stdout
            and "omega could not prove" not in result.stdout
        ):
            raise AssertionError((old, result.stdout, result.stderr))
    print(len(changes), f"faulty {model} models rejected")


def check_pass_tables():
    model = (ROOT / "proofs/Adam7.lean").read_text()
    source = (ROOT / "rune/apng/passes.kn").read_text()
    rows = []
    for name in ("x", "y", "dx", "dy"):
        values, = re.findall(rf"^list png_{name} +\{{([ 0-9]+)\}}$", source, re.MULTILINE)
        rows.append(tuple(map(int, values.split())))
    actual = list(zip(*rows, strict=True))
    body = model.split("def passes : List Pass :=", 1)[1].split("def span", 1)[0]
    tuples = re.findall(r"\((\d+), (\d+), (\d+), (\d+)\)", body)
    expected = [(0, 0, 1, 1), *(tuple(map(int, row)) for row in tuples)]
    if len(actual) != 8 or actual != expected:
        raise AssertionError("Kern scanline layout differs from the Lean model")
    print("matched ordinary and seven Adam7 pass layouts")


def reject_disposal(work):
    changes = (
        ("some (f.paint p.current)", "some clear"),
        ("⟨display f p.current, none⟩", "⟨display f p.current, p.saved⟩"),
        ("if f.covers then p.saved.getD p.current", "if f.covers then p.current"),
        ("i < min (x + w)", "i ≤ min (x + w)"),
    )
    reject_variants(work, "Apng", changes)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        work = Path(folder)
        replay_model(
            work,
            "Animated",
            {
                STANDARD: "midpoint partition selected unique",
                "propext, Quot.sound": "comparisons logarithmic inBounds",
            },
        )
        replay_model(
            work,
            "Apng",
            {
                STANDARD: "intersection",
                "propext": "step sequence selected",
            },
        )
        replay_model(
            work,
            "Webp",
            {
                STANDARD: "alpha equivalent blendSafe",
                "propext, Quot.sound": "round255 productBounds quantization",
                "": "weighted",
            },
        )
        replay_model(
            work,
            "Playback",
            {
                STANDARD: "ordered unique guard canvasStep",
                "propext, Quot.sound": "membership within halves scratch capacity page packet",
                "propext": "indexSpace",
                "": "separate",
            },
        )
        reject_variants(work, "Playback", [
            ("49 + 4 * (w * h) + 128", "49 + 4 * (w * h) + 129"),
            ("live : 4 * i < 4 * (w * h)", "live : 4 * i ≤ 4 * (w * h)"),
            ("stride ≤ cap - offset i stride", "stride < cap - offset i stride"),
            ("max 1 (w/2) ≤ 2^n", "max 1 (w/2) < 2^n"),
        ])
        replay_model(
            work,
            "Transport",
            {
                "propext": "digitExact resolveExact forward backward",
                "propext, Quot.sound": "inRange normalized productBound carry chargeExact maxGap frozen",
            },
        )
        reject_variants(work, "Transport", [
            ("≤ 4294967295", "≤ 4294967294"),
            ("remaining - min remaining dt", "remaining"),
        ])
        check_pass_tables()
        replay_model(
            work,
            "Adam7",
            {
                STANDARD: "loopBounds axis packedByte",
                "propext": "geometry",
                "propext, Quot.sound": "uniqueIndex coverage monoSpan sizeBound inflatedBound pitchBound",
            },
        )
        reject_variants(work, "Adam7", [
            ("a + i * s < n", "a + i * s ≤ n"),
            ("(cols * depth + 7) / 8", "(cols * depth + 6) / 8"),
        ])
        reject_disposal(work)
        reject_variants(work, "Webp", [("v + 127) / 255", "v + 126) / 255")])

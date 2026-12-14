"""Replay the frame search, disposal and blending proofs, checking their assumptions."""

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
        reject_disposal(work)
        reject_variants(work, "Webp", [("v + 127) / 255", "v + 126) / 255")])

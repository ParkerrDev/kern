"""Replay Rune's complete cache captures through the Wasm stream and JS reader."""

import json
import subprocess
import unittest
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.apng.fixtures import late_checksums
from rune.harness import ROOT
from rune.playback import cases
from rune.playback.build import compile_task
from rune.webp.cases import stills


class WebPlayback(unittest.TestCase):
    def test_stream(self):
        with TemporaryDirectory() as directory:
            work = Path(directory)
            compile_task(work / "cache.wasm", "wasm32")
            probes = [
                (name, b64encode(request).decode(), expected)
                for name, request, expected in cases.cases()
            ]
            images = [
                (b64encode(data).decode(), frame.w, frame.h)
                for _, data, frame in stills()
            ]
            late = [b64encode(data).decode() for data in late_checksums()]
            (work / "cases.json").write_text(json.dumps([probes, images, late]))
            subprocess.run(
                ["node", Path(__file__).with_suffix(".mjs"), work],
                cwd=ROOT, check=True, timeout=90,
            )


if __name__ == "__main__":
    unittest.main()

"""Check the decoder's destination weight against independent Kern laws."""

import re
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import ROOT, programs
from rune.webp.build import HERE

LAWS = HERE / "blend.laws.kn"


def weight():
    code = (
        (HERE / "canvas.kn")
        .read_text()
        .split("proc blend_webp(")[1]
        .split("proc compose_webp(")[0]
    )
    (expression,) = re.findall(r"let b = ([^;]+);", code)
    value = expression.replace("canvas[dst + 3]", "d")
    return f"""fn main(a,d) = if 0 <= a <= 255 && 0 <= d <= 255 {{
    {value}
}} else {{ -1 }}
"""


class Alpha(unittest.TestCase):
    def test_source_weight(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "weight.kn"
            source.write_text(weight())
            samples = [
                ((0, 255), 255),
                ((1, 255), 254),
                ((255, 255), 0),
                ((128, 1), 0),
                ((127, 1), 1),
                ((128, 128), 64),
            ]
            for program in programs(source, laws=LAWS, main=b""):
                program.check("alpha", samples)

    def test_wrong_weight(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "weight.kn"
            for old, new in [
                ("+ 127", "+ 126"),
                ("+ 127", "+ 128"),
                ("/ 255", "/ 256"),
                ("255 - a", "254 - a"),
            ]:
                with self.subTest(change=new):
                    original = weight()
                    self.assertEqual(original.count(old), 1)
                    source.write_text(original.replace(old, new))
                    result = subprocess.run(
                        [
                            ROOT / "kern-cross",
                            "check",
                            source,
                            "--strict",
                            "--laws",
                            LAWS,
                        ],
                        check=False,
                        capture_output=True,
                        timeout=10,
                    )
                    self.assertEqual(result.returncode, 1, result)
                    self.assertIn(b"E34 law is false", result.stderr)


if __name__ == "__main__":
    unittest.main()

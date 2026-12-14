"""Check the task's integer storage expressions against separate Kern laws."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs


def storage(source):
    # The checked task callers bound each side by the distance between
    # the minimum and maximum signed edges. The pool has 2^20 pixels.
    layer = source.split("proc blur_layer(", 1)[1]
    initial, capacity = re.findall(
        r"if ([^{};]+)\s*\{\s*return 1;\s*\}", layer.split("let src =", 1)[0]
    )
    ((src, tmp),) = re.findall(
        r"let src = ([^;]+);\s*let tmp = ([^;]+);",
        layer,
    )
    return f"""fn main(base,w,h,rw,rh,scratch) =
  if 0 <= base <= 1048576 && 0 <= w <= 16777216 && 0 <= h <= 16777216
     && 0 <= rw <= 16777216 && 0 <= rh <= 16777216 {{
    if {initial} || {capacity} {{ -1 }} else {{
      if scratch == 0 {{ {src} }} else {{ {tmp} }}
    }}
  }} else {{ -1 }}
"""


def test_blur_laws():
    body = (HERE / "blur.kn").read_text()
    laws = HERE / "blur.laws.kn"
    with TemporaryDirectory() as temp:
        path = Path(temp) / "storage.kn"
        path.write_text(storage(body))
        for program in programs(path, laws=laws, main=b""):
            program.check(
                "blur pool",
                [
                    ((0, 1024, 512, 1024, 512, 1), 8388608),
                    ((1, 1024, 512, 1024, 512, 1), -1),
                    ((0, 1024, 819, 512, 410, 1), 13418496),
                    ((1, 1024, 819, 512, 410, 1), -1),
                    ((0, 1024, 512, 1025, 1, 0), -1),
                    ((0, 1024, 512, 1, 0, 0), -1),
                    ((1048574, 1, 1, 1, 1, 0), 16777184),
                    ((1048574, 1, 1, 1, 1, 1), 16777200),
                    ((1048575, 1, 1, 1, 1, 0), -1),
                    ((0, 1, 0, 1, 0, 0), -1),
                    ((-1, 1, 1, 1, 1, 0), -1),
                    ((0, 2**63 - 1, 1, 1, 1, 0), -1),
                ],
            )
        for old, new in [
            ("base + w * h + rw * rh", "base + w * h"),
            ("base + w * h + rw * rh", "base + 2 * w * h"),
            ("rh > h", "rh > w"),
            ("16 * (base + w * h)", "16 * (base + w * h) - 1"),
        ]:
            path.write_text(storage(body.replace(old, new)))
            result = subprocess.run(
                [ROOT / "kern-cross", "check", path, "--strict", "--laws", laws],
                capture_output=True,
                check=False,
                timeout=15,
            )
            if result.returncode != 1 or b"E34 law is false" not in result.stderr:
                raise AssertionError((old, result.returncode, result.stderr))
    print("Blur storage laws passed on both targets. Four invalid plans rejected.")


if __name__ == "__main__":
    test_blur_laws()

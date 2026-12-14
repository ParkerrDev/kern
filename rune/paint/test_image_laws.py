"""Check the image slot guard and all four byte offsets under the wrap contract."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs


def addressing(source):
    # The header holds unsigned dimensions and the task rejects non-integral
    # slot fields. A validated slot and its endpoints are exact in binary32.
    reader = (HERE / "instances.kn").read_text().split("proc read_images()", 1)[1]
    (guard,) = re.findall(r"if (image_w [^{};]+) \{", reader.split("let size =", 1)[0])
    (slot,) = re.findall(r"if (field\(20\) [^{};]+) \{", source)
    (taps,) = re.findall(r"(let origin = [^{}]+)\s+let a = image_channel", source)
    slot = slot.replace("f32(", "(")
    for index, name in enumerate(("u", "v", "w", "h"), 20):
        slot = slot.replace(f"field({index})", name)
        taps = taps.replace(f"i64(field({index}))", name)
    for axis, size in (("x", "w"), ("y", "h")):
        taps = taps.replace(f"image_wrap({axis}, {size}, mode)", axis + "0")
        taps = taps.replace(f"image_wrap({axis} + 1, {size}, mode)", axis + "1")
    return f"""fn main(image_w,image_h,u,v,w,h,x0,x1,y0,y1,tap) =
  if {guard} || !(0 <= tap <= 4) ||
     !(-1000000 <= u <= 1000000 && -1000000 <= v <= 1000000 &&
       -1000000 <= w <= 1000000 && -1000000 <= h <= 1000000) {{
    -1
  }} else {{
    let outside = !(0 <= x0 < w && 0 <= x1 < w && 0 <= y0 < h && 0 <= y1 < h);
    if {slot} || (tap != 4 && outside) {{ -1 }} else {{
      if tap == 4 {{ 0 }} else {{
      {taps.strip()}
      if tap < 2 {{ if tap == 0 {{ p }} else {{ q }} }} else {{ if tap == 2 {{ s }} else {{ t }} }}
      }}
    }}
  }}
"""


def test_image_laws():
    source = (HERE / "image.kn").read_text()
    rules = HERE / "image.laws.kn"
    with TemporaryDirectory() as temp:
        path = Path(temp) / "address.kn"
        path.write_text(addressing(source))
        tile = (13, 7, 2, 1, 4, 3, 3, 0, 2, 0)
        cases = [((*tile, i), offset) for i, offset in enumerate((176, 164, 72, 60))]
        cases.extend(
            [
                ((2048, 2048, 2047, 2047, 1, 1, 0, 0, 0, 0, 3), 16777212),
                ((2048, 2048, 2047, 2047, 2, 1, 0, 0, 0, 0, 0), -1),
                ((2, 1, 0, 0, 0, 1, 0, 0, 0, 0, 4), -1),
                ((2049, 2048, 0, 0, 1, 1, 0, 0, 0, 0, 0), -1),
                ((2, 2, -1, 1, 1, 1, 0, 0, 0, 0, 0), -1),
            ]
        )
        for program in programs(path, laws=rules, main=b""):
            program.check("wrapped image", cases)
        for old, new in [
            ("field(22) < f32(1)", "field(22) < f32(0)"),
            ("field(22) > f32(image_w)", "field(22) > f32(image_w) + 1"),
            ("field(21)) * image_w", "field(21)) * image_h"),
            ("(top + right) * 4", "(top + left) * 4"),
            ("(bottom + right) * 4", "(bottom + right) * 3"),
        ]:
            path.write_text(addressing(source.replace(old, new)))
            result = subprocess.run(
                [ROOT / "kern-cross", "check", path, "--strict", "--laws", rules],
                capture_output=True,
                check=False,
                timeout=15,
            )
            if result.returncode != 1 or b"E34 law is false" not in result.stderr:
                raise AssertionError((old, result.returncode, result.stderr))
    print(
        "Image slot and tap laws passed on both targets. Five faulty samplers rejected."
    )


if __name__ == "__main__":
    test_image_laws()

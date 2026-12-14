"""Check page admission and wrapped tap addresses in both generated Paint tasks."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs
from rune.paint.build import renderer
from rune.paint.pages import profile


def extract(source):
    (budget,) = re.findall(r"buf images\[(\d+)\];", source)
    (count,) = re.findall(r"words page_start\[(\d+)\];", source)
    (side,) = re.findall(r"proc page_side\(\) \{ return (\d+);", source)
    reader = source.split("proc read_pages()", 1)[1].split("proc main()", 1)[0]
    (pages,) = re.findall(r"if (page_count [^{]+) \{ return 1;", reader)
    (dims,) = re.findall(r"if (w [^{]+) \{ return 1;", reader)
    (end,) = re.findall(r"let end = ([^;]+);", reader)
    (space,) = re.findall(r"if (end [^{]+) \{ return 1;", reader)
    (base,) = re.findall(r"page_start\[i\] = ([^;]+);", reader)
    (index,) = re.findall(r"let v = field\(16\);\s+if ([^{]+) \{ return 1;", source)
    # On the integer projection, a finite page selector equals its floor.
    index = index.replace("floor32(v)", "v").replace("f32(", "(")
    (slot,) = re.findall(r"if (field\(20\) [^{};]+) \{", source)
    (taps,) = re.findall(r"(let origin = [^{}]+)\s+let a = image_channel", source)
    slot = slot.replace("f32(", "(")
    for field, name in enumerate(("sx", "sy", "w", "h"), 20):
        slot = slot.replace(f"field({field})", name)
        taps = taps.replace(f"i64(field({field}))", name)
    for axis, size in (("x", "w"), ("y", "h")):
        taps = taps.replace(f"image_wrap({axis}, {size}, mode)", axis + "0")
        taps = taps.replace(f"image_wrap({axis} + 1, {size}, mode)", axis + "1")

    # Prior pages contribute an integral number of RGBA texels. Packet
    # coordinates have passed Paint's finite and bounded field checks.
    # Tap 4 probes admission without assuming a valid wrap domain. Tap 5
    # returns the byte after the page, before any slot has been read.
    return f"""fn read_page(before,w,h,field) =
  if !(0 <= before <= {budget} / 4) || {dims.replace("page_side()", side)} {{ -1 }}
  else {{
    let used = before * 4;
    let end = {end};
    if {space.replace("len(images)", budget)} {{ -1 }} else {{ if field == 0 {{ {base} }} else {{ end }} }}
  }}

fn main(page_count,v,before,image_w,image_h,sx,sy,w,h,x0,x1,y0,y1,tap) =
  if tap == 5 {{ read_page(before,image_w,image_h,1) }} else {{
    let page_base = read_page(before,image_w,image_h,0);
    if {pages.replace("len(page_start)", count)} || {index} || page_base < 0 ||
       !(-1000000 <= sx <= 1000000 && -1000000 <= sy <= 1000000 &&
         -1000000 <= w <= 1000000 && -1000000 <= h <= 1000000) {{
      -1
    }} else {{
      let outside = !(0 <= x0 < w && 0 <= x1 < w && 0 <= y0 < h && 0 <= y1 < h);
      if {slot} || (tap != 4 && outside) {{ -1 }} else {{
        if tap == 4 {{ page_base }} else {{
          {taps.strip()}
          if tap < 2 {{ if tap == 0 {{ p }} else {{ q }} }}
          else {{ if tap == 2 {{ s }} else {{ t }} }}
        }}
      }}
    }}
  }}
"""


def rules(limits):
    return f"""law payload(b,aw,ah) = {{
  let end = main(1,0,b,aw,ah,0,0,1,1,0,0,0,0,5);
  let used = b * 4;
  let size = aw * ah * 4;
  if 0 <= b && 1 <= aw <= {limits.side} && 1 <= ah <= {limits.side}
     && used + size <= {limits.budget} {{
    end == used + size && used < end <= {limits.budget}
  }} else {{ end == -1 }}
}}

law admission(n,i,b,aw,ah,u,v,w,h) = {{
  let start = main(n,i,b,aw,ah,u,v,w,h,0,0,0,0,4);
  let fits = 1 <= n <= {limits.count} && 0 <= i < n &&
             1 <= aw <= {limits.side} && 1 <= ah <= {limits.side} &&
             0 <= b && 4*(b + aw*ah) <= {limits.budget} &&
             0 <= u && 0 <= v && 1 <= w && 1 <= h && u+w <= aw && v+h <= ah;
  if fits {{ start == b }} else {{ start == -1 }}
}}

law taps(n,i,b,aw,ah,u,v,w,h,x0,x1,y0,y1,tap) req 0 <= tap < 4 = {{
  let pos = main(n,i,b,aw,ah,u,v,w,h,x0,x1,y0,y1,tap);
  let x = u + (if tap == 0 || tap == 2 {{ x0 }} else {{ x1 }});
  let y = v + (if tap < 2 {{ y0 }} else {{ y1 }});
  let inside = 0 <= x0 < w && 0 <= x1 < w && 0 <= y0 < h && 0 <= y1 < h;
  if main(n,i,b,aw,ah,u,v,w,h,0,0,0,0,4) == -1 || !inside {{ pos == -1 }}
  else {{
    pos == 4*(b + y*aw + x) && u <= x < u+w && v <= y < v+h &&
    4*b <= pos && pos+3 < 4*(b + aw*ah) <= {limits.budget}
  }}
}}
"""


def cases(limits):
    tile = (3, 1, 11, 13, 7, 2, 1, 4, 3, 3, 0, 2, 0)
    for i, offset in enumerate((176, 164, 72, 60)):
        yield (*tile, i), 44 + offset
    n, s = limits.count, limits.side
    base = limits.budget // 4 - s * s
    last = (s, s, s - 1, s - 1, 1, 1, 0, 0, 0, 0, 3)
    yield (n, n - 1, base, *last), limits.budget - 4
    yield (n, n - 1, base, *last[:-1], 4), base
    yield (n, n - 1, base, *last[:-1], 5), limits.budget
    yield (n, n - 1, base + 1, *last), -1
    yield (n, n, base, *last), -1
    yield (n + 1, n, base, *last), -1
    yield (n, -1, base, *last), -1
    yield (1, 0, 0, s + 1, *last[1:]), -1
    yield (1, 0, 0, 2, 2, 0, 0, 1, 1, 1, 0, 0, 0, 0), -1


MUTATIONS = (
    ("page_count > len(page_start)", "page_count >= len(page_start)"),
    ("v >= f32(page_count)", "v > f32(page_count)"),
    ("w > page_side()", "w >= page_side()"),
    ("end > len(images)", "end >= len(images)"),
    ("used + 4 * w * h", "used + 3 * w * h"),
    ("used + 4 * w * h", "used + 4 * w * h - 1"),
    ("page_start[i] = used / 4", "page_start[i] = used / 2"),
    ("page_base + i64(field(21))", "i64(field(21))"),
    ("field(21)) * image_w", "field(21)) * image_h"),
    ("field(22) > f32(image_w)", "field(22) > f32(image_w) + 1"),
    ("(top + left) * 4", "(top + right) * 4"),
    ("(bottom + right) * 4", "(bottom + left) * 4"),
)


def test_page_laws():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "pages.kn"
        laws = path.with_suffix(".laws.kn")
        for compact in (False, True):
            limits = profile(compact)
            source = renderer(compact=compact, pages=True)[0]
            laws.write_text(rules(limits))
            path.write_text(extract(source))
            for program in programs(path, laws=laws, main=b""):
                program.check("paged image", cases(limits))
            for old, new in MUTATIONS:
                if source.count(old) != 1:
                    raise AssertionError(f"expected one match for {old}")
                path.write_text(extract(source.replace(old, new)))
                result = subprocess.run(
                    [ROOT / "kern-cross", "check", path, "--strict", "--laws", laws],
                    capture_output=True,
                    check=False,
                    timeout=15,
                )
                if result.returncode != 1 or b"E34 law is false" not in result.stderr:
                    raise AssertionError((old, result.returncode, result.stderr))
    print(
        "Page admission and tap laws passed on both targets and profiles. "
        f"Rejected {2 * len(MUTATIONS)} faulty variants."
    )


if __name__ == "__main__":
    test_page_laws()

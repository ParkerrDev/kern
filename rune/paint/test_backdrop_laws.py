"""Prove the integer parts of the backdrop sampler with strict Kern laws."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs


def expression(source, name):
    (value,) = re.findall(rf"{re.escape(name)}\s*=\s*([^;]+);", source)
    return value


def slots(source):
    (guard,) = re.findall(r"if (extent [^{]+) \{", source)
    slot = expression(source, "let slot")
    first = expression(source, "var j")
    (inside,) = re.findall(r"while (j [^{]+) \{", source)
    (address,) = re.findall(r"if back_axis\(([^,]+), src,", source)
    # A level index below its halved size is also below the base extent.
    return f"""fn main(extent,axis,i,up,j) =
  if {guard} || !(0 <= axis <= 1 && 0 <= i < extent && 0 <= up <= 1) {{
    -1
  }} else {{
    let slot = {slot};
    if j >= {first} && {inside} {{ {address} }} else {{ -1 }}
  }}
"""


def slot_rules():
    storage = (HERE / "backdrop_storage.kn").read_text()
    capacities = []
    for name in ("first", "last", "weight"):
        (limit,) = re.findall(rf"words back_{name}[^[]*\[(\d+)\]", storage)
        capacities.append(int(limit))
    return f"""law valid(n,a,i,u,j) =
  (main(n,a,i,u,j) >= 0) ==
  (64 <= n <= 2048 && 0 <= a <= 1 && 0 <= i < n &&
   ((u == 0 && 0 <= j <= 4) || (u == 1 && 1 <= j <= 3)))

law offset(n,a,i,u,j) req main(n,a,i,u,j) >= 0 =
  main(n,a,i,u,j) == 10240*a + 5*i + j && main(n,a,i,u,j) < {min(capacities)}
"""


def neighbors(source):
    stride = expression(source, "let stride")
    left = expression(source, "back_first[slot]")
    right = expression(source, "back_last[slot]")
    # The floor conversion and the derivation of dimensions are outside this proof.
    return f"""fn main(axis,width,size,i,tap) =
  if 0 <= axis <= 1 && 1 <= width <= 4096 && 1 <= size <= 4096 &&
     i < 9223372036854775807 && 0 <= tap <= 1 {{
    let stride = {stride};
    if tap == 0 {{ {left} }} else {{ {right} }}
  }} else {{ -1 }}
""".replace("imin(", "min(").replace("imax(", "max(")


NEIGHBOR_RULES = """law clamped(a,w,n,i,t)
  req 0 <= a <= 1 && 1 <= w <= 4096 && 1 <= n <= 4096 &&
      i < 9223372036854775807 && 0 <= t <= 1 = {
    let scale = if a == 0 { 1 } else { w };
    let x = if i+t < 0 { 0 } else { if i+t >= n { n-1 } else { i+t } };
    main(a,w,n,i,t) == x*scale && 0 <= main(a,w,n,i,t) < n*scale
  }
"""


def apron(source):
    start = expression(source, "let start")
    end = expression(source, "let end")
    start = start.replace("i64(floor32((back_low[axis] - origin) / pitch))", "lo")
    end = end.replace("i64(floor32((origin - back_high[axis]) / pitch))", "neg_hi")
    return f"""fn main(size,lo,neg_hi,right) =
  if 0 <= lo < size <= 2048 && -size <= neg_hi <= 0 {{
    if right == 0 {{ {start} }} else {{ {end} }}
  }} else {{ -1 }}
""".replace("imin(", "min(").replace("imax(", "max(")


APRON_RULES = """law window(n,l,h) req 0 <= l < h <= n <= 2048 =
  main(n,l,-h,0) == (if l < 2 { 0 } else { l-2 }) &&
  main(n,l,-h,1) == (if h+2 > n { n } else { h+2 })

law covers(n,l,h,i,t)
  req 0 <= l < h <= n <= 2048 && l-1 <= i <= h && 0 <= t <= 1 =
    main(n,l,-h,0) <= clamp(i+t,0,n-1) < main(n,l,-h,1)
"""


def verify(extract, rules, cases, mutants):
    source = (HERE / "backdrop_plan.kn").read_text()
    with TemporaryDirectory() as temp:
        path = Path(temp) / "sampler.kn"
        laws = Path(temp) / "sampler.laws.kn"
        path.write_text(extract(source))
        laws.write_text(rules)
        for program in programs(path, laws=laws, main=b""):
            program.check(extract.__name__, cases)
        for old, new in mutants:
            path.write_text(extract(source.replace(old, new)))
            result = subprocess.run(
                [ROOT / "kern-cross", "check", path, "--strict", "--laws", laws],
                capture_output=True,
                check=False,
                timeout=15,
            )
            if result.returncode != 1 or b"E34 law is false" not in result.stderr:
                raise AssertionError((old, result.returncode, result.stderr))


def test_backdrop_laws():
    verify(
        slots,
        slot_rules(),
        [
            ((64, 0, 0, 0, 0), 0),
            ((2048, 1, 2047, 0, 4), 20479),
            ((2048, 1, 2047, 1, 3), 20478),
            ((2048, 1, 2047, 1, 4), -1),
            ((2049, 0, 0, 0, 0), -1),
            ((63, 0, 0, 0, 0), -1),
        ],
        [
            ("extent > 2048", "extent > 2049"),
            ("axis * 2048", "axis * 2047"),
            ("j < 5 - up", "j < 5"),
            ("slot + j", "slot + up"),
        ],
    )
    verify(
        neighbors,
        NEIGHBOR_RULES,
        [
            ((0, 22, 22, -1, 0), 0),
            ((1, 33, 1, 0, 1), 0),
            ((0, 7, 7, 2, 1), 3),
            ((1, 11, 7, 2, 1), 33),
            ((1, 4096, 4096, 4095, 1), 16773120),
            ((0, 4096, 4096, -(2**63), 0), 0),
            ((1, 4096, 4096, 2**63 - 2, 1), 16773120),
        ],
        [
            ("width - 1", "width"),
            ("imin(size - 1,", "imin(size,"),
            ("imax(0, i + 1)", "imax(0, i)"),
        ],
    )
    verify(
        apron,
        APRON_RULES,
        [
            ((1, 0, -1, 0), 0),
            ((1, 0, -1, 1), 1),
            ((2048, 121, -2000, 0), 119),
            ((2048, 121, -2000, 1), 2002),
            ((2048, 2047, -2048, 1), 2048),
        ],
        [
            ("pitch)) - 2", "pitch)) + 2"),
            ("imin(size, 2 -", "imin(size, 1 -"),
        ],
    )
    print("Backdrop sampler laws passed on both targets. Nine mutations rejected.")


if __name__ == "__main__":
    test_backdrop_laws()

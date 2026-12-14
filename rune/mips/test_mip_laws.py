"""Prove integer admission, reduction and rounding expressions from the mip task."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs


def dimensions(source):
    (guard,) = re.findall(r"if (w [^{]+) \{\s+return 1;", source)
    (even,) = re.findall(r"if ([^{]+) \{\s+return box\(", source)
    (size,) = re.findall(r"let size = ([^;]+);", source)
    ((base, leaf, reduced),) = re.findall(
        r"proc half\(n\) \{\s+if ([^{]+) \{ return ([^;]+); \}\s+return ([^;]+);",
        source,
    )
    # Unsigned packet fields have already been loaded. max_side is constant per build.
    return f"""fn half(n) = if {base} {{ {leaf} }} else {{ {reduced} }}
fn main(w,h,mode,limit,field) =
  if !(0 <= w <= 4294967295 && 0 <= h <= 4294967295 &&
       0 <= mode <= 4294967295 && (limit == 8192 || limit == 1024)) {{
    -1
  }} else {{
    if {guard.replace("max_side()", "limit")} {{ -1 }} else {{
      if field == 0 {{ {size} }} else {{
        if field == 1 {{ half(w) }} else {{ if {even} {{ 1 }} else {{ 0 }} }}
      }}
    }}
  }}
"""


DIMENSIONS = """law valid(w,h,m,t) req t == 1024 || t == 8192 =
    (main(w,h,m,t,0) >= 0) == (1 <= w <= t && 1 <= h <= t && 0 <= m <= 2)

law space(w,h,m,t) req main(w,h,m,t,0) >= 0 =
    main(w,h,m,t,0) == w*h*4 && main(w,h,m,t,0) <= 4*t*t

law shrink(w) req 1 <= w <= 8192 = {
    let n = main(w,1,0,8192,1);
    1 <= n <= w && (if w == 1 { n == 1 } else { 2*n <= w < 2*n+2 && n < w })
}

law tiles(w,h) req 1 <= w <= 8192 && 1 <= h <= 8192 =
    (main(w,h,0,8192,2) == 1) == (2*half(w) == w && 2*half(h) == h)
"""


def premul(source):
    ((condition, left, right),) = re.findall(
        r"proc smaller\(a, b\) \{\s+if ([^{]+) \{ return ([^;]+); \}\s+return ([^;]+);",
        source,
    )
    (value,) = re.findall(r"let v = (\(mip_linear16[^;]+);", source)
    (cap,) = re.findall(r"let v = (smaller\([^;]+);", source)
    return f"""fn smaller(a,b) = if {condition} {{ {left} }} else {{ {right} }}
fn main(linear,alpha,field) =
  if 0 <= linear <= 65535 && 0 <= alpha <= 255 {{
    let a = alpha;
    if field == 0 {{ {value.replace("mip_linear16[pixels[k]]", "linear")} }}
    else {{ {cap} }}
  }} else {{ -1 }}
"""


PREMUL = """law nearest(x,a) req 0 <= x <= 65535 && 0 <= a <= 255 = {
    let y = main(x,a,0);
    let err = y * 255 - x*a;
    -127 <= err <= 127 && 0 <= y <= 257*a
}

law clip(x,a) req 0 <= x <= 65535 && 0 <= a <= 255 = {
    let y = main(x,a,1);
    0 <= y <= x && y <= a*257 && (y == x || y == a*257)
}
"""


def box(source):
    (total,) = re.findall(r"let total = ([^;]+);", source)
    (alpha,) = re.findall(r"let alpha = ([^;]+);", source.split("proc add_texel(")[0])
    ((avg, first, weighted),) = re.findall(
        r"var avg = ([^;]+);\s+if ([^{]+) \{\s+avg = ([^;]+);", source
    )
    return f"""fn main(l,r,u,v,a,b,c,d,src,field) =
  if 0 <= l <= 65535 && 0 <= r <= 65535 && 0 <= u <= 65535 && 0 <= v <= 65535 &&
     0 <= a <= 255 && 0 <= b <= 255 && 0 <= c <= 255 && 0 <= d <= 255 {{
    let total = {total};
    let alpha = {alpha};
    if field == 0 {{ alpha }} else {{
      if {first} {{ {weighted} }} else {{ {avg} }}
    }}
  }} else {{ -1 }}
"""


BOX = """law alpha(a,b,c,d) req 0 <= a <= 255 && 0 <= b <= 255 && 0 <= c <= 255 && 0 <= d <= 255 = {
    let y = main(0,0,0,0,a,b,c,d,0,0);
    let err = y*4 - (a+b+c+d);
    0 <= y <= 255 && -2 < err <= 2
}

law color(l,r,u,v,a,b,c,d,src)
    req 0 <= l <= 65535 && 0 <= r <= 65535 && 0 <= u <= 65535 && 0 <= v <= 65535 &&
        0 <= a <= 255 && 0 <= b <= 255 && 0 <= c <= 255 && 0 <= d <= 255 = {
    let y = main(l,r,u,v,a,b,c,d,src,1);
    let energy = if src == 0 { l*a + r*b + u*c + v*d } else { 255*(l+r+u+v) };
    let err = y*1020 - energy;
    0 <= y <= 65535 && -510 < err <= 510
}
"""


def verify(files, extract, rules, cases, mutants):
    source = "\n".join((HERE / f"{name}.kn").read_text() for name in files)
    with TemporaryDirectory() as temp:
        path = Path(temp) / "mip.kn"
        laws = path.with_suffix(".laws.kn")
        laws.write_text(rules)
        path.write_text(extract(source))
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


def test_mip_laws():
    verify(
        ("size", "stream", "halve"),
        dimensions,
        DIMENSIONS,
        [
            ((8192, 8192, 2, 8192, 0), 268435456),
            ((1024, 1024, 0, 1024, 0), 4194304),
            ((0, 1, 0, 1024, 0), -1),
            ((1025, 1, 1, 1024, 0), -1),
            ((1, 4294967295, 1, 8192, 0), -1),
            ((1, 1, 3, 8192, 0), -1),
            ((1, 1, 0, 8192, 1), 1),
            ((3, 1, 1, 8192, 1), 1),
            ((8191, 2, 1, 8192, 1), 4095),
            ((2, 8192, 0, 8192, 2), 1),
            ((1, 2, 0, 8192, 2), 0),
            ((2, 3, 0, 8192, 2), 0),
        ],
        [
            ("w > max_side()", "w >= max_side()"),
            ("w < 1", "w < 0"),
            ("mode > 2", "mode > 3"),
            ("4 * w * h", "3 * w * h"),
            ("n / 2", "n / 3"),
            ("w % 2 == 0 && h", "w % 2 == 0 || h"),
        ],
    )
    verify(
        ("size", "transfer"),
        premul,
        PREMUL,
        [
            ((127, 1, 0), 0),
            ((128, 1, 0), 1),
            ((65535, 255, 0), 65535),
            ((65535, 0, 0), 0),
            ((65535, 1, 1), 257),
            ((256, 1, 1), 256),
        ],
        [
            ("+ 127) / 255", "+ 128) / 255"),
            ("alpha * 257", "alpha * 256"),
            ("if a < b", "if a > b"),
        ],
    )
    verify(
        ("halve",),
        box,
        BOX,
        [
            ((0, 0, 0, 0, 1, 0, 0, 0, 0, 0), 0),
            ((0, 0, 0, 0, 2, 0, 0, 0, 0, 0), 1),
            ((2, 0, 0, 0, 255, 255, 255, 255, 0, 1), 1),
            ((65535, 0, 0, 0, 2, 0, 0, 0, 0, 1), 129),
            ((65535, 0, 0, 0, 2, 0, 0, 0, 4, 1), 16384),
            ((65535, 65535, 65535, 65535, 255, 255, 255, 255, 0, 1), 65535),
        ],
        [
            ("total + 2", "total + 1"),
            ("+ v + 2", "+ v + 1"),
            ("+ 510", "+ 509"),
            ("l * a", "l * b"),
            ("src == 0", "src != 0"),
        ],
    )
    print("Mip laws passed on both targets. Fourteen mutations rejected.")


if __name__ == "__main__":
    test_mip_laws()

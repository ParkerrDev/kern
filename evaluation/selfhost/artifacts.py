"""Materialize the selected data layout and geometry and check their independent contracts."""
import argparse
from pathlib import Path
import struct

from synthesis import data as kn, lab

EXAMPLES = lab.HERE.parent/"examples/synthesis/design"


def selected(out, name):
    report = kn.load(kn.run(kn.KERN, "synth", "design", EXAMPLES/(name+".kn"), "-o", out/name))
    row = kn.single(report, "design")
    kn.require(row["exhaustive"] == 1 and row["winner"] >= 0, "missing finite optimum")
    return report["trials"][row["winner"]]


def packing(out):
    plan = selected(out, "packing")
    readings = kn.samples((EXAMPLES/"packing.kn").read_bytes().split(b"query ")[0])
    values = [x for x, in readings]
    base, bits = min(values), plan["id"]+1
    packed = sum((x-base) << (bits*i) for i, x in enumerate(values))
    payload = struct.pack("<q", base)+packed.to_bytes((bits*len(values)+7)//8, "little")
    (out/"packed.bin").write_bytes(payload)
    kn.require(len(payload)*8 == plan["cost"], "payload size mismatch")
    stored = (out/"packed.bin").read_bytes()
    base, = struct.unpack("<q", stored[:8])
    packed = int.from_bytes(stored[8:], "little")
    divisors = kn.vector("stride", [1 << (i*bits) for i in range(len(values))])
    program = out/"unpack.kn"
    program.write_text(divisors+f"""fn main(i) = if 0<=i<len(stride) {{
  {base}+({packed}/stride[i])%{1<<bits}
}} else {{ -1 }}
""")
    rule = "-1"
    for i, value in reversed(list(enumerate(values))):
        rule = f"if i=={i} {{ {value} }} else {{ {rule} }}"
    spec = out/"unpack.spec.kn"
    spec.write_text(f"spec(i) = out=={rule}\n")
    pair = lab.compile_pair(program, out, "--spec", spec)
    for i, value in enumerate(values):
        kn.require(lab.exercise(pair, str(i)) == f"{value}\n".encode(), "round trip failed")
    return kn.record("layout", {"items": len(values), "base": base, "bits": bits,
                                "before_bytes": 8*len(values), "after_bytes": len(payload)})


def panel(out):
    plan = selected(out, "panel")
    source = out/"solid.kn"
    source.write_text(f"""icon rim {{ fP0 0 12 0 12 6 0 6 }}
solid panel {{ extrude rim {plan["value"]} }}
query bounds {{ panel min(z) max(z) }}
law topology() = panel_faces()==12 && panel_vertices()==8
fn main(i) = if 0<=i<len(panel) {{ panel_z[i] }} else {{ -1 }}
""")
    spec = out/"solid.spec.kn"
    spec.write_text("spec(i) = out==if 0<=i<4 { 0 } else { if 4<=i<8 { 5 } else { -1 } }\n")
    pair = lab.compile_pair(source, out, "--spec", spec)
    for i in range(8):
        kn.require(lab.exercise(pair, str(i)) == (b"0\n" if i < 4 else b"5\n"), "wrong height")
    return kn.record("geometry", {"height": plan["value"], "volume": plan["cost"]})


def evaluate(out):
    out.mkdir()
    text = packing(out)+panel(out)
    (out/"results.kn").write_text(text)
    kn.run(kn.KERN, "check", out/"results.kn", "--no-solver")
    print(text, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    evaluate(parser.parse_args().output)

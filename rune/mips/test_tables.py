"""Replay the exact Rune sRGB tables and all 65,536 integer encodings."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import TARGETS
from rune.mips.tables import TABLE, generate
from rune.paint.build import build


def probe(tables):
    # Match oracle.rs in order: float words, edges with two encoded bytes,
    # decoded u16 words, then one output byte per possible u16 input.
    edges = 256 * 4
    decode = edges + 255 * 6
    encode = decode + 256 * 2
    bounds = (HERE / "size.kn").read_text().split("  proc higher(")[0]
    transfer = (HERE / "transfer.kn").read_text().split("  proc premultiply(")[0]
    return f"""{tables}
task {{
  buf bins[4096];
  buf out[{encode + 65536}];
{bounds}
{transfer}
  proc main() {{
    if init_bins() != 0 {{ return 1; }}
    var i = 0;
    while i < 256 {{
      store32(out, 4 * i, mip_linear[i]);
      let v = mip_linear16[i];
      out[{decode} + i * 2] = bit(v, 255);
      out[{decode + 1} + i * 2] = shr(v, 8);
      i = i + 1;
    }}
    i = 0;
    while i < 255 {{
      let pos = {edges} + 6 * i;
      let edge = mip_up[i];
      store32(out, pos, edge);
      out[pos + 4] = encode_float(from_bits32(u64(edge)), 255);
      out[pos + 5] = encode_float(from_bits32(u64(edge - 1)), 255);
      i = i + 1;
    }}
    i = 0;
    while i < 65536 {{
      out[{encode} + i] = encode16(i, 255);
      i = i + 1;
    }}
    i = 0;
    while i < 256 {{
      let capped = out[{encode} + 257 * i];
      if encode16(65535, i) != capped || encode_float(f32(1), i) != capped {{
        return 1;
      }}
      i = i + 1;
    }}
    write(1, out, 0, len(out));
    return 0;
  }}
}}
"""


def test_tables():
    tables = TABLE.read_text()
    if tables != generate():
        raise AssertionError("regenerate with python3 -B -m rune.mips.tables")
    reference = json.loads((HERE / "reference.json").read_bytes())["tables_sha256"]
    source = probe(tables)
    with TemporaryDirectory() as tmp:
        for arch, runner in TARGETS:
            exe = Path(tmp) / arch
            build(source, arch, exe)
            result = subprocess.run(
                [*runner, exe], input=b"", capture_output=True, timeout=10, check=True
            )
            digest = sha256(result.stdout).hexdigest()
            if digest != reference or result.stderr:
                raise AssertionError((arch, digest, result.stderr))
            print(arch, "255 mip boundaries and all 65536 integer encodings match Rune")


if __name__ == "__main__":
    test_tables()

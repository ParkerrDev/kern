"""Replay Rune Kit single-surface contrast on both targets without the desktop."""
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS

# Rune 6310d14246e7dc3955f74990ef5604388c18e086 MarkdownStyle::diff on
# a single addition, using Kit::neutral(true) and Kit::increased_contrast.
# Base RGB, row RGBA, text RGBA, resolved row RGB, normal RGB, increased RGB.
CASES = (
    (0x000000, 0x00000000, 0x00000000, 0x000000, 0x757575, 0x969696),
    (0xffffff, 0x00000000, 0xffffffff, 0xffffff, 0x767676, 0x585858),
    (0x000000, 0xffffff80, 0x00000000, 0xbcbcbc, 0x4c4c4c, 0x2f2f2f),
    (0x000000, 0xff000080, 0x00000000, 0xbc0000, 0xf6cbc4, 0xffffff),
    (0x777777, 0x00000000, 0x777777ff, 0x777777, 0x050505, 0x000000),
    (0x0000ff, 0x00000000, 0x0000ffff, 0x0000ff, 0x9cbdff, 0xdfe9ff),
    (0xffff00, 0x00000000, 0xffff00ff, 0xffff00, 0x757500, 0x575700),
    (0xffffff, 0x00000000, 0x000000ff, 0xffffff, 0x000000, 0x000000),
    (0x000000, 0x00000000, 0xffffffff, 0x000000, 0xffffff, 0xffffff),
    (0xc00a1a, 0x1d07c3c7, 0x4f370c66, 0x6308af, 0xbdabd5, 0xe2daed),
    (0x3f0a55, 0x3c15491b, 0x11ffd554, 0x3f0b54, 0x349c90, 0x80bcb3),
    (0xcadd2c, 0x0dcf00e4, 0xd20f40d9, 0x49d109, 0x773320, 0x491c10),
    (0x05816b, 0x6b53955d, 0x29f3cc34, 0x42737c, 0xe5f0ef, 0xffffff),
    (0x3e4f91, 0xc333a0fe, 0x1deddea7, 0xc333a0, 0xf0f8f9, 0xffffff),
    (0x146afd, 0xf7cd25b6, 0x61b554c7, 0xd5b894, 0x3b522b, 0x243319),
    (0x8c1f1a, 0x30bacbd8, 0x18a74986, 0x48adbd, 0x0e3e33, 0x021711),
    (0x7bc980, 0x0975eaa5, 0x60b7914c, 0x4c9acd, 0x132f38, 0x000000),
    (0x399f71, 0x3a657521, 0xa1f2a8a6, 0x399972, 0x142617, 0x000000),
)


def test_legible():
    source = ['include "rune/paint/srgb.kn"', 'task {', '  buf result_[12];',
              '  include "rune/color/legible_storage.kn"', '  include "rune/color/contrast.kn"',
              '  include "rune/color/legible.kn"',
              '  proc main() {']
    expected = bytearray()
    for base, tint, ink, fill, normal, high in CASES:
        source.extend([f'    store32(result_,0,lc_surface({base},{tint}));',
                       f'    store32(result_,4,lc_legible({ink},f32(9)/f32(2)));',
                       f'    store32(result_,8,lc_legible({ink},f32(7)));',
                       '    write(1,result_,0,12);'])
        expected.extend(pack("<3I", fill, normal, high))
    # A disabled floor still composites the translucent ink over black.
    source.append('    lc_surface(0,0);')
    for bits in (0x7f800000, 0xff800000, 0x7fc00000, 0x3f800000, 0):
        source.extend([f'    store32(result_,0,lc_legible({0xffffff80},from_bits32(u64({bits}))));',
                       '    write(1,result_,0,4);'])
        expected.extend(pack("<I", 0xbcbcbc))
    source.extend(['    return 0;', '  }', '}', ''])
    with TemporaryDirectory() as folder:
        src = Path(folder)/"contrast.kn"
        src.write_text("\n".join(source))
        for arch, runner in TARGETS:
            binary = src.with_suffix(f".{arch}")
            run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", "--opt",
                 "--include", ROOT, "-o", binary], check=True, timeout=30)
            got = run([*runner, binary], capture_output=True, check=True, timeout=10).stdout
            assert got == expected, (arch, got.hex(), expected.hex())
            print(f"{arch} matched {len(CASES)} row fills and {2*len(CASES)} text colors")


if __name__ == "__main__":
    test_legible()

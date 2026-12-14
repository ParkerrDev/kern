"""Derive canonical pairs for the supported alphabets from Python's Unicode database."""
from unicodedata import decomposition, normalize


def pairs():
    for lo, hi in [(0xC0, 0x24F), (0x370, 0x52F), (0x1E00, 0x1FFF)]:
        for cp in range(lo, hi+1):
            fields = decomposition(chr(cp)).split()
            if len(fields) != 2 or fields[0].startswith("<"):
                continue
            base, mark = (int(field, 16) for field in fields)
            if 0x300 <= mark <= 0x36f and normalize("NFC", chr(base)+chr(mark)) == chr(cp):
                yield base*2048+mark, cp


if __name__ == "__main__":
    print("# Canonical compositions from compositions.py, indexed by base*2048+mark.")
    rows = sorted(pairs())
    for start in range(0, len(rows), 256):
        print(f"table font_pairs{start//256} {{\n  key scalar")
        for key, cp in rows[start:start+256]:
            print(f"  {key} {cp}")
        print("}")

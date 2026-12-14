"""Turn the output of the Rust example into Kern lists without choosing breaks."""
import sys
from struct import pack, unpack


def freeze(lines):
    sample = 0
    for line in lines:
        if line.startswith("text"):
            sample += 1
            data = list(map(int, line.split()[1:]))
            atoms = []
            for end, bits, kind in zip(*[iter(data)]*3, strict=True):
                width = unpack("<f", pack("<I", bits))[0] * 1024
                if not width.is_integer():
                    raise ValueError("advance cannot be represented")
                atoms += [end, int(width), kind]
            print(f"list atoms{sample} {{", len(atoms)//3, *atoms, "}")
        else:
            anywhere, width, *ends = map(int, line.split())
            print(f"list line{sample}_{anywhere}_{width} {{", *ends, "}")


if __name__ == "__main__":
    freeze(sys.stdin)

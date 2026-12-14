"""Check four-copy voting with the exact instructions emitted for a protected local."""
from collections import Counter
from itertools import combinations, product
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from recovery_proofs import ROOT, make_probe, digest, need, run


# Offsets delimit the voter. Bind its bytes and the preceding argument load,
# four stores and address computation to the reviewed initialization sequence.
SITES = {
    "x86_64": (229, 308, "d5bc31e609351192d24dc8d79415d8b84b01854f027897dff6474f3364153b26"),
    "aarch64": (260, 352, "6b07bf42fe64b0a1dc34bba8bf5ea3223c87c748ca55d9d63dad6a0bce32d8aa"),
}
WORD = 0xDEADC0DE12345678


def inputs():
    # Every position and bit in the four words, including their sign bits.
    for i in range(256):
        values = [WORD] * 4
        values[i // 64] ^= 1 << (i % 64)
        yield "single", values, WORD
    for i, j in combinations(range(4), 2):
        for bit in (0, 63):
            values = [WORD] * 4
            values[i] ^= 1 << bit
            values[j] ^= 1 << bit
            yield "split", values, None
    # All equality patterns including a common error in three copies.
    for values in product((0, 1, 2**63, 2**64-1), repeat=4):
        winner = next((v for v, count in Counter(values).items() if count >= 3), None)
        yield "pattern", values, winner


def fragment(arch, image):
    start, end, expected = SITES[arch]
    need(digest(image[176:end]) == expected, "changed initialization or voter")
    return image[start:end]


def check_frontend(work, arch):
    compiler = ROOT / "kern-cross"
    args = ["--target", arch, "--no-solver"]
    for text, error in [
        ("fn main()={keep[4] a=[1];a[0]}", b"E50"),
        ("raw fn main()={keep[4] a=1;a}", b"E50"),
        ("law bad()={keep[4] a=1;a==1}", b"E50"),
        ("fn main()={keep[0] a=1;a}", b"E50"),
        ("fn main()={keep[04] a=1;a}", b"E50"),
        ("fn main()={keep[5] a=1;a}", b"E50"),
        ("fn main()={keep[4] a=1;0}", b"E16"),
        ("fn main()={keep[4] a=1;let a=2;a}", b"E15"),
    ]:
        (work / "bad.kn").write_text(text)
        out = run(work, compiler, "check", "bad.kn", *args, "--raw", status=1)
        need(error in out.stderr, (text, out.stderr))
    (work / "vote.kn").write_text("fn main(x) = { keep[4] y=x; y }\n")
    (work / "law.kn").write_text("law exact(x) = main(x)==x\n")
    run(work, compiler, "build", "vote.kn", *args, "--strict", "--laws", "law.kn", "--order", "-o", "vote")
    run(work, ROOT / "kern", "audit", "vote")
    image = (work / "vote").read_bytes()
    code = fragment(arch, image)
    changed = bytearray(image)
    changed[SITES[arch][0]] ^= 1
    try:
        fragment(arch, changed)
    except ValueError:
        return code
    raise AssertionError("admitted changed voter bytes")


def backend(work, arch):
    work.mkdir()
    code = check_frontend(work, arch)
    runner, probe = make_probe(work, arch, code, copies=4)
    for x in (-2**63, -1, 0, 2**63-1):
        out = run(work, *runner, work / "vote", str(x))
        need((out.stdout, out.stderr) == (f"{x}\n".encode(), b""), "healthy execution")
    left, right = 0x9A78B456F034D123, 0xE82145C98024AF51
    counts = Counter()
    for label, values, expected in inputs():
        data = struct.pack("<6Q", left, *values, right)
        out = run(work, *runner, probe, stdin=data, status=66 if expected is None else 0)
        wanted = b"" if expected is None else struct.pack("<7Q", left, *([expected]*4), right, expected)
        need(out.stdout == wanted and not out.stderr, (arch, label, values))
        counts[label] += 1
    need(counts == {"single": 256, "split": 12, "pattern": 256}, counts)
    print(arch, sum(counts.values()), "four-copy vote and repair checks")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        for arch in SITES:
            backend(Path(tmp)/arch, arch)

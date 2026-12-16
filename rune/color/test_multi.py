"""Replay pinned Rune Kit legible_on_all output in packed RGBA order."""
from hashlib import sha256
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS

# SHA-256 per 256 results, each encoded as a little-endian packed RGBA word.
# Rune 6310d14246e7dc3955f74990ef5604388c18e086, Color::hex after legible_on_all.
DIGESTS = (
    "8f6702110344c790d1ec736ec2a49468b58a1daceb6d67359868324aab505f9c",
    "836b0c2385429fcaeb16926af17355e81654984a3cf647f0b7ac08293df4df4b",
    "ef8a884d00c17b6df149c6386ce9b3944e4a9b81969118e782b4bfe36230e63d",
    "587e82b5b8e0e9ca9b05c8f3f7911a1eaafa26f64865f26887e158798245f71d",
    "f3fd820e8fcf58240ea4c29de80eed93078d6d21eccf6fb20d83a708db817fe7",
    "dde9144467cf808cae20dec7d3df749b914f636b4c5a4aaf95e7c986b4777a9d",
    "a753ce0de30e4f1968a5a20ba20c033cb11b9aabc59117c1f3f2298ff43384f1",
    "ea5afc3df5331cc56f6c577562b4bf5a64dc178aeb3d7af7b83162aeb6a60a9a",
    "b303b7ceb0de0c0bf7364f987521c79fbd36d0a5cf1d76d66e6c3606f67744d1",
    "e30215ef2472837ac777c8ba95996b7afc66893f63bcb71fe49dd6da93d8cf34",
    "c6177c3d8babc315a3587ce001e3a6c86f4d69d225bab8078c33e0b0dc7277dc",
    "5e4ffff34ef2071dca7bf0ce5a66863442aaf5bc58363c4afaf7eb224fea3761",
    "71cf9672ce12743e1017363ea82ad10cb5947ea99066cf27a2dd59d9bae0944c",
    "9e88a0c48e99de295a99a083b202ec6574fe7617a104070ef4d7b41d6bb1693c",
    "22eb508ea6373b8755fb0d04c76bd74e99dac4f9f3026c87bc8bc35f14f23536",
    "6583bdb9bc2bfedc417fe9e94980eeb0531b9a5e1c67063ccfc377ffa791df69",
    "43735630350993bd5e1416e41fa47644abf9f11960cc6b9e68b2e9e5773a09c1",
    "56d4baa90e279bafc6298144d521b640e573a3823b3b02ef00cd3527228f2a58",
    "fd64a120d6d7856d3b8ccd702935fb952f3cd589d945ccbd7769f91d67c9a932",
    "54189a23b6fa34164038412a8b40ba49d367bc2db27884472a9477ff146c1eb7",
    "4e18fb8eb2c093feaa4a91ce6d8abe0c67f43f9e0938c0b1c5baff34bf7c06ea",
)


def cases():
    from random import Random
    from struct import pack, unpack
    rng = Random(6310)
    black, white = 255, 0xffffffff
    surfaces = ([], [black], [white], [black, white], [white, black],
                [0, 0x777777ff, white], [0x424242ff]*3, [0x2468ac33, 0x7f991100, 0xdeadbeef],
                [black, 0x5a5a5aff], [0xffff00ff, 0x0000ffff, 0x00ff0088])
    for ink in (0, 0x80808080, white, 0x123456ef, 0xff0000ff, 0x00ffffff, 0xffff00ff, 0x0000ffff):
        for fills in surfaces:
            for floor in (float("inf"), float("nan"), -1, 0, 1, 1.01, 1.5, 2, 3, 4.5, 7, 12, 21, 25):
                yield ink, fills, unpack("<I", pack("<f", floor))[0]
    for i in range(4096):
        n = rng.choice((1, 2, 3, 3, 3, 4, 5, 8, 16, 32))
        alpha = 255 if i % 2 else 0
        ink = rng.getrandbits(32) | alpha
        fills = [rng.getrandbits(32) | alpha for _ in range(n)]
        floor = rng.choice((1.1, 2, 3, 4.5, 7, 21, rng.uniform(1, 12)))
        yield ink, fills, unpack("<I", pack("<f", floor))[0]
    many = [rng.getrandbits(32) for _ in range(4096)]
    for fills in (many, sorted(many), sorted(many, reverse=True), [black]*4096):
        yield 0x80808080, fills, unpack("<I", pack("<f", 4.5))[0]


def test_multi():
    requests = list(cases())
    payload = b"".join(pack(f"<III{len(fills)}I", ink, len(fills), bits, *fills)
                       for ink, fills, bits in requests)
    src = Path(__file__).with_name("multi_test.kn")
    with TemporaryDirectory() as folder:
        for arch, runner in TARGETS:
            binary = Path(folder)/arch
            run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", "--opt",
                 "--include", ROOT, "-o", binary], check=True, timeout=30)
            data = run([*runner, binary], input=payload, capture_output=True, check=True, timeout=60).stdout
            assert len(data) == len(requests)*4
            for i, digest in enumerate(DIGESTS):
                assert sha256(data[i*1024:(i+1)*1024]).hexdigest() == digest, (arch, i*256)
            assert len(DIGESTS) == (len(requests)+255)//256
            print(f"{arch} matched {len(requests)} multi-surface colors")


if __name__ == "__main__":
    test_multi()

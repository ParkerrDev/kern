"""Replay Rune grapheme navigation and key results on both Linux targets."""
from pathlib import Path
from struct import pack, unpack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.grapheme.cases import HERE, encode, key_rows, requests, verify
from rune.harness import ROOT, TARGETS, programs


def build(folder, arch, runner, task):
    exe = Path(folder) / f"{task}.{arch}"
    run([ROOT/"kern-cross", "build", HERE/f"{task}.kn", "--io", "--target", arch,
         "--include", HERE.parent, "-o", exe], check=True, timeout=45)
    return [*runner, exe]


def replay(cmd, raw):
    result = run(cmd, input=raw, capture_output=True, timeout=60)
    if result.returncode or result.stderr:
        raise AssertionError((len(result.stdout), result.stderr, result.returncode))
    return result.stdout


def limits(command):
    def case(text, caret, version, expected):
        actual = unpack("<3i", replay(command, encode(text.encode(), caret, version)))
        assert actual == expected, (version, actual, expected)

    case("", 0, 17, (0, 0, 0))
    case("a\u0301b", 3, 17, (0, 4, 1))
    case("a\u0301b", 1, 18, (0, 3, 0))
    case("🇦🇧🇨", 4, 18, (0, 12, 0))
    case("a\r\nb", 3, 17, (1, 4, 1))
    case("👩🏽\u200d💻", 15, 18, (0, 15, 0))
    case("्क", 6, 17, (3, 6, 3))
    case("्क", 6, 18, (0, 6, 3))
    case("\U0001f1ae\u200d", 7, 17, (0, 7, 0))
    case("\U0001f1ae\u200d", 7, 18, (0, 7, 4))
    case("a"*65536, 65536, 17, (65535, 65536, 65535))
    case("a"*2+"\u0301"*32767, 65536, 18, (1, 65536, 65534))
    case("🇦"*16384, 65536, 18, (65528, 65536, 65528))

    # Invalid text after the caret also rejects the entire request.
    bad = [(b"x", b"short"), (pack("<3i", -1, 0, 17), b"size"),
           (pack("<3i", 65537, 0, 18), b"size"), (encode(b"abc", 1, 17)[:-1], b"short"),
           (encode(b"a", -1, 17), b"request"), (encode(b"a", 2, 17), b"request"),
           (encode(b"", 0, 16), b"request"), (encode(b"", 0, 19), b"request")]
    for raw in (b"\x80", b"\xc0\x80", b"a\xe2\x82", b"\xed\xa0\x80", b"\xf4\x90\x80\x80"):
        bad.append((encode(raw, 0, 18), b"utf8"))
    for ch in ("é", "中", "💻"):
        bad += [(encode(ch.encode(), pos, 17), b"caret") for pos in range(1, len(ch.encode()))]
    for raw, reason in bad:
        result = run(command, input=raw, capture_output=True, timeout=10)
        assert result.returncode == 2 and not result.stdout and reason in result.stderr, (raw, result)
    empty = encode(b"", 0, 18)
    result = run(command, input=empty*131073, capture_output=True, timeout=30)
    assert result.returncode == 2 and b"limit" in result.stderr and result.stdout == bytes(12*131072)
    return len(bad)+1


def main():
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    for program in programs(HERE/"rules.kn"):
        program.check("boundary", [((0, 1, 2, 0, 0, 0), 0), ((0, 15, 15, 1, 0, 0), 0),
                                   ((0, 0, 16, 0, 0, 0), -1), ((3, 16, 0, 0, 1, 0), -1)])
    for fixture in ("breaks17.kn", "breaks18.kn", "properties.kn"):
        run([ROOT/"kern-cross", "check", HERE/fixture], check=True, timeout=20)
    with TemporaryDirectory() as folder:
        for arch, runner in TARGETS:
            stop_cmd = build(folder, arch, runner, "grapheme")
            key_cmd = build(folder, arch, runner, "keys")
            for version in (17, 18):
                data = b"".join(encode(s, p, version) for s, p in requests(version))
                actions = b"".join(encode(s, p, version) for s, p in key_rows())
                stops = replay(stop_cmd, data)
                keys = replay(key_cmd, actions)
                verify(version, stops, keys)
                print(arch, "Unicode", version, len(stops)//12, "positions,", len(keys)//12, "keys")
            print(arch, "13 boundary cases and", limits(stop_cmd), "rejections")


if __name__ == "__main__":
    main()

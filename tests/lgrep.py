"""Public, unscored lgrep checks. Pass a trusted executable, optionally --full or --emulate."""
import argparse
from dataclasses import dataclass, replace
import fcntl
import gzip
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
import zlib


MAX = 16 * 1024 * 1024


@dataclass(frozen=True)
class Case:
    name: str
    arguments: tuple
    stdin: bytes = b""
    stdout: bytes = b""
    status: int = 0
    channel: str = "ordinary"


def put(directory, filename, data):
    with open(os.path.join(os.fsencode(directory), filename), "wb") as stream:
        stream.write(data)


def gzip_streams(root):
    decode = ("--decode-gzip",)

    def bits(*fields):
        # Transmission order, including canonical Huffman codes.
        stream = "".join(fields)
        return int(stream[::-1], 2).to_bytes((len(stream)+7)//8, "little")

    def member(raw, payload=None, *, level=6, strategy=0, comment=None):
        header = b"\x1f\x8b\x08" + bytes([31 if comment is not None else 0]) + bytes(6)
        if comment is not None:
            header += b"\x03\x00abc../name\0" + comment + b"\0"
            header += struct.pack("<H", zlib.crc32(header) & 65535)
        if payload is None:
            codec = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strategy)
            payload = codec.compress(raw) + codec.flush()
        return header + payload + struct.pack("<II", zlib.crc32(raw), len(raw))

    def valid(name, raw, *args, **kwargs):
        packet = member(raw, *args, **kwargs)
        if gzip.decompress(packet) != raw:
            raise AssertionError(name)
        return Case("gzip-"+name, decode, packet, raw)

    yield valid("empty", b"")
    yield valid("stored", random.Random(497).randbytes(400000), level=0)
    yield valid("mixed", random.Random(492).randbytes(290000) + b"abc"*180000, level=1)
    yield valid("options", b"ok\n", comment=b"c"*270000)
    raw = b"".join(f"item {i*i%97} ok\n".encode() for i in range(65000))
    for strategy in (0, zlib.Z_FIXED, zlib.Z_HUFFMAN_ONLY, zlib.Z_RLE):
        yield valid(f"strategy-{strategy}", raw, level=9, strategy=strategy)
    history = bytes(range(256))*128
    stored = struct.pack("<BHH", 0, 32768, 32767) + history
    match = bits("110", "0000001", "11101", "1"*13, "0000000")
    yield valid("full-window", history*4 + history[:3], stored*4 + match)
    yield valid("overlap", bytes(259), bits("110", "00110000", "11000101", "00000", "0000000"))
    # Every legal fixed length/distance code pair with both ends of
    # each extra-bit range. Build overlap one byte at a time. Also
    # compare every byte with Python's independent gzip decoder.
    lengths = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
               35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258)
    distances = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129,
                 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097,
                 6145, 8193, 12289, 16385, 24577)
    stream = ["110"]
    seed = random.Random(416).randbytes(32768)
    expanded = bytearray(seed)
    for i, length in enumerate(lengths):
        code = i+257
        symbol = f"{code-256:07b}" if code < 280 else f"{code-88:08b}"
        for j, distance in enumerate(distances):
            for a, b in ((0, 0), (1, 0), (0, 1), (1, 1)):
                x = max(0, i//4-1) if i < 28 else 0
                y = max(0, j//2-1)
                n = length + a*((1 << x)-1)
                d = distance + b*((1 << y)-1)
                stream.extend((symbol, str(a)*x, f"{j:05b}", str(b)*y))
                for _ in range(n):
                    expanded.append(expanded[-d])
    stream.append("0000000")
    yield valid("fixed-pairs", bytes(expanded), stored[:5] + seed + bits(*stream))

    # Dynamic trees with one code at each width 1..14 and two at 15.
    # Header ends at shift 6. A nine-bit match moves to shift 7, then
    # the short literal and the longest pair use the last 57 bits.
    lit = [0]*285
    lit[:14] = range(1, 15)
    lit[7], lit[257] = 0, 8
    lit[256] = lit[284] = 15
    dist = list(range(1, 15)) + [0]*14 + [15, 15]
    # Four-bit canonical codes for widths 0..15, no repeat codes.
    header = "101" + "00111" + "10111" + "1111" + "000"*3 + "001"*16
    header += "".join(f"{v:04b}" for v in lit + dist)
    lead = "11111110" + "0"  # length 3, distance 1
    pair = "111111110" + "1"*15 + "01111" + "1"*15 + "1"*13
    if len(header + lead) % 8 != 7 or len(pair) != 57:
        raise AssertionError("expected an exact word boundary")
    payload = stored[:5] + seed + bits(header, lead, pair, "1"*14 + "0")
    yield valid("last-bit", seed + seed[-1:]*3 + b"\x08" + seed[4:261], payload)

    # Start the last literal before a match at every possible bit offset.
    # The run can end at any point in a group of five literals.
    for count in range(8):
        data = bytes([144])*count + b"ABCDEFG"
        literals = "110010000"*count + "".join(f"{v+48:08b}" for v in b"ABCDEFG")
        payload = bits("110", literals, "11000101", "00100", "1", "0000000")
        yield valid(f"burst-{count}", data + (b"BCDEFG"*43), payload)
    # Refill during a long fixed block and cross a flush in the middle of a run.
    line = bytes(range(144, 256))
    yield valid("long-literals", line*2200, bits("110", "".join(f"{c+256:09b}" for c in line)*2200, "0000000"))
    singleton = "0"*10 + "0111" + "000"*3 + "100" + "000"*13 + "100" + "0"*256 + "100"
    yield valid("singleton", b"", bits("101", singleton))
    yield valid("tree-switch", b"", bits("010", "0000000", "001", singleton, "110", "0000000"))
    first = member(b"left\ncon", comment=b"comment")
    last = member(b"tent\nright")
    joined = first + member(b"") + last
    yield Case("gzip-members", decode, joined, b"left\ncontent\nright")
    yield Case("gzip-fragments", ("-zn", "content"), joined, b"2:content\n", channel="fragmented")
    yield Case("gzip-regex", ("--search-zip", "-E", "r.ght$"), joined, b"right\n")
    yield Case("gzip-count", ("-zc", "ok"), member(raw), b"65000\n")
    yield Case("gzip-record-limit", ("-zc", "x"), member(b"x"*(MAX+1)), status=2)
    yield Case("gzip-boundary", ("-zn", "bc"), member(b"a"*131071+b"bc\n"), b"1:"+b"a"*131071+b"bc\n")
    yield Case("gzip-plain", decode, b"plain", status=2)
    yield Case("gzip-wrong-mode", ("--decode-zstd",), first, status=2)
    for cut in range(len(first)):
        yield Case(f"gzip-cut-{cut}", decode, first[:cut], status=2)
    for offset in (0, 1, 2, 3, 10, 12, 31, 32, -8, -1):
        corrupt = bytearray(first)
        corrupt[offset] ^= 128
        yield Case(f"gzip-damage-{offset}", decode, bytes(corrupt), status=2)
    for i, payload in enumerate([
            b"\x01\x00\x00\xff\x00", b"\x07",  # stored complement, reserved type
            bits("110", "11000110", "0000000"),  # reserved length
            bits("110", "0000001", "11110", "0000000"),  # reserved distance
            bits("110", "0000001", "00000", "0000000"),  # no history
            bits("101", "11111", "00000", "0000"),  # HLIT over 286
            bits("101", "0"*14, "100"*4),  # oversubscribed lengths
            bits("101", "0"*14, "010"*2, "0"*6),  # incomplete lengths
            bits("101", "0"*14, "100100000000", "0"),  # repeat first
            bits("101", "0"*14, "000100100000", "11111111"*2)]):  # repeat overrun
        yield Case(f"gzip-invalid-{i}", decode, member(b"", payload), status=2)
    missing = member(b"nnn", bits("110", "0000001", "00000", "0000000"))
    yield Case("gzip-history-reset", decode, first+missing, b"left\ncon", status=2)
    yield Case("gzip-junk", decode, first+b"x", b"left\ncon", status=2)
    corrupt = last[:-8] + bytes(4) + last[-4:]
    for flag in ("-zq", "-zl"):
        yield Case("gzip-checksum"+flag, (flag, "left"), first+corrupt,
                   b"(standard input)\n" if flag == "-zl" else b"", status=2)
    directory = root / "gzipped"
    directory.mkdir()
    put(directory, b"a.gz", joined)
    put(directory, b"b", joined)
    put(directory, b"c", b"content\n")
    put(directory, b"d.zst", bytes.fromhex("28b52ffd2008410000")+b"content\n")
    yield Case("gzip-tree", ("-rz", "-j2", "content", "gzipped"),
               stdout=b"".join(b"gzipped/"+name+b":content\n" for name in (b"a.gz", b"b", b"c", b"d.zst")))
    for name in ("bad.gz", "bad.gzip", "bad.zst"):
        put(directory, name.encode(), joined if name.endswith(".zst") else b"plain")
        yield Case("gzip-suffix-"+name, ("-z", "plain", "gzipped/"+name), status=2)


def zstandard(root):
    decode = ("--decode-zstd",)
    magic = bytes.fromhex("28b52ffd")
    header = magic + b"\x00\x38"

    def block(kind, n, data, last=True):
        return (8*n + 2*kind + last).to_bytes(3, "little") + data

    # Three frames from zstd -3 -T1 -c, including content checksums.
    left = bytes.fromhex("28b52ffd04584100006c6566740a636f6ed52fa986")
    right = bytes.fromhex("28b52ffd045851000074656e740a72696768743a19b124")
    multi = bytes.fromhex("28b52ffd0458b40000706f6e652074776f2074687265650a0100efff914f25"
                          "4c000008740100fcff39100245000008740100bcc50e843f6d87e0")
    # Repeated prefixes with varied numbers exercise both entropy decoders.
    text = b"".join(f"item {i*i % 97} ok\n".encode() for i in range(300))
    packed = bytes.fromhex(
        "28b52ffd0458a50700a2861112c0251da6916df59f812465922949fee2706e7c37deddfa90749ae26bc2"
        "daae6d38bf443a55242e61cab53e472610393785a8c255fd9a23debb510c030210100c6114c3800877a8"
        "1142df3f03e0229119320f125817c8afffffdf01a37f908c2158a4090811378085092175600001885db8"
        "0e21c52a2c47514fd41fecd39d7cec3c9c9c60b827d193f1687781dd64cee6007229dc42051c53c66811"
        "9e08224a0e101461ecf11220f78f6d1c89abc18c04035bb01aa453bcfe8de63fc39906087b3fcd10f08c"
        "dfd3330075c41799dff8f6ccbb77786cb03f10137dfff81b9ee2c3519b3296ec5977ec5e0b9c971dbdad"
        "2af107f3e1")
    yield Case("zstd-entropy", decode, packed, text)
    pair = b"a:a\n ab:ab!\n ab:abc!"
    stream = header + block(0, len(pair), pair)
    yield Case("zstd-repeat-tests", ("-zPn", r"(?<= )(\w+):\1(?=!)"), stream, b"2: ab:ab!\n")
    # One explicit weight and one inferred weight form a one-bit tree.
    # Three streams end with a single lookup. The fourth has even length.
    stream = b"\xaa"*1024 + b"\x02"
    last = b"\x55"*1024 + b"\x01"
    section = b"\x80\x10" + len(stream).to_bytes(2, "little")*3 + stream*3 + last
    config = (14 + (32771<<4) + (len(section)<<22)).to_bytes(5, "little")
    payload = config + section + b"\x00"
    yield Case("zstd-pairs", decode, header+block(2, len(payload), payload), (b"\0\1"*4096+b"\0")*3+b"\0\1"*4096)
    skip = bytes.fromhex("5f2a4d18") + (131073).to_bytes(4, "little") + b"x"*131073
    joined = left + skip + right
    yield Case("zstd-decode", decode, joined, b"left\ncontent\nright")
    yield Case("zstd-multi", decode, multi, b"one two three\n"*20000)
    yield Case("zstd-split", ("-zn", "content"), joined, b"2:content\n")
    yield Case("zstd-regex", ("--search-zip", "-E", "r.ght$"), joined, b"right\n")
    yield Case("zstd-fragments", ("-z", "content"), left+right, b"content\n", channel="fragmented")
    yield Case("zstd-empty", decode, magic+b"\x20\x00"+block(0, 0, b""))
    yield Case("zstd-plain", ("-z", "ab"), b"ab", b"ab\n")
    yield Case("zstd-short", ("-z", "a"), b"a\n"*65537, b"a\n"*65537)
    yield Case("zstd-skip", ("-z", "x"), skip, status=1)
    yield Case("zstd-count", ("-zc", "two"), multi, b"20000\n")
    yield Case("zstd-miss", ("-zq", "unseen"), multi, status=1)
    yield Case("zstd-nul", decode, header + block(1, 317, b"\0"), bytes(317))
    row = b"a"*131071 + b"b"
    cross = header + block(0, len(row), row, False) + block(0, 2, b"c\n")
    yield Case("zstd-block-boundary", ("-z", "bc"), cross, row+b"c\n")
    large = header + block(1, 131072, b"x", False)*193 + block(0, 3, b"end")
    yield Case("zstd-retain-history", decode, large, b"x"*(193*131072)+b"end")
    yield Case("zstd-record-limit", ("-zc", "end"), large, status=2)
    directory = root / "zipped"
    directory.mkdir()
    put(directory, b"a", joined)
    put(directory, b"b.zst", joined)
    put(directory, b"c", b"content\n")
    yield Case("zstd-tree", ("-rz", "-j2", "content", "zipped"),
               stdout=b"zipped/a:content\nzipped/b.zst:content\nzipped/c:content\n")
    put(directory, b"bad.zstd", b"plain")
    yield Case("zstd-suffix", ("-z", "plain", "zipped/bad.zstd"), status=2)
    corrupt = right[:-1] + bytes([right[-1] ^ 1])
    yield Case("zstd-quiet-checksum", ("-zq", "left"), left+corrupt, status=2)
    for n in range(len(left)):
        yield Case(f"zstd-short-{n}", decode, left[:n], status=2)
    for label, invalid in {
        "checksum": corrupt, "skip": skip[:-1], "dict": magic+b"\x21\x01\x00"+block(0, 0, b""),
        "window": magic+b"\x00\x71"+block(0, 0, b""), "size": magic+b"\x20\x02"+block(0, 1, b"x"),
        "reserved": magic+b"\x28\x00"+block(0, 0, b""), "type": header+block(3, 0, b""),
        "long-block": header+block(1, 131073, b"x"), "empty-block": header+block(2, 0, b""),
        "repeat": header+block(2, 4, b"\x00\x01\xfc\x01"),
        "huffman": header+block(2, 5, b"\x03\x00\x00\x01\x00"),
        "distance": header+block(2, 7, b"\x00\x01\x54\x00\x00\x00\x01"),
        "trailing": skip + b"trailing",
    }.items():
        yield Case("zstd-bad-"+label, decode, invalid, status=2)


def unicode_search(root):
    # Read the simple pairs directly, independent of the range compressor.
    source = Path(__file__).resolve().parents[1] / "text/CaseFolding-16.0.0.txt"
    subprocess.run([sys.executable, "-B", source.with_name("fold.py")], check=True, stdout=subprocess.PIPE)
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != "6f1f9c588eb4a5c718d9e8f93b782685e5c7fec872cf05e8e6878053599e09bb":
        raise ValueError("case folding input changed")
    pairs = {}
    for line in raw.decode().splitlines():
        fields = line.split("; ")
        if len(fields) >= 3 and fields[1] in ("C", "S"):
            pairs[int(fields[0], 16)] = int(fields[2], 16)
    if len(pairs) != 1484:
        raise ValueError("incomplete simple mappings")
    args = ("--unicode", "-Fi")
    before = "".join(map(chr, pairs))
    after = before.translate(pairs)
    for name, pattern, word in (("letters", before, after), ("keys", after, before)):
        put(root, name.encode(), pattern.encode())
        yield Case("unicode-all-" + name, (*args, "-f", name),
                   (word + "\n" + word[:-1] + "!").encode(), (word + "\n").encode())
    yield Case("unicode-simple", (*args, "Straße"), "ſtraẞE\nSTRASSE\nStraße".encode(),
               "ſtraẞE\nStraße\n".encode())
    yield Case("unicode-width", (*args, "-n", "Kſ"), b"ks\nkS\nx", b"1:ks\n2:kS\n")
    yield Case("unicode-no-normalization", (*args, "É"), "e\u0301\né".encode(), "é\n".encode())
    yield Case("unicode-default-i", (*args, "i"), "İ\nı\nI\ni".encode(), b"I\ni\n")
    yield Case("unicode-empty", (*args, ""), b"\n\xff", b"\n\xff\n")
    yield Case("unicode-multi", (*args, "-v", "-e", "σ", "-e", "K"),
               "ς\nk\nΣ\nok\nA".encode(), b"A\n")
    yield Case("unicode-malformed", (*args, "aB"), b"a\xffb\n\xffAB\xfe\n", b"\xffAB\xfe\n")
    junk = b"k\x80\x80\x80\x80s\nk\xc0\x80s\nk\xffs\n\x80kS\x80\n"
    yield Case("unicode-block-malformed", (*args, "Kſ"), junk*80, b"\x80kS\x80\n"*80)
    yield Case("unicode-nonbmp-limit", (*args, "\U0010ffff"), b"\xf4\x8f\xbf\xbf\n"*80,
               b"\xf4\x8f\xbf\xbf\n"*80)
    yield Case("unicode-truncated", (*args, "𐐀"), b"\xf0\x90\x90", status=1)
    yield Case("unicode-lf", (*args, "áb"), "Á\nb\n".encode()*200, status=1)
    # The first block fixes the anchor. A following key can have several
    # lead bytes. Also reject a different key with the same UTF-8 lead.
    for name, key, rows in [("kelvin", "k", ["K", "K", "k"]),
                            ("long-s", "s", ["S", "s", "ſ"]),
                            ("sigma", "σ", ["Σ", "ς", "σ"])]:
        prefix = key.encode()*2048+b"\n"
        yes = "".join("!"+c+"\n" for c in rows).encode()*100
        no = "!Å\n!ž\n!τ\n!\n".encode()*20
        yield Case("unicode-lead-"+name, (*args, "!"+key), prefix+no+yes, yes)
    yield Case("unicode-cross-read", (*args, "-c", "𐐀K"), b"x"*65534+"𐐨k\n".encode(), b"1\n")
    yield Case("unicode-overlap", (*args, "-c", "Σ"*100+"k"),
               ("ς"*60000+"K\n"+"Σ"*15000+"\n").encode(), b"1\n")
    put(root, b"nul-pattern", b"\x00k\n")
    yield Case("unicode-nul", (*args, "-f", "nul-pattern"), b"\0K\nK\n"*80, b"\0K\n"*80)
    for i, invalid in enumerate([b"\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80",
                                 b"\xe0\x80\x80", b"\xf0\x80\x80\x80", b"\xe2\x82", b"\xc2\n\x80"]):
        yield Case(f"unicode-invalid-{i}", (*args, invalid), status=2)
    for flag in ("-F", "-Ei", "-Pi"):
        yield Case("unicode-flag"+flag, ("--unicode", flag, "a"), status=2)
    # The lead alone cannot distinguish two Deseret characters.
    # An incomplete lead and a punctuation collision also need rejection.
    pre = b"other\n"*11000
    for label, word, good, bad in [
            ("deseret", "ABC DEF GHI 𐐀 xyz", "abc def GHI 𐐨 XYZ", "ABC DEF GHI 𐐁 xyz"),
            ("punct", "a[bcdefghijklmnop]", "A[BCDEFGHIJKLMNOP]", "a{bcdefghijklmnop}"),
            ("elastic", "abskdefghijmnopqrs", "ABſKDEFGHIJMNOPQRſ", "ABſKDEFxHIJMNOPQRſ"),
            ("fixed", "a"*128+"b", "Aa"*64+"B", "Aa"*63+"b"),
            ("far", "q"*30+"cd"+"z"*12, "Q"*30+"CD"+"Z"*12, "Q"*30+"XD"+"Z"*12)]:
        yes = good.encode()+b"\n"
        data = pre+b"\xf0\n"+bad.encode()+b"\n"+yes+b"x\n"+yes[:-1]
        yield Case("unicode-pair-"+label, (*args, word), data, yes+yes)
        yield Case("unicode-pair-count-"+label, (*args, "-cn", word), data, b"2\n")
        yield Case("unicode-pair-lines-"+label, (*args, "-n", word), data,
                   b"11003:"+yes+b"11005:"+yes)
    # The lead after the selected triple may follow many one-byte
    # classes. Kelvin and long s can change byte width at any position.
    for pos in (3, 4, 11, 31, 32, 33, 60):
        pattern = "!@."+"a"*(pos-3)+"ks"+"d"*(72-pos)
        variants = [pattern.replace("ks", text).encode() for text in ("Kſ", "Kſ", "KS", "ks")]
        good = b"\n".join(variants)+b"\n"
        wrong = good.replace(b"ddd", b"dddZ")
        yield Case(f"unicode-width-guard-{pos}", (*args, pattern), (wrong+good)*25, good*25)
    # The first three-byte hit fails its later guard. The following
    # start overlaps that rejected hit and must still be considered.
    overlap = b"aaaab"+b"q"*18+b"!\n"
    lead = (b"aab"+b"q"*18+b"!\n")*512
    yield Case("unicode-guard-overlap", (*args, "aaab"+"q"*18+"!"), lead+overlap*100, overlap*100)
    # Every key is frequent but the triple aab is rare. Include all
    # eight spellings and candidates overlapping a false start.
    pre = (b"a"*32+b"\n"+b"Ab"*16+b"\n")*40
    matches = b"".join(b"a"*31+bytes(triple)+b"\n" for triple in product(b"aA", b"aA", b"bB"))
    yield Case("unicode-triples", (*args, "a"*33+"B"), pre+matches, matches)
    repeated = b"ABab"*20+b"AABA\n"
    yield Case("unicode-triple-overlap", (*args, "abab"*16+"aaba"), pre+repeated*90, repeated*90)
    # A masked pair can pass with the wrong third byte. Check mixed
    # case, short final reads and an exact hit ending at the last byte.
    word = "abab"*16+"aaba"
    wrong = b"ABab"*20+b"BABA\n"
    for tail in (b"", b"b", b"ba", b"baa", b"baab"):
        yield Case(f"unicode-third-short-{len(tail)}", (*args, word),
                   pre+wrong*80+repeated+tail, repeated)
    yield Case("unicode-third-end", (*args, word), pre+wrong*80+repeated[:-1], repeated)
    # Punctuation with the same low five bits may occur on either
    # side. A valid triple can start inside a rejected candidate.
    for at in range(3):
        sample = [b"a", b"a", b"a"]
        sample[at] = b"["
        trigram = b"".join(sample)
        good = trigram.upper()+b"a"*32+b"\n"
        bad = good.replace(b"[", b"{")
        data = (b"a"*64+b"[[[[\n")*32+bad*40+good+bad[:-1]+good
        yield Case(f"unicode-masked-punctuation-{at}", (*args, (trigram+b"a"*32).decode()),
                   data, good+bad[:-1]+good)
    # All the x candidates below exhaust the verification allowance.
    # Restart at the first unreported record, even after a prior hit.
    word = b"A"*32+b"xXx"
    miss = b"x"*12000
    rows = [b"a"*2048, word, miss, miss+word, b"a"*31+b"xxx", word]
    payload = b"\n".join(rows)+b"\n"
    yield Case("unicode-budget", (*args, "-n", word), payload,
               b"2:"+word+b"\n4:"+miss+word+b"\n6:"+word+b"\n")
    yield Case("unicode-budget-count", (*args, "-c", word), payload, b"3\n")
    yield Case("unicode-budget-gap", (*args, word), b"a"*2048+b"\n"+miss+b"\xff"+word, miss+b"\xff"+word+b"\n")
    for length in (17, 255, 256, 257, 4096):
        text = ("ſ"*(length-1)+"K\n").encode()
        yield Case(f"unicode-long-{length}", (*args, "s"*(length-1)+"k"),
                   b"S"*65534+text, b"S"*65534+text)
    huge = b"a"*65535+"𐐀".encode()
    put(root, b"utf8-long-pattern", huge+b"\n")
    answer = b"A"*65535+"𐐨".encode()
    yield Case("unicode-pattern-read", (*args, "-f", "utf8-long-pattern"), b"short\n"+answer, answer+b"\n")
    # Exercise the filter, cached cursors, overlapping matches
    # and the long-pattern fallback with varying widths and invalid bytes.
    rng = random.Random(1729)
    alphabet = "KKkſSsßẞΣςσǅǆǄϴΘϑθ𐐀𐐨µμΜéÉaA☃\U0010ffff"
    rows = ["".join(rng.choices(alphabet, k=rng.randrange(8, 75))) for _ in range(1200)]
    data = b"".join((row+"\n").encode() for row in rows)
    for i, width in enumerate([1, 1, 2, 3, 5, 11, 16, 17, 18, 32]):
        pattern = next(row[:width] for row in rows[i:] if len(row) >= width).translate(pairs)
        answer = b"".join(f"{j}:{row}\n".encode() for j, row in enumerate(rows, 1)
                          if pattern in row.translate(pairs))
        yield Case(f"unicode-mixed-{i}", (*args, "-n", pattern), data, answer)
    # The s class can require two bytes (long s). The adjacent pair
    # must stay on one side of it. Punctuation collisions need checks
    # at either endpoint, even when the final match has no delimiter.
    for word, yes, no in [("else ", "ELſE ", "Elſe!"), ("s[az", "ſ[AZ", "ſ{az"),
                          ("sa[", "ſA[", "ſa{"), ("[as", "[Aſ", "{as"),
                          ("ksab", "KſAb", "Kſax"), ("ab", "Ab", "ac")]:
        fill = b"eeeeee llllll aaaaa bbbbb zzzzz [[[[[[ ssssss kkkkk\n"*200
        good, bad = yes.encode(), no.encode()
        payload = fill + (bad+b"\n")*200 + good+b"\n"+bad+b"\n"+good
        yield Case("unicode-duo-"+word.strip(), (*args, word), payload, (good+b"\n")*2)
    # A continuation byte after an otherwise valid prefix cannot be
    # skipped when verifying a variable-width prefix in reverse.
    for letter, variants in (("s", "sSſ"), ("k", "kKK"), ("σ", "Σςσ"), ("𐐀", "𐐀𐐨")):
        words = [c.encode()+b"ABaB" for c in variants]
        bad = b"".join(c.encode()+b"\x80ABaB\n" for c in variants)
        yes = b"".join(w+b"\n" for w in words)
        fill = (b"aaaabbbb\n"+letter.encode()*8+b"\n")*120
        for suffix in (b"", b"\x80", b"\xc0", b"\xf4\x90\x80\x80"):
            payload = fill + bad + yes + letter.encode()+suffix+b"aBaB"
            final = b"" if suffix else letter.encode()+b"aBaB\n"
            yield Case(f"unicode-backward-{ord(letter)}-{suffix.hex()}", (*args, letter+"abab"),
                       payload, yes+final)
    # Each pattern has independent spelling cursors and a verification
    # allowance. Only one line is emitted when several cursors tie.
    sets = [
        ("overlap", ["kS", "Kſ", "S", "sß"]),
        ("multiwidth", ["Σς", "µ", "ẞ", "𐐀", "θ", "Ǆ"]),
        ("empty", ["ks", "", "σ"]),
        ("long", ["abab"*16+"aaba", "Kſ"+"pq"*20+"ppqp", "A"*32+"xxx", "Σ"]),
        ("rare", ["𐐀"*12+"Ж"*6, "東京", "k"*65, "abc"+"Δ"*20, "q"]),
    ]
    for count in (2, 3, 8, 15, 16, 17, 31, 32, 33, 128):
        sets.append((str(count), [rows[i][:1+i*2].translate(pairs) for i in range(count)]))
    for label, words in sets:
        opts = tuple(part for word in words for part in ("-e", word))
        right = [w.translate(pairs) for w in words]
        tail = b"\n".join(w.encode() for w in reversed(words))
        mixed = (b"x"*65534 + "Kſ 𐐨 ςσ\n".encode() + tail + b"\n" + data +
                 b"X"*40000 + b"\xff" + tail + b"\n" + b"ABab"*64 + b"AABA\n" + tail)
        selected = [(n, line) for n, line in enumerate(mixed.split(b"\n"), 1)
                    if any(w in line.decode("utf8", "surrogateescape").translate(pairs) for w in right)]
        expected = b"".join(str(n).encode()+b":"+line+b"\n" for n, line in selected)
        yield Case("unicode-set-number-"+label, (*args, "-n", *opts), mixed, expected)
        yield Case("unicode-set-count-"+label, (*args, "-c", *opts), mixed, f"{len(selected)}\n".encode())
    # The highest pattern index, duplicate priorities, an expired heap,
    # then a new block where previously absent patterns are present.
    wide = [f"node-{i:04d}-K" for i in range(4096)]
    put(root, b"wide-patterns", "\n".join(wide).encode())
    opts = (*args, "-f", "wide-patterns")
    first = b"NODE-4095-k node-0001-K"
    second = b"node-4095-\xffk NODE-0000-k"
    third = b"Node-1024-K"
    blank = b"x\n" * 32768
    raw = first + b"\n" + blank + second + b"\n" + third
    yield Case("unicode-set-4096", (*opts, "-n"), raw,
               b"1:" + first + b"\n32770:" + second + b"\n32771:" + third + b"\n")
    yield Case("unicode-set-4096-miss", opts, b"node-4095-\xffk\n" * 30, status=1)
    put(root, b"wide-duplicates", ("Kſ\nkS\n" * 2048).encode())
    yield Case("unicode-set-ties", (*args, "-c", "-f", "wide-duplicates"),
               b"n"*300 + b"KS\nks\nX\nkS\n", b"3\n")
    # Ascending and descending heaps force both child choices during
    # root replacement. All keys first occur on different rows.
    for n, order in enumerate((wide, wide[::-1])):
        put(root, f"heap-{n}".encode(), "\n".join(order).encode())
        sequence = b"".join(f"NODE-{i:04d}-k\n".encode() for i in range(4096))
        yield Case(f"unicode-heap-{n}", (*args, "-f", f"heap-{n}"), sequence, sequence)
    markers = [f"item-{i:02d}" for i in range(32)]
    put(root, b"wide-mix", "\n".join(markers + ["ſAD", "Key", "σ", "𐐀", "\U0010ffff"]).encode())
    for i, marker in enumerate(["ſad", "KEY", "ς", "𐐨"]):
        put(root, f"wide-{i}".encode(), blank + (marker+"\n").encode() + b"item-00\n")
    yield Case("unicode-heap-workers", (*args, "-j2", "-c", "-f", "wide-mix",
               "wide-0", "wide-1", "wide-2", "wide-3"),
               stdout=b"wide-0:2\nwide-1:2\nwide-2:2\nwide-3:2\n")
    # Two distinct case-insensitive trigrams share bucket 18163.
    # Put each at the head and at the end of its collision chain.
    for i, count in enumerate((39, 40, 41, 96)):
        words = ["ax!", "a0n"] + [f"{n:03d}" for n in range(count-2)]
        if i%2:
            words.reverse()
        put(root, f"trigrams-{count}".encode(), ("\n".join(words)+"\nſ\nσ\n").encode())
        body = b"AX!\n\xffA0N\na\xffbi\n" + "ſ ax! ς\n".encode() + b"z"*300+b"\n000\naX!\n"
        answer = b"1:AX!\n2:\xffA0N\n" + "4:ſ ax! ς\n".encode() + b"6:000\n7:aX!\n"
        yield Case(f"unicode-index-{count}", (*args, "-n", "-f", f"trigrams-{count}"), body, answer)
    # Long shared prefixes, different variable-width spellings and
    # almost identical suffixes. Only the complete pattern may match.
    shared = [f"ſtock/{i*13:06d}/K" for i in range(160)]
    put(root, b"catalog", ("\n".join(shared)+"\n").encode())
    catalog_rows = ["STOCK/000013/k", "Stock/000014/K", "ſtock/000052/K", "stock/000000/y",
                    "ſTock/002067/k", "stock/002068/K"]
    yield Case("unicode-shared-catalog", (*args, "-n", "-f", "catalog"),
               ("\n".join(catalog_rows)+"\n").encode(),
               "".join(f"{i+1}:{catalog_rows[i]}\n" for i in (0, 2, 4)).encode())
    # Masking maps backticks to @. Each rejected collision consumes
    # a link. Exhaust the budget after an indexed and a separate hit,
    # then match again inside the current row and in a new block.
    put(root, b"clash", b"@@@\n"*64+b"abi\n" + "Σ\n".encode())
    junk = b"`"*5000
    noisy = "σ\n".encode()+b"@@@\n"+junk+b"\n"+junk+b"@@@\n"+b"x"*65535+b"\n@@@\n"
    opts = (*args, "-f", "clash")
    yield Case("unicode-index-resume", (*opts, "-n"), noisy,
               "1:σ\n".encode()+b"2:@@@\n4:"+junk+b"@@@\n6:@@@\n")
    yield Case("unicode-index-exhausted", (*opts, "-c"), junk+b"\n", b"0\n", status=1)
    yield Case("unicode-index-inverted", (*opts, "-vc"), noisy, b"2\n")
    # An LF in the fourth byte is legal. Never form the four-byte
    # load when a split read has only a short complete prefix.
    edge = b"\n"+b"x"*65531+b"@@@\n"
    yield Case("unicode-index-final-load", (*opts, "-c"), edge, b"1\n")
    yield Case("unicode-index-short-cut", (*opts, "-n"), b"\nx"+b"x"*65534+b"\n@@@\n", b"3:@@@\n")
    # Multiple files must rebuild both sources of pending hits.
    for i, text in enumerate((b"ABI", "Σ".encode(), b"@@@", b"\xffaBi")):
        put(root, f"indexed-{i}".encode(), b"x\n"*256 + text+b"\n")
    yield Case("unicode-index-workers", (*opts, "-j2", "-c",
               "indexed-0", "indexed-1", "indexed-2", "indexed-3"),
               stdout=b"indexed-0:1\nindexed-1:1\nindexed-2:1\nindexed-3:1\n")
    # The suffix bcd is also a prefix. ax! and a0n collide in bucket
    # 18163. The leading byte can be at either parity or the last start.
    group = ["abcd", "bcde", "pax!", "pa0n", "АБ", "אל", "K", "qq", "abcde!"]
    group += [str(n) for n in range(1000, 1040)]
    samples = [b"z"*307, b"ABCD", b"xbCDE", b"ax!", b"pAX!", b"pa0N", b"pa0m", b"",
               b"\xffxAbCd", b"bcdf", b"abc", b"bcd", "אלא".encode(), "xK".encode(),
               *[(x+y).encode() for x, y in product("Аа", "Бб")], b"\0ab", b"1000", b"1040",
               b"end", b"ABCd"]
    for order, patterns in enumerate((group, group[::-1])):
        # Generators build their files before running cases. Use a
        # distinct file for each insertion order.
        name = f"steps-{order}"
        put(root, name.encode(), ("\n".join(patterns)+"\n").encode())
        keys = [p.translate(pairs) for p in patterns]
        for flag in ("-n", "-vn", "-vc", "-vq", "-vl"):
            chosen = [(i, row) for i, row in enumerate(samples, 1)
                      if any(key in row.decode("utf8", "surrogateescape").translate(pairs)
                             for key in keys) != ("v" in flag)]
            answer = b"".join(str(i).encode()+b":"+row+b"\n" for i, row in chosen)
            if flag == "-vc":
                answer = f"{len(chosen)}\n".encode()
            if flag in ("-vq", "-vl"):
                answer = b"" if flag == "-vq" else b"(standard input)\n"
            yield Case(f"unicode-shift-{order}{flag}", (*args, flag, "-f", name),
                       b"\n".join(samples)+b"\n", answer)
    # A final LF completes the shifted four-byte key. A second block
    # can be smaller than a seed, even after a full read.
    split = b"x"*65531+b"bcde\n\n"+b"x"*65534+b"\nPA0N\nlast"
    yield Case("unicode-shift-end", (*args, "-n", "-f", "steps-0"), split,
               b"1:"+b"x"*65531+b"bcde\n4:PA0N\n")
    yield Case("unicode-shift-inverse", (*args, "-vn", "-f", "steps-1"), split,
               b"2:\n3:"+b"x"*65534+b"\n5:last\n")
    # Many masked false hits exhaust the table in consecutive blocks.
    # Reset all four Cyrillic spelling cursors before each fallback.
    put(root, b"repeated-index", ("@@@@\n"*64+"АБ\n").encode())
    block = b"@"*4+b"\n"+b"`"*65525+b"\n"+ "аБ\n".encode()
    yield Case("unicode-shift-fallback", (*args, "-c", "-f", "repeated-index"), block*3, b"6\n")
    yield Case("unicode-shift-none", (*args, "-vc", "-f", "repeated-index"),
               "аб\nАБ\n".encode()*100, b"0\n", status=1)
    # All four positions have a two-byte or three-byte alternative.
    # The first four bytes can end inside either UTF-8 sequence.
    variants = ["".join(v).encode() for v in product("sSſ", "kKK", "sSſ", "kKK")]
    samples = [b"x"*311, b"skss", b"\xe2\x84", b"sk\xc5\xbfk", b"SKS\xe2\x84\xaa",
               b"\xffSK\xc5\x80K", b"SKS\xe2\x84\xab", *variants, b"\x00sksk", b"SKS\xe2"]
    for count in (39, 40, 41):
        name = f"spellings-{count}"
        put(root, name.encode(), "ſKsK\n".encode() + b"ksxx\n"*(count-1))
        for flag in ("-n", "-vn"):
            expected = b"".join(f"{i}:".encode()+row+b"\n" for i, row in enumerate(samples, 1)
                                if ("sksk" in row.decode("utf8", "surrogateescape").translate(pairs))
                                != ("v" in flag))
            yield Case(f"unicode-{name}{flag}", (*args, flag, "-f", name),
                       b"\n".join(samples)+b"\n", expected)
    # The suffix *%? hashes to bucket 65535. Reach it after more
    # than 255 seeds and test both a prefix marker and a chain.
    put(root, b"last-bucket", b"sksk\n"*4094+b"*%?j\np*%?\n")
    yield Case("unicode-last-bucket", (*args, "-f", "last-bucket"),
               b"x"*500+b"\n*%?J\nxxP*%?\n*%?\n", b"*%?J\nxxP*%?\n")
    # A masked punctuation clash forces a scalar restart. Retain
    # both forms of the suffix across blocks and a malformed prefix.
    put(root, b"prefix-restart", b"@@@@\n"*48+"Σsksk\n".encode())
    before, after = "σſKsk\n".encode(), "\u03a3skſK\n".encode()
    part = before+b"`"*4096+b"\xff"+after+b"\n"
    padded = part+b"x"*(65535-len(part))+b"\n"
    yield Case("unicode-prefix-restart", (*args, "-f", "prefix-restart"), padded*2,
               (part[:-1])*2)
    # An initial three-byte key has no required predecessor. Exercise the
    # first probe, every possible preceding byte and an unterminated row.
    glyph = "界".encode()
    buf = glyph+b"\n"+b"".join(b"abc"+bytes([x])+glyph+b"\n" for x in range(256))
    buf += b"\xff"+glyph+b"\n"+glyph[:-1]+b"\n"+glyph
    put(root, b"initial-key", glyph+b"\n"+b"abcd\n"*39)
    yield Case("unicode-scalar-initial", (*args, "-n", "-f", "initial-key"), buf,
               b"".join(f"{i}:".encode()+row+b"\n" for i, row in enumerate(buf.split(b"\n"), 1)
                        if glyph in row))
    # Inverse classes include NUL, different widths, changing tail bytes
    # and scalars above the folding table. Mix ordinary and shifted filters.
    terms = ["\0山", "Kक", "ſป", "μ雪", "აᲑგ", "𐐀", "𠀀", "АБᲐก", "µιა", "abcd", "界"]
    variants = ["\0山", "x山", "Kक", "kक", "ſป", "Sป", "µ雪", "Μ雪", "ᲐბᲒ", "აᲑკ",
                "𐐨", "𠀀", "𠀁", "абაก", "абაค", "ΜιᲐ", "aBCd", "x界", "界"]
    glyph_rows = [b"\xff", b"\xe2", b"\0", *(v.encode() for v in variants)]
    glyph_rows += [b"\xff"+r for r in glyph_rows] + [r[:-1] for r in glyph_rows]
    for count in (39, 40, 41):
        name = f"scalar-{count}"
        patterns = terms + ["हवा"]*(count-len(terms))
        keys = [v.translate(pairs) for v in patterns]
        put(root, name.encode(), ("\n".join(patterns)+"\n").encode())
        for flag in ("-n", "-vn"):
            answer = bytearray()
            for i, row in enumerate(glyph_rows, 1):
                value = row.decode("utf8", "surrogateescape").translate(pairs)
                if any(k in value for k in keys) != ("v" in flag):
                    answer.extend(f"{i}:".encode()+row+b"\n")
            yield Case(f"unicode-{name}{flag}", (*args, flag, "-f", name),
                       b"\n".join(glyph_rows)+b"\n", bytes(answer))
    # Restart scalar verification after collisions. A key starts the next
    # complete block, with no predecessor and no final LF in the last row.
    put(root, b"scalar-restart", b"@@@@\n"*48+"界\nKक\n".encode())
    part = b"`"*65530+b"\n"+"kक\n".encode()
    yield Case("unicode-scalar-restart", (*args, "-f", "scalar-restart"),
               part+glyph+b"\n"+part+glyph, ("kक\n界\n"*2).encode())
    # Shared plans must reset both levels of lookahead for each file.
    for i in range(4):
        put(root, f"set{i}".encode(), b"x\n"*(150+i)+["Kſ", "ſ", "Σ", "𐐀"][i].encode()+b"\n")
    put(root, b"set-patterns", "ks\ns\nσ\n𐐨\n".encode())
    yield Case("unicode-set-workers", (*args, "-j2", "-c", "-f", "set-patterns", "set0", "set1", "set2", "set3"),
               stdout=b"set0:1\nset1:1\nset2:1\nset3:1\n")
    for file in (b"u1", b"u2"):
        put(root, file, data)
    yield Case("unicode-parallel", (*args, "-j2", "-c", "Σ", "u1", "u2"),
               stdout=b"".join(f"{f}:{sum('σ' in r.translate(pairs) for r in rows)}\n".encode()
                               for f in ("u1", "u2")))


def whole_corpus():
    # All records of lengths 0..6 over a three-byte alphabet.
    from itertools import product
    rows = [bytes(row) for n in range(7) for row in product(b"ab:", repeat=n)]
    raw = b"\n".join(rows)
    for mode, patterns in (
        ("F", ("a", "ab", "a:b", "::", "aba", "ab+", "z")),
        ("E", ("a|b:", "ab|a", "a*", "(a|b)+", "a.*b", "^ab|ba$", "[^:]{2,4}",
               "(ab)?a+", "a{1,3}:b?", "a:b|b:a", "a*ba*", "z+")),
        ("P", (r"([ab]+):\1", r"(?<=a)b", r"a(?=b)", r"a(?=b)b", r"(?!a)[ab]+")),
    ):
        for i, pattern in enumerate(patterns):
            match = re.compile(pattern.encode(), re.ASCII).fullmatch
            literal = pattern.encode()
            hits = [r for r in rows if (r == literal if mode == "F" else match(r))]
            yield Case(f"whole-{mode}-{i}", ("-x"+mode, pattern), raw,
                       b"".join(r+b"\n" for r in hits), int(not hits))


def whole_lines(root):
    yield from whole_corpus()
    yield Case("whole-long", ("--line-regexp", "hit"), b"hit\nnear hit\nhit later\nhit", b"hit\nhit\n")
    yield Case("whole-blank", ("-xn", ""), b"\n\r\n\nlast", b"1:\n3:\n")
    yield Case("whole-empty", ("-x", ""), status=1)
    yield Case("whole-cr", ("-x", "a"), b"a\r\na\n", b"a\n")
    yield Case("whole-fold", ("-xFivn", "-e", "A", "-e", "bb"), b"a\nAa\nBB\n\n", b"2:Aa\n4:\n")
    put(root, b"exact", b"\0a\n\nfoo")
    yield Case("whole-patterns", ("-xf", "exact"), b"x\0a\n\0a\n\nfoo\nfoobar", b"\0a\n\nfoo\n")
    yield Case("whole-expr-set", ("-xEn", "-e", "a|bc", "-e", "d*"),
               b"aa\na\nbc\ndd\nxbc\n\n", b"2:a\n3:bc\n4:dd\n6:\n")
    yield Case("whole-expr-empty", ("-xE", ""), b"\na\n", b"\n")
    yield Case("whole-expr-invert", ("-xEiv", "a|bc"), b"A\nBC\nxbc\nac", b"xbc\nac\n")
    yield Case("whole-budget", ("-xEc", "a{4093}"), b"a"*4093, b"1\n")
    yield Case("whole-budget-over", ("-xE", "a{4094}"), status=2)
    yield Case("whole-files", ("--files", "-x"), status=2)
    yield Case("whole-repeat-fold", ("-Pix", r"\b([a-z]+):\1\b"), b"a:A\nAa:a\nb:B!\n", b"a:A\n")
    yield Case("whole-repeat-space", ("-Px", r"(\w+)\s+\1"), b" a a\na  a\na a ", b"a  a\n")
    yield Case("whole-assert", ("-Px", r"(?<=a)b|ab(?=c)"), b"ab\nabc", status=1)
    yield Case("whole-ahead-empty", ("-Px", "a(?=$)"), b"a\nba\nab", b"a\n")
    yield Case("whole-unicode", ("--unicode", "-ix", "-e", "Kſ", "-e", "𐐀"),
               "ks\nKſ\nKS!\n𐐨\n".encode()+b"ks\xff\n\xffks\nk\n", "ks\nKſ\n𐐨\n".encode())
    yield Case("whole-unicode-empty", ("--unicode", "-ix", ""), b"\xff\n\n", b"\n")
    row = b"ab"*32769
    put(root, b"long-pattern", row)
    yield Case("whole-cross", ("-xcn", "-f", "long-pattern"), row+b"x\n"+row+b"\n"+row, b"2\n")
    yield Case("whole-cross-regex", ("-xEc", "(ab)+"), row+b"x\n"+row, b"1\n")
    yield Case("whole-block", ("-xFc", "hit"), b"prefixhit\nhit!\nhit\n"*4096, b"4096\n")


def basic(root):
    yield Case("help", ("--help",), channel="help")
    yield Case("version", ("--version",), channel="version")
    yield Case("default-literal", ("a.b",), b"axb\na.b\n", b"a.b\n")
    yield Case("literal-byte", ("-F", "[abc]"), b"a\n[abc]!\n", b"[abc]!\n")
    yield Case("empty-input", ("",), status=1)
    yield Case("no-selection", ("absent",), b"a\nb\n", status=1)
    yield Case("empty-lines", ("-n", ""), b"\n\nlast", b"1:\n2:\n3:last\n")
    yield Case("no-phantom-line", ("-c", ""), b"\na\n", b"2\n")
    yield Case("count-none", ("-c", "x"), b"abc", b"0\n", 1)
    yield Case("final-record", ("end",), b"x\nend", b"end\n")
    yield Case("carriage-return-data", (b"\r",), b"a\r\nb\n", b"a\r\n")
    yield Case("no-cross-record-match", ("ab",), b"a\nb\n", status=1)
    yield Case("longer-than-input", ("long",), b"lo", status=1)
    yield Case("duplicate-occurrences", ("-n", "aa"), b"aaa\na\naaa\n", b"1:aaa\n3:aaa\n")
    yield Case("count-records", ("-nc", "a"), b"aaa\na\naaa\n", b"3\n")
    yield Case("non-text-input", ("ab",), b"a\x00b\n\xff\x00ab\x80", b"\xff\x00ab\x80\n")
    yield Case("raw-argument", (b"\xff",), b"\xffa\n\xc0\n", b"\xffa\n")
    yield Case("ascii-only", ("-Fin", b"\xc3\x84z"), b"\xc3\xa4Z\n\xc3\x84Z", b"2:\xc3\x84Z\n")
    yield Case("or-deduplicates", ("-e", "a", "-e", "aa", "-e", "a"), b"aaa\nab\nz", b"aaa\nab\n")
    yield Case("empty-among-many", ("-e", "abc", "-e", ""), b"\nz\n", b"\nz\n")
    yield Case("explicit-stdin", ("-F", "ab", "-"), b"abc", b"abc\n")
    yield Case("attached-pattern", ("-FnieAb",), b"abc\nxab\n", b"1:abc\n2:xab\n")
    yield Case("inverted", ("-inv", "-e", "ab", "-e", "XY"), b"Ab\naB\n\nxY\nfoo", b"3:\n5:foo\n")
    yield Case("quiet-absent", ("-q", "ab"), b"foo\n", status=1)
    yield Case("quiet-count", ("-cq", "ab"), b"abc\n")
    yield Case("leading-dash", ("--", "-e"), b"a-e\n", b"a-e\n")
    yield Case("fragmented-read", ("-in", "boxtop"), b"noop\nboxTOP\nbox\ntop\nbOxToP",
               b"2:boxTOP\n5:bOxToP\n", channel="fragmented")
    for n in [512, 4096, 8192, 16384, 32768, 65536, 131072]:
        for offset in [1, 2]:
            payload = b"x" * (n - offset) + b"abc" + b"z" * 7
            yield Case(f"boundary-{n}-{offset}", ("-F", "abc"), payload, payload + b"\n")
    lines = b"r\n" * 100000 + b"yes"
    yield Case("large-ordinal", ("-n", "yes"), lines, b"100001:yes\n")
    yield Case("large-count", ("-c", "r"), lines, b"100000\n")
    yield Case("long-output", ("-n", "end"), b"x" * 200000 + b"end", b"1:" + b"x" * 200000 + b"end\n")
    # A fallback longer than one byte must survive mismatches on later lines.
    needle = b"a" * 512 + b"b"
    yield Case("long-failure-link", ("-n", needle), b"a"*4000 + b"c\n" + b"a"*700 + b"b",
               b"2:" + b"a"*700 + b"b\n")


def files(root):
    put(root, b"a", b"m\nx\nmm")
    put(root, b"b", b"x\nm\n")
    put(root, b"c", b"n\n")
    put(root, b"-n", b"--\n")
    put(root, b"p", b"x\nm")
    put(root, b"empty", b"")
    put(root, b"all", b"\n")
    put(root, b"binary", b"\0a\n\xfft\n")
    strange = b"raw\xff\t\nfile"
    put(root, strange, b"\xffx\n")
    yield Case("one-file", ("m", "a"), stdout=b"m\nmm\n")
    yield Case("file-order", ("-n", "m", "b", "a", "b"),
               stdout=b"b:2:m\na:1:m\na:3:mm\nb:2:m\n")
    yield Case("prefix-on", ("-H", "m", "a"), stdout=b"a:m\na:mm\n")
    yield Case("prefix-off", ("-h", "m", "a", "b"), stdout=b"m\nmm\nm\n")
    yield Case("last-prefix-on", ("-hHn", "m", "b"), stdout=b"b:2:m\n")
    yield Case("last-prefix-off", ("-Hhn", "m", "b", "a"), stdout=b"2:m\n1:m\n3:mm\n")
    yield Case("odd-name", ("-H", "x", strange), stdout=strange + b":\xffx\n")
    yield Case("dash-file", ("-e", "--", "--", "-n"), stdout=b"--\n")
    yield Case("file-and-stdin", ("-hn", "m", "b", "-", "a"), b"m", b"2:m\n1:m\n1:m\n3:mm\n")
    yield Case("count-files", ("-cn", "m", "b", "c", "a", "a"), stdout=b"b:1\nc:0\na:2\na:2\n")
    yield Case("count-all-zero", ("-c", "z", "b", "a"), stdout=b"b:0\na:0\n", status=1)
    yield Case("inverted-count", ("-vc", "m", "a"), stdout=b"1\n")
    yield Case("list-files", ("-l", "m", "b", "c", "a", "a"), stdout=b"b\na\na\n")
    yield Case("list-no-files", ("-l", "absent", "b", "a"), status=1)
    yield Case("list-before-count", ("-l", "-c", "-n", "m", "c", "a"), stdout=b"a\n")
    yield Case("count-before-list", ("-cnl", "m", "a", "c", "b"), stdout=b"a\nb\n")
    yield Case("inverted-list", ("-lv", "m", "a", "c"), stdout=b"a\nc\n")
    yield Case("quiet-priority", ("-qnlcH", "m", "c", "a"))
    yield Case("quiet-last", ("-clq", "m", "a"))
    yield Case("quiet-no-selection", ("-lcq", "m", "c"), status=1)
    yield Case("pattern-file", ("-f", "p", "a"), stdout=b"m\nx\nmm\n")
    yield Case("attached-file", ("-nfp", "b"), stdout=b"1:x\n2:m\n")
    yield Case("stdin-patterns", ("-f", "-", "a"), b"m\n", b"m\nmm\n")
    yield Case("empty-pattern-file", ("-f", "empty", "a"), status=1)
    yield Case("empty-inverted", ("-vf", "empty", "b"), stdout=b"x\nm\n")
    yield Case("blank-pattern-record", ("-f", "all", "b"), stdout=b"x\nm\n")
    yield Case("binary-patterns", ("-if", "binary"), b"a\n\x00A\n\xffT\nb\n", b"\x00A\n\xffT\n")
    yield Case("mixed-sources", ("-e", "n", "-f", "p", "-f", "binary", "-e", "x"),
               b"x\nnm\n\0a\nz", b"x\nnm\n\0a\n")


def projections(root):
    """Derive answers from an explicit Cartesian product, independent of argument parsing."""
    alphabet = (b"x", b"X", b"y", b"\x00", b"\xff")
    rows = [b""] + [b"".join(t) for n in (1, 2, 3) for t in product(alphabet, repeat=n)]
    data = b"\n".join(rows)
    put(root, b"rows", data)
    patterns = [b"yX", b"X", b"\0\xff", b"xy"]
    put(root, b"needles", b"\n".join(patterns))
    for fold, invert, mode in product((False, True), (False, True), ("n", "c", "l", "q")):
        options = "-" + ("i" if fold else "") + ("v" if invert else "") + mode
        subs = [x.lower() if fold else x for x in patterns]
        selected = [(i, row) for i, row in enumerate(rows, 1)
                    if any(sub in (row.lower() if fold else row) for sub in subs) != invert]
        answers = {"n": b"".join(str(i).encode() + b":" + row + b"\n" for i, row in selected),
                   "c": f"{len(selected)}\n".encode(), "l": b"rows\n" if selected else b"", "q": b""}
        yield Case("projection" + options, (options, "-f", "needles", "rows"),
                   stdout=answers[mode], status=int(not selected))


def ordered_files(root):
    # Embedded bytes and record lengths that straddle both the user
    # buffer and the per-worker pipe. Repeat operands across partitions.
    a, b, c = b"first", b"another", b"last\xff"
    line = b"X"+b"u"*270000+b"\0\xfe"
    put(root, a, b"skip\nx\n"+line)
    put(root, b, b"X\nno\n")
    put(root, c, b"no\n")
    paths = (a,b,c,b,a)
    want = a+b":2:x\n"+a+b":3:"+line+b"\n"
    for width in (1,2,3,5,16):
        yield Case(f"ordered-{width}", (f"-j{width}","-in","X",*paths),
                   stdout=want+(b+b":1:X\n")*2+want)
    yield Case("ordered-names", ("-j4","-lnc","X",*paths), stdout=b"\n".join([a,b,b,a])+b"\n")
    yield Case("ordered-counts", ("-j3","-hic","X",*paths), stdout=b"2\n1\n0\n1\n2\n")
    yield Case("ordered-no-match", ("-j3","absent",*paths),status=1)
    yield Case("ordered-stdin", ("-j2","X",b,"-","-",b),b"X0", (b+b":X\n")+
               b"(standard input):X0\n"+b+b":X\n")
    yield Case("ordered-early", ("-j4","-q","X",b,"missing"))
    yield Case("ordered-full", ("-j3","X",*paths),status=2,channel="full")
    yield Case("ordered-broken", ("-j3","X",*paths),status=2,channel="closed")
    yield Case("ordered-auto", ("-hc","X",*(b,c)*73),stdout=b"1\n0\n"*73)
    for bad in ("-j","-j0","-j17","-j+3","-jz"):
        yield Case(f"invalid-{bad}", (bad,"X",*paths),status=2)


def errors(root):
    for i, args in enumerate([(), ("-e",), ("-f",), ("-n",), ("--",), ("--unknown", "a"),
                              ("-E", "["), ("-G", "a"), ("-P", "(?"), ("-R", "a"),
                              ("-f", "missing"), ("x", "missing"), ("x", "."),
                              ("-q", "x", "missing")]):
        yield Case(f"invalid-{i}", args, status=2)
    if os.geteuid() != 0:
        put(root, b"unreadable", b"yes\n")
        (root / "unreadable").chmod(0)
        yield Case("permission", ("yes", "unreadable"), status=2)
    yield Case("full-output", ("a",), b"a\n", status=2, channel="full")
    yield Case("full-count", ("-c", "x"), b"a\n", status=2, channel="full")
    yield Case("closed-pipe", ("x",), b"x\n", status=2, channel="closed")
    yield Case("quiet-no-writes", ("-q", "y"), b"yes\n", channel="full")


def expressions(root):
    """Compare LF-delimited bytes with an independent matcher, including the block path."""
    rows = [b"", b"ababa", b"_42", b"fn check(", b"\\", b"123xyz", b"ABC]", b"\t\r a",
            b"\x00\xff", b"\x80a", b"xyababa", b"\xff", b"abcaaabcbca", b"]-",
            b"\x00" * 65532 + b"abc", b"x" * 65535 + b"fn valid(", b"ababa" * 80]
    rows.extend(bytes(p) for n in range(5) for p in product(b"ab_X1 ", repeat=n))
    rows.append(b"fn unterminated(")
    data = b"\n".join(rows)
    patterns = (
        rb"fn [a-z_]+\(", rb"^(a|ab){0,2}a$", rb"^$", rb"^.[^a-z]?\d*$", rb"(a|b)*a(ab)?a",
        rb"abc|xyz|_", rb"\b\w+\b", rb"\w\B\w", rb"[\s\d_]+", rb"^\S\D\W",
        rb"^[]A-Z-]+$", rb"\x00\xFF", rb"\xff$", rb"\t\r", rb"\\", rb"ababa[ ]",
        rb"a(b|c){2,}a", rb"(a?)*$", rb"a{0}b", rb"^(ab|b){1,3}$", rb"^a+|xyz$",
        rb"\n", rb"b\x0aa", rb"[^]]+", rb"(a|)b", rb"", rb"^.*abc$", rb"ababa",
        rb"ab(ab|ba)*X", rb"(a|b)+(a?b){2,3}", rb"^\b[a-z_]", rb"(a{0}b?)*X",
    )
    for i, pattern in enumerate(patterns):
        for flags in ("", "i", "v"):
            matcher = re.compile(pattern, re.ASCII | (re.I if "i" in flags else 0))
            expected = b"".join(b"%d:" % j + row + b"\n" for j, row in enumerate(rows, 1)
                                if bool(matcher.search(row)) != ("v" in flags))
            yield Case(f"expression-{i}-{flags}", ("-En"+flags, "--", pattern), data, expected, int(not expected))

    # No literal seed, including case-folded masks, optional paths,
    # alternatives and a run longer than the vector filter.
    runs = [b"aa", b"a", b"9"*15, b"9"*16, b"9"*17, b"9"*18, b"BbB", b"\xff"*4,
            b"aA9A", b"123", b"b"*60, b"y", b"", b"ab"*40, b"\t\tA", b"CCCC1",
            b"!"*50, b"X"*65534+b"1255Y", b"0001", b"33333x", b"AaA"]
    block = b"\n".join(runs)
    for i, pattern in enumerate((rb"[a-z]{3}", rb"[A-Z]{2,}", rb"(\d){2,3}", rb"\d{17,}",
                                 rb"\d{4}x", rb"^[a-z]{5,}", rb"\b\d{3,}\b", rb"\D{17}$",
                                 rb"\s{2}[^a-z]", rb"[^9]{3,}", rb"([a-z]{3})?", rb"\d{5}|[A-Z]",
                                 rb"[0-9]{2}[a-z]{3}", rb"[\xff]{3}", rb"([0-9]{2}){0,4}",
                                 rb"^[a-z]{2,4}$", rb"[^a]{4,}x", rb"\d{5,}x?", rb"[^\x00]{4}")):
        for flags in ("", "i"):
            matcher = re.compile(pattern, re.ASCII | (re.I if flags else 0))
            expected = b"".join(b"%d:" % j + row + b"\n" for j, row in enumerate(runs, 1) if matcher.search(row))
            yield Case(f"run-{i}-{flags}", ("-En"+flags, pattern), block, expected, int(not expected))
    yield Case("run-clear-lf", ("-Ec", r"\s{2}"), b" \n"*400, b"0\n", 1)
    yield Case("run-many", ("-Ec", "-e", r"[a-z]{3}", "-e", r"\d{4}"), b"abc\n1234\n"*64, b"128\n")
    put(root, b"patterns", b"^abc$\n^\\x00\n")
    put(root, b"left", b"abc\na\n1\n")
    put(root, b"right", b"\x00xyz\nabc\n")
    put(root, b"none", b"")
    yield Case("expr-list", ("-El", "-j2", "a.c", "right", "left"), stdout=b"right\nleft\n")
    yield Case("expr-inputs", ("-j2", "-EHc", "-e", "[0-9]", "-f", "patterns", "left", "right"),
               stdout=b"left:2\nright:2\n")
    yield Case("expr-empty-file", ("-Evf", "none"), b"abc", b"abc\n")
    yield Case("expr-no-backtracking", ("-Ec", "(a|aa)*[b]"), b"a" * 1048576, b"0\n", 1)
    yield Case("expr-depth", ("-Eq", "("*256+"a"+")"*256), b"a")
    yield Case("expr-budget", ("-Ec", "a{4095}"), b"a"*4095, b"1\n")
    rejects = b"prefix0\n" * 8192
    for flag, out in (("c", b"1\n"), ("q", b""), ("n", b"8193:prefix2\n")):
        yield Case("expr-block-"+flag, ("-E"+flag, "prefix[2]"), rejects+b"prefix2\n", out)
    # More distinct histories than cache entries. Check rejection and a later acceptance.
    data = bytes(random.Random(914).choices(b"ab", k=16000))
    yield Case("expr-cache-overflow", ("-Ec", "(a|b)*a(a|b){11}[z]"),
               data+b"\n"+data+b"a"*12+b"z\n", b"1\n")
    yield Case("expr-exclusive", ("-FE", "a"), status=2)
    for i, pattern in enumerate(("(", ")", "?", "a+?", "[^", "[z-a]", "[[:alpha:]]", "\\",
                                 r"\1", r"\x0", "(?=a)", "a{2,1}", "a{", "a{4096}",
                                 "a{4097}", "(" * 257 + ")" * 257, r"[\b]", r"^+", r"\b?")):
        yield Case(f"expr-error-{i}", ("-E", pattern), status=2)


def backreferences(root):
    """Make partial-word, boundary and case semantics observable on LF records."""
    rows = [b"", b"a a", b"xyzabc == abcdef", b"abc == abc", b"a==a", b"xabc abc",
            b"z  z1", b"AB::ab", b"1::1", b"x x X", b"xa-a", b"a-a9", b"...",
            b"a::ab", b"xy\tXY", b"z\x0bZ", b"a aaa aaa", b"abc.Abc", b"a:::a",
            b"1.1a", b"11.1!", b"\x80a\x00A", b"\xff:\xff", b"0::a::a",
            b"abcde" * 9 + b" == " + b"abcde" * 11, b"a == b == c == c"]
    rows.extend(bytes(p) for n in range(6) for p in product(b"ab 1:", repeat=n))
    rng = random.Random(915)
    for size in (15, 16, 17, 18, 31, 32, 33, 80):
        for _ in range(10):
            word = bytes(rng.choices(b"aAb1", k=size))
            rows += [word+b" == "+word+b"a", b"a"+word+b" == "+word[:-1]+b"z",
                     word+b"::"+word.lower(), word+b"   "+word[1:]]
    for n in (2, 8, 9, 15, 16, 17, 31, 32, 60):
        for word in (b"a"*n, b"ab"*n, b"aAb"*n):
            rows += [word+b":"+word, b"  "+word+b":"+word+b"!", b"X"+word+b":"+word+b"1"]
    rows += [b"aa:aa!", b" aa:aa!", b" \x00a:a!", b"abb:bb", b"ab == ab"]
    data = b"\n".join(rows)
    patterns = (rb"(\w+) == \1", rb"(\w+)\s+\1\b", rb"\b(\w+)\s+\1\b", rb"(\w+)::\1",
                rb"(\w+)\.\1\b", rb"(\w+) != \1", rb"\b(\w+) = \1\b", rb"(\w+)-\1\b",
                rb"\b(\d+)\.\1\b", rb"([a-z]+)[ \t]+\1", rb"(\w+)\x00\1",
                rb"^(\w+):\1$", rb"\b(\w+)::\1", rb"(\w+)::\1$", rb"([\x80-\xff]+):\1",
                rb"^(\w+)\s+\1", rb"([0-9]+)Ab\1", rb"(\w+):a:\1", rb"([^:]+):\1",
                rb"(?<!\w)(\w+)\s+\1(?!\w)", rb"\b(?<= )(\w+):\1\b(?!:)",
                rb"(?<=a)(\w+):\1(?=a)", rb"(?<=ab)(\w+):\1(?=ab)", rb"(?<=a)(\w+):\1(?!a)",
                rb"(?<=a)(\w+):\1(?=a$)", rb"(?=aa:)(\w+):\1(?<=aa)", rb"(?<!a)([ab]+):\1(?!b)",
                rb"(?<=\x00)(\w+):\1(?=!)", rb"^(?!b)(\w+):\1(?<!b)$", rb"(?=a)^(\w+):\1$(?<=a)",
                rb"(?<![a-z])([ab]+):\1(?![a-z])", rb"(?<!\w)([ab]+):\1(?!1)", rb"(?<!1)(\d+):\1",
                rb"(?=(?:ab|a)+:)(\w+):\1(?=a*!)", rb"(?<= )(?=a(?=b|a))(\w+):\1(?=!?$)",
                rb"(?=.{1,20}$)(?!.*11)(\w+):\1(?!.*bb)", rb"(?<!\d)([aA1]+):\1(?!\d)",
                rb"(?=)(?=)(?=)(?=)(\w+):\1(?=)(?=)(?=)(?=)", rb"(?<=\b)(\w+) == \1(?=\b)",
                rb"(?=a)(\w+):\1(?=[ab]+!)", rb"(?<=a)([ab]+):\1(?=a(?<!b))")
    for i, pattern in enumerate(patterns):
        for flags in ("", "i", "v", "iv"):
            matcher = re.compile(pattern, re.ASCII | (re.I if "i" in flags else 0))
            expected = b"".join(b"%d:" % j + row + b"\n" for j, row in enumerate(rows, 1)
                                if bool(matcher.search(row)) != ("v" in flags))
            yield Case(f"repeat-{i}-{flags}", ("-Pn"+flags, "--", pattern), data, expected, int(not expected))
    put(root, b"ref", rb"(\w+) == \1"+b"\n")
    put(root, b"first", b"a == a\nb == b")
    put(root, b"last", b"abc == d\nabc == c\n")
    yield Case("repeat-ordered", ("-j2", "-PHcf", "ref", "last", "first"), stdout=b"last:1\nfirst:2\n")
    yield Case("repeat-list", ("-j2", "-Plf", "ref", "last", "first"), stdout=b"last\nfirst\n")
    yield Case("repeat-cross-read", ("-Pnc", "-f", "ref"), b"x"*65534+b" == x\n"*2, b"1\n")
    put(root, b"guard", rb"(?<!\w)(\w+) == \1(?!\w)"+b"\n")
    yield Case("repeat-guard-files", ("-j2", "-PHcf", "guard", "last", "first"), stdout=b"last:0\nfirst:2\n")
    yield Case("repeat-guard-list", ("-j2", "-Plf", "guard", "last", "first"), stdout=b"first\n")
    yield Case("repeat-guard-read", ("-Pnc", r"(?<= )(\w+) == \1(?!a)"), b" "*65534+b"x == x\n", b"1\n")
    yield Case("repeat-variable-left", ("-Pn", r"(?<=^a+ )(\w+):\1(?=!$)"),
               b"ba a:a!\na a:a!\naa a:a!\na b:b! ", b"2:a a:a!\n3:aa a:a!\n")
    # The longest width and width one fail. Visit interior borders of the final match.
    for width in (16, 17, 262144):
        word = b"ab"*width
        yield Case(f"repeat-borders-{width}", ("-Pc", r"(?<=ab)(\w+):\1(?=ab$)"),
                   word+b":"+word+b"\n"+word+b":"+word+b"!", b"1\n")
    yield Case("repeat-all-rejected", ("-Pc", r"(?<=x)(\w+):\1(?!z)"),
               b"a"*262144+b":"+b"a"*262144, b"0\n", 1)
    yield Case("repeat-limit", ("-Pq", r"(\w+):\1"), b"a"*(MAX-2)+b":a")
    yield Case("repeat-separator-limit", ("-Pc", r"(\w+)"+":"*32+r"\1"), b"x"+b":"*32+b"x", b"1\n")
    # Equal first bytes are insufficient. An earlier partial hit must not count
    # if the final letter before the separator kills every candidate.
    run = b"a"*524288+b"b"
    yield Case("repeat-overlap", ("-Pc", r"(\w+):\1"), run+b":"+run+b"\n"+run+b":"+run[:-1]+b"c", b"1\n")
    yield Case("repeat-overlap-fold", ("-Pic", r"(\w+):\1"), run.upper()+b":"+run, b"1\n")
    yield Case("repeat-no-lf", ("-Pc", r"(\w+)\s+\1\b"), b"x\n"*800, b"0\n", 1)
    for i, pattern in enumerate((r"(\w+)\1", r"(\w+)a\1", r"(\w+)\d+\1", r"(\d+):\2",
                                 r"(a+):\1", r"([a-z]+):\1x", r"(.*)-\1", r"(\w+):\1?",
                                 r"(\w+):\10", r"(\w+) "+":"*32+r"\1", r"(\w+)\n\1",
                                 r"(\w+)\s\1", r"(\w+)\s+:\1", r"(\W+):\1\b", r"(\w+)|\1",
                                 r"\b([^:]+):\1", r"(\w+)() \1", r"(\w+)\b\1", r"(?=(a))(\w+):\1",
                                 r"(?=\1)(\w+):\1", r"(?:a)(\w+):\1", r"(?=a)*(\w+):\1",
                                 r"(\w+):\1(?<=a(b))", r"(\w+):\1(?=\1)", r"(\w+):\1(?=a",
                                 r"(\w+):\1(?=a)?", r"(\w+):\1(?=a)|a", r"(?=a)"*9+r"(\w+):\1")):
        yield Case(f"repeat-error-{i}", ("-P", pattern), status=2)
    for i, flags in enumerate(("-FP", "-PE", "-Pif")):
        args = (flags, "ref", "-e", r"(\w+):\1") if i==2 else (flags, r"(\w+):\1")
        yield Case(f"repeat-exclusive-{i}", args, status=2)
    yield Case("repeat-fold-overlap", ("-Pi", r"([a-z]+)A\1"), status=2)


def separator_corpus():
    """Use identical ASCII inputs and arguments for lgrep, bgrep and a byte oracle."""
    rows = [b"", b"ba:ba", b"ab:ab", b"ba::ba", b"a:A", b"xy\txy", b"aa  aa",
            b"ba    BA", b"ba:b", b"aba:aba:abc", b"ba:ab ba:ba!", b"ab   ab!",
            b"bb:ba:ba", b"ab(ab", b"ba:.:ba", b"xBA:ba", b"1b:1b", b"ab:aba",
            b"12a12", b"12:a12", b"ab1ab", b"user_id:user_id", b"id:id", b"user:user", b"aa:ab:ba:ba"]
    rows.extend(bytes(row) for n in range(6) for row in product(b"ab: ", repeat=n))
    for n in (15, 16, 17, 31, 32, 33, 127):
        word = b"ba"*n
        rows.extend((word+b":"+word, word+b"::"+word.upper(),
                     word+b"   "+word, word+b":"+word[:-1]+b"x"))
    data = b"\n".join(rows)
    patterns = (
        rb"(\w+)(?<=a):\1", rb"(\w+):(?=b)\1", rb"(\w+)(?<=a):(?=b)\1",
        rb"(\w+)(?<!a):(?!=)(?!a)\1", rb"(\w+)(?=:b):(?<=a:)\1",
        rb"^(\w+)(?<=a)::(?=b)\1$", rb"\b(\w+)(?<=a):(?!a)\1\b",
        rb"(\w+)(?<!b)\s+(?=b)\1", rb"(\w+)(?=\s{2,})[ \t]+(?<!\t)\1",
        rb"(\w+)(?=:a|:b):(?=(?:a|b)+$)\1", rb"(\w+)(?<=id):(?=user)\1",
        rb"(?<=ba)(\w+)(?<=a):(?=b)\1(?=ba$)", rb"(\w+)(?=\()\((?<=\()\1",
        rb"(\w+)(?<=a):\.:(?=b)\1", rb"(\w+)(?=:(?=b)):(?<=a:)\1",
        rb"(?=b)(?!c)(\w+)(?<=a)(?=:):(?=b)(?<!c)\1(?<=a)(?!c)",
        rb"(\w+)\b:\b\1", rb"(\d+)\Ba\B\1", rb"(\d+)\b:a\B\1",
        rb"([ab]+)\B\d+\B\1", rb"(\w+)(?<=a)\b\s+\b(?=b)\1",
        rb"([ab]+)\b(?=:):(?<=:)\b\1", rb"(\d+)\ba\b\1", rb"([ab]+)\B:\B\1",
    )
    for i, pattern in enumerate(patterns):
        for flags in ("", "i", "v", "iv", "x", "ix"):
            matcher = re.compile(pattern, re.ASCII | (re.I if "i" in flags else 0))
            matches = matcher.fullmatch if "x" in flags else matcher.search
            expected = b"".join(b"%d:" % j + row + b"\n" for j, row in enumerate(rows, 1)
                                if bool(matches(row)) != ("v" in flags))
            yield Case(f"separator-{i}-{flags}", ("-Pn"+flags, "--", pattern),
                       data, expected, int(not expected))


def separator_tests(root):
    yield from separator_corpus()
    # Without a backreference the ordinary expression grammar still applies.
    yield Case("inner-ordinary", ("-Pn", r"(\w+):(?=a)"), b"b:a\nb:b\n", b"1:b:a\n")
    # Variable-width lookbehind, raw bytes and implementation limits.
    yield Case("inner-run", ("-Pn", r"(\w+)(?<=^b+a):(?=b)\1"),
               b"ba:ba\nbbba:bbba\naba:aba\nb:b", b"1:ba:ba\n2:bbba:bbba\n")
    yield Case("inner-nul", ("-Pn", r"([\x80-\xff]+)(?<=\xff)\x00(?=\xff)\1"),
               b"\x80\0\x80\n\xff\0\xff\n", b"2:\xff\0\xff\n")
    yield Case("inner-fragment", ("-Pc", r"(\w+)(?<=a)::(?=b)\1"),
               b" "*65533+b"ba::ba\nb::b\n", b"1\n")
    word = b"ba"*32768
    yield Case("inner-borders", ("-Pc", r"(?<=ba)(\w+)(?<=a):(?=b)\1(?=ba$)"),
               word+b":"+word+b"\n"+word+b":"+word+b"x", b"1\n")
    put(root, b"inside", rb"(\w+)(?<=a):(?=b)\1"+b"\n")
    put(root, b"one", b"ba:ba\na:a")
    put(root, b"two", b"b:b\nba:ba\nBA:BA")
    yield Case("inner-workers", ("-j2", "-PHicf", "inside", "two", "one"),
               stdout=b"two:2\none:1\n")
    for i, pattern in enumerate((
            r"(\w+)\b*:\1", r"(\w+):\B?\1", r"(\w+)\b\b:\1", r"(\w+):\b:\1",
            r"(\w+)(?=a)\1", r"(\w+)(?=a)a\1", r"(\w+):(?=a):\1",
            r"(\w+)(?:a):\1", r"(\w+):(?:a)\1", r"(\w+)(?=(a)):\1",
            r"(\w+):(?=\1)\1", r"(\w+)(?=a)*:\1", r"(\w+):(?=a)?\1",
            r"(\w+)\s+(?=a)b\1", r"(\w+):(?=a\1", r"(\w+):(?=a)\2",
            r"(\w+)"+r"(?=a)"*4+":"+r"(?=b)"*5+r"\1")):
        yield Case(f"inner-error-{i}", ("-P", pattern), status=2)


def lookarounds(root):
    """Exercise both directions, including nested tests and the end position."""
    rows = [b"", b"fn name()", b"abc", b"impl<T> for T", b"fn f(&self)", b"unsafe fn test_a()",
            b"pub unsafe fn x()", b"xpub fn z_test()", b"a::b", b"///TODO", b"// TODO",
            b"//foo", b"xunsafe fn b()", b"Aab", b"\0ab", b"b\xff", b"a)b", b"ABababa",
            b"baabb", b"abab!", b"ad abb", b"aaa ba", b"(a", b"abc", b"aaab", b"ba\0",
            b"abab", b"ab", b"aa", b"\xffb", b"abb", b"a:b", b"baab", b"a\rb"]
    rows.extend(bytes(p) for n in range(6) for p in product(b"ab 1", repeat=n))
    rows.append(b"pub fn last()")
    data = b"\n".join(rows)
    patterns = (
        rb"(?<=fn )\w+", rb"pub(?= fn )", rb"(?<!pub )fn \w+", rb"fn (?!test_)\w+\(",
        rb"(?<=fn )\w+(?=\(&self\b)", rb"\bimpl(?=<[^>]+>)", rb"//(?=.*TODO)", rb"//(?!/)[^\n]+",
        rb"(?<![A-Za-z0-9_])unsafe\b", rb"impl(?!\s+.*\bfor\b)\s+\w+", rb"\bpub (?=(?:unsafe )?fn )\w+",
        rb"fn (?=[a-z_]+\()(?!.{0,16}_test\b)\w+", rb"(?=aa)a", rb"(?<!a)ab", rb"(?=a|b)a.",
        rb"(?<=a|b)(?!ab)\w", rb"(?<=^a)b(?=$)", rb"(?<!ab)(?:a|b)(?!.+a$)", rb"(?=a.*b)a+(?!.*b$)",
        rb"^(?=.*a)(?!.*bb)(?=.*b).+$", rb"(?<=a(?=b))b", rb"a(?=b(?<=ab))b", rb"(\w(?=a)){2}",
        rb"(?=(a?)*b)a", rb"(?=a|^$)", rb"(?=.{0,3}\b)a", rb"(?<!\w )a(?=\W|$)", rb"(?<=[ab])ba",
        rb"\baba(?!b)", rb"(^| )(?=ab)ab|(?<= )b", rb"a(?=(ab|a){1,3}b)a", rb"\Bba(?=\b)",
        rb"(?=\b)\w", rb"a(?=b$)|b(?<!b)", rb"(?=a(?=b)b)\w+", rb"(?<=ab)(?<!bb)$",
        rb"(?<!a)b(?=a)|a(?=b)c", rb"(?<=\x00)a", rb"(?=[ab]+!)a", rb"(?=[ab]+b)a", rb"(?!a)$",
        rb"[()](?=a)", rb"[]()](?=b)", rb"\((?=a)", rb"(?=(?:ab)?ba)b", rb"(?=)(?<!a)",
        rb"(?!)(?=a)", rb"(?=ab)ab(?=a)b", rb"(?=a)(?=a)(?=a)(?=a)(?=a)(?=a)(?=a)(?=a)a",
        rb"a(?=a.*b)(?=(?:aa|a)*b)a", rb"(?=a(?=a+b)a+b)a", rb"(?=ab(?<=ab))a", rb"(?:ab){2}(?=!)",
        rb"(?=a.*b)ab|(?=a.*a)ab", rb"(?!.*b)(?=a)a", rb"(?<=aa)(?=b| )", rb"(?<=[ab])(?=a.*b)a",
    )
    for i, pattern in enumerate(patterns):
        for flags in ("", "i", "v"):
            pat = re.compile(pattern, re.ASCII | (re.I if "i" in flags else 0))
            expected = b"".join(b"%d:" % j + row + b"\n" for j, row in enumerate(rows, 1)
                                if bool(pat.search(row)) != ("v" in flags))
            yield Case(f"look-{i}-{flags}", ("-Pn"+flags, "--", pattern), data, expected, int(not expected))
    yield Case("look-cross-read", ("-Pc", r"(?<=fn )\w+(?=\()"),
               b"x"*65534+b"fn first()\nfn last()", b"2\n")
    yield Case("look-plain", ("-P", "a"), b"ab", b"ab\n")
    yield Case("look-no-restart", ("-Pc", r"(?=a.*b)a"), b"a"*524288, b"0\n", 1)
    yield Case("look-run", ("-Pc", r"(?=[ab]+!)b"), b"a"*524288+b"!b", b"0\n", 1)
    yield Case("look-end", ("-Pc", r"(?<=a)(?!.)$"), b"a"*MAX, b"1\n")
    yield Case("look-scratch", ("-Pc", r"(?=[ab]*a[ab]{11}z)a"),
               bytes(random.Random(912).choices(b"ab", k=32000))+b"a"*12+b"z", b"1\n")
    yield Case("look-variable-behind", ("-Pn", r"b(?<=^a+b)c"), b"bc\nabbc\naaabc\nabc", b"3:aaabc\n4:abc\n")
    put(root, b"ahead", b"bg\nba\naa\n")
    put(root, b"behind", b"b\naba\n")
    yield Case("look-workers", ("-j2", "-PHc", r"(?=b.+)b", "ahead", "behind"), stdout=b"ahead:2\nbehind:1\n")
    for i, pattern in enumerate((r"(?=a", r"(?!a)*", r"(?<!a)+", r"(?=a){0}", r"(?<a>b)", r"(?b)",
                                 r"(?i)a", r"(?=a)"*9+"a", r"(?=a)\1", r"(?=a)[", r"(?<", r"[\\")):
        yield Case(f"look-error-{i}", ("-P", pattern), status=2)


def alternatives(root):
    """Paths through the compiled graph can merge, repeat or consume no literal."""
    rows = [b"q" * 65534 + b"ab", b"b", b"aab", b"abc", b"b!ab!", b"abc abc!", b"zz",
            b"TODO! FIXME", b"__TODO", b" TODO", b"foo ;", b"foo a;", b"foo aa", b"foo ax;",
            b" /// Test", b"//! Ab", b"   /// Nope", b"aaab\tB1", b"\0ab", b"\xffaa",
            b"A" * 32 + b"C", b"\t\t", b"q" * 1024 + b"!", b"xyxy!", b"ba" * 128]
    rows.extend(bytes(seq) for n in range(5) for seq in product(b"ab_! \xff", repeat=n))
    rows.extend([b"\t" * 65534 + b"//! OK", b"ab", b"b!", b"TODO"])
    data = b"\n".join(rows)
    patterns = [
        rb"a|ab|ba", rb"ab|b|ab|a", rb"TODO|FIXME|HACK", rb"^(ab|b)$", rb"^a|b$",
        rb"\b(ab|b)\b", rb"(a|b)\B", rb"\B(a|b)\b", rb"\b(a|b)\B", rb"(ab|a)\bb",
        rb"\B\B(a|b)", rb"$(aa|a)", rb"(ab|ba)^", rb"(a|a?a)\b", rb"^[(]*(ab|b)[a-z]",
        rb"^[ \t]*(///|//!) [A-Z]", rb"^[a]*(ab|bb)", rb"^[^!]*(a|b)[^ab]", rb"^(a|b|)$",
        rb"(foo|use) [a-z_]+;", rb"(a|b)[ab]+!", rb"(a|b)[a-z]+a", rb"(a|b)\s+!",
        rb"(a|b)[^x]", rb"(a|b)\s+\x0a", rb"((a|b)|a!)(b|!)", rb"([bc]*|[bc]+)a!",
        rb"[bc]*(ab|ba)", rb"([bc]*|)a", rb"((x|y)?|xy)+!", rb"(a|b){2,3}!",
        rb"(a|b)*", rb"(a|b)+", rb"([ab]|ba)", rb"a|(b|c)*", rb"a|\xff\x00", rb"\x00ZERO|b",
        rb"(a|b)\x0a", rb"\xff(a|b)", rb"(\b|\B)a", rb"(a|b)\b$", rb"(a|b).!",
        rb"A{32}B|b", rb"A{33}|a", rb"(a|b)(a|b)(a|b)(a|b)", rb"(a|b){5}",
        b"|".join(f"k{i}".encode() for i in range(16)) + b"|TODO",
    ]
    for i, pattern in enumerate(patterns):
        matcher = re.compile(pattern, re.ASCII)
        expected = b"".join(b"%d:" % j + row + b"\n" for j, row in enumerate(rows, 1) if matcher.search(row))
        yield Case(f"alternatives-{i}", ("-En", pattern), data, expected, int(not expected))
    for i, pattern in enumerate((rb"(a|b)(?=!)", rb"(?<!x)(ab|ba)", rb"a(?!a)|b(?=a)", rb"(?=ab|b)(ab|b)")):
        matcher = re.compile(pattern, re.ASCII)
        expected = b"".join(row + b"\n" for row in rows if matcher.search(row))
        yield Case(f"alternatives-assertion-{i}", ("-P", pattern), data, expected, int(not expected))
    pats = (rb"ab|ba", rb"^foo", rb"TODO$", rb"\xffb")
    want = b"".join(row + b"\n" for row in rows if any(re.search(p, row) for p in pats))
    args = tuple(a for p in pats for a in ("-e", p))
    yield Case("alternatives-many", ("-E", *args), data, want)
    for i in range(8):
        put(root, f"alt{i}".encode(), data)
    for j in (1, 4):
        yield Case(f"alternatives-workers-{j}", ("-Eh", f"-j{j}", *args, *(f"alt{i}" for i in range(8))),
                   stdout=want * 8)


def recursive(root):
    project = root / "tree"
    for sub in (".git", "a", "b", "skip", "b/c"):
        (project / sub).mkdir(parents=True)
    members = [
        b".dot", b"a/one", b"a/two", b"a.rs", b"b/.local", b"b/c/x.rs",
        b"b/one", b"b/two", b"file", b"line\nbreak", b"skip/item", b"\xff",
    ]
    for name in reversed(members):
        put(project, name, b"no\nhit hit" if name != b"file" else b"no")
    put(project, b".gitignore", b"skip/\n**/two\n*.rs\n")
    put(project, b".ignore", b"!*.rs\n/a/one\n!a/two\n!b/two\n")
    put(project, b".rgignore", b"!/a/one\nb/two\n")
    put(project, b"a/.ignore", b"one\ntwo\n")
    put(project, b"b/.gitignore", b"one\n")
    (project / "alias").symlink_to("a/one")
    (project / "loop").symlink_to(".")
    (project / "dangling").symlink_to("missing")
    os.mkfifo(project / "pipe")
    chosen = [b"a/one", b"a.rs", b"b/c/x.rs", b"file", b"line\nbreak", b"\xff"]
    hits = [x for x in chosen if x != b"file"]

    def names(selection, sep=b"\n"):
        return b"".join(b"tree/" + x + sep for x in selection)

    for j in (1, 2, 4, 16):
        workers = f"-j{j}"
        yield Case(f"tree-order-{j}", ("--files", workers, "tree/"), stdout=names(chosen))
        yield Case(f"tree-list-{j}", ("-rl0", workers, "hit", "tree"), stdout=names(hits, b"\0"))
        yield Case(f"tree-numbers-{j}", ("-rEn", workers, "^h.t", "tree"),
                   stdout=names(hits, b":2:hit hit\n"))
        yield Case(f"tree-count-{j}", ("-rc", workers, "hit", "tree"),
                   stdout=b"".join(names([x], b":0\n" if x == b"file" else b":1\n") for x in chosen))
    yield Case("tree-assert", ("--recursive", "-Ph", "hit(?= )", "tree"), stdout=b"hit hit\n" * len(hits))
    yield Case("tree-ref", ("-rPl", r"(\w+) \1", "tree"), stdout=names(hits))
    yield Case("tree-no-ignore", ("--files", "--no-ignore", "tree"),
               stdout=names([x for x in members if b"." not in [y[:1] for y in x.split(b"/")]]))
    yield Case("tree-no-vcs", ("--files", "--no-ignore-vcs", "tree"),
               stdout=names(chosen[:3] + [b"b/one"] + chosen[3:-1] + [b"skip/item", b"\xff"]))
    hidden = [b".gitignore", b".ignore", b".rgignore", b"a/.ignore", b"b/.gitignore"]
    yield Case("tree-hidden", ("--files", "--hidden", "--null", "tree"),
               stdout=names(sorted(chosen + hidden + [b".dot", b"b/.local"], key=lambda x: x.split(b"/")), b"\0"))
    yield Case("tree-all", ("--files", "--hidden", "--no-ignore", "tree"),
               stdout=names(sorted(members + hidden, key=lambda x: x.split(b"/"))))
    yield Case("tree-whitelist", ("--files", "-g*.rs", "-g", "!a.rs", "tree"), stdout=names([b"b/c/x.rs"]))
    yield Case("tree-cli", ("--files", "--glob", "tree/**/two", "-g!tree/a/**", "tree"), stdout=names([b"b/two"]))
    yield Case("tree-blacklist", ("--files", "-g!b/", "tree"), stdout=names(chosen[:2] + chosen[3:]))
    yield Case("tree-explicit", ("--files", "tree/.dot", "tree", "tree/b/one"),
               stdout=names([b".dot"] + chosen + [b"b/one"]))
    yield Case("tree-quiet", ("-rq", "hit", "tree"))
    yield Case("tree-no-match", ("-r", "never", "tree"), status=1)
    yield Case("tree-empty", ("--files", "tree/.git"), status=1)
    for i, args in enumerate([("--files", "-e", "a"), ("-0", "x"), ("--hidden", "x"),
                              ("--files", "-g"), ("--files", "--glob"), ("--files", "-g", ""),
                              ("--files", "-g", "[z-a]"), ("--files", "tree/alias"),
                              ("--files", "tree/loop/"), ("--files", "tree/pipe"),
                              ("--files", "tree/file/"), ("--files", "missing-root")]):
        yield Case(f"tree-error-{i}", args, status=2)
    sub = root / "scope"
    sub.mkdir()
    for name in [b"a3", b"a5", b"x", b"#file", b"!file", b"name ", b"b.2", b"o"]:
        put(sub, name, b"x")
    put(sub, b".gitignore", b"x\n")
    put(sub, b".ignore", b"\xef\xbb\xbf# note\r\na[1-4]  \r\n\\#file\n\\!file\nname\\ \nb.?\n[!ax]")

    yield Case("no-git", ("--files", "scope"), stdout=b"scope/a5\nscope/x\n")
    yield Case("require-git", ("--files", "--no-require-git", "scope"), stdout=b"scope/a5\n")
    yield Case("implicit-root", ("--files", "-g", "tree/a.rs"), stdout=b"tree/a.rs\n")
    for i, body in enumerate([b"[a", b"[a-\\", b"t\n" * 65537, b"#" * (4194304 + 1)]):
        put(sub, b".ignore", body)
        yield Case(f"tree-rule-limit-{i}", ("--files", "scope"), status=2)
    put(sub, b".ignore", b"")
    deep = "scope/" + "d/" * 160
    (root / deep).mkdir(parents=True)
    put(root, (deep + "item").encode(), b"yes")
    yield Case("tree-deep", ("-rl", "yes", "scope"), stdout=(deep + "item\n").encode())
    wide = root / "wide"
    wide.mkdir()
    paths = [f"wide/{i:05d}-abcdefghijk" for i in range(2200)]
    for path in reversed(paths):
        (root / path).touch()
    yield Case("tree-multiple-packets", ("--files", "-j4", "wide"),
               stdout=("\n".join(paths) + "\n").encode())


def limits(root):
    for n in (MAX - 1, MAX, MAX + 1):
        payload = b"a" * (n - 1) + b"x"
        allowed = n <= MAX
        yield Case(f"record-{n}", ("-c", "x"), payload + b"\n", b"1\n" if allowed else b"",
                   0 if allowed else 2)
        yield Case(f"unterminated-{n}", ("-c", "x"), payload, b"1\n" if allowed else b"",
                   0 if allowed else 2)
        put(root, b"large", payload)
        yield Case(f"pattern-{n}", ("-f", "large"), b"x\n", status=1 if allowed else 2)
    put(root, b"half", b"a" * (MAX // 2))
    yield Case("total-pattern-bytes", ("-f", "half", "-f", "half"), b"x\n", status=1)
    yield Case("total-pattern-over", ("-f", "half", "-f", "half", "-e", "x"), b"x\n", status=2)
    rows = b"".join(f"p{i:04d}\n".encode() for i in range(4096))
    put(root, b"many", rows)
    yield Case("max-pattern-count", ("-f", "many"), b"p4095\n", b"p4095\n")
    yield Case("pattern-count-over", ("-e", "extra", "-f", "many"), b"extra\n", status=2)
    put(root, b"over", rows + b"extra")
    yield Case("pattern-file-over", ("-f", "over"), b"extra\n", status=2)


def fragmented(command, payload, options):
    """Feed each byte only after the prior byte has left the kernel pipe."""
    reader, writer = os.pipe()
    with os.fdopen(reader, "rb") as src, os.fdopen(writer, "wb", buffering=0) as sink:
        with subprocess.Popen(command, stdin=src, stdout=subprocess.PIPE, **options) as child:
            try:
                end = time.monotonic() + 10
                for byte in payload:
                    sink.write(bytes([byte]))
                    while fcntl.ioctl(reader, termios.FIONREAD, bytes(4)) != bytes(4):
                        if time.monotonic() >= end or child.poll() is not None:
                            raise AssertionError("input was not consumed")
                        time.sleep(0.001)
                sink.close()
                out, err = child.communicate(timeout=10)
            except BaseException:
                child.kill()
                raise
            return subprocess.CompletedProcess(command, child.returncode, out, err)


def execute(prefix, root, case):
    command = [*prefix, *case.arguments]
    options = dict(cwd=root, stderr=subprocess.PIPE, env={"PATH": os.defpath, "LC_ALL": "C"})
    if case.channel == "fragmented":
        return fragmented(command, case.stdin, options)
    if case.channel in ("closed", "full"):
        if case.channel == "closed":
            read_end, write_end = os.pipe()
            os.close(read_end)
            stream = os.fdopen(write_end, "wb")
        else:
            stream = open("/dev/full", "wb")
        with stream:
            return subprocess.run(command, input=case.stdin, stdout=stream, timeout=10, **options)
    return subprocess.run(command, input=case.stdin, stdout=subprocess.PIPE, timeout=45, **options)


def description(data):
    if len(data) <= 96:
        return repr(data)
    return f"{len(data)} bytes, sha256={sha256(data).hexdigest()}, prefix={data[:40]!r}"


def verify(result, case):
    if result.returncode != case.status:
        raise AssertionError(f"exit {result.returncode}, expected {case.status}, stderr {description(result.stderr)}")
    if case.status == 2 and not result.stderr.strip():
        raise AssertionError("expected an error diagnostic on stderr")
    if case.channel in ("full", "closed"):
        return
    if case.channel in ("help", "version"):
        if b"lgrep" not in result.stdout.lower():
            raise AssertionError("expected the tool name on stdout")
        if case.channel == "version" and not any(b in range(48, 58) for b in result.stdout):
            raise AssertionError("expected a version number on stdout")
        return
    if result.stdout != case.stdout:
        raise AssertionError(f"stdout {description(result.stdout)}, expected {description(case.stdout)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--emulate", action="store_true", help="use qemu-aarch64-static")
    parser.add_argument("--bgrep", type=Path, help="also replay the whole-line and separator corpora with a trusted Blood binary")
    parser.add_argument("--full", action="store_true", help="also exercise 16 MiB and 4096-pattern boundaries")
    args = parser.parse_args()
    target = args.binary.resolve(strict=True)
    command = [target]
    if args.emulate:
        emulator = shutil.which("qemu-aarch64-static")
        if not emulator:
            parser.error("qemu-aarch64-static is unavailable")
        command.insert(0, emulator)
    failed = []
    count = 0
    with tempfile.TemporaryDirectory(prefix="lgrep-check-") as tmp:
        root = Path(tmp)
        groups = [basic, whole_lines, unicode_search, files, projections, errors, ordered_files]
        if args.full:
            groups.extend([expressions, backreferences, separator_tests, lookarounds, alternatives, recursive, limits, zstandard, gzip_streams])
        for group in groups:
            for case in group(root):
                count += 1
                try:
                    verify(execute(command, root, case), case)
                except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
                    print(f"{case.name}: {exc}", file=sys.stderr)
                    failed.append(case.name)
        if args.bgrep:
            peer = args.bgrep.resolve(strict=True)
            checks = 0
            for case in whole_corpus():
                # Blood uses regular expressions by default. Its -E sets encoding.
                if case.arguments[0] == "-xE":
                    case = replace(case, arguments=("-x", case.arguments[1]))
                verify(execute([peer], root, case), case)
                checks += 1
            separators = 0
            for case in separator_corpus():
                verify(execute([peer], root, case), case)
                separators += 1
            print(json.dumps(dict(scored=False, separator_checks=separators,
                                  bgrep_sha256=sha256(peer.read_bytes()).hexdigest(),
                                  whole_line_checks=checks)))
    print(json.dumps(dict(scored=False, host=platform.machine(), binary_sha256=sha256(target.read_bytes()).hexdigest(),
                          mode="supplemental_emulation" if args.emulate else "host",
                          full=args.full, checks=count, failed=failed,
                          permission_covered=os.geteuid() != 0)))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())

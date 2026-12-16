"""Deterministic UTF-8 byte positions and fresh Rune word captures."""
from hashlib import sha256
from itertools import product
from random import Random
from struct import pack
from subprocess import run

PLAIN = (
    "", "a", "  ", "alpha beta  gamma ", " \t  first...  next\t\t",
    "foo.bar:baz_1/x@y", "3.14:5 ٣.٣ 1,234", "a․b﹒c．d︓e﹕f：g",
    "can't won’t e\u0301te\u0301", "a\n  b\n\n c", "x\r\n\r\ny", "a \r\n b",
    "x\u00a0y\u2003?!!\u200bz", "a\u2028b\u2029c", "\0a\0b", "אב' ג\"ד ה:",
    "हिन्दी क्षत्रिय", "العربيةُ ١٢٣", "αβ γδ Привет_мир", "가나다 한글",
    "A中.Bあc", "🌈👩🏾\u200d💻!🇫🇷🇨🇦 1️⃣", "x\u200dⓂb", "a.\u200d🙂",
    "a\u200d\U0001f1ae", "\u0301a\u0300b", "a" + " "*64 + "b",
)
COMPLEX = (
    "東京大学 日本語のテスト", "中文测试 北京大学", "今日は晴れ。東京へ行く",
    "你好世界! abc中文123", "あいうえお カタカナ", "ภาษาไทยทดสอบ",
    "ສະບາຍດີລາວ", "မြန်မာစာ", "ភាសាខ្មែរ", "ไทย中文日本語", "漢字。かな\nไทย",
)


def positions(text, full):
    data = text.encode()
    for i in range(len(text)+1):
        at = len(text[:i].encode())
        for anchor in sorted({0, at, len(data)} if full else {at}):
            yield data, anchor, at, full


def samples(complex_text=False):
    for text in COMPLEX if complex_text else PLAIN:
        yield from positions(text, 1)
    if not complex_text:
        for triple in product("aא1_🇦 \r\n\u0301\u200d'\".:,🙂", repeat=3):
            yield from positions("".join(triple), 0)


def corpus(path):
    for line in path.read_text().splitlines():
        codes = line.partition("#")[0].split()[1::2]
        if codes:
            yield from positions("".join(chr(int(c, 16)) for c in codes), 0)


def capture(exe, rows, platform="linux"):
    request = pack("<I", len(rows)) + b"".join(
        pack("<4i", len(data), anchor, at, full)+data for data, anchor, at, full in rows)
    out = run([exe, platform], input=request, capture_output=True, check=True, timeout=90).stdout
    if len(out) != sum(16+96*r[3] for r in rows):
        raise ValueError("short Rune capture")
    return out


def dictionary_corpus(path):
    import re
    for line in path.read_text().splitlines():
        sample = line.partition("#")[0].strip().replace("|","")
        if sample:
            text = re.sub(r"\\u\{([\da-fA-F]+)\}",lambda m: chr(int(m[1],16)),sample)
            yield from positions(text,0)


def extra(folder,version):
    name = "WordBreakTest_17.txt" if version == 17 else "WordBreakTest.txt"
    yield from corpus(folder/name)
    yield from dictionary_corpus(folder/"WordBreakDictionary.txt")
    for line in (folder/"WordBreakRandomTest_17.txt").read_text().splitlines():
        codes = line.partition("#")[0].split()[1::2]
        if codes:
            text = "".join(chr(int(c,16)) for c in codes)
            for i in (0,len(text)//3,len(text)//2,len(text)):
                at = len(text[:i].encode())
                yield text.encode(), at, at, 0


def mixed():
    # Combine incomplete dictionary prefixes, script changes and marks.
    # Keep a fixed sequence so the two versions see identical bytes.
    alphabets = (
        "ab1_\r\n\t. :אב\u0301\u200d\u200c🙂🇦Ⓜ\u2028'\".,:",
        "中今ああกาีดခင်日本か\u0301あษิไผកក្م🇦.._\u200d\u200c🇨",
        "字大学人中国今天の言ですこひら日本語我大家好こんにちは。",
        "ภาษาไทยผมรักคุณไก่ที่มาแล้ว",
        "ខ្ញុំស្រឡាញ់អ្នកမြန်မာစာ",
    )
    rng = Random(1878)
    for i in range(7500):
        text = "".join(rng.choices(alphabets[i % len(alphabets)], k=rng.randint(3,15)))
        at = len(text[:rng.randrange(len(text)+1)].encode())
        yield text.encode(), at, at, int(i < 1200)


FROZEN = {
    17: ("ac389fd721a8877d83b39e3d54a48cafeec5e29fa3b10b4de7ca6627fe28544b",
         "aa3d91738a440466378cad297041f726e6126520877fa28a5b8a250d700d01e2",
         "b0ffd0c3493ef5decf441fb981f89987298ffad2e526e272a94eaa24d9e12bd9",
         "38fe96e96f1df3e9535a9f07943d54a2ae4f613af15502851c28e27fa7f43c66"),
    18: ("2d8ff21324cc9ef041188875d4d10981c14f765a541f61229f910fe5512f7527",
         "aa3d91738a440466378cad297041f726e6126520877fa28a5b8a250d700d01e2",
         "7e82b84f81761da0cd2959fc2cdad664f5ff1cee210bad6dd7b4e5d4a55fe59a",
         "3442df6812d648fed4595b92bf19ca7d4637867b29774b725f81a1be9a297901"),
}


# KeyPlatform order in field/key.kn. The Windows and Linux captures
# are identical for these chords and are replayed independently.
PLATFORMS = ("linux", "mac", "windows")
MAC = {
    17: ("de183e1344949ea273a08d8f205a867622b33871a4b6eeea391b62c2d1d96528",
         "4fb59b9194894b0ca251cca1c3c5473c52a3e5a09de19232181874b738307c7f",
         "44bce66c1fe50f967ae1e05bcaba96541f5f7f744e52b9e127f3ba23d92769bf",
         "f4cb1176a494f8d38cfa90780e67c7da77cd692656643f98734ef9a178f6444b"),
    18: ("30f42a8c3c3c30f47389cef9db78d8f8f849f4a6980a72dc20e7129914bc5b42",
         "4fb59b9194894b0ca251cca1c3c5473c52a3e5a09de19232181874b738307c7f",
         "7a53557312437b6f13b35fea861d258b90e650afe9d91dc99bc91322e57eb6a8",
         "af9eaf3901051972fee44550c2a1aaa93e747928ed1a7f1de4421ae6229b22ba"),
}


def groups(version, dictionary, folder, platform="linux"):
    if platform not in PLATFORMS:
        raise ValueError(platform)
    digests = (MAC if platform == "mac" else FROZEN)[version]
    yield list(samples()), digests[0]
    if dictionary:
        yield list(samples(True)), digests[1]
        yield list(mixed()), digests[3]
        if folder:
            yield list(extra(folder,version)), digests[2]


def verify_rust(exe, version, folder=None):
    for platform in PLATFORMS:
        for rows, digest in groups(version, True, folder, platform):
            data = capture(exe, rows, platform)
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Rune word capture changed for {platform}, {version}, {len(rows)} rows")

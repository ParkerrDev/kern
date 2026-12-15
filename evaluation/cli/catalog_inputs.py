"""Fixed-string pattern files drawn from Unicode 16 and CLDR 46, with an ordered oracle."""
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from evaluation.cli import folding, paired

SOURCES = {
    "UnicodeData.txt": ("https://www.unicode.org/Public/16.0.0/ucd/UnicodeData.txt",
                        "ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f"),
    "cldr-46.zip": ("https://www.unicode.org/Public/cldr/46/core.zip",
                    "fbce9c2275862ad26668fb34783fe6c339f3d92ddfeb5a10a1775fb58181a15d"),
}
LOCALES = "en es de fr ar uk el tr ja zh ko hi ta th pl ru he vi".split()
# A named subset restricts the pattern pool only. Every query scans its entire file.
JOBS = {
    **{f"codes{n}": ("ucd", n, "codes") for n in (64, 512, 1024, 4096)},
    **{f"names{n}": ("ucd", n, "names") for n in (64, 256)},
    "latin": ("locales", 64, "es fr de vi"),
    "east": ("locales", 64, "ja zh ko"),
    "cyrillic": ("locales", 64, "uk ru"),
    "rtl": ("locales", 64, "ar he"),
    "mixed": ("locales", 256, "all"),
    "exclude": ("locales", 64, "all"),
}


def commands(jobs=JOBS):
    result = {}
    for key, (source, _, _) in jobs.items():
        flags = ["-j1", "-Fi", *(["-v"] if key == "exclude" else []), "-f", "/patterns/" + key]
        other = ["--no-config", "--color", "never", "-a", *flags]
        result[key] = dict(stdin=source, SlopLang=["/lgrep", "--unicode", *flags],
                           Previous=["/previous", "--unicode", *flags],
                           Blood=["/bgrep", *other], ripgrep=["/rg", *other])
    return result


def local_names(archive):
    with ZipFile(archive) as files:
        for language in LOCALES:
            root = ElementTree.fromstring(files.read(f"common/main/{language}.xml"))
            for group in ("languages", "scripts", "territories"):
                for entry in root.findall("./localeDisplayNames/" + group + "/*"):
                    if entry.text and "alt" not in entry.attrib:
                        yield language, group, entry.attrib["type"], entry.text


def choose(pool, n, family):
    """Use a stable hash order, so larger sets include their smaller counterparts."""
    def order(word):
        return sha256((family + "\0" + word).encode()).digest(), word
    words = sorted(set(pool), key=order)[:n]
    if len(words) != n or any(not word or "\n" in word or "\r" in word for word in words):
        raise ValueError(f"bad pattern file for {family}")
    return words


def matching(rows, words, mapping, invert):
    # A trie over Unicode scalars, independent of the byte filters used by lgrep.
    trie = {}
    for word in words:
        node = trie
        for char in word.translate(mapping):
            node = node.setdefault(char, {})
        node[None] = True

    def contains(text):
        for start, char in enumerate(text):
            node = trie.get(char)
            pos = start + 1
            while node:
                if None in node:
                    return True
                if pos == len(text):
                    break
                node = node.get(text[pos])
                pos += 1
        return False

    for line in rows:
        if contains(line.translate(mapping)) != invert:
            yield line.encode()


def inputs(root):
    for name, (url, digest) in SOURCES.items():
        if paired.digest(Path("build") / name) != digest:
            raise ValueError(f"expected {url} in build/{name}")
    raw = Path("build/UnicodeData.txt").read_bytes()
    localized = list(local_names("build/cldr-46.zip"))
    (root / "ucd").write_bytes(raw)
    (root / "locales").write_bytes(b"".join(("\t".join(row) + "\n").encode() for row in localized))
    ucd = [line.split(";", 2) for line in raw.decode().splitlines()]
    pools = {"codes": (r[0].lower() + ";" for r in ucd),
             "names": (r[1].lower() for r in ucd if not r[1].startswith("<"))}
    pools = {key: list(values) for key, values in pools.items()}
    mapping = folding.reference()
    patterns = root / "patterns"
    patterns.mkdir()
    files, fixture = {}, {}
    for name in ("ucd", "locales"):
        source = root / name
        rows = source.read_bytes().decode().splitlines(keepends=True)
        if any(not row.endswith("\n") for row in rows):
            raise ValueError("expected complete LF records")
        files[name] = dict(size=source.stat().st_size, rows=len(rows), sha256=paired.digest(source),
                           case_sha256=paired.digest(folding.DATA))
        for key, (file, n, family) in JOBS.items():
            if file != name:
                continue
            pool = pools[family] if file == "ucd" else (
                r[-1] for r in localized if family == "all" or r[0] in family.split())
            words = choose(pool, n, family)
            path = patterns / key
            path.write_bytes(("\n".join(words) + "\n").encode())
            result = b"".join(matching(rows, words, mapping, key == "exclude"))
            fixture[key] = dict(count=result.count(b"\n"), sha256=sha256(result).hexdigest(),
                                patterns=n, pattern_sha256=paired.digest(path))
    return files, fixture

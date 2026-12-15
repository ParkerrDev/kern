"""Reserved searches of localized symbol names and keywords from CLDR 46."""
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from evaluation.cli import catalog_inputs, folding, paired

LANGUAGES = "ja ko zh hi th ta ka el ar ru fr en".split()
JOBS = {
    **{lang: ("annotations", 64, lang) for lang in LANGUAGES},
    "small": ("annotations", 32, "ja"),
    "mixed": ("annotations", 256, "all"),
    "symbols": ("annotations", 128, "symbols"),
    "exclude": ("annotations", 64, "all"),
}


def commands():
    return catalog_inputs.commands(JOBS)


def records(archive, languages):
    for lang in languages:
        tree = ElementTree.fromstring(archive.read(f"common/annotations/{lang}.xml"))
        for item in tree.findall("./annotations/annotation"):
            kind = item.get("type", "keywords")
            row = lang, item.attrib["cp"], kind, item.text
            if any(not x or any(c in x for c in "\t\r\n") for x in row):
                raise ValueError(f"invalid annotation in {lang}")
            yield row


def select(rows, count, family):
    if family == "symbols":
        pool = (symbol for _, symbol, _, _ in rows)
    else:
        pool = (text for lang, _, kind, text in rows if kind == "tts" and family in (lang, "all"))
    return catalog_inputs.choose(pool, count, family)


def inputs(root):
    name = "cldr-46.zip"
    url, digest = catalog_inputs.SOURCES[name]
    path = Path("build") / name
    if paired.digest(path) != digest:
        raise ValueError(f"expected {url} in {path}")
    with ZipFile(path) as archive:
        rows = list(records(archive, LANGUAGES))
    lines = ["\t".join(row) + "\n" for row in rows]
    source = root / "annotations"
    source.write_bytes("".join(lines).encode())
    files = {"annotations": dict(size=source.stat().st_size, rows=len(rows), sha256=paired.digest(source),
                                 case_sha256=paired.digest(folding.DATA))}
    mapping = folding.reference()
    patterns = root / "patterns"
    patterns.mkdir()
    fixture = {}
    for key, (_, count, family) in JOBS.items():
        words = select(rows, count, family)
        pattern = patterns / key
        pattern.write_bytes(("\n".join(words) + "\n").encode())
        output = b"".join(catalog_inputs.matching(lines, words, mapping, key == "exclude"))
        fixture[key] = dict(count=output.count(b"\n"), sha256=sha256(output).hexdigest(),
                            patterns=count, pattern_sha256=paired.digest(pattern))
    return files, fixture

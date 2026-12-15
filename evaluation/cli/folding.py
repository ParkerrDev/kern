"""Unicode 16 simple case-insensitive fixed-string searches over a multilingual log."""
from dataclasses import replace
from functools import partial
from hashlib import sha256
from pathlib import Path
from random import Random

from evaluation.cli import paired, regex


ARCHIVE = Path("bench/cli-folding.json")
NAMES = regex.NAMES
DATA = Path("text/CaseFolding-16.0.0.txt")
ROWS = 115000
JOBS = {
    "kelvin": ("log", "KELVIN"),
    "sigma": ("log", "Σίγμα"),
    "street": ("log", "Straße"),
    "data": ("log", "данные"),
    "angstrom": ("log", "ÅNGSTRÖM"),
    "micro": ("log", "µm"),
    "deseret": ("log", "𐐀emo"),
    "tokyo": ("log", "東京"),
    "sharp": ("log", "ẞ"),
    "status": ("log", "ſtatus"),
    "umlaut": ("log", "Ä"),
    "delta": ("log", "ΔΕΛΤΑ"),
    "table": ("log", "tábla"),
    "element": ("log", "élément"),
    "omega": ("log", "Ωmega"),
}
EXAMPLES = ("Kelvin", "ΣΊΓΜΑ", "ſtraẞe", "ДанНЫЕ", "ångström", "μM", "𐐨EMO",
            "東京", "ß", "ſtatus", "ä", "δελτα", "táBLa", "ÉLÉMENT", "ωmega")
MESSAGES = ("office task completed in 12ms", "Καταγραφή της ώρας ΣΗΜΕΡΑ",
            "пример записи на русском", "日本語のテストです", "Türkçe metin örneği",
            "user task start location=home", "prêt à tourner en équipe",
            "Arbeit erfolgreich abgeschlossen", "status=waiting key=active", "Задача завершена успешно")


def commands():
    flags = ["--no-config", "--color", "never", "-j1", "-a", "-Fi", "--"]
    return {k: dict(stdin=file, SlopLang=["/lgrep", "--unicode", "-j1", "-Fi", "--", pattern],
                    Blood=["/bgrep", *flags, pattern], ripgrep=["/rg", *flags, pattern])
            for k, (file, pattern) in JOBS.items()}


def reference():
    """Parse the scalar pairs directly, without using the SlopLang table or its generator."""
    mapping = {}
    for line in DATA.read_text().splitlines():
        fields = line.partition("#")[0].split(";")
        if len(fields) > 2 and fields[1].strip() in ("C", "S"):
            mapping[int(fields[0], 16)] = int(fields[2], 16)
    return mapping


def inputs(root):
    rng = Random(59)
    mapping = reference()
    words = {k: p.translate(mapping) for k, (_, p) in JOBS.items()}
    hashes = {k: sha256() for k in JOBS}
    counts = dict.fromkeys(JOBS, 0)
    path = root / "log"
    with path.open("wb") as stream:
        for i in range(ROWS):
            msg = rng.choice(MESSAGES if i % 31 else EXAMPLES)
            row = f"2026-12-12T12:00:00.035Z service-{i%60} {i} {msg} id={i*3}\n"
            raw = row.encode()
            stream.write(raw)
            folded = row.translate(mapping)
            for k, word in words.items():
                if word in folded:
                    hashes[k].update(raw)
                    counts[k] += 1
    files = dict(log=dict(size=path.stat().st_size, rows=ROWS, sha256=paired.digest(path),
                          case_sha256=paired.digest(DATA)))
    return files, {k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in JOBS}


class Folding(regex.Expressions):
    prepare = paired.Study.prepare
    trial = staticmethod(paired.sample)


REVISION = "66e00c1175d7bc0b5093a2234ea4a00c25ca4da9"
PINS = {
    "compiler_image": "731d22f8b45fe3b7bffc7e2d61cd8c78f20078d8a87bf45069ce2464959493c3",
    "sources": "0c1b2538f69f81dc03ba781fcadd9f1c89d640a63b251cad396eb5828fff0838",
    "binaries": "a9fad557a20e31c2768b8821e57c426a57d975ff5f9085c6139296322364a68b",
    "inputs": "42e6ffb6423570c338c74303ed1c3be36be27f9c708b08e6f88113cd7eaaff79",
    "fixture": "442c33b2263b8780229aeb0d5c40950bc63b00c44f4fde58adde6483dfa9a8a5",
    "commands": "4c38bc43853a3e2dfd77d1b85d0fbe1ec7433ab86aaf5985992400720d51e9df"
}
study = Folding(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
# The first run led to a filter change. Keep its source and executable
# fingerprints separate from the otherwise identical replay.
before = replace(study, archive=Path("bench/cli-folding-before.json"),
                 revision="dfa562bec12000911b1ede7cd1d4b1f87d3f1b79",
                 pins={**PINS,
                       "sources": "d961d659afbf917322f15e7fe58caca2fd58f1f6f59ca0e465ec0a841eaeddf6",
                       "binaries": "3613663ca62fcac289897d6703e5b099a05f80327e0350fca09454fa5d9f5adf"})
checked = study.checked
export = partial(regex.pattern_report, study)


if __name__ == "__main__":
    study.run(__doc__)

"""Fixed string sets, with one output per matching LF record in input order."""
from hashlib import sha256
from itertools import islice

from evaluation.cli import folding, paired, phrase_inputs, stream_inputs

MESSAGES = tuple(phrase_inputs.JOBS[k][1] for k in
                 ("vienna", "report", "greek", "update", "remote", "queue", "session", "cjk"))
KNOWN = {
    "script": ("log", ("ẞ", "μm", "𐐀", "東京")),
    "cities": ("log", ("Wien", "大阪", "KELVIN")),
    "pair": ("log", MESSAGES[:2]),
    "messages": ("log", MESSAGES),
    "overlap": ("log", ("Straße", "ſtraße", "gesperrt", "Straße gesperrt in Wien")),
    "states": ("log", ("status=error", "status=ok", "status=idle")),
}

RESERVED = {
    "targets": ("project", ("aarch64", "x86_64", "arm64", "riscv64")),
    "names": ("project", ("ſlop", "Kern", "Blood", "ZeroLang")),
    "headers": ("project", ("from pathlib import Path", "from itertools import", "from collections import")),
    "functions": ("project", ("proc main(", "fn main(", "def main(", "int main(")),
    "exceptions": ("project", ("ValueError", "Exception", "AssertionError", "RuntimeError", "TypeError",
                               "KeyError", "OSError", "SystemExit")),
    "options": ("project", ("--no-solver", "--io", "--workers", "--target", "--opt", "--wasm", "--help",
                            "--name", "--quiet", "--version", "--check", "--json", "--file", "--path",
                            "--format", "--output")),
}
# Check whether sharing the planner costs time on one-pattern searches.
CONTROLS = {
    "single_city": ("log", ("Wien",)),
    "single_state": ("log", ("status=ok",)),
    "single_phrase": ("log", MESSAGES[:1]),
    "single_target": ("project", ("aarch64",)),
}
JOBS = {**KNOWN, **RESERVED, **CONTROLS}


def commands(jobs=JOBS):
    result = {}
    for k, (file, patterns) in jobs.items():
        args = ["-j1", "-Fi", *(part for word in patterns for part in ("-e", word))]
        flags = ["--no-config", "--color", "never", "-a", *args]
        result[k] = dict(stdin=file, SlopLang=["/lgrep", "--unicode", *args],
                         Previous=["/previous", "--unicode", *args],
                         Blood=["/bgrep", *flags], ripgrep=["/rg", *flags])
    return result


def inputs(root, jobs=JOBS, extra=()):
    mapping = folding.reference()
    hashes = {k: sha256() for k in jobs}
    counts = dict.fromkeys(jobs, 0)
    files = {}
    # Distribute the project sample across the whole pinned archive.
    for name, rows in (("log", islice(phrase_inputs.log_lines(), 12000)),
                       ("project", islice(stream_inputs.project_lines(), 0, None, 10)), *extra):
        words = {k: tuple(word.translate(mapping) for word in patterns)
                 for k, (file, patterns) in jobs.items() if file == name}
        path = root / name
        with path.open("wb") as out:
            for n, row in enumerate(rows, 1):
                out.write(row)
                text = row.decode("utf-8", "surrogateescape").translate(mapping)
                for k, keys in words.items():
                    if any(key in text for key in keys):
                        hashes[k].update(row)
                        counts[k] += 1
        files[name] = dict(size=path.stat().st_size, rows=n, sha256=paired.digest(path),
                           case_sha256=paired.digest(folding.DATA))
    return files, {k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in jobs}

# Reserved after the first six project searches informed the short filter.
FRESH = {
    "tools": ("other", ("lgrep", "lfind", "ljson", "ldu", "lfields")),
    "editor": ("other", ("Editor", "Document", "Window", "View", "Buffer")),
    "control": ("other", ("while ", "else ", "return ")),
    "places": ("later", ("Berlin", "東京", "Wien", "大阪", "Kelvin")),
    "units": ("later", ("25 μm", "12ms", "25 mm")),
    "services": ("later", ("СЕРВИС", "VÉRIFICATION", "ΣΉΜΕΡΑ", "ſtraße")),
}
ALL = {**JOBS, **FRESH}


def expanded(root):
    extra = (("other", islice(stream_inputs.project_lines(), 5, None, 10)),
             ("later", islice(phrase_inputs.log_lines(), 12000, 24000)))
    return inputs(root, ALL, extra)

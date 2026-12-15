"""Case-insensitive fixed strings from command flags, diagnostics and log records."""
from hashlib import sha256
from itertools import islice
import subprocess
from tarfile import open as open_archive

from evaluation.cli import folding, multi_inputs, paired, phrase_inputs, stream_inputs

FLAGS = tuple("--" + w for w in """
hidden version follow quiet json count zip file replace pre context word-regexp fixed-strings
invert-match files files-with-matches max-columns line-buffered heading stats trim crlf text
encoding glob type threads type-add color type-clear null mmap binary multiline with-filename
passthru no-config only-matching help flags line-number no-solver check out wasm opt workers io
target linux aarch64 build input path system model output slice source name path-prefix shell
prefix time""".split())
WORDS = tuple("""
Report Error Warning Timeout Pending Resource Health Alert Action Failure Status Unsupported
Unresolved Unexpected Invalid Request Handle Source Target Marker Argument Missing Closed Queue
Offline Disk Waiting Session Login Read Write File Open Event Message Load Fetch Store Record
Cache Trace Expired Compute Settings Config Size Current Count Format Operation Version Language
Interval Client Network Server Host Ready Abort Debug Local Global Default Access""".split())
DEVELOPMENT = {
    **{f"flags{n}": ("project", FLAGS[:n]) for n in (16, 17, 32, 64)},
    **{f"words{n}": ("project", WORDS[:n]) for n in (16, 17, 32, 64)},
    **{f"ids{n}": ("log", tuple(f"session={i*7} " for i in range(24000, 24000+n)))
       for n in (17, 64, 256)},
}


RUNE = "f684568be705fae763ca971c18eb5d3ee9c3ca1b"
RESERVED = {
    "syntax": ("rune", tuple("""
        return yield while import break print switch continue loop struct interface class
        static public await match async enum assert const type false true impl
    """.split())),
    "layout": ("rune", tuple("""
        Window Document Editor Cluster Syntax Selection Layout Grapheme Path Cursor Measure
        Shape Padding Offset Size Width Height Caret Index Unicode Boundary Anchor Whitespace
        Extent Header Footer Rendering Glyph Font Script Position Frame Region Column Scroll
        Text Run Baseline Horizontal Vertical Align Wrap Viewport Canvas Highlight Paint Buffer Range
    """.split())),
    "extensions": ("rune", tuple("." + ext for ext in """
        py rs ts tsx js html css md cpp hpp toml json png wasm kn lean csv txt zip svg
        xml cjs yml mjs rb jpg avif jpeg zst gz bin pdf
    """.split())),
    "scripts": ("later", tuple("""
        ẞ Š Straße Wien Paris ΑΘΗΝΑ ΜΜ ΚΑΤΑΓΡΑΦΉ µm Size 東京 大阪 北海道 Москва
        ПРИВЕТ СЕРВИС ΔΕΔΟΜΈΝΩΝ Vérification Kelvin 𐐨eseret Québec São Zürich München
    """.split())),
    "tasks": ("later", tuple(f"task={27000 + 15*i}" for i in range(128))),
}
JOBS = {**DEVELOPMENT, **RESERVED}


def rune_lines():
    """Sample committed application code outside the project directories used in tuning."""
    with subprocess.Popen(["git", "archive", RUNE, "rune"], stdout=subprocess.PIPE) as child:
        with open_archive(fileobj=child.stdout, mode="r|") as files:
            for entry in files:
                if entry.isfile() and entry.name.endswith((".kn", ".rs", ".py")):
                    with files.extractfile(entry) as src:
                        for line in src:
                            yield line if line.endswith(b"\n") else line + b"\n"
        while child.stdout.read(65536):
            pass
        if child.wait():
            raise ValueError("could not read the pinned Rune archive")


def commands():
    return multi_inputs.commands(JOBS)


def inputs(root):
    mapping = folding.reference()
    hashes = {k: sha256() for k in JOBS}
    counts = dict.fromkeys(JOBS, 0)
    files = {}
    for name, rows in (("log", islice(phrase_inputs.log_lines(), 24000, 26000)),
                       ("project", islice(stream_inputs.project_lines(), 2, None, 48)),
                       ("rune", islice(rune_lines(), 0, None, 10)),
                       ("later", islice(phrase_inputs.log_lines(), 27000, 29000))):
        words = {k: tuple(word.translate(mapping) for word in patterns)
                 for k, (file, patterns) in JOBS.items() if file == name}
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
    return files, {k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in JOBS}

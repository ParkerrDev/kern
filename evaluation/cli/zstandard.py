"""Checked Zstandard search against bgrep, ripgrep and the previous zstd pipeline."""
from base64 import b64encode
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from pathlib import Path
import random
import subprocess

from evaluation.blood import published as upstream
from evaluation.cli import paired, regex, runs

ARCHIVE = Path("bench/cli-zstandard.json")
NAMES = runs.NAMES
FILES = {"numbered": 40, "joined": 1, "source": 1, "shards": 32, "repeated": 1, "literals": 1}
JOBS = {key: (key, "fn ") for key in FILES}


def commands():
    results = {}
    for key, (_, pattern) in JOBS.items():
        paths = [f"{i:02}.zst" for i in range(FILES[key])]
        peer = ["-z", "--no-config", "--no-unicode", "-a", "--no-filename", "-j1", "-F", pattern, *paths]
        results[key] = dict(SlopLang=["/lgrep", "-z", "-h", "-j1", "-F", pattern, *paths],
                            Blood=["/bgrep", *peer], ripgrep=["/rg", *peer],
                            Previous=["/usr/bin/bash", "-o", "pipefail", "-c",
                                      'zstd -dc "${@:2}" | /previous -h -j1 -F "$1"', "pipeline", pattern, *paths])
    return results


def corpora():
    # Recreate measure.compressed_fixtures exactly, retaining the original
    # bytes for an oracle independent of all four search commands.
    numbered = ["".join(f"fn test{j}()\n" if j % 67 == 0 else f"let v{j} = {i};\n"
                        for j in range(20000)).encode() for i in range(40)]
    yield "numbered", numbered
    yield "joined", [b"".join(numbered)]
    source = bytearray()
    for name in upstream.fixture_files():
        source.extend((upstream.WORK / name).read_bytes())
        if not source.endswith(b"\n"):
            source.append(10)
        if len(source) >= 2**21:
            break
    lines = bytes(source).split(b"\n")[:-1]
    yield "source", [bytes(source)]
    yield "shards", [b"\n".join(lines[i*len(lines)//32:(i+1)*len(lines)//32])+b"\n" for i in range(32)]
    yield "repeated", [(b"fn handle()\n"+b"  let value = 0;\n"*99)*4096]
    rng = random.Random(8401)
    yield "literals", [b"".join((b"fn " if i % 64 == 0 else b"") + b64encode(rng.randbytes(96)) + b"\n"
                                for i in range(16384))]


def inputs(work):
    files, expected = {}, {}
    for key, parts in corpora():
        root = work / key
        root.mkdir()
        if len(parts) != FILES[key] or not all(part.endswith(b"\n") for part in parts):
            raise ValueError("pipeline needs complete records in every file")
        for i, block in enumerate(parts):
            subprocess.run(["/usr/bin/zstd", "-q", "-T1", "-3", "-o", root / f"{i:02}.zst"],
                           input=block, check=True)
        raw = b"".join(parts)
        pattern = JOBS[key][1].encode()
        out = b"".join(line+b"\n" for line in raw.split(b"\n") if pattern in line)
        hashes = {p.name: paired.digest(p) for p in sorted(root.iterdir())}
        files[key] = dict(files=len(parts), size=len(raw), rows=raw.count(b"\n"), sha256=sha256(raw).hexdigest(),
                          compressed=sum(p.stat().st_size for p in root.iterdir()), frames=hashes)
        expected[key] = dict(count=out.count(b"\n"), sha256=sha256(out).hexdigest())
    return files, expected


class Compressed(runs.Runs):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        for name in ("bash", "zstd"):
            exe = Path("/usr/bin", name)
            pins[exe] = paired.digest(exe)
            info["binaries"][name] = [pins[exe], exe.stat().st_size]
        return tools, pins, info

    @contextmanager
    def prepare(self, work, tools, cpus):
        files, expected = self.inputs(work)
        box = paired.sandbox(tools, cpus[0])
        boxes = {key: [*box[:-1], "--ro-bind", str(work / key), "/w", "--chdir", "/w", "/measure"]
                 for key in self.jobs}
        yield files, expected, boxes
        for key, meta in files.items():
            if {p.name: paired.digest(p) for p in (work / key).iterdir()} != meta["frames"]:
                raise ValueError("compressed inputs changed during measurement")

    trial = staticmethod(paired.sample)


REVISION = "97023f4ba4ec423d7383b7d1360d3fd739468bb8"
PINS = {
    "compiler_image": "5d7a91fcc373b2e210b4ccb4d3a18da887c9c0db7582beacb20d7f25401d6bdb",
    "sources": "c63fc082b19906dad8ef04e79f1d1367bf35815fa949734cef192f508278835f",
    "binaries": "d634c963202980d7d3748e1584814e676633e806c19297987aacb65b90fbf03e",
    "inputs": "b4f5af12e9ace3d6133fa1c8198840e63391e63f8148a715905fd28f002d3815",
    "fixture": "b508e8715c1143f11fa06ee903f17da1325b8d9ea47f646768afc85564d800f1",
    "commands": "cef6bff62c6ae2c013c301e1545bf5ffe05c927fc807ca6c0feacab21de76895"
}
study = Compressed(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked
export = partial(regex.pattern_report, study)

if __name__ == "__main__":
    study.run(__doc__)

"""Build the reproducible source kit and bind the one-line installer to both archives."""

import io
import json
from pathlib import Path
import zipfile

from .build import HERE, sha
from .catalog import SITE
from .toolchains import LANGS, files

MODULES = """analysis.py build.py cases.py drivers.py emit.py local.py ports.py programs.py
run.py toolchains.py score.py startup.py tokens.py tokens.json formatted.kova design.md expanded.md Cargo.lock.in Cargo.toml.in clippy.toml"""


def sources():
    root = Path("evaluation")
    for name in ("", "field", "matched"):
        yield (root / name / "__init__.py").as_posix(), b""
    paths = [
        root / "field/cases.py",
        *sorted((root / "field/programs").glob("*/main.c")),
        *(root / "matched" / f for f in MODULES.split()),
        root / "observe/meter.c",
        *(
            root / "observe" / f
            for f in (
                "__init__.py",
                "worker.py",
                "sample.py",
                "report.py",
                "devices.py",
            )
        ),
    ]
    for path in paths:
        yield path.as_posix(), path.read_bytes()


def outputs():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, content in sources():
            archive.writestr(zipfile.ZipInfo(name), content)
    source = buf.getvalue()
    native = (SITE / "bench-linux.zip").read_bytes()
    with zipfile.ZipFile(io.BytesIO(native)) as archive:
        meta = json.loads(archive.read("native/manifest.json"))
        if sha(archive.read("native/meter")) != meta["meter"]:
            raise ValueError("timer digest")
        for name, info in meta["entries"].items():
            digests = {p: sha(s.encode()) for p, s in files(name).items()}
            if (
                digests != info["sources"]
                or sha(archive.read("native/" + LANGS[name])) != info["tool"]
            ):
                raise ValueError("local kit mismatch for " + name)
    installer = (HERE / "installer.py").read_text()
    yield SITE / "bench-kit.zip", source
    yield (
        SITE / "bench.py",
        installer.replace("KIT_DIGEST", sha(source))
        .replace("NATIVE_DIGEST", sha(native))
        .encode(),
    )

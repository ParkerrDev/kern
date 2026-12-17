"""Build the reproducible source kit and bind the one-line installer to both archives."""

import io
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

from .build import HERE, sha
from .catalog import SITE
from .toolchains import LANGS, files

MODULES = """analysis.py correctness.py robustness.py volume.py build.py cases.py drivers.py emit.py local.py ports.py programs.py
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


def native_kit(raw, batch):
    """Bind the local runner to the selected edition without trusting imported code."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest = json.loads(archive.read("native/manifest.json"))
        if manifest["meter"] != batch["meter"]:
            raise ValueError("refresh the native timer for this edition")
        for name, info in manifest["entries"].items():
            published = batch["entries"][name]
            if name == "Go":
                # The distributed Go build removes local absolute paths.
                if any(info[k] != published[k] for k in ("sources", "version")):
                    raise ValueError("refresh the portable Go executable")
            elif name != "Metal" and info != published:
                raise ValueError("refresh the native kit for " + name)
        metal = batch["entries"]["Metal"]
        if (
            manifest["revision"] == batch["revision"]
            and manifest["entries"]["Metal"] == metal
        ):
            return raw
        image = archive.read("native/kn")
        if sha(image) != metal["tool"]:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / "Suite.kn"
                source.write_bytes(files("Metal")["Suite.kn"].encode())
                binary = root / "suite"
                subprocess.run(
                    ["./kern", "build", source, "--io", "--opt", "-o", binary],
                    check=True,
                )
                image = binary.read_bytes()
        if sha(image) != metal["tool"] or sha(image) != metal["artifact"]:
            raise ValueError(
                "rebuild the measured Metal compiler before publishing the kit"
            )
        manifest["entries"]["Metal"] = metal
        manifest["revision"] = batch["revision"]
        changes = {
            "native/kn": image,
            "native/manifest.json": (json.dumps(manifest, indent=2) + "\n").encode(),
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as out:
            for entry in archive.infolist():
                content = changes.get(entry.filename)
                out.writestr(entry, archive.read(entry) if content is None else content)
        return buf.getvalue()


def outputs(batch):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, content in sources():
            archive.writestr(zipfile.ZipInfo(name), content)
    source = buf.getvalue()
    native = native_kit((SITE / "bench-linux.zip").read_bytes(), batch)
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
    yield SITE / "bench-linux.zip", native
    yield SITE / "bench-kit.zip", source
    yield (
        SITE / "bench.py",
        installer.replace("KIT_DIGEST", sha(source))
        .replace("NATIVE_DIGEST", sha(native))
        .encode(),
    )

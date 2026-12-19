"""Build the reproducible source kit and bind the one-line installer to both archives."""

import argparse
import io
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

from .build import HERE, sha
from .catalog import SITE
from .functional_build import required
from .toolchains import LANGS, files

MODULES = """analysis.py correctness.py robustness.py volume.py build.py cases.py drivers.py emit.py local.py ports.py programs.py
functional.py functional_build.py edition3.md fire.py edition4.md omega.py koru.py edition5.md edition6.md edition7.md edition8.md short.py run.py toolchains.py score.py startup.py tokens.py tokens.json formatted.kova design.md expanded.md Cargo.lock.in Cargo.toml.in clippy.toml"""


def sources():
    root = Path("evaluation")
    for name in ("", "field", "matched"):
        yield (root / name / "__init__.py").as_posix(), b""
    paths = [
        root / "field/cases.py",
        *sorted((root / "field/programs").glob("*/main.c")),
        *(root / "matched" / f for f in MODULES.split()),
        *sorted((root / "matched/catalogue").glob("*.py")),
        root / "matched/catalogue/excluded.json",
        root / "observe/meter.c",
        root / "observe/peak.c",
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
        if manifest.get("peak") != batch.get("peak"):
            raise ValueError("refresh the native memory launcher for this edition")
        for name, info in manifest["entries"].items():
            published = batch["entries"][name]
            if name == "Go":
                # The distributed Go build removes local absolute paths.
                if any(info[k] != published[k] for k in ("sources", "version")):
                    raise ValueError("refresh the portable Go executable")
            elif name == "Gig" and info != published:
                if info != dict(
                    published,
                    artifact=info["tool"],
                    tool=info["tool"],
                    unstripped=published["tool"],
                ):
                    raise ValueError("refresh the stripped Gig executable")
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
        if sha(archive.read("native/peak")) != meta["peak"]:
            raise ValueError("memory launcher digest")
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


def strip_debug(image):
    """Drop private paths, verifying all loadable code and data after stripping."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "original").write_bytes(image)
        subprocess.run(
            ["objcopy", "--strip-debug", "original", "portable"], cwd=root, check=True
        )
        for name in ("original", "portable"):
            subprocess.run(
                ["objcopy", "-O", "binary", name, name + ".bin"], cwd=root, check=True
            )
        before = (root / "original.bin").read_bytes()
        if not before or before != (root / "portable.bin").read_bytes():
            raise ValueError("stripping changed a loadable section")
        return (root / "portable").read_bytes()


def package(folder, entries, raw):
    """Package explicitly selected local builds. Never fetch code during a report."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        contents = {k: archive.read(k) for k in archive.namelist()}
    meta = json.loads(contents["native/manifest.json"])
    contents["native/peak"] = (folder / "peak").read_bytes()
    meta["peak"] = sha(contents["native/peak"])
    for name in ("Alien", "Gig", "Fire", "Omega"):
        ext = LANGS[name]
        image = (folder / ext / "suite").read_bytes()
        info = entries[name]
        if sha(image) != info["tool"] or sha(image) != info["artifact"]:
            raise ValueError("local executable mismatch for " + name)
        if name == "Gig" and "unstripped" not in info:
            image = strip_debug(image)
            info = dict(
                info, artifact=sha(image), tool=sha(image), unstripped=info["tool"]
            )
        if b"/home/" in image or b"/Users/" in image:
            raise ValueError("local build paths in " + name)
        meta["entries"][name] = info
        contents["native/" + ext] = image
        checkout = required(name.upper() + "_ROOT")
        terms = [(checkout / n).read_bytes() for n in ("LICENSE", "NOTICE") if (checkout / n).exists()]
        contents[f"native/licenses/{ext}.txt"] = b"\n".join(terms)
    contents["native/manifest.json"] = (json.dumps(meta, indent=2) + "\n").encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for path, content in sorted(contents.items()):
            archive.writestr(
                zipfile.ZipInfo(path), content, compress_type=zipfile.ZIP_DEFLATED
            )
    return buf.getvalue()


if __name__ == "__main__":
    import gzip

    cli = argparse.ArgumentParser(description="Package local Alien, Gig, Fire and Omega builds")
    cli.add_argument("folder", type=Path)
    root = cli.parse_args().folder
    trial = json.loads(gzip.decompress((root / "trial.json.gz").read_bytes()))
    path = SITE / "bench-linux.zip"
    updated = package(root, trial["entries"], path.read_bytes())
    path.write_bytes(native_kit(updated, trial))

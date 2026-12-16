"""Build the offline web SDK and verify the exact archive in a clean directory."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import web_demo
import web_paint

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT))
from rune.paint.build import renderer
from rune.paint.kits import packets


def scenes():
    fixtures = json.loads((ROOT / "rune/paint/frames.json").read_bytes())["cases"]
    data = json.loads(packets())
    hashes = {"paint.krs": fixtures["mark"]["rgba_sha256"],
              "transforms.krs": fixtures["transforms"]["rgba_sha256"]}
    for name in ("blur", "images", "backdrop"):
        hashes[name + ".krs"] = data[name]["demo"][1]
    return hashes


def compile_examples(work):
    subprocess.run(["make", "wasm"], cwd=ROOT, check=True)
    files = {"ripples.kn": (ROOT / "docs/web/ripples.kn").read_bytes(),
             "ripples.wasm": (BUILD / "ripples.wasm").read_bytes(),
             "ripples-simd.wasm": (BUILD / "ripples-simd.wasm").read_bytes(),
             "metal-web.html": web_demo.bundle().encode()}
    for name in web_demo.SHADERS:
        source = ROOT / "docs/web" / (name + ".metl")
        binary = work / (name + ".wasm")
        subprocess.run([ROOT / "metal", "build", source, "--target", "wasm32", "--batch",
                        "-o", binary], cwd=ROOT, check=True, timeout=30)
        files[source.name] = source.read_bytes()
        files[binary.name] = binary.read_bytes()
        if files[binary.name] != source.with_suffix(".wasm").read_bytes():
            raise ValueError(f"Rebuild the browser example {source.name} before publishing")
    simd = work / "ripples-hd-simd.wasm"
    subprocess.run([ROOT / "metal", "build", "docs/web/ripples-hd.metl", "--target", "wasm32",
                    "--batch", "--simd", "-o", simd], cwd=ROOT, check=True, timeout=30)
    files[simd.name] = simd.read_bytes()
    if files[simd.name] != (ROOT / "docs/web" / simd.name).read_bytes():
        raise ValueError(f"Rebuild the browser example {simd.name} before publishing")
    for name in web_demo.TEXTURES:
        files[name] = (ROOT / "docs" / name).read_bytes()
    for name, methods in (("motion", ("position", "aim", "ease", "sparkle")),
                          ("header", ("project", "pixel", "sampleAt")),
                          ("header-scalar", ("project", "pixel", "sampleAt")),
                          ("silver", ("light", "shade")),
                          ("silver-scalar", ("light", "shade"))):
        source = ROOT / "docs/effects" / (name.removesuffix("-scalar") + ".metl")
        binary = work / (name + ".wasm")
        flags = ["--batch", "--preserve-input"] if name in ("silver", "header") else []
        exports = [arg for method in methods for arg in ("--export", method + ":i32")]
        subprocess.run([ROOT / "metal", "build", source, "--target", "wasm32", "--io",
                        *flags, *exports, "-o", binary], cwd=ROOT, check=True, timeout=30)
        files[source.name] = source.read_bytes()
        files[binary.name] = binary.read_bytes()
        folder = "web" if name == "silver-scalar" else "effects"
        if files[binary.name] != (ROOT / "docs" / folder / binary.name).read_bytes():
            raise ValueError(f"Rebuild the website effect {binary.name} before publishing")
    relaxed = work / "ripples-relaxed.wasm"
    subprocess.run([ROOT / "metallang", "build", "docs/web/ripples.kn", "--target", "wasm32",
                    "--batch", "--relaxed-simd", "-o", relaxed], cwd=ROOT, check=True, timeout=30)
    files[relaxed.name] = relaxed.read_bytes()
    for name, methods in (("colors", ("rgba", "luma", "mix")), ("rolling", ("push", "recent", "reset")),
                          ("vectors", ("length32:f32", "length64:f64")),
                          ("points", ("xyz32:f32", "xyzw32:f32", "xyz64:f64", "xyzw64:f64")),
                          ("filters", ("clip:i32", "lower:i32", "middle:i32", "ascending:i32", "choose:i32",
                                       "intensity:i32", "median64", "choose64"))):
        source = ROOT / "docs/web" / (name + ".kn")
        files[source.name] = source.read_bytes()
        flags = [] if name == "colors" else ["--io"]
        variants = {"": methods}
        if name == "filters":
            flags = ["--no-solver"]
            octets = tuple(method.removesuffix(":i32") + ":u8" for method in methods if method.endswith(":i32"))
            variants = {"-batch": methods, "-batch-simd": methods,
                        "-batch-u8": octets, "-batch-u8-simd": octets}
        elif name == "rolling":
            variants["-i32"] = tuple(method + ":i32" for method in methods)
            variants["-batch"] = variants["-i32"]
            for ending in ("-opt", "-opt-simd"):
                variants["-batch" + ending] = variants["-i32"]
                variants["-batch-i64" + ending] = methods
        elif name == "colors":
            variants["-batch"] = ("rgba", "luma:i32", "mix:i32")
        else:
            variants["-batch"] = methods
            variants["-batch-simd"] = methods
            if name == "points":
                variants["-batch-preserve"] = methods
                variants["-batch-preserve-simd"] = methods
        for suffix, names in variants.items():
            library = work / (name + suffix + ".wasm")
            exports = [arg for method in names for arg in ("--export", method)]
            batch = ["--batch"] if suffix.startswith("-batch") else []
            if "-preserve" in suffix:
                batch.append("--preserve-input")
            if "-opt" in suffix:
                batch.append("--opt")
            if suffix.endswith("-simd"):
                batch.append("--simd")
            subprocess.run([ROOT / "metallang", "build", source, "--target", "wasm32",
                            *flags, *batch, *exports, "-o", library], cwd=ROOT, check=True, timeout=30)
            files[library.name] = library.read_bytes()
    template = (ROOT / "tools/web_rolling.html").read_text()
    binary = base64.b64encode(files["rolling-i32.wasm"]).decode()
    files["metallang-rolling.html"] = template.replace("ROLLING_WASM", binary).encode()
    for name, source in (("count", (ROOT / "bench/web/count.kn").read_bytes()),
                         ("utf8", (ROOT / "examples/utf8.kn").read_bytes()),
                         ("columns", (ROOT / "docs/web/columns.kn").read_bytes()),
                         ("linecount", (ROOT / "examples/linecount.kn").read_bytes()),
                         ("normalize", (ROOT / "examples/normalize.kn").read_bytes()),
                         ("paint", renderer()[0].encode()),
                         ("paint-compact", renderer(compact=True)[0].encode())):
        src = work / (name + ".kn")
        files[src.name] = source
        src.write_bytes(source)
        modes = {
            "count": ("", "-vector"),
            "utf8": ("", "-vector", "-chunks", "-chunks-vector"),
            "columns": ("-chunks", "-chunks-vector"),
            "linecount": ("-chunks", "-chunks-vector"),
            "normalize": ("-chunks", "-chunks-vector"),
        }.get(name, ("",))
        for suffix in modes:
            binary = work / (name + suffix + ".wasm")
            flags = ["--target", "wasm32", "--io", "--stream"]
            if "-chunks" in suffix:
                flags.append("--chunks")
            if suffix.endswith("-vector"):
                flags.append("--simd")
            subprocess.run([ROOT / "metallang", "build", src, *flags, "-o", binary],
                           cwd=ROOT, check=True, timeout=30)
            files[binary.name] = binary.read_bytes()
        if name.startswith("paint"):
            page = web_paint.bundle(compact=name == "paint-compact", binary=binary)
            files["metallang-" + name + ".html"] = page.encode()
    return files


def package(work):
    files = compile_examples(work)
    for item in ("metal.mjs", "metal.d.mts", "metallang.mjs", "metallang.d.mts", "slop.mjs", "slop.d.mts", "kern.mjs", "worker.mjs", "kern.d.mts", "library.mjs", "library.d.mts",
                 "library-worker.mjs", "header.mjs",
                 "chunks.mjs", "chunk-worker.mjs", "chunks.d.mts"):
        files[item] = (ROOT / "docs/web" / item).read_bytes()
    files["README.md"] = (ROOT / "tools/web_sdk.md").read_bytes()
    files["check.mjs"] = (ROOT / "tests/wasm_sdk.mjs").read_bytes()
    hashes = scenes()
    files["scenes.json"] = (json.dumps(hashes, indent=2) + "\n").encode()
    for scene in hashes:
        files[scene] = (ROOT / "docs" / scene).read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    archive = work / "metal-web.zip"
    with ZipFile(archive, "w") as package_file:
        for name, data in sorted(files.items()):
            entry = ZipInfo("metal-web/" + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package_file.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(archive) as package_file:
        package_file.extractall(work / "verify")
    subprocess.run(["node", "check.mjs"], cwd=work / "verify/metal-web", check=True, timeout=90)
    return archive.replace(BUILD / archive.name)


def distribution(archive, stage):
    folder = ROOT / "docs/downloads"
    bundle = folder / archive.name
    hashes = bundle.with_suffix(".sha256")
    raw = archive.read_bytes()
    note = f"{hashlib.sha256(raw).hexdigest()}  {archive.name}\n"
    if stage:
        folder.mkdir(parents=True, exist_ok=True)
        bundle.write_bytes(raw)
        hashes.write_text(note)
    if bundle.read_bytes() != raw or hashes.read_text() != note:
        raise SystemExit("Web SDK differs from the rebuilt archive. Review and run with --stage.")
    print(note, end="")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--stage", action="store_true", help="copy the verified SDK into docs/downloads")
    mode.add_argument("--check", action="store_true", help="compare docs/downloads with a clean rebuild")
    args = cli.parse_args()
    BUILD.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=BUILD) as scratch:
        archive = package(Path(scratch))
    print(archive)
    if args.stage or args.check:
        distribution(archive, args.stage)

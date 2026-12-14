"""Stage the window event task and pixel renderer as separate stream entries."""
from pathlib import Path
import shutil
import subprocess

from native.stream import build as stream
from .build import HERE, compose


def prepare(work, cpu):
    directory = work / f"pixels-{cpu}"
    directory.mkdir()
    src = directory / "pixels.kn"
    src.write_text(compose())
    return directory, *stream.module(directory, src, cpu)


def archive(folder, cpu, system, events, task):
    work, data, storage, entry = task
    obj = stream.assemble(work, cpu, system, storage, entry, len(data),
                          fast_crc=True, symbol="kern_pixels")
    # Archive members need distinct names for toolchains that extract them.
    obj = obj.rename(work / "pixels.o")
    fmt = "darwin" if system == "macos" else "gnu"
    out = work / f"{system}.a"
    subprocess.run(["llvm-ar", "--format="+fmt, "rcsD", out, events, obj], check=True)
    shutil.copyfile(work / "pixels.kn", folder / "pixels.kn")
    shutil.copyfile(work / "module.ksm", folder / "pixels.ksm")
    for file in ("pixels.h", "Inter-LICENSE.txt"):
        shutil.copyfile(HERE / file, folder / file)
    (folder / "pixel_storage.h").write_text(f"#define PIXEL_STORAGE {storage}\n")
    return out


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected one host anchor: {old}")
    return text.replace(old, new)


def source(path: Path, system):
    # Reuse the published input handlers verbatim. Its three host files
    # are pinned by tools.todo_downloads and also ship in older kits.
    text = path.read_text()
    start, end = {
        "linux": ("static void paint(", "static void draw("),
        "macos": ("- (void)drawRect:", "- (void)frame:"),
        "windows": ("static void draw(", "static Result frame("),
    }[system]
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("unexpected Todo window layout")
    text = text[:text.index(start)] + (HERE / (system+path.suffix)).read_text() + "\n" + text[text.index(end):]
    if system == "windows":
        text = text[:text.index("IMPORT(gdi32,")] + text[text.index("static Todo scene;"):]
        text = replace_once(text, "body, small, hand, arrow", "hand, arrow")
        text = text[:text.index("    body = CreateFontW")] + text[text.index("    WindowClass cls"):]
        text = replace_once(text, " || !body || !small", "")
        text = replace_once(text, "    DeleteObject(body);\n    DeleteObject(small);\n", "")
    text = replace_once(text, '#include "selftest.h"', '#include "selftest.h"\n#include "pixels.h"')
    return replace_once(text, "selftest(&scene, &display)", "pixel_test(&scene, &display)")

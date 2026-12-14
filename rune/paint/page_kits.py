"""Build a shared offline kit of bounded multi-page Paint programs."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build
from rune.paint.build import HERE, ROOT, renderer
from rune.paint.build import build as compile_task
from rune.paint.capture import REVISION
from rune.paint.page_cases import scenes
from rune.paint.page_replay import PROGRAMS, digest
from rune.paint.pages import profile
from rune.paint.scene import pack


def packets():
    cases = {}
    for name, scene, rgba in scenes():
        if len(rgba) != 4 * scene["width"] * scene["height"] or name in cases:
            raise ValueError(f"invalid reference for {name}")
        cases[name] = {
            "cpu": pack(scene, compact=True).hex(),
            "device": pack(scene, cpu=False, compact=True).hex(),
            "sha256": digest(rgba),
        }
    return cases


def shared():
    files = {
        name: (HERE / name).read_bytes() for name in ("page_replay.py", "replay.py")
    }
    files["LICENSE"] = (HERE.parent / "LICENSE").read_bytes()
    files["pages.json"] = (
        json.dumps(packets(), sort_keys=True, indent=2) + "\n"
    ).encode()
    for name in PROGRAMS:
        files[name + ".kn"] = renderer(compact=name == "paint-small", pages=True)[
            0
        ].encode()
    return files


def binaries(root, work, target, modules, common):
    dest = root / target
    dest.mkdir()
    cpu, system = build.TARGETS[target]
    hashes = common.copy()
    ids = {}
    for name in PROGRAMS:
        compact = name == "paint-small"
        path = root / (name + ".kn")
        exe = dest / (name + (".exe" if system == "windows" else ""))
        capacity = profile(compact)
        for out in (exe, work / exe.name):
            build.build(
                path,
                out,
                target,
                input_limit=capacity.input_bytes,
                output_limit=capacity.output_bytes,
            )
        raw = exe.read_bytes()
        if raw != (work / exe.name).read_bytes():
            raise ValueError(f"nonreproducible executable for {target}/{name}")
        module, _, _ = build.module(work, path, cpu)
        key = (cpu, name)
        if raw.count(module) != 1 or modules.setdefault(key, module) != module:
            raise ValueError(f"platform modules disagree for {target}/{name}")
        hashes[exe.name] = digest(raw)
        ids[name] = digest(module)
        if system == "linux":
            direct = dest / (name + "-direct")
            for out in (direct, work / direct.name):
                compile_task(path.read_text(), cpu, out)
            if direct.read_bytes() != (work / direct.name).read_bytes():
                raise ValueError(f"nonreproducible direct build for {target}/{name}")
            hashes[direct.name] = digest(direct.read_bytes())
    meta = {"target": target, "revision": REVISION, "modules": ids, "files": hashes}
    (dest / "kit.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(target, ids, flush=True)


def stage(output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(f"choose a new output directory, {output} already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        root = work / "kits"
        root.mkdir()
        modules = {}
        hashes = {}
        for name, raw in shared().items():
            (root / name).write_bytes(raw)
            hashes[name] = digest(raw)
        for target in build.TARGETS:
            binaries(root, work, target, modules, hashes)
        root.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, default=ROOT / "build/paint-pages")
    stage(parser.parse_args().o)

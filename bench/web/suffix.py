"""Compare the compiled suffix loop with the previous SDK and pinned two-dot peers."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC
import fills
import palette
import six
from swizzle import ORDERS

HERE = OUT / "suffix"
NAMES = six.NAMES[:-2] + ("Prior portable", "Prior relaxed") + tuple(six.COPIES)
SHAPES = {"edge":fills.SHAPES["edge"], **six.WIDE_SHAPES}
PASSES = {shape:480 if shape == "panorama" else 240 for shape in SHAPES}
ROUNDS = 7


def sources():
    paths = (SRC / "suffix.py", Path("src/wasm_simd.s"), Path("src/driver.s"))
    return {**six.sources(), **fills.sources(), **{str(p):sha256(p.read_bytes()).hexdigest() for p in paths}}


def modules():
    prior = json.loads(fills.BASE.read_text())["sha256"]
    pilot = json.loads((SRC / "history/fills/edge.json").read_text())["sha256"]["Two"]
    controls, _ = palette.modules()
    for path, text in six.generated().items():
        target = HERE / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(text)
    entries = {"Rust "+mode:six.build(HERE / mode, mode == "relaxed") for mode in six.MODES}
    files, hashes = {}, {}
    for name in NAMES[:-2]:
        language, mode = name.split()
        path = HERE / (name+".wasm")
        if language == "Hoisted":
            path.write_bytes(base64.b64decode(controls[six.CONTROLS[name]]))
        elif language == "Prior":
            tag = "simd" if mode == "portable" else mode
            with ZipFile(fills.SDK) as package:
                path.write_bytes(package.read(f"slop-web/ripples-{tag}.wasm"))
        else:
            path.write_bytes((HERE / mode / (language+".wasm")).read_bytes())
        raw = six.inspect(path, name)
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
        if language == "Slop":
            wat = path.with_suffix(".wat").read_text()
            if wat.count("v128.store32_lane") != 2 or wat.count("i32.const 1025") != 2:
                raise ValueError(f"Review the constant suffix in {name}")
        elif hashes[name] != prior[name.replace("Prior ", "Slop ")]:
            raise ValueError(f"Control differs from 902f5e6 for {name}")
    if hashes["Slop relaxed"] != pilot:
        raise ValueError("Compiled loop differs from the Two probe")
    for copy, source in six.COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    fills.modules()
    (HERE / "driver.js").write_bytes((fills.HERE / "driver.js").read_bytes())
    return files, hashes, entries


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    files, hashes, entries = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        versions = six.versions()
        for shape in SHAPES:
            fills.study(args.cpu, args.output, shape, files, hashes, names=NAMES, peers=six.HOSTED,
                        entries=entries, directory=HERE, shapes=SHAPES, passes=PASSES, rounds=ROUNDS,
                        orders=ORDERS, fingerprints=sources, tools=versions)

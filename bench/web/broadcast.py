"""Compare scalar row expressions with the prior SDK and identical peer modules."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC
import fills
import radii
import repeated
from repeated import MODES, NAMES, ORDERS, PEERS, ROUNDS
import six

HERE = OUT / "broadcast"
PREVIOUS = Path("build/repeated-reference.zip")
BASE = SRC / "history/repeated/scene.json"
SHAPES = {"short":(8,1024), "strip":(8,48000), "tall":(160,2400),
          "scene":(960,400), "wide":(2400,160), "first":(374,1025)}
PASSES = {"short":4096, **repeated.PASSES}


def sources():
    return {**repeated.sources(), str(SRC / "broadcast.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def modules():
    old = json.loads(BASE.read_text())["sha256"]
    files, hashes, entries = repeated.modules()
    HERE.mkdir(parents=True, exist_ok=True)
    with ZipFile(PREVIOUS) as sdk:
        for name in NAMES[:-2]:
            language, mode = name.split()
            path = HERE / (name+".wasm")
            if language == "Prior":
                tag = "simd" if mode == "portable" else "relaxed"
                path.write_bytes(sdk.read(f"slop-web/ripples-{tag}.wasm"))
                label = "Slop "+("distance" if mode == "portable" else "relaxed")
                raw = radii.inspect(path,label)
                hashes[name] = sha256(raw).hexdigest()
                files[name] = base64.b64encode(raw).decode()
                if hashes[name] != old["Slop "+mode]:
                    raise ValueError(f"Use the SDK from bd3e111 for {mode}")
            else:
                for ext in (".wasm",".wat",".dis"):
                    source = repeated.HERE / (name+ext)
                    (HERE / source.name).write_bytes(source.read_bytes())
                if language == "Slop":
                    text = " ".join(path.with_suffix(".wat").read_text().split())
                    if text.count("i32.or i32x4.splat") != 1 or hashes[name] == old[name]:
                        raise ValueError(f"Missing scalar row in {name}")
                elif hashes[name] != old[name]:
                    raise ValueError(f"Changed peer {name}")
    (HERE / "driver.js").write_bytes((repeated.HERE / "driver.js").read_bytes())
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
            fills.study(args.cpu, args.output, shape, files, hashes, names=NAMES, peers=PEERS,
                        entries=entries, directory=HERE, shapes=SHAPES, passes=PASSES,
                        rounds=ROUNDS, orders=ORDERS, fingerprints=sources, tools=versions)

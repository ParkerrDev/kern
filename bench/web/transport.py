"""Compare SDK input paths on one checked Wasm module in three browsers."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median

from bench import measure
from build import OUT, SRC, run

ENGINES = ("chromium", "firefox", "webkit")
SDK = Path("docs/web")


def hashes():
    paths = [SDK / "kern.mjs", SDK / "worker.mjs", SRC / "transport.js", SRC / "count.kn"]
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--rounds", type=int, default=15)
    cli.add_argument("--engines", nargs="+", choices=ENGINES, default=ENGINES)
    cli.add_argument("--output", type=Path, default=OUT / "transport.json")
    args = cli.parse_args()
    if not 1 <= args.rounds <= 1000:
        cli.error("Supply 1 to 1000 rounds")
    OUT.mkdir(exist_ok=True, parents=True)
    path = OUT / "transport.wasm"
    run("./kern", "build", SRC / "count.kn", "--target", "wasm32", "--io", "--stream",
        "--simd", "-o", path)
    run("wasm-validate", path)
    wasm = path.read_bytes()
    setup = dict(length=8 * 1024 * 1024, calls=4, seed=0x7b41ac53, rounds=args.rounds)
    data = dict(machine=platform.machine(), system=platform.system(), sources=hashes(),
                sha256=sha256(wasm).hexdigest(), bytes=len(wasm), setup=setup, engines={})
    for engine in args.engines:
        result = measure(engine, dict(wasm=b64encode(wasm).decode(), **setup), "transport.js")
        data["engines"][engine] = result
        print(engine, result["checks"], "transactions checked, median block ms",
              {k: round(median(v), 2) for k, v in result["samples"].items()}, flush=True)
    args.output.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()

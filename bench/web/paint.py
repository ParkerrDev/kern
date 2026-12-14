"""Replay the full Kern renderer and float blur probe across web engines."""
import argparse
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median
import struct
import sys
from time import perf_counter_ns

from bench import measure
from build import OUT, run

sys.path.append(str(Path(__file__).resolve().parents[2]))
from rune.paint.build import renderer, blur_probe
from rune.paint.compare_blur import cases
from rune.paint.kits import packets


def encoded(data):
    return base64.b64encode(data).decode()


def frame(name, data, expected=None, length=None):
    if expected and length is None:
        width, height = struct.unpack_from("<II", data, 4)
        length = width * height * 4
    return dict(name=name, packet=encoded(data), sha256=expected,
                limit=length if expected else 64 << 20)


def scenes():
    fixtures = json.loads(Path("rune/paint/frames.json").read_bytes())["cases"]
    data = json.loads(packets())
    for name, item in fixtures.items():
        raw = bytes.fromhex(data["inputs"][name])
        expected = item.get("rgba_sha256") or sha256(bytes.fromhex(item["rgba"])).hexdigest()
        yield frame(name, raw, expected)
        if name in data["clips"]:
            yield frame("clip/" + name, b"KRI1" + raw[4:], expected)
    for group, tag in (("blur", b"KRI2"), ("images", b"KRI3"), ("backdrop", b"KRI4")):
        for name, (packet, expected) in data[group]["checks"].items():
            raw = bytes.fromhex(packet)
            cpu, device = expected if group == "backdrop" else (expected, expected)
            yield frame(group + "/" + name, raw, cpu)
            yield frame("clip-" + group + "/" + name, tag + raw[4:], device)
        packet, expected = data[group]["demo"]
        yield frame(group, bytes.fromhex(packet), expected)
    for group in ("", "blur", "images", "backdrop"):
        batch = data[group] if group else data
        for n, packet in enumerate(batch["invalid"]):
            yield frame(f"invalid/{group}/{n}", bytes.fromhex(packet))
    # Expand the last texel test in the host to avoid shipping 16 MiB of zeros.
    packet, expected = data["images"]["checks"]["image-last-texel"]
    raw = bytes.fromhex(packet)
    aw, ah = struct.unpack_from("<II", raw, 16)
    prefix = raw[:40 + aw * ah] + struct.pack("<II", 2048, 2048)
    tail = bytearray(raw[-132:])
    struct.pack_into("<2f", tail, 84, 2047, 2047)
    yield dict(frame("atlas", prefix, expected), tail=encoded(tail))


def filters():
    rows = json.loads(Path("docs/blur.json").read_bytes())["cases"]
    for n, (row, case) in enumerate(zip(rows, cases(), strict=True)):
        size, additive, sigma, pixels = case
        raw = struct.pack(f"<IIIf{len(pixels)}f", *size, additive, sigma, *pixels)
        if sha256(raw).hexdigest() != row["input_sha256"]:
            raise ValueError("Changed linear blur fixture")
        yield frame(f"linear/{n}", raw, row["kern_sha256"], len(pixels) * 4)


def program(name, source, fixtures):
    file = OUT / f"{name}.kn"
    wasm = OUT / f"{name}.wasm"
    file.write_text(source)
    flags = [file, "--target", "wasm32", "--io", "--stream"]
    run("./kern", "check", *flags)
    start = perf_counter_ns()
    run("./kern", "build", *flags, "-o", wasm)
    elapsed = perf_counter_ns() - start
    run("wasm-validate", wasm)
    binary = wasm.read_bytes()
    info = dict(source_sha256=sha256(file.read_bytes()).hexdigest(), source_bytes=file.stat().st_size,
                sha256=sha256(binary).hexdigest(), bytes=len(binary), build_ns=elapsed,
                gzip=len(gzip.compress(binary, compresslevel=9, mtime=0)))
    return dict(wasm=encoded(binary), tests=list(fixtures)), info


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", default=["node"],
                     choices=["node", "chromium", "firefox", "webkit"])
    cli.add_argument("--rounds", type=int, default=15)
    cli.add_argument("--output", type=Path, default=OUT / "paint.json")
    args = cli.parse_args()
    if args.rounds < 1:
        cli.error("--rounds must be positive")
    OUT.mkdir(parents=True, exist_ok=True)
    modules, sizes = {}, {}
    for name, source, tests in (("paint", renderer()[0], scenes()), ("linear", blur_probe(), filters())):
        modules[name], sizes[name] = program(name, source, tests)
    payload = dict(programs=modules, rounds=args.rounds)
    results = dict(machine=platform.machine(), system=platform.system(), modules=sizes, engines={})
    for engine in args.engines:
        data = measure(engine, payload, "paint.js")
        results["engines"][engine] = data
        print(engine, data["version"], data["checks"], "transactions checked,", data["rejects"],
              "malformed scenes rejected, median ms",
              {n: round(median(v), 3) for n, v in data["samples"].items()}, flush=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()

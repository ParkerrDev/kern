"""Measure the Wasm files distributed inside the offline SDK."""
import argparse
from hashlib import sha256
import gzip
import json
from pathlib import Path
import platform
import re
from zipfile import ZipFile

from build import OUT, SRC, run

BASE = "a1c4c40"
# The published measurements refer to this SDK, including the original color modules.
ARCHIVE = SRC / "history/b394616/slop-web.zip"
RECORD = SRC / "footprint.json"
BYTE_FILTERS = {"filters-batch-u8.wasm", "filters-batch-u8-simd.wasm"}
FILTERS = BYTE_FILTERS | {"filters-batch.wasm", "filters-batch-simd.wasm"}
COLUMNS = {"columns-chunks.wasm", "columns-chunks-vector.wasm"}
POINTS = {"points.wasm", "points-batch.wasm", "points-batch-simd.wasm",
          "points-batch-preserve.wasm", "points-batch-preserve-simd.wasm"}
WINDOWS = {"rolling-batch-opt.wasm", "rolling-batch-opt-simd.wasm",
           "rolling-batch-i64-opt.wasm", "rolling-batch-i64-opt-simd.wasm"}
OLD_DIGEST = "1b3f265ca924ffb7e84f796cf0e347d98e0c16d4f16a7238c3ac359d5fb23e8d"


def sdk_prefix(archive):
    roots = [root for root in ("metal-web/", "metallang-web/", "slop-web/", "kern-web/") if root+"SHA256SUMS" in archive.namelist()]
    if len(roots) != 1:
        raise ValueError("Expected a single SDK directory")
    return roots[0]


def sizes(path):
    result = {}
    with ZipFile(path) as archive:
        prefix = sdk_prefix(archive)
        for entry in archive.infolist():
            if not entry.filename.endswith(".wasm"):
                continue
            name = entry.filename.removeprefix(prefix)
            if entry.filename != prefix + name or Path(name).name != name:
                raise ValueError(f"Unexpected SDK path {entry.filename}")
            raw = archive.read(entry)
            if name in result or not raw.startswith(b"\0asm\1\0\0\0"):
                raise ValueError(f"Invalid or duplicate Wasm file {name}")
            result[name] = dict(bytes=len(raw), gzip=len(gzip.compress(raw, 9, mtime=0)),
                                sha256=sha256(raw).hexdigest())
    if not result:
        raise ValueError("No Wasm in the SDK")
    return dict(bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest(), modules=result)


def verify():
    data = json.loads(RECORD.read_text())
    if data[BASE]["sha256"] != OLD_DIGEST or data["current"] != sizes(ARCHIVE):
        raise ValueError("SDK identity or size changed")
    old, new = (data[key]["modules"] for key in (BASE, "current"))
    additions = {"normalize-chunks-vector.wasm", "colors.wasm", "rolling.wasm", "rolling-i32.wasm",
                 "colors-batch.wasm", "rolling-batch.wasm", "vectors.wasm", "vectors-batch.wasm",
                 "vectors-batch-simd.wasm", "ripples-simd.wasm", "ripples-relaxed.wasm"}
    if old.keys() | additions | COLUMNS | FILTERS | POINTS | WINDOWS != new.keys():
        raise ValueError("Review the SDK module set")
    return old, new


def instructions(binary, count, inline):
    # Force one optimizing tier and check every defined function was compiled exactly once.
    script = 'new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]))'
    mode = "--trace-wasm-inlining" if inline else "--no-wasm-inlining"
    text = run("node", "--no-liftoff", "--no-wasm-lazy-compilation",
               "--wasm-num-compilation-tasks=1", "--print-wasm-code", mode, "-e", script, binary)
    entries = re.findall(r"index: (\d+)\nkind: wasm function\ncompiler: TurboFan\n"
                         r"[^\n]*\nInstructions \(size = (\d+)\)", text)
    if count < 1 or sorted(int(idx) for idx, _ in entries) != list(range(count)):
        raise ValueError(f"Unexpected functions in {binary}")
    binary.with_suffix(".asm" if inline else ".noinline.asm").write_text(text + "\n")
    return sum(int(size) for _, size in entries)


def native(path, label, modules):
    directory = OUT / "codegen" / label
    directory.mkdir(exist_ok=True, parents=True)
    result = {}
    with ZipFile(path) as archive:
        prefix = sdk_prefix(archive)
        for name, identity in modules.items():
            binary = directory / name
            if Path(name).name != name:
                raise ValueError(f"Invalid SDK member {name}")
            raw = archive.read(prefix + name)
            if sha256(raw).hexdigest() != identity["sha256"]:
                raise ValueError(f"Unexpected SDK module {name}")
            binary.write_bytes(raw)
            header = run("wasm-objdump", "-h", binary)
            count = int(re.search(r"Function .+ count: (\d+)", header)[1])
            binary.with_suffix(".wat").write_text(run("wasm2wat", binary) + "\n")
            result[name] = dict(sha256=identity["sha256"], functions=count,
                                instruction_bytes=instructions(binary, count, True),
                                no_inlining=instructions(binary, count, False))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--previous", type=Path, help=f"recheck the SDK from {BASE}")
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--native", action="store_true", help="dump V8 optimized code for both SDKs")
    args = cli.parse_args()
    if (args.write or args.native) and not args.previous:
        cli.error("--write and --native require --previous")
    if args.previous:
        prior = sizes(args.previous)
        if prior["sha256"] != OLD_DIGEST:
            cli.error(f"expected the archive published at {BASE}")
        if args.write:
            data = {BASE: prior, "current": sizes(ARCHIVE)}
            RECORD.write_text(json.dumps(data, indent=2) + "\n")
        elif prior != json.loads(RECORD.read_text())[BASE]:
            raise ValueError("Archived measurements differ")
    previous, current = verify()
    if args.native:
        results = dict(machine=platform.machine(), node=run("node", "--version"),
                       v8=run("node", "-p", "process.versions.v8"),
                       runs={BASE: native(args.previous, BASE, previous),
                             "current": native(ARCHIVE, "current", current)})
        record = SRC / "sdk-v8.json" if args.write else OUT / "codegen" / "sdk-v8.json"
        record.write_text(json.dumps(results, indent=2) + "\n")
    for name in sorted(current):
        print(name, previous.get(name, {}).get("bytes", "new"), current[name]["bytes"])

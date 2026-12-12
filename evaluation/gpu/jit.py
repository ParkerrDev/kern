"""One public SM89 JIT correctness run. No cache changes or acceptance scoring."""
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from time import perf_counter_ns

import native
import trial as t

CASE = "BS-GPU-0018"
HOST = native.TOP / "build/gpu/host"
LINK = ["ld", "-pie", "-z", "noexecstack", "-z", "relro", "-z", "now",
        "--dynamic-linker", "/lib64/ld-linux-x86-64.so.2"]
TIMING = re.compile(rb"^kern_jit setup_ns=(\d+) create_ns=(\d+) add_ns=(\d+) "
                    rb"complete_ns=(\d+) wall_ms_bits=([0-9a-f]{8})$", re.M)


def inspect_jit(out):
    image = (out / "device.cubin").read_bytes()
    t.require(64 <= len(image) <= 16 * 1024 * 1024 and
              image[:8] == b"\x7fELF\x02\x01\x01A" and image[16:20] == b"\x02\x00\xbe\x00"
              and image[49] == 89, "bad SM89 envelope")
    code = t.run(["cuobjdump", "-sass", "device.cubin"], out)
    dis = t.run(["nvdisasm", "device.cubin"], out)
    t.require(code == (out / "device.sass").read_bytes() and
              dis == (out / "device.dis").read_bytes(), "changed native listings")
    kernels = sorted(native.ENTRIES)
    helpers = sorted(["__cuda_sm70_shflsync_up_p", "__cuda_reduxsync_s32_add"])
    listing = dis.decode()
    entries = re.findall(r'\.other\s+(\w+),@"STO_CUDA_ENTRY STV_DEFAULT"', listing)
    weak = re.findall(r"\.weak\s+(\w+)", listing)
    funcs = re.findall(r"Function : (\w+)", code.decode())
    t.require(sorted(entries) == kernels and listing.count("STO_CUDA_ENTRY") == len(kernels)
              and sorted(weak) == helpers and sorted(funcs) == sorted(kernels+helpers)
              and b"code for sm_89" in code, "incorrect JIT kernels or support functions")
    return image


def parse_timings(log, elapsed):
    rows = TIMING.findall(log)
    t.require(len(rows) == 1, "missing or duplicate JIT timing line")
    setup, create, add, complete = map(int, rows[0][:4])
    raw = rows[0][-1].decode()
    wall, = struct.unpack(">f", bytes.fromhex(raw))
    t.require(math.isfinite(wall) and wall >= 0, "invalid driver wall clock")
    t.require(setup + create + add + complete <= elapsed, "invalid JIT interval")
    return dict(setup_ns=setup, create_ns=create, add_ns=add, complete_ns=complete,
                link_calls_ns=create+add+complete, driver_wall_ms=wall, driver_float_hex=raw)


def build(out):
    source = native.SOURCE
    staged = out / "native/gpu"
    staged.mkdir(parents=True)
    for name in ("jit.s", "kernels.ptx", "host.s"):
        shutil.copyfile(source / name, staged / name)
    for name in ("host", "jit"):
        t.run(["as", "--64", "native/gpu/" + name + ".s", "-o", name + ".o"], out)
        t.run([*LINK, "-o", name, name + ".o", "-lcuda", "-lc"], out)
    t.require((out / "host").read_bytes() == HOST.read_bytes(),
              "rebuild the assembly host with make -f native/gpu/Makefile build/gpu/host")
    ptx = (staged / "kernels.ptx").read_bytes()
    t.require(ptx and b"\0" not in ptx and len(ptx) <= 1048576, "invalid PTX size or string")
    t.require((out / "jit").read_bytes().count(ptx+b"\0") == 1, "embedded PTX changed")
    (out / "kernels.ptx").write_bytes(ptx)
    return {str(p.relative_to(out)): t.digest(p.read_bytes()) for p in sorted(staged.iterdir())}


def run_physical(out, report, name, cmd, payload=b""):
    info = t.hardware(out)
    report.setdefault("preflight", {})[name] = info
    t.available(info)
    with (out / "commands.jsonl").open("ab") as log:
        log.write(t.canonical(cmd) + b"\n")
    start = perf_counter_ns()
    proc = subprocess.run(cmd, cwd=out, capture_output=True, input=payload, timeout=90)
    elapsed = perf_counter_ns() - start
    report.setdefault("process_wall_ns", {})[name] = elapsed
    (out / (name + ".stderr")).write_bytes(proc.stderr)
    (out / (name + ".stdout")).write_bytes(proc.stdout)
    if proc.returncode and b"CUDA_ERROR_DEVICE_UNAVAILABLE" in proc.stderr:
        raise t.DeviceBlocked("CUDA_ERROR_DEVICE_UNAVAILABLE")
    t.require(proc.returncode == 0, f"{name} error {proc.returncode}: {proc.stderr!r}")
    if name == "jit":
        report["jit_intervals"] = parse_timings(proc.stderr, elapsed)
    return proc.stdout


def execute(out, report):
    t.require("CUDA_VISIBLE_DEVICES" not in os.environ, "need unremapped device zero")
    report["source_digests"] = build(out)
    report["tools"] = {tool: t.run([tool, "--version"], out).decode().strip()
                       for tool in ["as", "ld", "cuobjdump", "nvdisasm"]}
    rows = [row for row in t.cases() if row["id"] == CASE]
    t.require(len(rows) == 1 and rows[0]["parameters"]["scenario"] == "first_use_jit",
              "changed JIT catalog entry")
    fixture = t.fixture(rows[0], out, None)
    t.require(fixture["operation"] == "vector_add" and fixture["elements"] == 65536,
              "changed JIT fixture")
    report["fixture"] = fixture
    wire = native.stream(out, [fixture])
    (out / "request.bin").write_bytes(wire)
    image = run_physical(out, report, "jit", ["./jit"])
    (out / "device.cubin").write_bytes(image)
    for tool, flags, suffix in [("cuobjdump", ["-sass"], "sass"), ("nvdisasm", [], "dis"),
                                ("cuobjdump", ["-res-usage"], "resources")]:
        data = t.run([tool, *flags, "device.cubin"], out)
        (out / ("device." + suffix)).write_bytes(data)
    t.require(inspect_jit(out) == image, "native image mismatch")
    report["module_digest"] = t.digest(image)
    t.require((out / "host").read_bytes() == HOST.read_bytes(), "assembly host changed")
    reply = run_physical(out, report, "host", [str(HOST), "device.cubin"], wire)
    t.require((out / "host").read_bytes() == HOST.read_bytes(), "assembly host changed")
    report["matches"] = native.check_results(out, image, reply, [fixture])
    t.require((out / "device.cubin").read_bytes() == image, "changed retained image")
    report.update(development_status="OUTPUTS_MATCH", observations=1)
    print("SM89 image", report["module_digest"], "bytes", len(image))
    print("JIT intervals", report["jit_intervals"])
    print("Process wall ns", report["process_wall_ns"])
    print(CASE, "public output and module echo matched, scoring disabled")


def main():
    base = t.ROOT / "build"
    base.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=base, prefix="jit-"))
    print("Artifacts in", out, flush=True)
    report = dict(
        scope="PUBLIC_FRESH_PROCESS_DRIVER_JIT", scored=False, acceptance="NOT_RUN",
        utc=datetime.now(timezone.utc).isoformat(), observations=0,
        caches="Uncontrolled and unchanged. A fresh process does not imply a cold driver cache.",
        environment_present=[key for key in sorted(os.environ)
                             if key.startswith(("CUDA_CACHE_", "CUDA_MODULE_", "CUDA_FORCE_"))],
        timing_scope="Separate fresh linker and host processes. Intervals overlap. See jit.md.",
        harness={str(p.relative_to(native.TOP)): t.digest(p.read_bytes()) for p in [
            Path(__file__).resolve(), t.ROOT / "native.py", t.ROOT / "trial.py",
            t.ROOT.parent / "contract.py", t.ROOT.parent / "catalog/benchmark_suites.json"]})
    try:
        execute(out, report)
    except (t.DeviceBlocked, FileNotFoundError) as exc:
        report.update(development_status="BLOCKED", reason=str(exc))
        raise SystemExit(f"BLOCKED: {exc}") from exc
    except Exception as exc:
        report.update(development_status="ERROR", reason=str(exc))
        raise
    finally:
        report["artifacts"] = {str(p.relative_to(out)): t.digest(p.read_bytes())
                               for p in sorted(out.rglob("*")) if p.is_file()}
        (out / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()

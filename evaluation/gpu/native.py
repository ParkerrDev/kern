"""Bounded public correctness check for Kern's assembly device programs."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

import trial as t

TOP = t.ROOT.parents[1]
SOURCE = TOP / "native/gpu"
DIRECT = "f48cd74c61b0f1a7c53228d5423f97042f4b3ae1bc597a9ca299f83ed7453e29"
ENTRIES = {"vector_add", "bounded_reduction", "prefix_scan", "add_offsets", "tiled_matmul"}


def inspect(out, name):
    raw = (out / (name + ".cubin")).read_bytes()
    t.require(name in ("direct", "device") and len(raw) >= 64 and
              raw[:8] == b"\x7fELF\x02\x01\x01A" and raw[16:20] == b"\x02\x00\xbe\x00"
              and raw[49] == 89, "bad device envelope")
    if name == "direct":
        t.require(t.digest(raw) == DIRECT, "unexpected literal instruction image")
    code = t.run(["cuobjdump", "-sass", name + ".cubin"], out)
    t.require(code == (out / (name + ".sass")).read_bytes(), "stale disassembly")
    expected = {"vector_add"} if name == "direct" else ENTRIES
    entries = re.findall(r"Function : (\w+)", code.decode())
    t.require(b"code for sm_89" in code and len(entries) == len(expected) and
              set(entries) == expected, "incorrect device entry points")
    dis = t.run(["nvdisasm", name + ".cubin"], out)
    t.require(dis == (out / (name + ".dis")).read_bytes(), "stale native listing")
    return raw


def stream(out, rows):
    t.require(1 <= len(rows) <= 20, "case count")
    data = bytearray(struct.pack("<I", len(rows)))
    for case in rows:
        payload = (out / (case["case_id"] + ".in")).read_bytes()
        t.require(t.digest(payload) == case["input_digest"], "input mismatch")
        data.extend(struct.pack("<II", t.OPS[case["operation"]], case["elements"]))
        data.extend(payload)
    return data


def check_results(out, image, reply, rows):
    t.require(reply[:len(image)] == image, "loaded image receipt mismatch")
    pos = len(image)
    results = {}
    for case in rows:
        ident = case["case_id"]
        length = case["output_bytes"]
        block = reply[pos:pos+length]
        (out / (ident + ".actual")).write_bytes(block)
        t.require(len(block) == length and t.digest(block) == case["expected_digest"],
                  f"{ident} output mismatch")
        results[ident] = dict(actual_digest=t.digest(block), fixture_digest=case["fixture_digest"])
        pos += length
    t.require(pos == len(reply), "trailing result bytes")
    return results


def execute(out, report, name, rows):
    image = inspect(out, name)
    data = stream(out, rows)
    info = t.hardware(out)
    report.setdefault("preflight", {})[name] = info
    t.available(info)
    args = ["./host", name + ".cubin"] + (["direct"] if name == "direct" else [])
    reply = t.run(args, out, input=data)
    checks = check_results(out, image, reply, rows)
    report["modules"][name] = dict(sha256=t.digest(image), matches=checks)
    print(name, len(checks), "public results matched")


def main():
    path = t.ROOT / "build"
    path.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=path, prefix="native-"))
    print("Artifacts in", out, flush=True)
    report = dict(scope="PUBLIC_NATIVE_DEVICE_DEVELOPMENT", scored=False,
                  utc=datetime.now(timezone.utc).isoformat(), modules={},
                  sources={str(p.relative_to(TOP)): t.digest(p.read_bytes()) for p in
                           [SOURCE / f for f in ("Makefile", "host.s", "kernels.ptx", "add-sm89.s")]
                           + [t.ROOT / f for f in ("trial.py", "native.py", "mat_oracle.cpp")]})
    try:
        t.require("CUDA_VISIBLE_DEVICES" not in os.environ, "need unremapped device zero")
        subprocess.run(["make", "-f", "native/gpu/Makefile", "inspect", f"OUT={out}"],
                       check=True, cwd=TOP, timeout=90, stdout=subprocess.DEVNULL)
        report["assembler"] = t.run(["ptxas", "--version"], out).decode().strip()
        report["binutils"] = t.run(["as", "--version"], out).decode().splitlines()[0]
        matrix = t.build_oracle(out)
        rows = [t.fixture(c, out, matrix) for c in t.cases()]
        (out / "fixtures.json").write_text(json.dumps(rows, indent=2) + "\n")
        regular = [r for r in rows if r["comparison"] == "cuda_cpp"]
        direct = [r for r in rows if r["case_id"] == "BS-GPU-0014"]
        t.require(len(regular) == 15 and len(direct) == 1, "incomplete device fixtures")
        report["outside_run"] = [r["case_id"] for r in rows if r not in regular + direct]
        for name, subset in (("direct", direct), ("device", regular)):
            execute(out, report, name, subset)
        report["development_status"] = "OUTPUTS_MATCH"
    except (t.DeviceBlocked, FileNotFoundError) as e:
        report.update(development_status="BLOCKED", reason=str(e))
        raise SystemExit(f"BLOCKED: {e}") from e
    except Exception as e:
        report.update(development_status="ERROR", reason=str(e))
        raise
    finally:
        t.save(out, report)


if __name__ == "__main__":
    main()

"""Public integer fixtures and a single, unscored CUDA comparator check."""
import argparse
from array import array
from datetime import datetime, timezone
from hashlib import shake_256
from itertools import accumulate
import json
from math import isqrt
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from contract import PUBLIC, canonical, digest, files, require

OPS = {"vector_add": 1, "bounded_reduction": 2, "prefix_scan": 3, "tiled_matmul": 4,
       "cumulative_change": 5, "resident_matmul": 6}
SCENARIOS = {
    "complete_host_device_application": ("cumulative_change", 65539),
    "direct_native_assembly_kernel": ("vector_add", 4099),
    "first_use_jit": ("vector_add", 65536),
    "transfer_dominated": ("vector_add", 1048576),
    "steady_compute": ("resident_matmul", 65536),
}
FIXTURE_ONLY = {"direct_native_assembly_kernel", "first_use_jit"}
# Public traces describe misuse for a future checker. Never launch invalid kernels.
NEGATIVE = {
    "device_bounds_negative": [[["read", 1024]]],
    "device_lifetime_negative": [[["free"]]],
    "barrier_and_race_negative": [
        [["barrier", 31]], [["write", 4, 0], ["write", 4, 1]],
    ],
}
CXX = ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror"]


class DeviceBlocked(RuntimeError):
    """Unavailable physical device or insufficient free resources."""


def cases():
    catalog = files(PUBLIC, False)["benchmark_suites.json"]
    result = [c for c in json.loads(catalog)["cases"] if c["suite_id"] == "BS-GPU"]
    require(len(result) == 20, "expected all 20 BS-GPU cases")
    return result


def trace_oracle(trace):
    live = False
    outstanding = False
    writers = {}
    for event, *args in trace:
        if event == "alloc":
            require(not live and len(args) == 1, "invalid allocation")
            live = True
            words, = args
        elif event == "launch":
            require(live and not outstanding, "invalid launch")
            outstanding = True
            lanes, = args
            writers.clear()
        elif event == "sync":
            require(outstanding, "unexpected synchronization")
            outstanding = False
        elif event == "free":
            require(live, "unexpected release")
            if outstanding:
                return "LIFETIME"
            live = False
        elif event == "barrier":
            require(outstanding, "missing launch")
            if args != [lanes]:
                return "BARRIER"
            writers.clear()
        else:
            require(outstanding and event in {"read", "write"}, "unexpected device action")
            if not 0 <= args[0] < words:
                return "BOUNDS"
            if event == "write":
                word, lane = args
                require(0 <= lane < lanes, "invalid lane")
                if writers.setdefault(word, lane) != lane:
                    return "RACE"
    require(not live and not outstanding, "incomplete trace")
    return "OK"


def inputs(case_id, seed, elements, channels):
    require(sys.byteorder == "little" and array("i").itemsize == 4, "need little-endian i32")
    require(1 <= elements <= 1048576 and channels in {1, 2}, "oversized fixture")
    key = f"kern/gpu/v1/{case_id}/{seed}".encode("ascii")
    stream = shake_256(key).digest(elements * channels)
    return array("i", ((x & 31) - 16 for x in stream))


def oracle(op, n, values, matrix):
    if op in {"tiled_matmul", "resident_matmul"}:
        width = isqrt(n)
        require(width * width == n, "non-square matrix")
        return subprocess.check_output([matrix, str(width)], input=values.tobytes(), timeout=60)
    if op == "bounded_reduction":
        return struct.pack("<i", sum(values))
    if op == "prefix_scan":
        return array("i", accumulate(values)).tobytes()
    require(op in {"vector_add", "cumulative_change"}, "unknown operation")
    totals = (x + y for x, y in zip(values[:n], values[n:], strict=True))
    return array("i", accumulate(totals) if op == "cumulative_change" else totals).tobytes()


def fixture(case, out, matrix):
    ident = case["id"]
    params = case["parameters"]
    scenario = params.get("scenario")
    if scenario in NEGATIVE:
        traces = [[["alloc", 1024], ["launch", 32], *actions, ["sync"], ["free"]]
                  for actions in NEGATIVE[scenario]]
        traces.append([["alloc", 1024], ["launch", 32], ["read", 1023], ["write", 4, 0],
                       ["barrier", 32], ["write", 4, 1], ["sync"], ["free"]])
        payload = canonical(traces)
        expected = canonical([trace_oracle(t) for t in traces])
        spec = dict(operation="trace", comparison="fixture_only")
    else:
        op, n = SCENARIOS[scenario] if scenario else (params["operation"], params["elements"])
        source = inputs(ident, params["seed"], n, 1 if op in {"bounded_reduction", "prefix_scan"} else 2)
        payload = source.tobytes()
        expected = oracle(op, n, source, matrix)
        require(len(expected) == (4 if op == "bounded_reduction" else 4 * n), "oracle size")
        spec = dict(operation=op, elements=n, repeats=4 if op == "resident_matmul" else 1,
                    comparison="fixture_only" if scenario in FIXTURE_ONLY else "cuda_cpp")
    (out / f"{ident}.in").write_bytes(payload)
    (out / f"{ident}.expected").write_bytes(expected)
    spec.update(case_id=ident, case_digest=digest(canonical(case)), seed=params["seed"],
                input_digest=digest(payload), expected_digest=digest(expected),
                output_bytes=len(expected))
    return dict(spec, fixture_digest=digest(canonical(spec)))


def run(command, out, **kwargs):
    with (out / "commands.jsonl").open("ab") as log:
        log.write(canonical(command) + b"\n")
    proc = subprocess.run(command, timeout=90, cwd=out, stderr=subprocess.PIPE,
                          stdout=subprocess.PIPE, **kwargs)
    with (out / "diagnostics.log").open("ab") as log:
        log.write(proc.stderr)
    if proc.returncode and b"CUDA_ERROR_DEVICE_UNAVAILABLE" in proc.stderr:
        raise DeviceBlocked("CUDA_ERROR_DEVICE_UNAVAILABLE")
    if proc.returncode:
        raise RuntimeError(f"{command[0]} failed ({proc.returncode}): {proc.stderr.decode(errors='replace')}")
    return proc.stdout


def build_oracle(out):
    run([*CXX, "-O3", str(ROOT / "mat_oracle.cpp"), "-o", "mat_oracle"], out)
    return out / "mat_oracle"


def hardware(out):
    fields = ["name", "compute_cap", "driver_version", "memory.total", "memory.free",
              "vbios_version", "power.limit", "utilization.gpu", "compute_mode"]
    result = run(["nvidia-smi", "-i", "0", "--query-gpu=" + ",".join(fields),
                  "--format=csv,noheader,nounits"], out).decode().strip()
    info = dict(zip(fields, result.split(", "), strict=True))
    clients = run(["nvidia-smi", "-i", "0", "--query-compute-apps=used_gpu_memory",
                   "--format=csv,noheader,nounits"], out).decode().strip()
    info["compute_clients"] = len(clients.splitlines())
    return info


def available(info):
    if info["compute_cap"] != "8.9":
        raise DeviceBlocked("wrong device architecture")
    if info["compute_mode"] == "Prohibited":
        raise DeviceBlocked("CUDA context creation prohibited")
    if info["compute_mode"].startswith("Exclusive") and info["compute_clients"] > 0:
        raise DeviceBlocked("GPU held by an exclusive compute client")
    if int(info["memory.free"]) < 384 or int(info["utilization.gpu"]) >= 40:
        raise DeviceBlocked("GPU busy or low on free memory")


def build_comparator(out):
    nvcc = shutil.which("nvcc")
    require(nvcc, "nvcc unavailable")
    include = Path(nvcc).resolve().parents[1] / "include"
    run([*CXX, "-O2", "-I" + str(include), str(ROOT / "runner.cpp"), "-lcuda", "-o", "runner"], out)
    run(["nvcc", "-std=c++17", "-arch=sm_89", "--cubin", str(ROOT / "kernels.cu"),
         "-o", "comparator.cubin", "--ptxas-options=-v"], out)
    code = run(["cuobjdump", "--dump-sass", "comparator.cubin"], out)
    (out / "comparator.sass").write_bytes(code)
    require(b"code for sm_89" in code and code.count(b"Function :") == 5,
            "expected five native functions")


def compare(out, fixtures):
    selected = [f for f in fixtures if f["comparison"] == "cuda_cpp"]
    stream = bytearray(struct.pack("<I", len(selected)))
    for spec in selected:
        source = (out / (spec["case_id"] + ".in")).read_bytes()
        require(digest(source) == spec["input_digest"], "input digest mismatch")
        stream.extend(struct.pack("<II", OPS[spec["operation"]], spec["elements"]))
        stream.extend(source)
    cubin = (out / "comparator.cubin").read_bytes()
    response = run(["./runner", "comparator.cubin"], out, input=stream)
    require(response[:len(cubin)] == cubin, "module input differs from retained cubin")
    offset = len(cubin)
    checks = {}
    for spec in selected:
        ident = spec["case_id"]
        data = response[offset:offset + spec["output_bytes"]]
        (out / (ident + ".actual")).write_bytes(data)
        require(digest(data) == spec["expected_digest"], f"wrong CUDA output for {ident}")
        checks[ident] = dict(actual_digest=digest(data), fixture_digest=spec["fixture_digest"])
        offset += len(data)
    require(offset == len(response), "unexpected driver data")
    return checks


def save(out, report):
    report["artifacts"] = {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())
                           if p.name != "receipt.json"}
    (out / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu", action="store_true", help="also run one sm_89 CUDA correctness pass")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="trial-", dir=build))
    print(f"Artifacts in {out}", flush=True)
    report = dict(scope="PUBLIC_FIXTURES_ONLY", scored=False, candidate_run=False,
                  utc=datetime.now(timezone.utc).isoformat(), comparator_status="NOT_RUN",
                  catalog_digest=digest((PUBLIC / "benchmark_suites.json").read_bytes()),
                  contract_loader_digest=digest((ROOT.parent / "contract.py").read_bytes()),
                  sources={p: digest((ROOT / p).read_bytes()) for p in
                           ["trial.py", "mat_oracle.cpp", "kernels.cu", "runner.cpp"]},
                  compiler=run(["g++", "--version"], out).decode().splitlines()[0])
    matrix = build_oracle(out)
    rows = [fixture(c, out, matrix) for c in cases()]
    (out / "fixtures.json").write_text(json.dumps(rows, indent=2) + "\n")
    if args.gpu:
        report["scope"] = "CUDA_CPP_COMPARATOR_CORRECTNESS_ONLY"
        try:
            report["nvcc"] = run(["nvcc", "--version"], out).decode().strip()
            build_comparator(out)
            report["device"] = hardware(out)
            available(report["device"])
            report["matches"] = compare(out, rows)
            report["comparator_status"] = "OUTPUTS_MATCH"
            print(f"{len(report['matches'])} CUDA comparator outputs matched")
        except (DeviceBlocked, FileNotFoundError) as error:
            report.update(comparator_status="BLOCKED", reason=str(error))
            save(out, report)
            raise SystemExit(f"BLOCKED: {error}") from error
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
            report.update(comparator_status="ERROR", reason=str(error))
            save(out, report)
            raise
    save(out, report)
    print(f"{len(rows)} public fixtures. No candidate run or score.")


if __name__ == "__main__":
    main()

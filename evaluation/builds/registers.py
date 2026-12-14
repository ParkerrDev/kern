"""Paired register-call builds and exact whole-process comparisons on x86-64."""
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import struct
import subprocess
import tempfile

from evaluation.stats import require
from evaluation.stats.timings import ratios
from . import ROOT, chain_process as process, chains, scale, scale_verify, selection, sha

REPORT = ROOT / "bench/chain-registers.json"
COMPILERS = {
    "Kern": "7f67a9655656cc3353f11b203f4e0b7fd36c2b145849b935e28a37b2c2bc3532",
    "Previous": "d0171d76341aaf73c95dcd43201a33dc3cf2e6ede9a81523e1d7be1e318d6c05",
}
CHECKED = {
    1000: "703521cfa1ac1fa64b45af3bfd3e1edcc0e6adc750fd32781070a6d94c703cfb",
    10000: "b5ed0d1a7b54a9f4ea95dd2f08870185d344fe79a6532cbecd05c44580ced9dc",
    100000: "f6f31f2507e274241199b48812cb55783f312238e4c8404aea592df9e1447552",
}
RUST = ["--edition=2024", "-Copt-level=2", "-Ccodegen-units=1", "-Cstrip=symbols"]
PLAN = dict(process.PLAN, version="KERN-REGISTERS1", stripped=COMPILERS, group=32,
            build=selection.PLAN["build"], rust=RUST, rust_limit_s=210, rust_address_mib=4096,
            rust_stack=chains.PLAN["stack"], rust_worker_stack=chains.PLAN["rust_min_stack"])


def pins():
    files = (Path(__file__), Path(selection.__file__), selection.REPORT, Path(scale.__file__),
             Path(process.__file__), process.TIMER, chains.REPORT)
    return {p.name: sha(p.read_bytes()) for p in files}


def inspect(code, n, source):
    """Independently reconstruct register flow, all key/value pairs and group exits."""
    lines = source.splitlines()
    keys = [int(line.split(b" == ")[1].split()[0]) for line in lines]
    require(len(keys) == n and set(keys) == set(range(n)), "key permutation changed")
    pos, last = 176, None
    for start in range(0, n, 32):
        block = keys[start:start+32]
        if start + len(block) == n:
            require(code[pos:pos+5] == bytes.fromhex("488b442408"), "wrong incoming argument")
            pos += 5
        entry = pos
        for k in reversed(block):
            body = b"\x48\x3d" + struct.pack("<i", k) + b"\x48\xc7\xc1" + struct.pack("<i", -k-1)
            body += b"\x48\x0f\x44\xc1"
            require(code[pos:pos+17] == body, f"changed selector at {pos}")
            pos += 17
        if last is None:
            edge = b"\xc3"
        elif last - pos - 2 >= -128:
            edge = b"\xeb" + struct.pack("b", last - pos - 2)
        else:
            edge = b"\xe9" + struct.pack("<i", last - pos - 5)
        require(code[pos:pos+len(edge)] == edge, f"wrong successor at {pos}")
        last, pos = entry, pos + len(edge)
    require(int.from_bytes(code[24:32], "little") == pos, "wrong code boundary")


def rust_programs(folder, library):
    meta = json.loads(chains.REPORT.read_bytes())["library"]
    require(scale.describe(library.read_bytes()) == {k: meta[k] for k in ("sha256", "bytes")},
            "wrong Rust dependency")
    folder.mkdir(exist_ok=True, parents=True)
    lib = folder / meta["name"]
    if lib.resolve() != library.resolve():
        shutil.copyfile(library, lib)
    for limit, value in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_AS, PLAN["rust_address_mib"] << 20),
                         (resource.RLIMIT_STACK, PLAN["rust_stack"])):
        resource.setrlimit(limit, (value, resource.getrlimit(limit)[1]))
    env = dict(os.environ, RUST_MIN_STACK=str(PLAN["rust_worker_stack"]))
    for n in scale.COUNTS:
        src, output = folder/f"chain{n}.rs", folder/f"opt-rust-{n}"
        src.write_bytes(scale.sources(n)["rs"])
        output.unlink(missing_ok=True)
        p = subprocess.run(["timeout", "-k", "5", str(PLAN["rust_limit_s"]), "rustc", *RUST,
                            "--extern", f"anyhow={lib}", src, "-o", output], env=env)
        if p.returncode:
            output.unlink(missing_ok=True)
        print(n, p.returncode, flush=True)


def jobs(sizes):
    require(sizes == sorted(set(sizes) & scale.COUNTS.keys()), "unknown Rust size")
    ref = json.loads(selection.REPORT.read_bytes())
    return {key: selection.engines(n, ref["sizes"]) + (["Rust -O2"] if n in sizes else [])
            for n, key in scale.COUNTS.items()}


def check_images(images, plan):
    prior = json.loads(selection.REPORT.read_bytes())["images"]
    require(images.keys() == plan.keys(), "different workloads")
    for n, key in scale.COUNTS.items():
        row = images[key]
        require(set(row) == set(plan[key]), "missing or unexpected configuration")
        for name, data in row.items():
            scale_verify.artifact(data)
            if name == "Kern":
                require(data["sha256"] == CHECKED[n], "register image changed")
            elif name != "Rust -O2":
                peer = "Kern" if name == "Previous" else name
                require(data == prior[key][peer], "reference image changed")


def collect(tools, peers, optimized, rust, work):
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    model = next(x.split(":", 1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                 if x.startswith("model name"))
    machine = dict(cpu=cpu, arch=platform.machine(), kernel=platform.release(), model=model)
    versions = {k: subprocess.check_output([k, "--version"], text=True).splitlines()[0]
                for k in ("rustc", "clang", "gcc")}
    timer = work/"timer"
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", process.TIMER, "-o", timer],
                   check=True, timeout=30)
    for name, tool in tools.items():
        subprocess.run(["strip", "--strip-all", "-o", work/name, tool], check=True, timeout=15)
        require(sha((work/name).read_bytes()) == COMPILERS[name], "different compiler")
    sizes = [n for n in scale.COUNTS if (rust/f"opt-rust-{n}").is_file()]
    plan = jobs(sizes)
    sources, images, programs = {}, {}, {}
    reference = json.loads(chains.REPORT.read_bytes())
    for n, key in scale.COUNTS.items():
        source = scale.sources(n)
        for ext, data in source.items():
            require(scale.describe(data) == reference["projects"][key]["files"][ext], "source changed")
        src = sources[key] = work/f"chain{n}.kn"
        src.write_bytes(source["kn"])
        images[key] = {}
        for name in plan[key]:
            if name in tools:
                exe = work/f"{name}-{n}"
                selection.timer_build(tools[name], src, exe)
                subprocess.run([tools[name], "audit", exe], check=True, capture_output=True, timeout=15)
                (inspect if name == "Kern" else selection.inspect)(exe.read_bytes(), n, source["kn"])
            elif name == "Rust -O2":
                exe = rust/f"opt-rust-{n}"
            elif name in selection.PROFILES:
                mode, cc = selection.PROFILES[name]
                exe = optimized/f"{mode}-{cc}-{n}"
            else:
                exe = peers/f"image-{n}-{name}"
            programs[key, name] = exe
            images[key][name] = scale.describe(exe.read_bytes())
    check_images(images, plan)
    for n, key in scale.COUNTS.items():
        for name in plan[key]:
            scale.oracle(n, False, [programs[key, name]])
    runs = []
    for row in process.schedule(plan):
        key, order = row["case"], row["order"]
        times = {k: process.observe(timer, programs[key, k], row) for k in order}
        builds = {}
        for k in order:
            if k in tools:
                output = work/"result"
                builds[k] = selection.timer_build(tools[k], sources[key], output)
                require(scale.describe(output.read_bytes()) == images[key][k], "different build result")
        runs.append(dict(row, measurements=times, builds=builds))
    for (key, name), exe in programs.items():
        require(scale.describe(exe.read_bytes()) == images[key][name], "changed during trial")
    return dict(plan=PLAN, machine=machine, tools=versions, sizes=sizes, pins=pins(), images=images,
                timer=scale.describe(timer.read_bytes()), runs=runs)


def analyze(raw):
    require(raw["plan"] == PLAN and raw["pins"] == pins(), "protocol changed")
    require(raw["machine"]["arch"] == "x86_64" and raw["machine"]["cpu"] >= 0, "wrong host")
    require(set(raw["tools"]) == {"rustc", "clang", "gcc"} and all(raw["tools"].values()), "tool versions")
    scale_verify.artifact(raw["timer"])
    plan = jobs(raw["sizes"])
    check_images(raw["images"], plan)
    cells = {}
    for expected, r in zip(process.schedule(plan), raw["runs"], strict=True):
        key, order, block = expected["case"], expected["order"], expected["block"]
        values, builds = r["measurements"], r["builds"]
        require(r == dict(expected, measurements=values, builds=builds), "inputs or schedule changed")
        require(set(order) == set(values) and builds.keys() == COMPILERS.keys(), "missing observation")
        for label, v in values.items():
            require(v["output"] == sha(f'{expected["answer"]}\n'.encode()), "wrong result")
            require(type(v["cpu_us"]) is int and v["cpu_us"] >= 0, "invalid CPU time")
            costs = [v[m] for m in process.METRICS] + list(builds.values())
            require(all(type(x) is int and x > 0 for x in costs), "invalid measurement")
            if block < 0 or label == "Kern":
                continue
            metrics = {m: (values["Kern"][m], v[m]) for m in process.METRICS}
            if label == "Previous":
                metrics["build_ns"] = (builds["Kern"], builds[label])
            first = "candidate" if order.index("Kern") < order.index(label) else "baseline"
            for metric, (candidate, baseline) in metrics.items():
                cells.setdefault(f"{key}/{label}/{metric}", []).append(dict(
                    block=str(block), first=first, candidate=candidate, baseline=baseline,
                    candidate_ok=True, baseline_ok=True))
    return ratios(cells, list(cells), False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-rust", type=Path, help="build optimized Rust programs into this directory")
    parser.add_argument("--library", type=Path)
    parser.add_argument("--collect", type=Path, help="directory of prepared development programs")
    parser.add_argument("--current", type=Path, default=ROOT/"kern")
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--optimized", type=Path, default=ROOT/"build")
    parser.add_argument("--rust", type=Path, default=ROOT/"build")
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    if args.prepare_rust:
        if not args.library:
            parser.error("--prepare-rust needs --library")
        rust_programs(args.prepare_rust, args.library)
    elif args.collect:
        if not args.prior:
            parser.error("--collect needs --prior")
        with tempfile.TemporaryDirectory() as tmp:
            data = collect({"Kern": args.current, "Previous": args.prior}, args.collect,
                           args.optimized, args.rust, Path(tmp))
        result = analyze(data)
        with args.out.open("x") as stream:
            stream.write(json.dumps(data, separators=(",", ":"), sort_keys=True)+"\n")
        print(json.dumps(result, sort_keys=True))
    else:
        print(json.dumps(analyze(json.loads(args.out.read_bytes())), sort_keys=True))

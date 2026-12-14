"""Time the checked comparison lowering with the previous build and C/Rust peers."""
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
import time

from evaluation.stats import require
from evaluation.stats.timings import ratios
from . import ROOT, chain_process as process, chains, scale, scale_verify, sha, startup

REPORT = ROOT / "bench/chain-select.json"
COMPILERS = {
    "Kern": "769876d67f08ba5fc349d2e90bb38a2fdf0441f4cf8c379cfd93e602fb7d6669",
    "Previous": "b4ad86b1286393d546bef376db32392ad5ce05e1a6a05a72d4f4076bfd11ee76",
}
CHECKED = {
    1000: "9680a2f14dc03a65677a2c6c268e6af208e8c5118ef1cb3240c31014405543ee",
    10000: "079430c355d915943f1362c2c043079a6e2fcc13fbb3d443d7228d8ae79da1d2",
    100000: "c22f90915496cb5d00b4bcaee904151822040c7ad944abedbe2bf8859327dd65",
}
FLAGS = {"opt": ["-O2", "-s", "-std=c17"], "keep": ["-O2", "-fno-inline", "-s", "-std=c17"]}
PROFILES = {f"{cc} {label}": (mode, cc.lower()) for cc in ("GCC", "Clang")
            for mode, label in (("opt", "-O2"), ("keep", "-fno-inline"))}
PLAN = dict(process.PLAN, version="KERN-SELECT1", stripped=COMPILERS,
            build="fresh Kern processes, absent output, perf_counter_ns through waitpid",
            c_optimized=FLAGS, time_limit_s=210, address_space_mib=3072, stack_mib=192)


def pins():
    return {f.name: sha(f.read_bytes()) for f in (Path(__file__), Path(process.__file__),
            process.TIMER, Path(scale.__file__), chains.REPORT, startup.REPORT)}


def prepare_peers(folder, library):
    """Recreate one copy of each archived peer without repeating the build-time study."""
    builds = json.loads(chains.REPORT.read_bytes())
    lib = builds["library"]
    require(scale.describe(library.read_bytes()) == {k: lib[k] for k in ("bytes", "sha256")},
            "the prepared Rust library differs")
    environment = dict(os.environ, RUST_MIN_STACK=str(chains.PLAN["rust_min_stack"]))
    resource.setrlimit(resource.RLIMIT_STACK, (chains.PLAN["stack"], resource.getrlimit(resource.RLIMIT_STACK)[1]))
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        (source / lib["name"]).write_bytes(library.read_bytes())
        for n, key in scale.COUNTS.items():
            texts = scale.sources(n)
            for name, tool in (("Clang", "clang"), ("GCC", "gcc"), ("Rust", "rustc")):
                ext = scale.EXT[name]
                path = f"chain{n}.{ext}"
                (source / path).write_bytes(texts[ext])
                command = scale.flags(name, path, lib["name"])
                require(command == builds["jobs"][key][name], "build flags differ")
                output = source / "product"
                subprocess.run([tool, *command, "-o", output.name], cwd=source, env=environment,
                               check=True, timeout=180)
                require(scale.describe(output.read_bytes()) == builds["images"][key][name]["image"],
                        f"different {name} artifact at {n}")
                shutil.copy2(output, folder / f"image-{n}-{name}")
                print("Matched", n, name, flush=True)


def prepare_c(folder, n, cc, mode):
    source = folder / f"chain{n}.c"
    source.write_bytes(scale.sources(n)["c"])
    output = folder / f"{mode}-{cc}-{n}"
    output.unlink(missing_ok=True)
    # GNU timeout also stops compiler children when the budget expires.
    subprocess.run(["timeout", str(PLAN["time_limit_s"]), cc, *FLAGS[mode], source, "-o", output], check=True)


def inspect(code, n, source):
    """Check every immediate, argument slot, tail edge and return, independently of timings."""
    offset = 176
    previous = None
    keys = set()
    lines = source.splitlines()
    require(len(lines) == n, "wrong function count")
    for line in lines:
        key = int(line.split(b" == ")[1].split()[0])
        keys.add(key)
        body = (bytes.fromhex("554889e54881ec00000000488b4510483d") + struct.pack("<i", key)
                + bytes.fromhex("48c7c1") + struct.pack("<i", -key-1) + bytes.fromhex("480f44c1"))
        if previous is None:
            body += bytes.fromhex("c9c3")
        else:
            body += bytes.fromhex("48894510c9e9")
            body += struct.pack("<i", previous-offset-len(body)-4)
        require(code[offset:offset+len(body)] == body, f"wrong function at {offset}")
        previous, offset = offset, offset+len(body)
    require(keys == set(range(n)) and offset == int.from_bytes(code[24:32], "little"),
            "invalid chain or entry point")


def engines(n, extra):
    return ["Kern", "Previous", "Rust", "GCC", "Clang", *[cc for cc in sorted(extra) if n in extra[cc]]]


def check_images(images, extra):
    prior = json.loads(startup.REPORT.read_bytes())["images"]
    require(set(images) == set(scale.COUNTS.values()), "wrong workloads")
    require(extra.keys() == PROFILES.keys(), "unexpected optimized tools")
    for sizes in extra.values():
        require(sizes and sizes == sorted(set(sizes) & scale.COUNTS.keys()), "bad optimized cases")
    for n, key in scale.COUNTS.items():
        row = images[key]
        require(set(row) == set(engines(n, extra)), "different peers")
        for artifact in row.values():
            scale_verify.artifact(artifact)
        for peer in ("Previous", "Rust", "GCC", "Clang"):
            require(row[peer] == prior[key]["Kern" if peer == "Previous" else peer], "reference changed")
        require(row["Kern"]["sha256"] == CHECKED[n], "different selected executable")
        require(row["Kern"]["bytes"] == row["Previous"]["bytes"] - 35*n, "unexpected code size")


def timer_build(compiler, src, exe):
    exe.unlink(missing_ok=True)
    args = [compiler, "build", src, "--no-solver", "-o", exe]
    start = time.perf_counter_ns()
    process_id = os.posix_spawn(compiler, args, os.environ)
    _, status = os.waitpid(process_id, 0)
    elapsed = time.perf_counter_ns() - start
    require(status == 0, "build failed")
    return elapsed


def collect(folder, tools, optimized, sizes, work):
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    machine = dict(cpu=cpu, arch=platform.machine(), kernel=platform.release(),
                   model=next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                              if line.startswith("model name")))
    timer = work / "timer"
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", process.TIMER, "-o", timer],
                   check=True, timeout=30)
    for label, compiler in tools.items():
        subprocess.run(["strip", "--strip-all", "-o", work / label, compiler], check=True, timeout=15)
        require(sha((work / label).read_bytes()) == COMPILERS[label], "unexpected Kern compiler")
    builds = json.loads(chains.REPORT.read_bytes())
    sources, programs, images = {}, {}, {}
    for n, key in scale.COUNTS.items():
        source = scale.sources(n)
        for ext, data in source.items():
            require(scale.describe(data) == builds["projects"][key]["files"][ext], "source changed")
        src = sources[key] = work / f"chain{n}.kn"
        src.write_bytes(source["kn"])
        images[key] = {}
        for name in engines(n, sizes):
            if name in tools:
                program = work / f"{name}-{n}"
                timer_build(tools[name], src, program)
                subprocess.run([tools[name], "audit", program], capture_output=True, check=True, timeout=30)
                if name == "Kern":
                    inspect(program.read_bytes(), n, source["kn"])
            elif name in sizes:
                mode, cc = PROFILES[name]
                program = optimized / f"{mode}-{cc}-{n}"
            else:
                program = folder / f"image-{n}-{name}"
            programs[key, name] = program
            images[key][name] = scale.describe(program.read_bytes())
    check_images(images, sizes)
    for n, key in scale.COUNTS.items():
        for name in images[key]:
            scale.oracle(n, False, [programs[key, name]])
    runs = []
    for row in process.schedule(images):
        key = row["case"]
        measured = {name: process.observe(timer, programs[key, name], row) for name in row["order"]}
        costs = {}
        for name in row["order"]:
            if name in tools:
                output = work / "result"
                costs[name] = timer_build(tools[name], sources[key], output)
                require(scale.describe(output.read_bytes()) == images[key][name], "different output bytes")
        runs.append(dict(row, measurements=measured, builds=costs))
    for (key, name), path in programs.items():
        require(scale.describe(path.read_bytes()) == images[key][name], "image changed during measurement")
    cc = {k: subprocess.check_output([k, "--version"], text=True).splitlines()[0] for k in ("gcc", "clang")}
    return dict(plan=PLAN, pins=pins(), machine=machine, sizes=sizes, tools=cc, images=images,
                timer=scale.describe(timer.read_bytes()), runs=runs)


def analyze(raw):
    require(raw["plan"] == PLAN and raw["pins"] == pins(), "trial protocol changed")
    require(set(raw["tools"]) == {"gcc", "clang"} and all(raw["tools"].values()), "C compiler versions")
    require(raw["machine"]["arch"] == "x86_64" and raw["machine"]["cpu"] >= 0, "host")
    scale_verify.artifact(raw["timer"])
    sizes = raw["sizes"]
    check_images(raw["images"], sizes)
    jobs = {key: engines(n, sizes) for n, key in scale.COUNTS.items()}
    cells = {}
    for expected, r in zip(process.schedule(jobs), raw["runs"], strict=True):
        values, builds, order = r["measurements"], r["builds"], expected["order"]
        require(r == dict(expected, measurements=values, builds=builds) and set(order) == set(values)
                and set(builds) == set(COMPILERS), "missing or different run")
        for label, observation in values.items():
            require(observation["output"] == sha(f'{expected["answer"]}\n'.encode()), "wrong result")
            require(type(observation["cpu_us"]) is int and observation["cpu_us"] >= 0, "invalid CPU time")
            for v in [observation[k] for k in process.METRICS] + list(builds.values()):
                require(type(v) is int and v > 0, "invalid sample")
            if expected["block"] < 0 or label == "Kern":
                continue
            for metric in [*process.METRICS, *(["build_ns"] if label == "Previous" else [])]:
                candidate, baseline = ((builds["Kern"], builds[label]) if metric == "build_ns"
                                       else (values["Kern"][metric], observation[metric]))
                first = "candidate" if order.index("Kern") < order.index(label) else "baseline"
                cells.setdefault(f'{expected["case"]}/{label}/{metric}', []).append(dict(
                    block=str(expected["block"]), first=first, candidate=candidate, baseline=baseline,
                    candidate_ok=True, baseline_ok=True))
    return ratios(cells, list(cells), False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-peers", type=Path, help="rebuild the nine development executables")
    parser.add_argument("--library", type=Path, help="prepared libanyhow rlib for the original Rust builds")
    parser.add_argument("--collect", type=Path, help="archived GCC, Clang and Rust image directory")
    parser.add_argument("--current", type=Path, default=ROOT / "kern")
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--optimized", type=Path, default=ROOT / "build")
    parser.add_argument("--out", type=Path, default=REPORT)
    parser.add_argument("--prepare-c", choices=["gcc", "clang"])
    parser.add_argument("--no-inline", action="store_true", help="compile C with -O2 -fno-inline")
    parser.add_argument("--size", type=int, choices=scale.COUNTS)
    args = parser.parse_args()
    if args.prepare_peers:
        if not args.library:
            parser.error("--prepare-peers needs --library")
        prepare_peers(args.prepare_peers, args.library)
    elif args.prepare_c:
        if not args.size:
            parser.error("--prepare-c needs --size")
        for limit, number in ((resource.RLIMIT_STACK, PLAN["stack_mib"]), (resource.RLIMIT_AS, PLAN["address_space_mib"])):
            resource.setrlimit(limit, (number << 20, resource.getrlimit(limit)[1]))
        args.optimized.mkdir(parents=True, exist_ok=True)
        prepare_c(args.optimized, args.size, args.prepare_c, "keep" if args.no_inline else "opt")
    else:
        if args.collect:
            if not args.prior:
                parser.error("--collect needs --prior")
            sizes = {name: [n for n in scale.COUNTS if (args.optimized / f"{mode}-{cc}-{n}").is_file()]
                     for name, (mode, cc) in PROFILES.items()}
            with tempfile.TemporaryDirectory() as tmp:
                data = collect(args.collect, {"Kern": args.current, "Previous": args.prior},
                               args.optimized, sizes, Path(tmp))
            result = analyze(data)
            with args.out.open("x") as stream:
                stream.write(json.dumps(data, separators=(",", ":"), sort_keys=True)+"\n")
        else:
            result = analyze(json.loads(args.out.read_bytes()))
        print(json.dumps(result, sort_keys=True))

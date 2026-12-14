"""Public deep dependency and CLI compiler controls. No acceptance credit."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import tempfile
import time

from evaluation.stats import require
from . import HERE, ROOT, PROFILES, checked, commands, sha
from .prior_compiler import build as build_prior

REPORT = ROOT / "bench/scale-builds.json"
PLAN = dict(version="KERN-SCALE1", seed=410237, blocks=30, warmups=2,
            cache="Prebuilt dependencies, warm filesystem, fresh process and absent output",
            clock="perf_counter_ns", status="NOT_RUN", scored=False)
COUNTS = {1000: "BS-BUILD-0066", 10000: "BS-BUILD-0070", 100000: "BS-BUILD-0074"}
APPS = ("lls", "lgrep", "lfind", "lfetch")
BOUNDS = (-(1 << 63), -1, (1 << 63)-1)
EXT = {"Kern": "kn", "Previous": "kn", "Rust": "rs", "GCC": "c", "Clang": "c"}


def describe(data):
    return dict(bytes=len(data), sha256=sha(data))


def sources(n):
    """One observable key per node. Every edge is traversed, including on a hit."""
    keys = list(range(n))
    random.Random(PLAN["seed"] + n).shuffle(keys)
    outputs = {"kn": [], "rs": [], "c": []}
    for i, k in enumerate(keys):
        name = f"f{i}" if i+1 < n else "main"
        cond = f"if x == {k} {{ -{k+1} }} else {{ x }}"
        c_cond = f"x == {k} ? -{k+1} : x"
        if i:
            cond = f"f{i-1}({cond})"
            c_cond = f"f{i-1}({c_cond})"
        outputs["kn"].append(f"fn {name}(x) = {cond}")
        outputs["rs"].append(f"fn f{i}(x: i64) -> i64 {{ {cond} }}")
        outputs["c"].append(f"static long f{i}(long x) {{ return {c_cond}; }}")
    for ext, path, expr in (("rs", "bench/rust/src/main.rs", "x.clamp(0, 100)"),
                            ("c", "bench/clamp.c", "x < 0 ? 0 : x > 100 ? 100 : x")):
        wrapper = (ROOT / path).read_text()
        require(wrapper.count(expr) == 1, "ambiguous CLI wrapper")
        outputs[ext].append(wrapper.replace(expr, f"f{n-1}(x)").rstrip())
    return {ext: ("\n".join(lines)+"\n").encode() for ext, lines in outputs.items()}


def inputs(n, full):
    return (*BOUNDS, n, *range(n)) if full else (*BOUNDS, n, 0, n//2, n-1)


def oracle(n, full, program=None):
    stream = bytearray()
    for x in inputs(n, full):
        expected = f"{-1-x if 0 <= x < n else x}\n".encode()
        if program:
            result = subprocess.run([*program, str(x)], capture_output=True, timeout=5)
            require((result.returncode, result.stdout, result.stderr) == (0, expected, b""),
                    f"incorrect {program} for {x}")
        stream.extend(expected)
    return dict(count=len(inputs(n, full)), **describe(stream))


def flags(engine, path, library):
    if engine == "Rust":
        return ["--edition=2024", "-Copt-level=0", "-Ccodegen-units=1", "-Cstrip=symbols",
                "--extern", f"anyhow={library}", path]
    if engine in ("Clang", "GCC"):
        return ["-O0", "-s", "-std=c17", path]
    return ["build", path, "--no-solver"]


def projects(directory=None):
    plans = {x["catalog"]["id"]: x for x in checked()[1]}
    cases = {}
    for n, key in COUNTS.items():
        plan = plans[key]
        graph = sha("".join(f"deep_dependency {i} {i-1}\n" for i in range(n)).encode())
        require(plan["catalog"]["parameters"] == dict(semantic_units=n, shape="deep_dependency",
                build_state="clean_app", threads=1) and plan["details"]["unit_graph_sha256"] == graph,
                "catalog graph changed")
        src = sources(n)
        if directory:
            for ext, data in src.items():
                (directory / f"chain{n}.{ext}").write_bytes(data)
        cases[key] = dict(units=n, graph=graph, files={k: describe(v) for k, v in src.items()})
    return cases


def references():
    data = {}
    for engine, prefix in (("Previous", "history/edges-"), ("Kern", "history/names-")):
        trace = json.loads((HERE / (prefix + "development.json")).read_bytes())
        data[engine] = trace["compiler_sha256"]
        for row in trace["observations"]:
            if row["state"] == "clean_app":
                case = row["program"] + "/" + row["profile"]
                image = row["attempt"]["artifact"]["module"]
                require(data.setdefault(case, image) == image, f"changed artifact {case}")
    return data


def workloads(library):
    jobs = {}
    for n in (1000, 10000):
        jobs[COUNTS[n]] = {k: flags(k, f"chain{n}.{ext}", library)
                           for k, ext in EXT.items() if k != "Previous" or n == 1000}
    for app in APPS:
        for profile in PROFILES:
            args = dict(commands(app, profile, "clean_app")["phases"])["compile"]
            jobs[app + "/" + profile] = {k: args[1:-2] for k in ("Kern", "Previous")}
    return jobs


def schedule(jobs):
    rng = random.Random(PLAN["seed"])
    cases = list(jobs)
    # Reverse each random permutation once, then shuffle the blocks independently per job.
    orders = {}
    for case, engines in jobs.items():
        pairs = []
        for _ in range(PLAN["blocks"] // 2):
            order = list(engines)
            rng.shuffle(order)
            pairs.extend([order, order[::-1]])
        rng.shuffle(pairs)
        orders[case] = pairs
    for block in range(-PLAN["warmups"], PLAN["blocks"]):
        rng.shuffle(cases)
        for case in cases:
            order = orders[case][block] if block >= 0 else rng.sample(list(jobs[case]), len(jobs[case]))
            yield block, case, order


def compile_one(tool, args, out):
    out.unlink(missing_ok=True)
    start = time.perf_counter_ns()
    proc = subprocess.run([tool, *args, "-o", out], capture_output=True, timeout=60)
    ns = time.perf_counter_ns() - start
    require((proc.returncode, proc.stdout, proc.stderr) == (0, b"", b""), str(proc)[:600])
    return ns, describe(out.read_bytes())


def capacity(tools, out):
    errors = {}
    for n, engine in ((10000, "Previous"), (100000, "Kern")):
        out.unlink(missing_ok=True)
        args = flags(engine, f"chain{n}.kn", None)
        p = subprocess.run([tools[engine], *args, "-o", out], capture_output=True, timeout=60)
        require(p.returncode > 0 and not p.stdout and b"E01 " in p.stderr and not out.exists(),
                "unexpected capacity result")
        errors[COUNTS[n]] = dict(engine=engine, exit=p.returncode, stderr=p.stderr.decode())
    return errors


def collect(folder, cpu):
    old = folder / "previous"
    build_prior(old, edges=True)
    build_prior(folder/"kern", names=True)
    for name in ("utilities", ".venv"):
        (folder / name).symlink_to(ROOT / name)
    rustc = subprocess.check_output(["rustup", "which", "rustc"], text=True).strip()
    tools = dict(Kern=folder/"kern", Previous=old, Rust=Path(rustc),
                 GCC=Path(shutil.which("gcc")), Clang=Path(shutil.which("clang")))
    refs = references()
    binaries = {k: describe(v.read_bytes()) for k, v in tools.items()}
    for k in ("Kern", "Previous"):
        require(binaries[k]["sha256"] == refs[k], f"wrong compiler {k}")
    for k in ("Rust", "GCC", "Clang"):
        binaries[k]["version"] = subprocess.check_output(
            [tools[k], "--version"], text=True).splitlines()[0]
    library, = (ROOT/"bench/rust/target/release/deps").glob("libanyhow-*.rlib")
    (folder/library.name).symlink_to(library)
    jobs = workloads(library.name)
    host = next(x.split(":", 1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                if x.startswith("model name"))
    data = dict(plan=PLAN, machine=dict(cpu=cpu, model=host, kernel=platform.release(),
                arch=platform.machine()), tools=binaries, projects=projects(folder), jobs=jobs,
                sources={a: describe((ROOT/f"utilities/{a}.kn").read_bytes()) for a in APPS},
                library=dict(name=library.name, **describe(library.read_bytes())),
                driver=sha(Path(__file__).read_bytes()), runs=[], images={})
    out = folder/"product"
    os.chdir(folder)
    data["capacity"] = capacity(tools, out)
    print(data["capacity"], flush=True)
    for block, case, order in schedule(jobs):
        elapsed = {}
        n = data["projects"].get(case, {}).get("units")
        for engine in order:
            elapsed[engine], image = compile_one(tools[engine], jobs[case][engine], out)
            entries = data["images"].setdefault(case, {})
            if n:
                if engine not in entries:
                    entries[engine] = dict(image=image, full=oracle(n, True, [out]))
                oracle(n, False, [out])
            else:
                require(image == refs[case], f"CLI image changed {case}")
                entries[engine] = dict(image=image)
            require(entries[engine]["image"] == image, f"nondeterministic output {case} {engine}")
        data["runs"].append(dict(block=block, case=case, order=order, ns=elapsed))
        if case == COUNTS[10000]:
            print(block, case, elapsed, flush=True)
    return data


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    here, available = Path.cwd(), os.sched_getaffinity(0)
    cpu = min(available)
    with tempfile.TemporaryDirectory() as temp:
        try:
            os.sched_setaffinity(0, {cpu})
            raw = collect(Path(temp).resolve(), cpu)
        finally:
            os.chdir(here)
            os.sched_setaffinity(0, available)
    with args.out.open("x") as stream:
        json.dump(raw, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")


if __name__ == "__main__":
    run()

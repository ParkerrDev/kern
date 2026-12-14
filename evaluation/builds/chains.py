"""Matched development builds after tail calls. Run collectors serially on one CPU."""
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import time

from evaluation.stats import require
from . import ROOT, HERE, sha
from . import scale as s

PLAN = dict(s.PLAN, version="KERN-CHAINS1", rust_min_stack=512 << 20, stack=256 << 20)
REPORT = ROOT / "bench/chain-builds.json"
LARGE = s.COUNTS[100000]


def workloads(library):
    jobs = s.workloads(library)
    jobs[s.COUNTS[10000]]["Previous"] = s.flags("Previous", "chain10000.kn", library)
    jobs[LARGE] = {k: s.flags(k, f"chain100000.{ext}", library)
                   for k, ext in s.EXT.items() if k != "Previous"}
    return jobs


def references():
    refs = s.references()
    refs["Previous"] = refs["Kern"]
    trace = json.loads((HERE / "development.json").read_bytes())
    refs["Kern"] = trace["compiler_sha256"]
    for row in trace["observations"]:
        if row["state"] == "clean_app":
            case = row["program"] + "/" + row["profile"]
            require(row["attempt"]["artifact"]["module"] == refs[case], "CLI changed")
    return refs


def prepare(folder):
    library, = (ROOT/"bench/rust/target/release/deps").glob("libanyhow-*.rlib")
    (folder/library.name).symlink_to(library)
    for name in ("utilities", ".venv"):
        (folder/name).symlink_to(ROOT/name)
    old = folder / "previous"
    s.build_prior(old, names=True)
    rustc = subprocess.check_output(["rustup", "which", "rustc"], text=True).strip()
    tools = dict(Kern=ROOT/"kern", Previous=old, Rust=Path(rustc),
                 GCC=Path(shutil.which("gcc")), Clang=Path(shutil.which("clang")))
    pins = {k: s.describe(v.read_bytes()) for k, v in tools.items()}
    refs = references()
    for k in ("Kern", "Previous"):
        require(pins[k]["sha256"] == refs[k], "wrong compiler")
    for k in ("Rust", "GCC", "Clang"):
        pins[k]["version"] = subprocess.check_output([tools[k], "--version"], text=True).splitlines()[0]
    cpu = min(os.sched_getaffinity(0))
    host = next(x.split(":", 1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                if x.startswith("model name"))
    raw = dict(plan=PLAN, machine=dict(cpu=cpu, model=host, kernel=platform.release(),
               arch=platform.machine()), tools=pins, projects=s.projects(folder),
               sources={a: s.describe((ROOT/f"utilities/{a}.kn").read_bytes()) for a in s.APPS},
               library=dict(name=library.name, **s.describe(library.read_bytes())),
               drivers=dict(scale=sha(Path(s.__file__).read_bytes()), chains=sha(Path(__file__).read_bytes())),
               jobs=workloads(library.name), runs=[], images={})
    return raw, tools, refs


def invoke(tool, args, out, warning):
    out.unlink(missing_ok=True)
    start = time.perf_counter_ns()
    result = subprocess.run([tool, *args, "-o", out], capture_output=True, timeout=180)
    elapsed = time.perf_counter_ns() - start
    diagnostic = result.stderr.decode()
    require(result.returncode == 0 and not result.stdout, diagnostic[:500])
    if diagnostic:
        require(warning and diagnostic.count("warning:") == 1 and "[-Wstack-exhausted]" in diagnostic
                and diagnostic.endswith("1 warning generated.\n"), diagnostic[:500])
    return elapsed, dict(image=s.describe(out.read_bytes()), diagnostic=diagnostic)


def measure(folder, data, tools, refs):
    out = folder / "product"
    os.sched_setaffinity(0, {data["machine"]["cpu"]})
    os.environ["RUST_MIN_STACK"] = str(PLAN["rust_min_stack"])
    _, maximum = resource.getrlimit(resource.RLIMIT_STACK)
    resource.setrlimit(resource.RLIMIT_STACK, (PLAN["stack"], maximum))
    os.chdir(folder)
    prior = subprocess.run([tools["Previous"], "build", "chain100000.kn", "--no-solver", "-o", out],
                           capture_output=True, timeout=30)
    require(prior.returncode == 1 and not prior.stdout and not out.exists(), "prior capacity changed")
    data["capacity"] = prior.stderr.decode()
    jobs = data["jobs"]
    for block, case, order in s.schedule(jobs):
        times = {}
        n = data["projects"].get(case, {}).get("units")
        for engine in order:
            times[engine], value = invoke(tools[engine], jobs[case][engine], out, case == LARGE and engine == "Clang")
            images = data["images"].setdefault(case, {})
            if n:
                value["probe"] = s.oracle(n, False, [out])
                if engine not in images:
                    shutil.copy2(out, folder/f"image-{n}-{engine}")
            else:
                require(value["image"] == refs[case], "wrong program")
            require(images.setdefault(engine, value) == value, f"unstable {case} {engine}")
        data["runs"].append(dict(block=block, case=case, order=order, ns=times))
        tmp = folder/"progress.tmp"
        tmp.write_text(json.dumps(data, separators=(",", ":"))+"\n")
        tmp.replace(folder/"progress.json")
        if n:
            print(block, case, times, flush=True)
    (folder/"timed.json").write_bytes((folder/"progress.json").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    work = parser.parse_args().work.resolve()
    work.mkdir(mode=0o700)
    measure(work, *prepare(work))

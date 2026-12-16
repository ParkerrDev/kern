"""Matched single-core experiment. Run from a clean Kern checkout on x86-64 Linux."""
import argparse
import datetime
import hashlib
import itertools
import math
import os
import platform
import random
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluation.observe import Capture, new_file, write_report
from evaluation.observe.report import digest as file_digest

HERE = Path("evaluation/leaderboard")
RUST = "bench/rust/src/bin/leaderboard.rs"
SEED = 787131
TASKS = ["Startup", "Recurrence", "Euclid", "Prime sieve", "Byte stream"]
ROUNDS = 15
WARMUP = 2


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_artifacts(images, archive=None):
    """Check every original path, even if two entries shared a digest."""
    saved = set()
    for path, expected in images:
        data = path.read_bytes()
        key = digest(data)
        if key != expected:
            raise ValueError(f"Artifact changed during trial: {path}")
        if archive is not None and key not in saved:
            with new_file(archive / key) as out:
                out.write(data)
            saved.add(key)


def oracle(seed, stream):
    # Use modular exponentiation, the library GCD and bulk slice marking.
    value = pow(48271, 3000000, 2147483647) * seed % 2147483647
    gcd = sum(math.gcd(i + seed, 360360) for i in range(1, 150001))
    n = 1000000 + seed
    primes = bytearray(b"\1") * (n+1)
    for p in range(2, math.isqrt(n)+1):
        if primes[p]:
            primes[p*p::p] = bytes(len(range(p*p, n+1, p)))
    scan = sum(abs(x-y) for x, y in itertools.pairwise(bytes([seed])+stream))
    return [seed, value, gcd, sum(primes[2:]), scan]


def build(candidate=False, controls=False, binary_gcd=False, strided=False, periodic=False, batched=False, *, with_zed=False):
    # The published field has one entry per language.
    entries = {
        "C": ("gcc --version", "program.c", "gcc -O3 {src} -o {dir}/c", "{dir}/c"),
        "C++": ("g++ --version", "program.c", "g++ -x c++ -std=c++20 -O3 {src} -o {dir}/cpp", "{dir}/cpp"),
        "Go": ("go version", "program.go", "go build -o {dir}/go {src}", "{dir}/go"),
        "Java": ("java --version", "Program.java", "javac -d {dir} {src}", "java -cp {dir} Program"),
        "JavaScript": ("node --version", "program.js", "", "node {src}"),
        "Kern": ("git rev-parse HEAD", "candidate.kn" if candidate else "program.kn", "./kern build {src} --io --opt -o {dir}/kern", "{dir}/kern"),
        "Kova": ("kova --version", "program.kova", "kova build --release --out-dir={dir}/kova {src}", "{dir}/kova/program"),
        "Lua": ("lua -v", "program.lua", "", "lua {src}"),
        "Pomarlang": ("pomar --version", "program.pmr", "pomar build {src} --release --cc=clang -o {dir}/pomar", "{dir}/pomar"),
        "Python": ("python3 --version", "program.py", "", "python3 {src}"),
        "Ruby": ("ruby --version", "program.rb", "", "ruby {src}"),
        "Rust": ("rustc --version", RUST, "cargo build --release --locked --manifest-path bench/rust/Cargo.toml --bin leaderboard",
                 "bench/rust/target/release/leaderboard"),
        "Swift": ("swiftc --version", "program.swift", "swiftc -O {src} -o {dir}/swift", "{dir}/swift"),
    }
    if with_zed:
        entries["Zed"] = ("zedc --version", "program.zed",
                          "zedc build --dot-assign --strip --no-dwarf --opt speed -o {dir}/zed {src}", "{dir}/zed")
    if controls:
        for cc in ("gcc", "clang"):
            entries["Tuned C " + cc] = (
                cc + " --version", "matched.c", cc + " -O3 {src} -o {dir}/" + cc, "{dir}/" + cc
            )
    if binary_gcd:
        if not controls:
            raise ValueError("binary GCD requires the division controls")
        for width, cc in itertools.product((32, 64), ("gcc", "clang")):
            dest = f"{{dir}}/{cc}{width}"
            entries[f"Tuned C binary{width} {cc}"] = (
                cc + " --version", "matched.c", f"{cc} -O3 -DBINARY_GCD={width} {{src}} -o {dest}", dest
            )
    if strided:
        if not binary_gcd:
            raise ValueError("strided recurrence requires the binary GCD controls")
        for cc in ("gcc", "clang"):
            dest = f"{{dir}}/{cc}-strided"
            entries[f"Tuned C strided {cc}"] = (
                cc + " --version", "matched.c",
                f"{cc} -O3 -DBINARY_GCD=32 -mavx2 -DSTRIDED {{src}} -o {dest}", dest
            )
    if periodic:
        if not strided:
            raise ValueError("periodic GCD requires the strided controls")
        for lanes, cc in itertools.product((8, 16), ("gcc", "clang")):
            dest = f"{{dir}}/{cc}-periodic{lanes}"
            flags = " -DSTRIDED -mavx2" if lanes == 16 else ""
            entries[f"Tuned C periodic{lanes} {cc}"] = (
                cc + " --version", "matched.c",
                f"{cc} -O3{flags} -DGCD_RANGE={lanes} {{src}} -o {dest}", dest
            )
    if batched:
        if not periodic:
            raise ValueError("batched GCD requires the periodic controls")
        for cc in ("gcc", "clang"):
            dest = f"{{dir}}/{cc}-batched"
            entries[f"Tuned C batched {cc}"] = (
                cc + " --version", "matched.c",
                f"{cc} -O3 -DSTRIDED -mavx2 -DGCD_RANGE=16 -DGCD_BATCH {{src}} -o {dest}", dest
            )
    return entries


def main(cpu, output, rounds=ROUNDS, candidate=False, controls=False, binary_gcd=False,
         strided=False, periodic=False, batched=False, *, keep_artifacts=False, with_zed=False):
    if cpu not in os.sched_getaffinity(0):
        raise SystemExit("Choose an available logical CPU.")
    if strided:
        records = Path("/proc/cpuinfo").read_text().split("\n\n")
        fields = [{k.strip(): v.strip() for k, v in (line.split(":", 1) for line in record.splitlines() if ":" in line)}
                  for record in records]
        if not any(str(cpu) == f.get("processor") and
                   "avx2" in f.get("flags", "").split() for f in fields):
            raise SystemExit("The strided C controls require AVX2 on the selected CPU.")
    if output.exists():
        raise SystemExit("Choose an unused output path.")
    archive = None
    if keep_artifacts:
        archive = output.with_name(output.name + ".artifacts")
        try:
            archive.mkdir(mode=0o700, parents=True)
        except FileExistsError:
            raise SystemExit(f"Artifact directory already exists: {archive}") from None
    conditions = output.with_name(output.name+".host.json")
    with Capture(conditions, exclude=[cpu]) as observation:
        report = measure(cpu, observation, rounds, candidate, controls, binary_gcd,
                         strided, periodic, batched, archive=archive, with_zed=with_zed)
    host = observation.report
    report["host_observation"] = dict(sha256=file_digest(conditions), samples=host["samples"],
                                      risks=host["risks"], gaps=host["gaps"], review=host["review"],
                                      acceptance="NOT_RUN")
    write_report(output,report)


def measure(cpu, observation, rounds, candidate=False, controls=False, binary_gcd=False,
            strided=False, periodic=False, batched=False, *, archive=None, with_zed=False):
    import tiktoken
    os.sched_setaffinity(0, {cpu})
    rng = random.Random(SEED)
    root = Path("build")
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as directory:
        work = Path(directory)
        meter = work/"measure"
        launcher = Path("evaluation/distance/measure.c")
        subprocess.run(["cc", "-O2", launcher, "-o", meter], check=True)
        enc = tiktoken.get_encoding("o200k_base")
        report = dict(date=str(datetime.date.today()), system=platform.system(), release=platform.release(),
                      arch=platform.machine(), cpu=cpu, nice=os.nice(0), seed=SEED, rounds=rounds,
                      warmup=WARMUP, tasks=TASKS, timer_sha256=digest(launcher.read_bytes()),
                      meter_sha256=file_digest(meter),
                      kern_sha256=digest(Path("kern").read_bytes()), tiktoken=tiktoken.__version__,
                      model=next(row.split(":")[1].strip() for row in Path("/proc/cpuinfo").read_text().splitlines()
                                 if row.startswith("model name")), entries={}, inputs={}, runs=[],
                      columns=["block","task","language","wall_ms","cpu_ms","peak_kib"])
        images = [(meter, report["meter_sha256"]), (Path("kern"), report["kern_sha256"])]
        commands = {}
        for name, (version, file, compile_cmd, run_cmd) in build(candidate, controls, binary_gcd, strided, periodic, batched, with_zed=with_zed).items():
            source = Path(file) if file == RUST else HERE/file
            flags = dict(dir=work, src=source)
            if compile_cmd:
                with observation.trial("build",name,0):
                    subprocess.run(shlex.split(compile_cmd.format(**flags)), check=True, timeout=180)
            commands[name] = shlex.split(run_cmd.format(**flags))
            if name == "Kern" and (not Path(".git").exists() or subprocess.run(
                    ["git","status","--porcelain","--","src","native","Makefile"],capture_output=True,check=True).stdout):
                release = "sha256:" + report["kern_sha256"]
            else:
                release = subprocess.check_output(shlex.split(version), text=True, stderr=subprocess.STDOUT).splitlines()[0]
            if name == "Pomarlang":
                release += " / " + subprocess.check_output(["clang", "--version"], text=True).splitlines()[0]
            image = work/"Program.class" if name == "Java" else Path(commands[name][0]) if compile_cmd else source
            report["entries"][name] = dict(version=release, source=str(source), sha256=digest(source.read_bytes()),
                                           build=compile_cmd, command=run_cmd,
                                           tokens=len(enc.encode(source.read_text())), bytes=image.stat().st_size,
                                           artifact_sha256=digest(image.read_bytes()))
            images.append((image, report["entries"][name]["artifact_sha256"]))
        fixtures = {}
        for seed in range(1, 10):
            stream = random.Random(SEED+seed).randbytes(1048576)
            fixtures[seed] = work/f"input-{seed}"
            fixtures[seed].write_bytes(stream)
            report["inputs"][seed] = dict(sha256=digest(stream), expected=oracle(seed, stream))
        observation.metadata.update(kern_sha256=report["kern_sha256"],seed=SEED,rounds=rounds,
                                    warmup=WARMUP,entries=report["entries"],inputs=report["inputs"],
                                    timer_sha256=report["timer_sha256"], meter_sha256=report["meter_sha256"])
        for block in range(-WARMUP, rounds):
            seed = block % 9 + 1
            jobs = list(itertools.product(range(len(TASKS)), commands))
            rng.shuffle(jobs)
            for task, name in jobs:
                expected = report["inputs"][seed]["expected"][task]
                with observation.trial(TASKS[task],name,block) as trial:
                    with open(fixtures[seed] if task == 4 else os.devnull, "rb") as stdin:
                        p = subprocess.run([meter, *commands[name], str(task), str(seed)], stdin=stdin,
                                           capture_output=True, timeout=20, check=False)
                    if p.returncode or p.stdout != f"{expected}\n".encode():
                        raise SystemExit(f"Failed {block} {task} {name} expected {expected}, got {p}")
                    wall, cpu_time, rss = p.stderr.split()
                    report["runs"].append([block,task,name,float(wall),float(cpu_time),int(rss)])
                    trial.update(wall_ms=float(wall),cpu_ms=float(cpu_time),peak_kib=int(rss))
            print("Checked block", block, flush=True)
        for path,expected in [(launcher,report["timer_sha256"]),
                              *((Path(e["source"]),e["sha256"]) for e in report["entries"].values())]:
            if digest(path.read_bytes())!=expected:
                raise ValueError(f"Source changed during trial: {path}")
        verify_artifacts(images, archive)
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--rounds", type=int, default=ROUNDS,
                        help="15 for the website protocol, at least 30 for local paired analysis")
    parser.add_argument("--candidate", action="store_true",
                        help="measure candidate.kn instead of the published Kern source for local development")
    parser.add_argument("--with-zed", action="store_true", help="include the Zed compiler and program")
    parser.add_argument("--controls", action="store_true",
                        help="also time the tuned C algorithm under GCC and Clang for local analysis")
    parser.add_argument("--binary-gcd", action="store_true",
                        help="add 32-bit and 64-bit binary GCD controls to --controls")
    parser.add_argument("--strided", action="store_true",
                        help="also run matched 32-lane C controls on AVX2 with --binary-gcd")
    parser.add_argument("--periodic", action="store_true",
                        help="add 8-lane and 16-lane GCD controls with --strided")
    parser.add_argument("--batched", action="store_true",
                        help="include AVX2 controls that accumulate 512 blocks at a time with --periodic")
    parser.add_argument("--keep-artifacts", action="store_true",
                        help="save measured files by SHA-256 in a new OUTPUT.artifacts directory")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.batched and not args.periodic:
        parser.error("--batched requires --periodic")
    if args.periodic and not args.strided:
        parser.error("--periodic requires --strided")
    if args.strided and not args.binary_gcd:
        parser.error("--strided requires --binary-gcd")
    if args.binary_gcd and not args.controls:
        parser.error("--binary-gcd requires --controls")
    if not 15<=args.rounds<=1000:
        parser.error("use 15 to 1000 retained blocks")
    main(args.cpu, args.output, args.rounds, args.candidate, args.controls, args.binary_gcd,
         args.strided, args.periodic, args.batched, keep_artifacts=args.keep_artifacts, with_zed=args.with_zed)

"""External benchmark driver. The compiler and its build do not use Python."""
import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import tiktoken
from resident import at_output
from toolchains import cases, commands, scripts

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation.observe import Capture

wide = "--compare" in sys.argv
rounds = 7 if wide else 15
encoding = tiktoken.get_encoding("o200k_base")


def timed(sequence, out_fd):
    start = time.perf_counter_ns()
    for cmd in sequence:
        pid = os.posix_spawn(cmd[0], cmd, os.environ,
                             file_actions=[(os.POSIX_SPAWN_DUP2, out_fd, 1)])
        _, status = os.waitpid(pid, 0)
        if status:
            raise RuntimeError((cmd, status))
    return time.perf_counter_ns() - start


def validate(name, cmd):
    for x in [-2**63, -1, 0, 42, 100, 101, 2**63 - 1]:
        got = subprocess.check_output([*cmd, str(x)], timeout=10)
        if got != f"{min(max(x, 0), 100)}\n".encode():
            raise RuntimeError((name, x, got))


order = [*cases, *scripts]
compile_ms = {name: [] for name in cases}
startup_us = {name: [] for name in order}
rng = random.Random(77)
suite = "compare" if wide else "bench"
host = Path(f"build/{suite}-{time.time_ns()}.host.json")
with Capture(host) as observation, tempfile.TemporaryDirectory(dir="build") as tmp, open(os.devnull, "wb") as null:
    programs = dict(scripts)
    for name, cmd in scripts.items():
        validate(name, cmd)
    for i in range(rounds + 1):
        folder = f"{tmp}/round{i}"
        os.mkdir(folder)
        names = list(cases)
        rng.shuffle(names)
        for name in names:
            dest = f"{folder}/{name}"
            with observation.trial("build", name, i-1) as trial:
                ns = timed(commands(name, dest, folder), null.fileno())
                trial["wall_ns"] = ns
            if i:
                compile_ms[name].append(ns / 1e6)
            programs[name] = [dest]
            validate(name, [dest])
    for i in range(51 if wide else 101):
        names = order.copy()
        rng.shuffle(names)
        for name in names:
            with observation.trial("startup", name, i-1) as trial:
                ns = timed([[*programs[name], "42"]], null.fileno())
                trial["wall_ns"] = ns
            if i:
                startup_us[name].append(ns / 1e3)
    print("clamp      compile ms   process us   ELF bytes    tokens    RSS KiB")
    samples = {}
    for name in order:
        if name in cases:
            _, src, extra = cases[name]
            sources = [src] + ([extra[-1]] if "--laws" in extra else [])
            compile_time = f"{statistics.median(compile_ms[name]):.3f}"
            size = str(os.stat(programs[name][0]).st_size)
        else:
            compile_time, size = "n/a", "n/a"
            sources = [scripts[name][1]]
        tokens = sum(len(encoding.encode(Path(f).read_text())) for f in sources)
        with observation.trial("memory",name,0) as trial:
            readings = [at_output([*programs[name], "42"]) for _ in range(7)]
            trial["rss_kib"] = readings
        rss = str(statistics.median(readings)) if all(readings) else "n/a"
        samples[name] = dict(build_ms=compile_ms.get(name), run_us=startup_us[name],
                             elf_bytes=int(size) if name in cases else None,
                             source_tokens=tokens, rss_at_output_kib=readings)
        print(f"{name:10} {compile_time:>10} {statistics.median(startup_us[name]):11.1f}"
              f" {size:>11} {tokens:9} {rss:>10}")
    report = "build/compare.json" if wide else "build/bench.json"
    encoded = json.dumps(samples, indent=2) + "\n"
    observation.metadata = dict(result_file=report,sha256=hashlib.sha256(encoded.encode()).hexdigest())
Path(report).write_text(encoded)
print(f"Conditions and trial timeline: {host}")

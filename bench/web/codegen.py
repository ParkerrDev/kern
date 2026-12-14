"""Reproduce Wasm and optimized local machine code for the measured functions."""
import argparse
from collections import Counter
import hashlib
import json
import os
import platform
import re
import subprocess
import sys

from build import OUT, SRC, run
from count_matched import prepare_study
from count_pair import PREVIOUS
from counter_memory import prepare as input_driver
from paired import BEFORE, STUDY, TASKS, prepare

DUMP = OUT / "codegen"
MODULE = 'new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]))'
SCRIPT = f'new WebAssembly.Instance({MODULE})'
INPUT = 'new WebAssembly.Instance(' + MODULE + ',{bench:{input:new WebAssembly.Memory({initial:18})}})'


def native(path, output, script=SCRIPT):
    # Include offsets and machine bytes locally. Absolute JIT addresses change with each process.
    text = run("node", "--no-liftoff", "--no-wasm-lazy-compilation",
               "--print-wasm-code-function-index=0", "--print-wasm-code", "-e", script, path)
    section = re.search(r"index: 0\nkind: wasm function\ncompiler: TurboFan\n.*?\n"
                        r"Instructions \(size = (\d+)\)\n(.+?)\n\n", text, re.S)
    if not section:
        raise ValueError(f"Missing optimizing compiler output for {path}")
    rows = section[2].splitlines()
    output.write_text("\n".join(line.split(maxsplit=1)[1] for line in rows) + "\n")
    ops = Counter()
    for line in rows:
        match = re.match(r"0x\w+\s+\w+\s+\w+\s+(?:REX.W )?(\w+)", line)
        if not match:
            raise ValueError(f"Unrecognized V8 instruction in {path}")
        ops[match[1]] += 1
    return dict(instruction_bytes=int(section[1]), mnemonics=dict(sorted(ops.items())))


def inspect(task, label, path, expected, script=SCRIPT):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected["sha256"] or len(raw) != expected["bytes"]:
        raise ValueError(f"Rebuild {task} {label} with the recorded toolchain first")
    base = DUMP / f"{task}-{label}"
    base.with_suffix(".wat").write_text(run("wasm2wat", path) + "\n")
    base.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path) + "\n")
    return dict(bytes=len(raw), sha256=digest, **native(path, base.with_suffix(".asm"), script))


def inspect_all():
    DUMP.mkdir(exist_ok=True, parents=True)
    old, _, ids = prepare()
    counts = json.loads((SRC / "count.json").read_text())["modules"]
    cases = json.loads((SRC / "samples.json").read_text())["engines"]["node"]["samples"]
    data = {}
    for task in TASKS:
        data[task] = {BEFORE: inspect(task, BEFORE, STUDY / f"{task}.wasm", old[task][BEFORE])}
        for label, row in cases[task].items():
            data[task][label] = inspect(task, label, OUT / f"{task}-{label}.driver.leaf.wasm", row)
    data["count"] = {BEFORE: inspect("count", BEFORE, STUDY / "count.wasm", ids[BEFORE])}
    for label, row in counts.items():
        path = OUT / "count" / f"{label}.driver.wasm"
        data["count"][label] = inspect("count", label, path, row)
    data["common"] = {}
    input_driver(OUT / "count" / f"{PREVIOUS}.driver.wasm")
    drivers = json.loads((SRC / "count-pair.json").read_text())["drivers"]
    for label, name in ((PREVIOUS, PREVIOUS), ("Kern", "Kern SIMD")):
        path = OUT / "count" / f"{name}.driver.input.wasm"
        data["common"][label] = inspect("common", label, path, drivers[label], INPUT)
    matched = json.loads((SRC / "count-matched.json").read_text())["drivers"]
    if prepare_study()[1] != matched:
        raise ValueError("Rebuilt drivers differ from the matched comparison")
    data["matched"] = {label: inspect("matched", label, OUT / "count" / f"{label}.driver.input.wasm",
                                      expected, INPUT) for label, expected in matched.items()}
    report = dict(node=run("node", "--version"), v8=run("node", "-p", "process.versions.v8"),
                  machine=platform.machine(), tasks=data)
    (DUMP / "v8.json").write_text(json.dumps(report, indent=2) + "\n")


def webkit():
    # Run in a separate process. Never use this diagnostic run's times in the report.
    env = dict(os.environ, DEBUG="pw:browser", JSC_dumpOMGDisassembly="true", JSC_useConcurrentJIT="false")
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    with (DUMP / "webkit.asm").open("w") as log:
        subprocess.run([sys.executable, SRC / "paired.py", "--engines", "webkit",
                        "--output", DUMP / "diagnostic.json"], check=True,
                       env=env, stdout=log, stderr=log)
    if "Generated OMG " not in (DUMP / "webkit.asm").read_text():
        raise ValueError("No optimized WebKit disassembly. Check the JavaScriptCore build and logs.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--webkit", action="store_true", help="also trace JavaScriptCore in Playwright")
    args = cli.parse_args()
    inspect_all()
    if args.webkit:
        webkit()
    print(f"Inspect the dumps in {DUMP}")

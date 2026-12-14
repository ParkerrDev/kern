"""Run paired bitwise and dispatched scene updates on a native Linux runner."""
import json
import os
import platform
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path


def cpu_model(text, cpu_id):
    for entry in text.split("\n\n"):
        fields = {}
        for line in entry.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
        if fields.get("processor") == str(cpu_id):
            if "model name" in fields:
                return fields["model name"]
            return ", ".join(f"{key}: {value}" for key, value in fields.items() if key.startswith("CPU "))
    return platform.machine()


def measure(work):
    cpu = platform.machine()
    if platform.system() != "Linux" or work.name != f"{cpu}-linux":
        raise ValueError("run on the matching Linux host")
    app = work.parents[1] / work.name
    kit = json.loads((app / "kit.json").read_bytes())
    data = (app / "module.kpm").read_bytes()
    if sha256(data).hexdigest() != kit["module_sha256"] or kit["target"] != work.name:
        raise ValueError("application module mismatch")
    todo = (app / "draw.h").is_file()
    args = ["clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function"]
    if todo:
        args.append("-DTODO")
    cpu_id = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu_id})
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "timing"
        subprocess.run([*args, "-I", app, work / "time.c", work / "scalar.o",
                        app / "bridge.o", "-o", exe], check=True)
        if exe.read_bytes().count(data) != 2:
            raise ValueError("expected two identical module copies")
        lines = subprocess.check_output([exe], timeout=90, text=True).splitlines()
    calls, repetitions, pairs, hardware = map(int, lines[0].split())
    batches = [list(map(int, line.split())) for line in lines[1:]]
    if len(batches) != pairs or not all(len(b) == 2 and min(b) > 0 for b in batches):
        raise ValueError("incomplete measurements")
    model = cpu_model(Path("/proc/cpuinfo").read_text(), cpu_id)
    return {"app": "todo" if todo else "lights", "target": kit["target"], "cpu": model,
            "kernel": platform.release(), "affinity": cpu_id,
            "compiler": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
            "module_sha256": kit["module_sha256"], "module_bytes": len(data),
            "bridge_sha256": sha256((app / "bridge.o").read_bytes()).hexdigest(),
            "scalar_sha256": sha256((work / "scalar.o").read_bytes()).hexdigest(),
            "hardware": bool(hardware), "calls": calls, "repetitions": repetitions,
            "alternating_batches_ns": batches}


if __name__ == "__main__":
    print(json.dumps(measure(Path(__file__).resolve().parent)))

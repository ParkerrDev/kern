"""Compare expanded and compact Kern sources with identical external laws."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import tiktoken

ENC = tiktoken.get_encoding("o200k_base")
EDGE = (-(1 << 63), -1, 0, 1, (1 << 63)-1)
TASKS = {
    "clamp": ("bench/clamp.kn", "bench/compact/clamp.kn", "bench/clamp.laws.kn"),
    "median": ("bench/median.kn", "bench/compact/median.kn", "bench/median.laws.kn"),
    "between": ("bench/between.kn", "bench/compact/between.kn", "bench/between.laws.kn"),
    "sensors": ("bench/compact/sensors.original.kn", "examples/sensors.kn", "examples/sensors.laws.kn"),
    "anomaly": ("bench/compact/anomaly.original.kn", "examples/anomaly.kn", "examples/anomaly.laws.kn"),
}


def cases(task):
    if task == "clamp":
        for x in (*EDGE, 42, 99, 100, 101):
            yield (x,), max(0, min(x, 100))
        return
    if task == "anomaly":
        for a, b, c in product((-2**31, 0, 2**31-1), repeat=3):
            m = sorted((a,b,c))[1]
            mad = sorted(abs(x-m) for x in (a,b,c))[1]
            for x in EDGE:
                yield (a,b,c,x), int(abs(x-m) > 3*mad) if -2**31 <= x < 2**31 else -1
        for x in (96,97,100,103,104):
            yield (99,100,101,x), int(abs(x-100) > 3)
        return
    for a,b,c in product(EDGE, repeat=3):
        yield (a,b,c), int(a <= b <= c) if task == "between" else sorted((a,b,c))[1]


def source(path):
    data = Path(path).read_bytes()
    return dict(path=path, sha256=sha256(data).hexdigest(), tokens=len(ENC.encode(data.decode())))


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, timeout=15).stdout


def measure(task, path, laws, output):
    result = source(path)
    for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
        args = [path, "--strict", "--laws", laws, "--target", arch]
        run("./kern-cross", "build", *args, "-o", output)
        run("./kern", "audit", output)
        image = output.read_bytes()
        if task != "anomaly":
            run("./kern-cross", "build", *args, "--order", "--no-solver", "-o", output)
            if image != output.read_bytes():
                raise ValueError(f"{path} differs across proof methods on {arch}")
        count = 0
        for inputs, expected in cases(task):
            actual = run(*runner, output, *map(str,inputs))
            if actual != f"{expected}\n".encode():
                raise ValueError((path, arch, inputs, expected, actual))
            count += 1
        result[arch] = dict(bytes=len(image), sha256=sha256(image).hexdigest(), cases=count)
    return result


def main():
    rows = {}
    with TemporaryDirectory(dir="build") as folder:
        output = Path(folder)/"program"
        for task, (expanded, compact, laws) in TASKS.items():
            rows[task] = dict(laws=source(laws),
                              expanded=measure(task, expanded, laws, output),
                              compact=measure(task, compact, laws, output))
    print(json.dumps(dict(encoding=ENC.name, tiktoken=tiktoken.__version__,
                          targets={"x86_64": "native", "aarch64": "qemu-aarch64-static"},
                          programs=rows), indent=2))


if __name__ == "__main__":
    main()

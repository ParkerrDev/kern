"""Recheck the measured modules and save their V8 diagnostics outside the timer."""
from pathlib import Path
import json
import platform
import re

from build import SRC, run
from counter_memory import identity
from footprint import instructions
from normalize import HERE, LABELS


def inspect(name, expected):
    path = HERE / f"{name}.wasm"
    raw = identity(path.read_bytes())
    if any(raw[k] != expected[k] for k in raw):
        raise ValueError(f"Unmatched module {name}")
    header = run("wasm-objdump", "-h", path)
    count = int(re.search(r"Function .+ count: (\d+)", header)[1])
    size = instructions(path, count, False)
    native = path.with_suffix(".noinline.asm").read_text()
    counts = {op: native.count(op + " ") for op in ("vpcmpeqb", "vpand", "vpmovmskb", "tzcntl")}
    return dict(**raw, functions=count, no_inlining=size, **counts)


if __name__ == "__main__":
    data = json.loads((SRC / "normalize-forward.json").read_text())
    result = dict(node=run("node", "--version"), v8=run("node", "-p", "process.versions.v8"),
                  machine=platform.machine(), source=identity(Path(__file__).read_bytes()),
                  modules={name: inspect(name, data["modules"][name]) for name in LABELS})
    (HERE / "native.json").write_text(json.dumps(result, indent=2) + "\n")

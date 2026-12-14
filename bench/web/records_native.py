"""Inspect the measured record callers in Node. No diagnostic timings enter the study."""
import json
from pathlib import Path
import platform
import re

from build import SRC, run
from counter_memory import identity
from records import HERE, ROWS

SCRIPT = """
const raw = require('node:fs').readFileSync(process.argv[1])
const input = new WebAssembly.Memory({initial:69,maximum:32767})
const {batch} = new WebAssembly.Instance(new WebAssembly.Module(raw),{bench:{input}}).exports
const n = Number(process.argv[2])
const output = new Uint32Array(input.buffer,327680,n)
for (let i=0;i<16;i++) {
  batch(n,0,64,i)
  if (output[0] !== (i===0 ? 64 : 0)) throw Error('Wrong record')
}
"""


def inspect(name, spec):
    path = HERE / f"{name}.driver.wasm"
    if identity(path.read_bytes()) != spec["driver"]:
        raise ValueError("Rebuild the recorded drivers first")
    index = spec["caller"]
    text = run("node", "--print-wasm-code", "-e", SCRIPT, path, str(ROWS))
    (HERE / f"{name}.asm").write_text(text)
    listings = re.findall(rf"index: {index}\nkind: wasm function\ncompiler: TurboFan\n.*?"
                          r"Instructions \(size = (\d+)\)\n(.+?)\n\n", text, re.S)
    if not listings:
        raise ValueError(f"Missing optimized batch loop for {name}")
    size, code = listings[-1]
    (HERE / f"{name}.dis").write_text(run("wasm-objdump", "-d", path) + "\n")
    trace = run("node", "--trace-wasm-inlining", "-e", SCRIPT, path, str(ROWS))
    (HERE / f"{name}.inline").write_text(trace)
    return dict(driver=spec["driver"], caller=index, instruction_bytes=int(size),
                comparisons=code.count("vpcmpeqb"), masks=code.count("vpmovmskb"),
                popcounts=code.count("popcntl"))


if __name__ == "__main__":
    specs = json.loads((SRC / "records-normal.json").read_text())["modules"]
    data = dict(node=run("node", "--version"), v8=run("node", "-p", "process.versions.v8"),
                machine=platform.machine(), source=identity(Path(__file__).read_bytes()),
                callers={n: inspect(n, spec) for n, spec in specs.items()})
    (HERE / "records-v8.json").write_text(json.dumps(data, indent=2) + "\n")

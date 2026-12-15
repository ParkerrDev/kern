"""Check how the warmup width affects optimized Node callers. No timing."""
import json
from pathlib import Path
import re

from build import run
from counter_memory import identity
from records import ROWS
import vector_runs as runs

WIDTHS = tuple(range(16,128,16))
CALLERS = ("Slop","Prior","AssemblyScript")
OUTPUT = runs.HERE / "widths"
PROGRAM = """
const [file, rows, width] = process.argv.slice(1)
const input = new WebAssembly.Memory({initial:69,maximum:32767})
const bytes = require('node:fs').readFileSync(file)
const {batch} = new WebAssembly.Instance(new WebAssembly.Module(bytes),{bench:{input}}).exports
const output = new Uint32Array(input.buffer,327680,+rows)
for (let i=0;i<16;i++) {
  batch(+rows,0,+width,i)
  if (output[0] !== (i===0 ? +width : 0)) throw Error('Wrong first field')
}
"""


def listing(text, index):
    pattern = (rf"index: {index}\nkind: wasm function\ncompiler: TurboFan\n"
               r".*?Instructions \(size = (\d+)\)\n(.+?)\n\n")
    matches = re.findall(pattern,text,re.S)
    if not matches:
        raise ValueError("Missing optimized caller")
    size, code = matches[-1]
    lines, end = [], 0
    for line in code.splitlines():
        _, offset, raw, asm = line.split(None,3)
        if int(offset,16) != end:
            raise ValueError("Discontinuous code listing")
        end += len(bytes.fromhex(raw))
        # Keep relative branch labels and call kinds. Absolute addresses
        # and displacements to the external jump table vary by process.
        asm = re.sub(r"^(j\w+|call) 0x[0-9a-f]+ +",r"\1 ",asm)
        lines.append(offset+" "+asm)
    if end != int(size):
        raise ValueError("Incomplete code listing")
    return "\n".join(lines)+"\n", end


def inspect(name, spec, width):
    wasm = runs.HERE / (name+".driver.wasm")
    if identity(wasm.read_bytes()) != spec["driver"]:
        raise ValueError("Changed timed driver")
    text = run("node","--print-wasm-code","-e",PROGRAM,wasm,str(ROWS),str(width))
    code, size = listing(text,spec["caller"])
    (OUTPUT/f"{name}-{width}.asm").write_text(text+"\n")
    (OUTPUT/f"{name}-{width}.txt").write_text(code)
    return dict(instruction_bytes=size, listing=identity(code.encode()),
                broadcasts=code.count("vpbroadcastb"), popcounts=code.count("popcntl"))


def inputs(build):
    return dict(node=build["versions"]["node"], v8=build["versions"]["v8"],
                source=identity(Path(__file__).read_bytes()),
                drivers={n:build["modules"][n] for n in CALLERS})


def validate(data, build):
    if data["inputs"] != inputs(build) or set(data["callers"]) != set(CALLERS):
        raise ValueError("Changed width inputs")
    for name, records in data["callers"].items():
        if list(records) != list(map(str,WIDTHS)):
            raise ValueError("Missing warmup width")
        for row in records.values():
            if (any(type(row[k]) is not int or row[k]<1 for k in ("instruction_bytes","broadcasts","popcounts"))
                    or not re.fullmatch("[a-f0-9]{64}",row["listing"]["sha256"])
                    or row["listing"]["bytes"] < 1):
                raise ValueError("Invalid code summary")
        for key in ("instruction_bytes","popcounts"):
            if records["64"][key] != build["native"][name][key]:
                raise ValueError("Changed reference caller")


if __name__ == "__main__":
    build = json.loads((runs.HERE/"builds.json").read_text())
    if run("node","--version") != build["versions"]["node"]:
        raise ValueError("Changed Node")
    OUTPUT.mkdir(exist_ok=True)
    callers = {}
    for name in CALLERS:
        callers[name] = {str(w):inspect(name,build["modules"][name],w) for w in WIDTHS}
        print(name,len({r["listing"]["sha256"] for r in callers[name].values()}),"distinct listings")
    data = dict(inputs=inputs(build),callers=callers)
    validate(data,build)
    (runs.HERE/"widths.json").write_text(json.dumps(data,indent=2)+"\n")

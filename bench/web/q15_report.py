"""Verify the fixed-point lookup experiment and report every paired block."""
import argparse
import json
from pathlib import Path
from statistics import median

from build import run
from check_halfwords import paired
from q15_probe import BASE, COPIES, HERE, NAMES, PASSES, SRC, check_lanes, modules, sources
from swizzle_report import COMPILER, check_trials, measurements

ARCHIVE = SRC / "history/q15"


def check_node():
    # Check actual Wasm lanes as well as both outcomes of the Python model.
    binary = HERE / "q15-lanes.wasm"
    run("wat2wasm", SRC / "q15_lanes.wat", "-o", binary)
    run("node", "-e", """
const wasm = new WebAssembly.Module(require('node:fs').readFileSync(process.argv[1]))
const {memory, lookup} = new WebAssembly.Instance(wasm).exports
const bytes = new DataView(memory.buffer)
for (let base = 0; base < 65536; base += 8) {
  for (let i = 0; i < 8; ++i) bytes.setUint16(2*i, base+i, true)
  lookup()
  for (let i = 0; i < 8; ++i) {
    const index = (base+i) >>> 11
    const expected = index < 16 ? index : 0
    if (bytes.getUint16(16+2*i,true) !== expected) throw Error('Wrong lane at ' + (base+i))
  }
}
""", binary)


def rows(folder, hashes):
    inputs = sources()
    if folder.resolve() == ARCHIVE.resolve():
        inputs.update(COMPILER)
        # The timing loop later gained parameters for the constant placement study.
        inputs["bench/web/q15_probe.py"] = "b58a7ce8ec033a80668de97294f0e5d05d7c00172ae516a17385cb3abc92b04a"

    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES)

    for shape, engine, pooled, _ in measurements(folder, hashes, NAMES, check):
        cells = [shape, engine, *(f"{median(pooled[n])/PASSES:.5f}" for n in NAMES)]
        for rival in ("Relaxed", "Halfwords", "AS q15", "Copy"):
            cells.append(paired(pooled["Q15"], pooled[rival]))
        cells.append(paired(pooled["AS q15"], pooled["AS relaxed"]))
        yield "| " + " | ".join(cells) + " |"


def published():
    check_lanes()
    old = json.loads(BASE.read_text())["sha256"]
    hashes = {k:old[k] for k in NAMES[2:6]}
    hashes.update({"Q15":"f108a3d6fe1cc71cf0709fc29a4e1d7039a26c2e77cb00e5dd16cf30c55e5e08",
                   "AS q15":"7990361a8c39863303f207342fa66e5c83371ec0e5709c1f38931193d7ec8712"})
    hashes.update({copy:hashes[original] for copy, original in COPIES.items()})
    if "\n".join(rows(ARCHIVE, hashes)) not in (SRC / "q15.md").read_text():
        raise ValueError("Rounded multiply comparison changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    check_node()
    print(*rows(args.input, hashes), sep="\n")

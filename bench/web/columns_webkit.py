"""Dump WebKit's optimizing tier separately from the timed frame comparison."""
import json
import os
import subprocess
import sys

from bench import measure
from pixels import BATCHED, COLUMNS, CURRENT, LANES, LOOPS, PACKED, PAIRED, QUOTIENTS, REPEATED, SPANS, build


def inspect():
    spans = "--spans" in sys.argv
    packed = "--quotients" in sys.argv
    lanes = "--lanes" in sys.argv
    loops = "--loops" in sys.argv
    modules, _, inputs = build(not (spans or packed or lanes or loops), spans=spans, quotients=packed,
                               lanes=lanes, loops=loops)
    directory, names = ((LOOPS, BATCHED) if loops else (LANES, PAIRED) if lanes else
                        (QUOTIENTS, PACKED) if packed else (SPANS, REPEATED) if spans else (COLUMNS, CURRENT))
    env = dict(os.environ, DEBUG="pw:browser", JSC_dumpOMGDisassembly="true", JSC_useConcurrentJIT="false")
    for name in names:
        payload = dict(inputs, files={name: inputs["files"][name]}, labels=[name],
                       rounds=1, passes=24, reverse=False)
        path = directory / (name + ".webkit.asm")
        with path.open("w") as output:
            subprocess.run([sys.executable, __file__, "--single"], input=json.dumps(payload),
                           text=True, check=True, env=env, stdout=output, stderr=output, timeout=90)
        if "Generated OMG " not in path.read_text():
            raise ValueError(f"Missing WebKit disassembly for {name}")
        print(name, modules[name]["sha256"], path)


if __name__ == "__main__":
    if sys.argv[1:] == ["--single"]:
        measure("webkit", json.load(sys.stdin), "pixels.js")
    else:
        inspect()

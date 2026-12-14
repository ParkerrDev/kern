"""Dump WebKit's optimizing tier separately from the timed frame comparison."""
import json
import os
import subprocess
import sys

from bench import measure
from pixels import CURRENT, COLUMNS, build


def inspect():
    modules, _, inputs = build(True)
    env = dict(os.environ, DEBUG="pw:browser", JSC_dumpOMGDisassembly="true", JSC_useConcurrentJIT="false")
    for name in CURRENT:
        payload = dict(inputs, files={name: inputs["files"][name]}, labels=[name],
                       rounds=1, passes=24, reverse=False)
        path = COLUMNS / (name + ".webkit.asm")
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

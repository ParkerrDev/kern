"""Compare WebKit's optimized code before and after eight prior allocations."""
import json
import os
import re
import subprocess
import sys

from allocation import LABELS
from bench import measure
from build import OUT, SRC
from count import DIR, encoded
from counter_memory import verify_pair

DUMP = OUT / "codegen"


def probe(label, occupied):
    private = DIR / f"{label}.driver.wasm"
    raw = private.with_suffix(".input.wasm").read_bytes()
    reference = json.loads((SRC / "allocation.json").read_text())
    if verify_pair(private.read_bytes(), raw) != reference["drivers"][label]:
        raise ValueError(f"Rebuild the recorded {label} driver first")
    result = measure("webkit", dict(driver=encoded(raw), occupied=occupied), "allocation_probe.js")
    if result["version"] != reference["engines"]["webkit"]["common"]["version"]:
        raise ValueError("WebKit version changed")
    print(json.dumps(result))


def hot_loop(text):
    # Restrict this diagnostic to the observed x86-64 OMG format. Find a
    # backward branch spanning eight vector comparisons. Strip JIT addresses.
    region = text.split("Generated OMG functionIndexSpace:(0)", 1)[1].split("Generated OMG", 1)[0]
    code = re.findall(r"asm +(0x[a-f0-9]+): (.+)", region)
    offsets = {}
    for i, (address, instruction) in enumerate(code):
        offsets[address] = i
        branch = re.fullmatch(r"j\w+ (0x[a-f0-9]+)", instruction)
        if not branch or branch[1] not in offsets:
            continue
        body = [op for _, op in code[offsets[branch[1]]:i+1]]
        if sum(op.startswith("vpcmpeqb ") for op in body) == 8:
            return [re.sub(r"^(j\w+) 0x[0-9a-f]+", r"\1 exit", op) for op in body[:-1]] + [
                body[-1].split()[0] + " loop"]
    raise ValueError("No eight-vector comparison loop in JavaScriptCore trace")


def dump():
    env = dict(os.environ, DEBUG="pw:browser", JSC_dumpOMGDisassembly="true", JSC_useConcurrentJIT="false")
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    DUMP.mkdir(exist_ok=True, parents=True)
    for label in LABELS:
        for n in (0, 8):
            path = DUMP / f"allocation-{label}-{n}.log"
            with path.open("w") as log:
                subprocess.run([sys.executable, __file__, label, str(n)], env=env,
                               stdout=log, stderr=log, check=True)
            text = path.read_text()
            if "Generated OMG functionIndexSpace:(0)" not in text:
                raise ValueError("Missing optimized code, inspect " + str(path))
            loop = hot_loop(text)
            path.with_suffix(".asm").write_text("\n".join(loop) + "\n")
            print(path.with_suffix(".asm"), len(loop), "instructions,",
                  sum(op.startswith("cmp %r15,") for op in loop), "memory comparisons")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        dump()
    else:
        probe(sys.argv[1], int(sys.argv[2]))

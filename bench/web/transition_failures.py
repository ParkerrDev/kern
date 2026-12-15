"""Reproduce two discarded branch probes and check their replacements."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from build import run
from transition_retry import HERE,old,driver
from transition_probes import w,r

BROKEN = {
    "i32":{"Direct":"983f8efad24252be3bebe451d397e3926f9e2d896c89e7ec392cddeb3a5a84f0",
           "Early":"78879851b8289cb6a37a8e42c2b222a588cebdd449e14340c7efce8c9e580cc6"},
    "i64":{"Direct":"04cc6144dd8aab9fcd1e908f4e5051a82b3db982ab6acf8ca9f08cfd99e2524d",
           "Early":"557a9eae240dafcfb2bfa21d3ba991432109b1fcbf1736b167db7990d7782923"}}

CHECK = """
const fs = require("node:fs"), assert = require("node:assert/strict")
const [word,name,...paths] = process.argv.slice(1)
const T = word==="i32" ? Int32Array : BigInt64Array, cast = word==="i32" ? Number : BigInt
const input = name==="Direct" ? [1,2,3,4,-1,-1,-1,-1,5] : [1,2,3,4,5]
for (const [i,path] of paths.entries()) {
  const api = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(path))).exports
  const data = new T(api.memory.buffer,0,input.length)
  data.set(input.map(cast))
  api["map.push"](data.length)
  assert.equal(data.at(-1),cast(i===0 ? 14 : 15))
  assert.equal(api.recent(cast(1)),cast(i===0 ? 0 : 4))
}
"""


def original(folder,name,dest):
    wat = (folder/(name+".source.wat")).read_text()
    if name=="Direct":
        wat = wat.replace("i32.lt_u br_if 2\n","i32.lt_u br_if 2 br 3\n")
    else:
        wat = wat.replace("br_if 1 else ","br_if 1 br 2 end ")
        wat = wat.replace("            end end\n        end\n","            end end\n")
    path = dest.with_suffix(".wat")
    path.write_text(wat)
    run("wat2wasm",path,"-o",dest)


def intervals(path):
    # Run the same warmup that originally stopped at the first tail word.
    f = dict(wasm=r.encoded(path.read_bytes()),base=0,exports=w.symbols("Early",{}))
    payload = dict(files={"Early":f},rows=old.ROWS,passes=1,arity={"intervals":4},
                   reverse=False,orders=[["Early"]])
    script = driver().split("if (typeof process")[0]
    failure = run("node","-e",script+"measure("+json.dumps(payload)+").catch(e=>console.log(e.message))")
    if failure!="Early intervals word 2097152":
        raise ValueError(f"Unexpected first mismatch {failure!r}")


def replay(tmp):
    for word,programs in BROKEN.items():
        folder = HERE/word
        for name,digest in programs.items():
            bad = tmp/f"{word}-{name}.wasm"
            original(folder,name,bad)
            if sha256(bad.read_bytes()).hexdigest()!=digest:
                raise ValueError("Discarded binary changed")
            run("node","-e",CHECK,word,name,bad,folder/(name+".wasm"),folder/"Slop.wasm")
            if name=="Early" and word=="i32":
                intervals(bad)
            print(word,name,"reproduced 14, verified 15 in corrected probe and Slop")


if __name__=="__main__":
    with TemporaryDirectory() as d:
        replay(Path(d))

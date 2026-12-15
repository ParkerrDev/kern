"""Separate input copies from Wasm calls in the archived wide f32 comparison."""
import argparse
import json

from counter_memory import identity
import wide_build as wide
import wide_repeat as repeat

ROOT = wide.OUT/"refill"
ARCHIVE = wide.SRC/"history/wide"
TAGS = {"split":("split","parts"),"prefix":("prefix","restore")}
ENGINES = {"split":("node","chromium"),"prefix":wide.r.ENGINES}
ROWS = wide.STUDIES["compiled"][3]


def replace(text,old,new):
    if text.count(old)!=1:
        raise ValueError("Changed timer or buffer setup")
    return text.replace(old,new)


def driver(study):
    code = wide.driver()
    if study=="prefix":
        # Initialize all bytes once. Each completed pass only changes rows
        # elements, so copying that prefix restores the original buffer.
        code = replace(code,'      const run =', '''      dst.set(source)
      const refill = source.subarray(0,rows * Type.BYTES_PER_ELEMENT)
      const run =''')
        return replace(code,'          dst.set(source)','          dst.set(refill)')
    if study!="split":
        raise ValueError("Unknown study")
    code = replace(code,'const calls = {}, samples = {}','const calls = {}, samples = {}, copies = {}')
    code = replace(code,'calls[name] = count=>{','''copies[name] = []
      calls[name] = (count,record=false)=>{''')
    code = replace(code,'const start = performance.now()','''const start = performance.now()
        let copy = 0, previous = start''')
    code = replace(code,'          dst.set(source)','''          dst.set(source)
          copy += performance.now()-previous''')
    code = replace(code,"throw Error('Peer rejected valid extent')","""throw Error('Peer rejected valid extent')
          previous = performance.now()""")
    code = replace(code,'const elapsed = performance.now()-start','''const elapsed = previous-start
        if (record) copies[name].push(copy)''')
    code = replace(code,'calls[name](passes)','calls[name](passes,true)')
    return replace(code,'{samples,hash:', '{samples,copies,hash:')


def sources(study):
    path = wide.SRC/"refill_runs.py"
    return {**repeat.sources(),str(path):identity(path.read_bytes()),"timed":identity(driver(study).encode())}


def load_files():
    # Use every original module, descriptor and duplicate, in the same order.
    modules = json.loads((ARCHIVE/"long.json").read_bytes())["modules"]
    files = {}
    for name,meta in modules.items():
        raw = (wide.HERE/"compiled"/(name+".wasm")).read_bytes()
        if identity(raw)!={k:meta[k] for k in ("bytes","sha256")}:
            raise ValueError("Rebuild the e208d36 module for "+name)
        files[name] = dict(wasm=raw,exports=meta["exports"],base=meta["base"])
    return files


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    cli.add_argument("--trial",choices=sum(TAGS.values(),()),required=True)
    args = cli.parse_args()
    study, = [s for s,names in TAGS.items() if args.trial in names]
    files = load_files()
    folder = ROOT/args.trial
    folder.mkdir(parents=True)
    wide.r.harness = lambda:driver(study)
    wide.r.ROWS,wide.r.PASSES,wide.r.ENGINES = ROWS,repeat.PASSES,ENGINES[study]
    wide.r.study(folder,args.cpu,repeat.KEYS,files,sources(study))


if __name__=="__main__":
    main()

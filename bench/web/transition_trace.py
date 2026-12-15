"""Count retry paths in separate, instrumented copies of the timed modules."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from build import run
import transition_runs as b

PROGRAMS = ("Prior","Slop")
FIELDS = ("short","long","individual")


def instrument(source,width,dest):
    wat = run("wasm2wat",source)
    marks = {"short":f"i32.const {16*width-1}\n","long":f"i32.const {1024*width-1}\n",
             "individual":"            loop  ;; label = @5\n"}
    for field,marker in marks.items():
        if wat.count(marker)!=1:
            raise ValueError(f"Missing unique instruction for {field}")
        amount = 4 if field=="individual" else 1
        counter = f"global.get ${field} i32.const {amount} i32.add global.set ${field}\n"
        wat = wat.replace(marker,marker+counter)
        wat = wat[:-1]+f'\n  (global ${field} (export "{field}") (mut i32) (i32.const 0)))'
    path = dest.with_suffix(".wat")
    path.write_text(wat)
    run("wat2wasm",path,"-o",dest)


def harness(driver=b.driver):
    # Use the regular input generator, reference, guards and cell checks.
    text = driver().split("if (typeof process")[0]
    text = text.replace("modules[name] = {data","modules[name] = {api,data")
    start,end = text.index("      return elapsed"),text.index("  return {creation,results}")
    text = text[:start]+"""
    }
    results[key] = {}
    for (const name of creation) {
      const {api} = modules[name]
      for (const field of fields) api[field].value = 0
      trial(name)
      results[key][name] = fields.map(f=>api[f].value)
    }
  }
"""+text[end:]
    return text.replace("const start = performance.now()","").replace("const elapsed = performance.now()-start","")


def collect(builder=b,patch=instrument,fields=FIELDS,validate=None):
    results = {}
    with TemporaryDirectory() as d:
        for word,width in b.old.WIDTHS.items():
            files = {}
            for name in PROGRAMS:
                path = Path(d)/(name+".wasm")
                patch(builder.HERE/word/path.name,width,path)
                files[name] = dict(wasm=b.r.encoded(path.read_bytes()),base=0,exports=b.w.symbols(name,{}))
            payload = dict(files=files,rows=b.old.ROWS,arity=dict.fromkeys(builder.KEYS,width),passes=1)
            code = harness(builder.driver)+f"\nconst fields={json.dumps(fields)}\nmeasure({json.dumps(payload)})"
            results[word] = json.loads(run("node","-e",code+".then(x=>console.log(JSON.stringify(x.results)))"))
    (validate or check)(results)
    return results


def check(results):
    if tuple(results)!=tuple(b.old.WIDTHS) or results["i32"]!=results["i64"]:
        raise ValueError("Different retry paths across widths")
    for group in results.values():
        if tuple(group)!=b.KEYS:
            raise ValueError("Incomplete retry inputs")
        for key,data in group.items():
            if tuple(data)!=PROGRAMS:
                raise ValueError("Missing retry counters")
            for counts in data.values():
                if len(counts)!=3 or any(type(c)!=int or c<0 for c in counts):
                    raise ValueError("Invalid counters")
                short,long,rows = counts
                if rows%4 or rows>b.old.ROWS or not long<=short or 4*(2*short+long)>rows:
                    raise ValueError("Inconsistent span lengths")
                if (rows==0)!=(key in ("valid","invalid","burst","above")):
                    raise ValueError("Unexpected individual checks")


if __name__=="__main__":
    print(json.dumps(collect(),indent=2))

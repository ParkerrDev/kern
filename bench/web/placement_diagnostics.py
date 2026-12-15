"""Check exported modules and retain the normalized Node caller listings."""
import argparse
import json
import re

from bench import measure
from build import SRC,run
from count import encoded
from counter_memory import identity
import placement_runs as runs
import vector_code

CASES = ((16,None),(63,None),(127,None),(128,None),(256,None),
         (256,15),(256,31),(256,63),(256,127),(256,255),(47,127))
CALLERS = ("Slop","Prior","AssemblyScript")
SOURCE = """task {{
  buf data[{cap}];
  proc scan(pos,width,key){{
    let n={expr};
    var i=0;
    var hits=0;
    while i<1 {{
      hits=countbyte(data,pos,n,key);
      i=i+1;
    }}
    return hits;
  }}
  proc main(){{return 0;}}
}}
"""


def sources():
    return {name:identity((SRC/name).read_bytes()) for name in
            ("placement_check.js","placement_diagnostics.py","vector_code.py","bench.py")}


def program(cap,mask):
    expr = "width" if mask is None else f"bit(width,{mask})"
    return SOURCE.format(cap=cap,expr=expr)


def needs_helper(label,cap,mask):
    return label=="Prior" or (cap>=128 and (mask is None or mask>=128))


def modules(folder):
    cases, inputs = {}, []
    for cap,mask in CASES:
        name = f"{cap}-"+("local" if mask is None else str(mask))
        source = folder/(name+".kn")
        source.write_text(program(cap,mask))
        row = cases[name] = {"source":identity(source.read_bytes())}
        for label,exe in (("Slop","./slop"),("Prior",runs.probes.OLD)):
            path = folder/f"{name}-{label}.wasm"
            run(exe,"build",source,"--target","wasm32","--io","--export","scan","--simd","-o",path)
            run("wasm-validate",path)
            raw = path.read_bytes()
            wat = run("wasm2wat",path)
            path.with_suffix(".wat").write_text(wat+"\n")
            body = wat.split("(func (;0;)")[1].split("(func (;1;)")[0]
            helper = bool(re.search(r"\bcall \d+",body))
            if helper != needs_helper(label,cap,mask):
                raise ValueError(f"Wrong helper in {name} {label}")
            row[label] = dict(module=identity(raw),helper=helper)
            inputs.append(dict(name=name+"-"+label,cap=cap,mask=mask,bytes=encoded(raw)))
    return cases,inputs


def expected():
    totals = {}
    for cap,mask in CASES:
        name = f"{cap}-"+("local" if mask is None else str(mask))
        widths = [*range(258),-1,-(1<<63),1<<32,(1<<32)+17,(1<<63)-1]
        bound = (1<<64)-1 if mask is None else mask
        good = sum((n & bound)<=cap for n in widths)
        faults = len(widths)-good+4*sum((n & bound)<=cap for n in (0,1,15,16,17,31,64,112,127,128))
        for label in ("Slop","Prior"):
            totals[name+"-"+label] = dict(valid=2*good,faults=faults)
    return totals


def listings(build):
    callers = {}
    for name in CALLERS:
        meta = build["native"][name]
        text = (runs.HERE/(name+".asm")).read_text()
        code, size = vector_code.listing(text,meta["caller"])
        if size != meta["instruction_bytes"]:
            raise ValueError("Changed optimized caller")
        callers[name] = dict(driver=meta["driver"],listing=identity(code.encode()),lines=code.splitlines())
    return callers


# One local helper per measured Slop and C driver. The 64-byte
# warmup never enters the Slop helper. Exercise both longer paths.
HELPERS = {"Slop":1,"Prior":1,"C":0}
WIDTHS = (128,384)


def helper_code(code):
    # V8 loads two absolute addresses of vector constants. Identify
    # them by the consuming instruction, preserving numeric immediates.
    return re.sub(r"(REX.W movq r10,)0x[0-9a-f]+(?=\n[0-9a-f]+ vpmadd(?:ubsw|wd) [^\n]*\[r10\])",
                  r"\1<constant address>",code)


def helpers(build):
    results = {}
    for name,index in HELPERS.items():
        path = runs.HERE/(name+".driver.wasm")
        driver = build["modules"][name]["driver"]
        if identity(path.read_bytes())!=driver:
            raise ValueError("Changed long scan driver")
        rows = results[name] = {}
        for width in WIDTHS:
            text = run("node","--print-wasm-code","-e",vector_code.PROGRAM,path,str(vector_code.ROWS),str(width))
            (runs.HERE/f"{name}-{width}.asm").write_text(text+"\n")
            raw,size = vector_code.listing(text,index)
            code = helper_code(raw)
            rows[str(width)] = dict(driver=driver,listing=identity(code.encode()),instruction_bytes=size,
                                    comparisons=code.count("vpcmpeqb"),masks=code.count("vpmovmskb"),
                                    subtractions=code.count("vpsubb"),popcounts=code.count("popcntl"),
                                    constants=code.count("<constant address>"))
    return results


def check_helpers(results,build):
    if set(results)!=set(HELPERS):
        raise ValueError("Changed helper set")
    for name,rows in results.items():
        if set(rows)!=set(map(str,WIDTHS)):
            raise ValueError("Changed helper warmups")
        for row in rows.values():
            if (row["driver"]!=build["modules"][name]["driver"]
                    or not re.fullmatch("[a-f0-9]{64}",row["listing"]["sha256"])
                    or any(row[key]<1 for key in ("instruction_bytes","comparisons","masks","subtractions","popcounts"))):
                raise ValueError("Changed long scan listing")


def validate(data,build,versions):
    check_helpers(data["helpers"],build)
    if data["sources"]!=sources() or set(data["callers"])!=set(CALLERS):
        raise ValueError("Changed diagnostic sources or callers")
    for name,record in data["callers"].items():
        code = "\n".join(record["lines"])+"\n"
        if (record["driver"]!=build["modules"][name]["driver"] or identity(code.encode())!=record["listing"]
                or code.count("popcntl")!=build["native"][name]["popcounts"]):
            raise ValueError("Changed normalized assembly")
    if set(data["engines"])!=set(versions):
        raise ValueError("Missing engine")
    for engine,results in data["engines"].items():
        if results["version"]!=versions[engine] or results["totals"]!=expected():
            raise ValueError("Changed export checks")
    if list(data["modules"])!=[f"{c}-"+("local" if m is None else str(m)) for c,m in CASES]:
        raise ValueError("Changed export cases")
    for row,(cap,mask) in zip(data["modules"].values(),CASES,strict=True):
        if row["source"]!=identity(program(cap,mask).encode()):
            raise ValueError("Changed export source")
        for label in ("Slop","Prior"):
            module = row[label]["module"]
            if (row[label]["helper"] is not needs_helper(label,cap,mask)
                    or not re.fullmatch("[a-f0-9]{64}",module["sha256"])
                    or type(module["bytes"]) is not int or module["bytes"]<=0):
                raise ValueError("Changed export module or helper")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--node",action="store_true",help="only run a local smoke test")
    args = cli.parse_args()
    folder = runs.HERE/"exports"
    folder.mkdir(exist_ok=True)
    build = json.loads((runs.HERE/"builds.json").read_text())
    cases,inputs = modules(folder)
    engines = {}
    for engine in ("node",) if args.node else runs.rows.p.ENGINES:
        engines[engine] = measure(engine,dict(inputs=inputs),"placement_check.js")
        if engines[engine]["totals"]!=expected():
            raise ValueError(engine)
        print(engine,sum(sum(row.values()) for row in expected().values()),"export checks",flush=True)
    if not args.node:
        info = dict(sources=sources(),modules=cases,engines=engines,callers=listings(build),helpers=helpers(build))
        ref = json.loads((runs.HERE/"runs.json" if (runs.HERE/"runs.json").exists() else
                          SRC/"history/placement/compiled/runs.json").read_text())
        validate(info,build,{e:t["version"] for e,t in ref["engines"]["normal"].items()})
        (runs.HERE/"diagnostics.json").write_text(json.dumps(info,indent=2)+"\n")

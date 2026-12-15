"""Rebuild direct exports and compare the optimized long-count helpers in Node."""
import argparse
from io import BytesIO
import json

from bench import measure
from build import SRC,run
from count import encoded
from counter_memory import identity,sections
import long_runs as runs
import placement_diagnostics as prior
import vector_code

CAP = 16416
MORE = (639,767,1023,1024,1151,2047,4095,8063,8064,8065,8079,8080,8191,8192,16127,16128,16129)
LOOP = """  proc scan(pos,n,key){
    var i=0;
    var hits=0;
    while i<1 {
      hits=countbyte(data,pos,n,key);
      i=i+1;
    }
    return hits;
  }
"""
OTHER = "  proc plain(pos,n,key){return countbyte(data,pos,n,key);}\n"
CASES = {"only":LOOP,"before":OTHER+LOOP,"after":LOOP+OTHER}


def program(name):
    return ("task {\n  buf data["+str(CAP)+"];\n"+CASES[name]
            +"  proc mark(pos,key){data[pos]=key;return 0;}\n  proc main(){return 0;}\n}\n")


def sources():
    return {name:identity((SRC/name).read_bytes()) for name in
            ("long_check.js","long_diagnostics.py","placement_diagnostics.py","vector_code.py","counter_memory.py","bench.py")}


def u32(stream):
    value = 0
    for shift in range(0,35,7):
        chunk = stream.read(1)
        if not chunk or (shift==28 and chunk[0]>15):
            raise ValueError("Invalid driver length")
        byte = chunk[0]
        value |= (byte & 127)<<shift
        if byte<128:
            return value
    raise ValueError("Unterminated driver length")


def bodies(raw):
    parts = sections(raw,(1,2,3,7,10))
    stream = BytesIO(parts.pop(10)[1:])
    size = u32(stream)
    if stream.tell()+size!=len(stream.getvalue()) or u32(stream)!=3:
        raise ValueError("Unexpected driver layout")
    result = {"header":identity(b"".join(parts.values()))}
    for role in ("caller","counter","wrapper"):
        length = u32(stream)
        code = stream.read(length)
        if len(code)!=length or not code.endswith(b"\x0b"):
            raise ValueError("Invalid driver function")
        result[role] = identity(code)
    if stream.read(1):
        raise ValueError("Extra driver bytes")
    return result


def layouts(build):
    result = {}
    for name in ("Prior","Slop"):
        raw = (runs.HERE/(name+".driver.wasm")).read_bytes()
        if identity(raw)!=build["modules"][name]["driver"]:
            raise ValueError("Changed driver")
        result[name] = bodies(raw)
    return result


def check_layouts(records,build):
    a,b = records["Prior"],records["Slop"]
    if (a["counter"]==b["counter"] or any(a[key]!=b[key] for key in ("header","caller","wrapper"))
            or a["counter"]["bytes"]-b["counter"]["bytes"]!=
            build["modules"]["Prior"]["driver"]["bytes"]-build["modules"]["Slop"]["driver"]["bytes"]):
        raise ValueError("Expected a change only to the count helper")


def exports():
    folder = runs.HERE/"exports"
    folder.mkdir(exist_ok=True)
    records,inputs = {},[]
    for name in CASES:
        path = folder/(name+".kn")
        path.write_text(program(name))
        record = records[name] = dict(source=identity(path.read_bytes()))
        mixed = name!="only"
        args = ("--export","plain") if mixed else ()
        for label,exe in (("Prior",runs.probes.OLD),("Slop","./slop")):
            out = folder/f"{name}-{label}.wasm"
            run(exe,"build",path,"--target","wasm32","--io","--simd","--export","scan",
                "--export","mark",*args,"-o",out)
            run("wasm-validate",out)
            wat = run("wasm2wat",out)
            out.with_suffix(".wat").write_text(wat+"\n")
            helpers = [part for part in wat.split("\n  (func ") if "i8x16.sub" in part]
            if len(helpers)!=1 or ("i32.load8_u" in helpers[0])!=(mixed or label=="Prior"):
                raise ValueError(f"Unexpected helper in {out}")
            raw = out.read_bytes()
            record[label] = identity(raw)
            inputs.append(dict(name=name+"-"+label,mixed=mixed,bytes=encoded(raw)))
    return records,inputs


def totals():
    # All positions through 513, then the first 16, last 128 and
    # each intervening multiple of 128. Include both sentinel checks.
    count = sum(n+2 for n in range(514))+1
    for n in MORE:
        count += 2+16+128+(n-129)//128
    return {name+"-"+label:dict(checked=count*k,faults=7*k)
            for name,k in (("only",1),("before",2),("after",2)) for label in ("Prior","Slop")}


def native(build):
    # Preserve the earlier study's files when reusing its disassembler.
    saved,prior.runs.HERE = prior.runs.HERE,runs.HERE
    try:
        helpers = prior.helpers(build)
        callers = {n:row["listing"] for n,row in prior.listings(build).items()}
    finally:
        prior.runs.HERE = saved
    listings = {}
    for name,index in prior.HELPERS.items():
        for width in prior.WIDTHS:
            text = (runs.HERE/f"{name}-{width}.asm").read_text()
            code,_ = vector_code.listing(text,index)
            code = prior.helper_code(code)
            listings[identity(code.encode())["sha256"]] = code.splitlines()
    return helpers,listings,callers


def validate(info,build,versions):
    if info["sources"]!=sources() or set(info["exports"])!=set(CASES):
        raise ValueError("Changed long count inputs")
    for name,record in info["exports"].items():
        if (record["source"]!=identity(program(name).encode())
                or (record["Slop"]==record["Prior"])!=(name!="only")):
            raise ValueError("Changed mixed exports")
    check_layouts(info["bodies"],build)
    expected = totals()
    if set(info["engines"])!=set(versions):
        raise ValueError("Changed engines")
    for engine,trial in info["engines"].items():
        if trial["version"]!=versions[engine] or trial["totals"]!=expected:
            raise ValueError("Changed marker checks")
    previous = json.loads(runs.probes.ARCHIVE.with_name("diagnostics.json").read_text())
    for name in prior.CALLERS:
        label = "Slop" if name=="Prior" else name
        if info["callers"][name]!=previous["callers"][label]["listing"]:
            raise ValueError("Changed optimized caller")
    helpers = info["helpers"]
    prior.check_helpers(helpers,build)
    if helpers["Prior"]!=previous["helpers"]["Slop"] or helpers["C"]!=previous["helpers"]["C"]:
        raise ValueError("Changed reference listings")
    used = set()
    for widths in helpers.values():
        for row in widths.values():
            digest = row["listing"]["sha256"]
            used.add(digest)
            code = "\n".join(info["listings"].get(digest,[]))+"\n"
            if identity(code.encode())!=row["listing"]:
                raise ValueError("Changed helper listing")
            for key,op in (("comparisons","vpcmpeqb"),("masks","vpmovmskb"),("subtractions","vpsubb"),
                           ("popcounts","popcntl"),("constants","<constant address>")):
                if code.count(op)!=row[key]:
                    raise ValueError("Changed helper totals")
    if used!=set(info["listings"]):
        raise ValueError("Unexpected listing")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--node",action="store_true",help="only run local marker tests")
    args = cli.parse_args()
    cases,inputs = exports()
    engines = {}
    for engine in ("node",) if args.node else runs.rows.p.ENGINES:
        data = measure(engine,dict(inputs=inputs,cap=CAP,more=MORE),"long_check.js")
        if data["totals"]!=totals():
            raise ValueError(engine)
        engines[engine] = data
        print(engine,sum(sum(row.values()) for row in totals().values()),"export checks",flush=True)
    if not args.node:
        build = json.loads((runs.HERE/"builds.json").read_text())
        helpers,listings,callers = native(build)
        info = dict(sources=sources(),exports=cases,engines=engines,bodies=layouts(build),
                    helpers=helpers,listings=listings,callers=callers)
        validate(info,build,{e:t["version"] for e,t in engines.items()})
        (runs.HERE/"diagnostics.json").write_text(json.dumps(info,indent=2)+"\n")

"""Check which driver body changed and save optimized callers at both entry widths."""
import json

from bench import measure
from build import SRC,run
from count import encoded
from counter_memory import identity
import block_runs as runs
import long_diagnostics as previous
import placement_diagnostics as asm
import vector_code as native

NAMES = ("Slop","Prior","C","AssemblyScript","Zig","Rust")
WARMUPS = {"64":(64,0),"128":(128,0),"256 to 383":(256,127)}


def sources():
    return {**previous.sources(),"block_diagnostics.py":identity((SRC/"block_diagnostics.py").read_bytes())}


def programs():
    folder = runs.HERE/"exports"
    folder.mkdir(exist_ok=True)
    records,inputs = {},[]
    for name in previous.CASES:
        path = folder/(name+".kn")
        path.write_text(previous.program(name))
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
            if len(helpers)!=1 or ("i32.load8_u" in helpers[0])!=mixed:
                raise ValueError(f"Unexpected helper in {out}")
            raw = out.read_bytes()
            record[label] = identity(raw)
            inputs.append(dict(name=name+"-"+label,mixed=mixed,bytes=encoded(raw)))
    return records,inputs


def exports(build):
    cases,inputs = programs()
    bodies = {}
    for name in ("Slop","Prior"):
        raw = (runs.HERE/(name+".driver.wasm")).read_bytes()
        if identity(raw)!=build["modules"][name]["driver"]:
            raise ValueError("Changed timed driver")
        bodies[name] = previous.bodies(raw)
    engines = {}
    for engine in runs.rows.p.ENGINES:
        data = measure(engine,dict(inputs=inputs,cap=previous.CAP,more=previous.MORE),"long_check.js")
        if data["totals"]!=previous.totals():
            raise ValueError(engine)
        engines[engine] = data
        print(engine,sum(sum(row.values()) for row in data["totals"].values()),"export checks",flush=True)
    return cases,bodies,engines


def metrics(code):
    return dict(listing=identity(code.encode()),comparisons=code.count("vpcmpeqb"),
                masks=code.count("vpmovmskb"),popcounts=code.count("popcntl"),
                subtractions=code.count("vpsubb"),broadcasts=code.count("vpbroadcastb"))


def inspect(build):
    results,lines = {},{}
    for name in NAMES:
        path = runs.HERE/(name+".driver.wasm")
        spec = build["modules"][name]
        if identity(path.read_bytes())!=spec["driver"]:
            raise ValueError("Changed driver")
        records = results[name] = {}
        for label,(width,mask) in WARMUPS.items():
            if width==64:
                text = (runs.HERE/(name+".asm")).read_text()
            else:
                script = native.PROGRAM.replace("batch(+rows,0,",f"batch(+rows,{mask},")
                text = run("node","--print-wasm-code","-e",script,path,str(native.ROWS),str(width))
                (runs.HERE/f"{name}-{width}.asm").write_text(text+"\n")
            raw,size = native.listing(text,spec["caller"])
            code = asm.helper_code(raw)
            row = records[label] = dict(instruction_bytes=size,**metrics(code))
            lines[row["listing"]["sha256"]] = code.splitlines()
        print(name,*(row["instruction_bytes"] for row in records.values()),flush=True)
    return results,lines


def switched(build):
    # First exercise the workload that opened a timed schedule, then
    # switch to the other one in the same instance. Retain the final
    # optimized caller and helper identities and the inlining decision.
    checks = {}
    for name in ("Slop","Prior"):
        path = runs.HERE/(name+".driver.wasm")
        if identity(path.read_bytes())!=build["modules"][name]["driver"]:
            raise ValueError("Changed switch driver")
        checks[name] = {}
        for label in ("128","256 to 383"):
            width,mask = WARMUPS[label]
            width2,mask2 = WARMUPS["128" if mask else "256 to 383"]
            script = native.PROGRAM.replace("batch(+rows,0,",f"batch(+rows,{mask},")
            script += f"""
for (let i=0;i<16;i++) {{
  batch(+rows,{mask2},{width2},i)
  if (output[0] !== (i===0 ? {width2} : 0)) throw Error('Wrong second field')
}}
"""
            args = ("-e",script,path,str(native.ROWS),str(width))
            text = run("node","--print-wasm-code",*args)
            trace = run("node","--trace-wasm-inlining",*args)
            (runs.HERE/f"{name}-{width}-switch.asm").write_text(text+"\n")
            (runs.HERE/f"{name}-{width}-switch.inline").write_text(trace+"\n")
            decision = "[function 0: inlining direct call #0 to function 1]" in trace
            if not decision and "not called often enough" not in trace:
                raise ValueError("Missing inlining decision")
            records = {"inlined":decision}
            for index,key in enumerate(("caller","helper")):
                raw,_ = native.listing(text,index)
                records[key] = identity(asm.helper_code(raw).encode())
            checks[name][label] = records
    return checks


def check_switch(info,reference):
    rows = info["switched"]
    if set(rows)!={"Slop","Prior"}:
        raise ValueError("Missing switch driver")
    for name,records in rows.items():
        if set(records)!={"128","256 to 383"}:
            raise ValueError("Missing warmup order")
        for label,row in records.items():
            first = info["callers"][name][label]
            if (row["caller"]!=first["listing"] or row["helper"]!=reference["helpers"]["Slop"]["384"]["listing"]
                    or row["inlined"] is not (first["subtractions"]>0)):
                raise ValueError("Changed optimized code across warmup orders")



def check_wasm(info,build,versions):
    reference = json.loads(runs.probes.ARCHIVE.with_name("diagnostics.json").read_text())
    old,new = info["bodies"]["Prior"],info["bodies"]["Slop"]
    if old!=reference["bodies"]["Slop"] or any(old[k]!=new[k] for k in ("counter","wrapper","header")):
        raise ValueError("Expected the same helper, wrapper and section headers")
    delta = build["modules"]["Slop"]["driver"]["bytes"]-build["modules"]["Prior"]["driver"]["bytes"]
    if delta<=0 or new["caller"]["bytes"]-old["caller"]["bytes"]!=delta:
        raise ValueError("Caller growth differs from driver growth")
    if set(info["exports"])!=set(previous.CASES) or set(info["engines"])!=set(versions):
        raise ValueError("Missing program or engine")
    for name,record in info["exports"].items():
        ref = reference["exports"][name]
        if (record["source"]!=ref["source"] or record["Prior"]!=ref["Slop"]
                or record["Slop"]["bytes"]-record["Prior"]["bytes"]!=delta):
            raise ValueError("Changed export program")
    for engine,trial in info["engines"].items():
        if trial["version"]!=versions[engine] or trial["totals"]!=previous.totals():
            raise ValueError("Changed direct export checks")
    return reference


def validate(info,build,versions):
    if info["sources"]!=sources() or set(info["callers"])!=set(NAMES):
        raise ValueError("Changed caller study")
    reference = check_wasm(info,build,versions)
    check_switch(info,reference)
    seen = set()
    for name,records in info["callers"].items():
        if list(records)!=list(WARMUPS):
            raise ValueError("Missing warmup")
        if name in ("Prior","AssemblyScript"):
            old = "Slop" if name=="Prior" else name
            if records["64"]["listing"]!=reference["callers"][old]:
                raise ValueError("Changed reference caller")
        for label,row in records.items():
            digest = row["listing"]["sha256"]
            code = "\n".join(info["listings"].get(digest,[]))+"\n"
            if row["instruction_bytes"]<=0 or row!=dict(instruction_bytes=row["instruction_bytes"],**metrics(code)):
                raise ValueError("Changed normalized listing")
            if label=="64" and any(row[k]!=build["native"][name][k] for k in
                                   ("instruction_bytes","comparisons","masks","popcounts")):
                raise ValueError("Changed caller metrics")
            seen.add(digest)
    if seen!=set(info["listings"]):
        raise ValueError("Unexpected listing")


if __name__=="__main__":
    build = json.loads((runs.HERE/"builds.json").read_text())
    cases,bodies,engines = exports(build)
    callers,lines = inspect(build)
    info = dict(sources=sources(),exports=cases,bodies=bodies,engines=engines,callers=callers,listings=lines,
                switched=switched(build))
    validate(info,build,{e:t["version"] for e,t in engines.items()})
    (runs.HERE/"diagnostics.json").write_text(json.dumps(info,indent=2)+"\n")

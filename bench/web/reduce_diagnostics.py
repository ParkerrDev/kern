"""Check the inline driver layout, direct export behavior and optimized code."""
from io import BytesIO
import json

from bench import measure
from build import SRC,run
from counter_memory import identity,sections
import block_diagnostics as last
import long_diagnostics as previous
import placement_diagnostics as asm
import reduce_runs as runs
import vector_code as native


def sources():
    return {**last.sources(),"reduce_diagnostics.py":identity((SRC/"reduce_diagnostics.py").read_bytes())}


def inline_bodies(raw):
    parts = sections(raw,(1,2,3,7,10))
    stream = BytesIO(parts.pop(10)[1:])
    size = previous.u32(stream)
    if stream.tell()+size!=len(stream.getvalue()) or previous.u32(stream)!=2:
        raise ValueError("Expected a single caller and wrapper")
    result = {"header":identity(b"".join(parts.values()))}
    for role in ("caller","wrapper"):
        length = previous.u32(stream)
        code = stream.read(length)
        if len(code)!=length or not code.endswith(b"\x0b"):
            raise ValueError("Invalid driver function")
        result[role] = identity(code)
    if stream.read(1):
        raise ValueError("Extra driver bytes")
    return result


def inspect(build):
    # The export sources, inputs and caller warmups are the same as in
    # the previous study. Keep those pinned scripts byte-identical.
    saved,last.runs = last.runs,runs
    try:
        cases,inputs = last.programs()
        callers,lines = last.inspect(build)
    finally:
        last.runs = saved
    bodies = {}
    for name,decode in (("Slop",inline_bodies),("Prior",previous.bodies)):
        raw = (runs.HERE/(name+".driver.wasm")).read_bytes()
        if identity(raw)!=build["modules"][name]["driver"]:
            raise ValueError("Changed driver")
        bodies[name] = decode(raw)
    engines = {}
    for engine in runs.rows.p.ENGINES:
        data = measure(engine,dict(inputs=inputs,cap=previous.CAP,more=previous.MORE),"long_check.js")
        if data["totals"]!=previous.totals():
            raise ValueError(engine)
        engines[engine] = data
        print(engine,sum(sum(row.values()) for row in data["totals"].values()),"export checks",flush=True)
    return dict(sources=sources(),exports=cases,bodies=bodies,engines=engines,callers=callers,listings=lines,
                switched=switched(build))


def switched(build):
    checks = {}
    for name in ("Slop","Prior"):
        path = runs.HERE/(name+".driver.wasm")
        if identity(path.read_bytes())!=build["modules"][name]["driver"]:
            raise ValueError("Changed switch driver")
        checks[name] = {}
        for label in ("128","256 to 383"):
            width,mask = last.WARMUPS[label]
            width2,mask2 = last.WARMUPS["128" if mask else "256 to 383"]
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
            raw,_ = native.listing(text,0)
            rec = checks[name][label] = dict(caller=identity(asm.helper_code(raw).encode()))
            if name=="Prior":
                rec["inlined"] = "[function 0: inlining direct call #0 to function 1]" in trace
                if not rec["inlined"] and "not called often enough" not in trace:
                    raise ValueError("Missing prior inlining decision")
                helper,_ = native.listing(text,1)
                rec["helper"] = identity(asm.helper_code(helper).encode())
            elif "no callees" not in trace or "call #0" in trace:
                raise ValueError("Unexpected call")
    return checks


def layout(info,build,versions,reference):
    old,new = info["bodies"]["Prior"],info["bodies"]["Slop"]
    if (old!=reference["bodies"]["Slop"] or set(new)!={"header","caller","wrapper"}
            or old["wrapper"]!=new["wrapper"] or old["header"]==new["header"]):
        raise ValueError("Changed driver layout")
    for name,record in info["bodies"].items():
        # The module signature and version take eight bytes. The code
        # section uses four bytes for ID, size and count, plus two-byte
        # sizes for caller and counter and one for the wrapper.
        overhead = 8 + 7 + (2 if name=="Prior" else 0)
        if sum(v["bytes"] for v in record.values())+overhead!=build["modules"][name]["driver"]["bytes"]:
            raise ValueError("Driver size mismatch")
    if set(info["exports"])!=set(previous.CASES) or set(info["engines"])!=set(versions):
        raise ValueError("Missing program or engine")
    for name,record in info["exports"].items():
        ref = reference["exports"][name]
        if record["source"]!=ref["source"] or record["Prior"]!=ref["Slop"]:
            raise ValueError("Changed export input or baseline")
        if name=="only":
            delta = build["modules"]["Slop"]["driver"]["bytes"]-build["modules"]["Prior"]["driver"]["bytes"]
            if record["Slop"]["bytes"]-record["Prior"]["bytes"]!=delta:
                raise ValueError("Unexpected single-site size")
        elif record["Slop"]!=record["Prior"]:
            raise ValueError("Changed shared general helper")
    for engine,trial in info["engines"].items():
        if trial["version"]!=versions[engine] or trial["totals"]!=previous.totals():
            raise ValueError("Changed direct export checks")


def validate(info,build,versions):
    reference = json.loads(runs.probes.ARCHIVE.with_name("diagnostics.json").read_text())
    layout(info,build,versions,reference)
    if info["sources"]!=sources() or set(info["callers"])!=set(last.NAMES):
        raise ValueError("Changed caller study")
    seen = set()
    for name,records in info["callers"].items():
        if list(records)!=list(last.WARMUPS):
            raise ValueError("Missing warmup")
        if name!="Slop" and records!=reference["callers"]["Slop" if name=="Prior" else name]:
            raise ValueError("Changed reference caller")
        for label,row in records.items():
            digest = row["listing"]["sha256"]
            code = "\n".join(info["listings"].get(digest,[]))+"\n"
            if row["instruction_bytes"]<=0 or row!=dict(instruction_bytes=row["instruction_bytes"],**last.metrics(code)):
                raise ValueError("Changed normalized listing")
            if label=="64" and any(row[k]!=build["native"][name][k] for k in
                                   ("instruction_bytes","comparisons","masks","popcounts")):
                raise ValueError("Changed caller metrics")
            if name=="Slop" and (not row["subtractions"] or code.count("vpextrq")<2):
                raise ValueError("Missing packed fold")
            seen.add(digest)
    if seen!=set(info["listings"]):
        raise ValueError("Unexpected listing")
    switched = {"Prior":reference["switched"]["Slop"],
                "Slop":{k:dict(caller=info["callers"]["Slop"][k]["listing"]) for k in ("128","256 to 383")}}
    if info["switched"]!=switched:
        raise ValueError("Changed switch result")


if __name__=="__main__":
    build = json.loads((runs.HERE/"builds.json").read_text())
    info = inspect(build)
    validate(info,build,{e:t["version"] for e,t in info["engines"].items()})
    (runs.HERE/"diagnostics.json").write_text(json.dumps(info,indent=2)+"\n")

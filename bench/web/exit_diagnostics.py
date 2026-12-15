"""Check short and long callers against the actual timed Wasm and direct exports."""
import json

from bench import measure
from build import SRC
from counter_memory import identity
import block_diagnostics as code
import long_diagnostics as direct
import reduce_diagnostics as last
import exit_runs as runs

WARMUPS = {"16":(16,0),"32":(32,0),**code.WARMUPS,"512 to 639":(512,127),"2048":(2048,0)}
EXTRA = tuple(n for n in range(2032,2065) if n not in direct.MORE)


def sources():
    return {**last.sources(),"exit_diagnostics.py":identity((SRC/"exit_diagnostics.py").read_bytes())}


def totals():
    result = direct.totals()
    # Two sentinels plus each sampled position in long_check.js.
    extra = sum(2+sum(i<16 or i>=n-128 or i%128==0 for i in range(n)) for n in EXTRA)
    for name,record in result.items():
        record["checked"] += extra*(1 if name.startswith("only-") else 2)
    return result


def clang_counter(build,lines):
    # The C and C++ row functions call a separate counter. Archive it
    # alongside the callers so its vector operations remain visible.
    results = []
    for name in ("C","C++"):
        path = runs.HERE/(name+".driver.wasm")
        if identity(path.read_bytes())!=build["modules"][name]["driver"]:
            raise ValueError("Changed Clang driver")
        raw,size = code.native.listing((runs.HERE/(name+".asm")).read_text(),0)
        listing = code.asm.helper_code(raw)
        row = dict(instruction_bytes=size,**code.metrics(listing))
        lines[row["listing"]["sha256"]] = listing.splitlines()
        results.append(row)
    if results[0]!=results[1]:
        raise ValueError("C and C++ counters differ")
    return results[0]


def inspect(build):
    saved = code.runs,code.WARMUPS
    try:
        code.runs,code.WARMUPS = runs,WARMUPS
        cases,inputs = code.programs()
        callers,lines = code.inspect(build)
    finally:
        code.runs,code.WARMUPS = saved
    bodies = {}
    for name in ("Slop","Prior"):
        raw = (runs.HERE/(name+".driver.wasm")).read_bytes()
        if identity(raw)!=build["modules"][name]["driver"]:
            raise ValueError("Changed timed driver")
        bodies[name] = last.inline_bodies(raw)
    engines = {}
    expected = totals()
    payload = dict(inputs=inputs,cap=direct.CAP,more=(*direct.MORE,*EXTRA))
    for engine in runs.rows.p.ENGINES:
        data = measure(engine,payload,"long_check.js")
        if data["totals"]!=expected:
            raise ValueError(engine)
        engines[engine] = data
        print(engine,sum(sum(row.values()) for row in data["totals"].values()),"export checks",flush=True)
    helper = clang_counter(build,lines)
    return dict(sources=sources(),exports=cases,bodies=bodies,engines=engines,callers=callers,
                clang=helper,listings=lines)


def layout(info,build,versions,reference):
    old,new = info["bodies"]["Prior"],info["bodies"]["Slop"]
    if (set(info["bodies"])!={"Slop","Prior"} or old!=reference["bodies"]["Slop"]
            or set(new)!=set(old) or old["wrapper"]!=new["wrapper"]
            or old["header"]!=new["header"] or old["caller"]==new["caller"]):
        raise ValueError("Changed driver layout")
    for name,record in info["bodies"].items():
        # 8 magic and version bytes, 4 for code section framing and 3 for body sizes.
        if sum(v["bytes"] for v in record.values())+15!=build["modules"][name]["driver"]["bytes"]:
            raise ValueError("Driver size mismatch")
    if set(info["exports"])!=set(direct.CASES) or set(info["engines"])!=set(versions):
        raise ValueError("Missing program or engine")
    for name,record in info["exports"].items():
        ref = reference["exports"][name]
        if record["source"]!=ref["source"] or record["Prior"]!=ref["Slop"]:
            raise ValueError("Changed export input or baseline")
        growth = new["caller"]["bytes"]-old["caller"]["bytes"]
        if record["Slop"]["bytes"]-record["Prior"]["bytes"]!=growth or record["Slop"]==record["Prior"]:
            raise ValueError("Unexpected export change")
    expected = totals()
    for engine,trial in info["engines"].items():
        if trial["version"]!=versions[engine] or trial["totals"]!=expected:
            raise ValueError("Changed direct export checks")


def validate(info,build,versions):
    reference = json.loads(runs.probes.ARCHIVE.with_name("diagnostics.json").read_text())
    layout(info,build,versions,reference)
    if info["sources"]!=sources() or set(info["callers"])!=set(code.NAMES):
        raise ValueError("Changed caller study")
    seen = set()
    for name,records in info["callers"].items():
        if list(records)!=list(WARMUPS):
            raise ValueError("Missing warmup")
        if name!="Slop":
            ref = reference["callers"]["Slop" if name=="Prior" else name]
            if any(records[k]!=v for k,v in ref.items()):
                raise ValueError("Changed reference caller")
        for label,row in records.items():
            digest = row["listing"]["sha256"]
            listing = "\n".join(info["listings"].get(digest,[]))+"\n"
            if row["instruction_bytes"]<=0 or row!=dict(instruction_bytes=row["instruction_bytes"],**code.metrics(listing)):
                raise ValueError("Changed normalized listing")
            if label=="64" and any(row[k]!=build["native"][name][k] for k in
                                   ("instruction_bytes","comparisons","masks","popcounts")):
                raise ValueError("Changed caller metrics")
            if name in ("Slop","Prior") and (not row["subtractions"] or listing.count("vpextrq")<2):
                raise ValueError("Missing packed fold")
            seen.add(digest)
    helper = info["clang"]
    digest = helper["listing"]["sha256"]
    listing = "\n".join(info["listings"].get(digest,[]))+"\n"
    if (helper["instruction_bytes"]<=0 or not helper["subtractions"] or not helper["masks"]
            or helper!=dict(instruction_bytes=helper["instruction_bytes"],**code.metrics(listing))):
        raise ValueError("Changed Clang counter")
    seen.add(digest)
    if seen!=set(info["listings"]):
        raise ValueError("Unexpected listing")


if __name__=="__main__":
    build = json.loads((runs.HERE/"builds.json").read_text())
    info = inspect(build)
    validate(info,build,{e:t["version"] for e,t in info["engines"].items()})
    (runs.HERE/"diagnostics.json").write_text(json.dumps(info,indent=2)+"\n")

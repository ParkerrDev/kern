"""Validate the clamped-channel study, including the rejected seed and moved C constants."""
import argparse
import json
from pathlib import Path
import subprocess

from build import SRC, run
import channel_build as build
import channel_chromium as chromium
import channel_probes as p
import channel_weights as weights
from counter_memory import identity
from count import encoded
from filter_report import LABELS, windows
import pair_report as prior
import pair_runs as r
from scan_report import table

ROOT = SRC/"history/channel-dots"
TRIALS = {**dict.fromkeys(p.TRIALS,p.NAMES),**dict.fromkeys(weights.TRIALS,weights.NAMES),**build.TESTS}
FILES = ("builds.json","code.json","chromium.json",*(tag+".json" for tag in TRIALS))
MARK = "<!-- channel-dots results -->\n\n"
PEERS = (*r.fb.PEERS,*p.previous.EXTRA)
CLANG = (*PEERS,*weights.EXTRA)
EXPANDED = (*CLANG,*build.MOVED)


def check_bad_seed():
    folder = p.HERE/"variants"
    wat = run("wasm2wat",folder/"Original.wasm")
    raw = p.reassemble(folder/"BadSeed.wasm",p.rewrite(wat,"DotBadSeed"))
    if identity(raw)["sha256"]!="30fc4443a1c6b4509e96887a09860e8e4608d3f95adfd1f5a8f01eab5c226ed8":
        raise ValueError("Changed rejected seed")
    driver = folder/"reject.js"
    driver.write_text(r.harness())
    payload = dict(files={"Dot":dict(wasm=encoded(raw),base=0,exports={p.KEY:"map."+p.KEY})},
                   arity={p.KEY:3},rows=4,passes=1,reverse=False,orders=[["Dot"]])
    result = subprocess.run(["node",driver],input=json.dumps(payload),text=True,capture_output=True,timeout=20)
    if result.returncode!=1 or "Error: Dot intensity word 0 got 533 expected 149" not in result.stderr:
        raise ValueError("Expected first-word failure for i32x4.splat 1")


def check_build(meta,code):
    old = prior.read(p.OLD/"builds.json")
    mods = meta["modules"]
    if (meta["sources"]!=build.sources() or meta["previous"]!=p.BASE or meta["versions"]!=old["versions"]
            or meta["machine"]!=old["machine"] or tuple(mods)!=(*build.ALL[:-2],*build.OTHERS)):
        raise ValueError("Changed build or sources")
    for name in ("Original",*PEERS):
        if mods[name]!=old["modules"]["Slop" if name=="Original" else name]:
            raise ValueError("Reference binary or code changed")
    archive = ROOT.parent/p.BASE[:7]
    base = prior.read(archive/"footprint.json")["current"]["modules"]
    released = ROOT.parent/"33fa048"
    sdk = prior.read(released/"footprint.json")["current"]
    if sdk["sha256"]!="7e5d23fc9218ceaeea152c4788e8b4660310ef31b7bd007713ad33440a161733":
        raise ValueError("Changed 33fa048 SDK")
    prior.check_sdk_change(mods,base,sdk["modules"],archive,released)
    for key in r.fb.ARITY:
        if (mods["Slop"]["maps"][key]!=mods["Original"]["maps"][key])!=(key==p.KEY):
            raise ValueError("Unexpected change to another filter")
    for name,mod in mods.items():
        if name in build.FULL:
            keys = tuple(r.fb.ARITY)
        elif name in p.previous.EXTRA:
            keys = tuple(p.previous.p.KEYS)
        else:
            keys = (p.KEY,)
        if tuple(mod["maps"])!=keys:
            raise ValueError("Incorrect set of exports")
        fn = mod["maps"][p.KEY]
        if name in ("Slop",*weights.EXTRA,*build.MOVED,*build.OTHERS) and fn["vectors"]!=1:
            raise ValueError("Expected packed store")
    prior.check_listings(mods,code)


def check_run(tag,data,modules,versions,files=None):
    names = TRIALS[tag]
    source = p if tag in p.TRIALS else weights if tag in weights.TRIALS else build
    keys = tuple(r.fb.ARITY) if names==build.FULL else (p.KEY,)
    prior.check_schedule(data,versions,names,keys,source.sources())
    if tuple(data["modules"])!=names:
        raise ValueError("Missing comparison")
    probe = source!=build
    for name,record in data["modules"].items():
        ref = name
        if name in ("Copy","Reset"):
            ref = "Original" if probe else "Slop"
        expected = prior.spec(modules["Slop" if ref==build.SELECTED else ref])
        if probe:
            expected["base"] = 131072 if ref in EXPANDED else 0
            expected["exports"] = {p.KEY:expected["exports"][p.KEY]}
            if files:
                info = files[name]
                if expected!={**identity(info["wasm"]),"base":info["base"],"exports":info["exports"]}:
                    raise ValueError("Changed probe")
        if expected!=record:
            raise ValueError("Timing uses the wrong program")


def validate(root=ROOT,rebuilt=False):
    meta,code = prior.read_archive(root,FILES,p.HERE/"compiled",rebuilt)
    check_build(meta,code)
    files = weights.variants() if rebuilt else None
    if rebuilt:
        check_bad_seed()
    trials = {tag:prior.read(root/(tag+".json")) for tag in TRIALS}
    versions = {}
    for tag,data in trials.items():
        check_run(tag,data,meta["modules"],versions,files)
    if len({t["affinity"][0] for t in trials.values()})!=1:
        raise ValueError("Different CPUs")
    for a,b in (p.TRIALS,weights.TRIALS,("first","second"),("matched","repeat")):
        if trials[a]["engines"]==trials[b]["engines"]:
            raise ValueError("Duplicated run")
    chrome = root/"chromium.json"
    chromium.check(prior.read(chrome),meta["modules"],versions["chromium"])
    if rebuilt and chrome.read_bytes()!=(chromium.FOLDER/chrome.name).read_bytes():
        raise ValueError("Changed Chromium measurements")
    return meta,code,trials,versions


def comparisons(trials):
    for engine,label in LABELS.items():
        full = list(prior.groups(trials,engine,p.KEY,False))
        expanded = list(prior.groups(trials,engine,p.KEY,True))
        yield [label,prior.verdict(full,["Original"]),prior.verdict(full,r.fb.PEERS),
               *[prior.verdict(expanded,peers) for peers in (PEERS,CLANG,EXPANDED)],
               *[f'{100*(m["Slop"]/m["Original"]-1):+.1f}%' for m in full]]


def machine(meta,code):
    for name,mod in meta["modules"].items():
        if name=="C++":
            continue
        fn = mod["maps"][p.KEY]
        ops = [line.split()[1] for line in code[fn["listing"]]]
        yield [name,mod["bytes"],fn["instructions"],*[ops.count(op) for op in
               ("vpmulld","vpackssdw","vpackuswb","vpshufb","vpmaddwd")]]


def measurements(trials,tag):
    rows = []
    for engine,label in LABELS.items():
        for side,row in zip(r.SIDES,windows([trials[tag]],engine,p.KEY),strict=True):
            rows.append([label,side,*[round(row[n],4) for n in TRIALS[tag]]])
    return table(["Engine","Order",*TRIALS[tag]],rows)


def render(root=ROOT,rebuilt=False):
    meta,code,trials,versions = validate(root,rebuilt)
    sizes = prior.read(root/"chromium.json")["modules"]
    parts = ["## Compiled intensity results",
             "The first two comparisons use the full runs. The next three use the expanded runs. "
             "The original group has six builds from five languages. The layout group adds C transpose and C overlap. "
             "The dot group adds C dot and C add. The final group adds the two hand-edited C modules.",
             "A lead or loss requires the same direction in both orders of both runs. In every schedule "
             "the difference from the comparison target must exceed both absolute gaps between identical "
             "programs (Slop and Copy, C and C++). The fastest peer is selected per schedule. A tie requires "
             "equality in all four schedules. Other outcomes are uncertain. This rule gives no confidence interval.",
             "The percentages give the change in time from c4d505b in the full runs, forward (F) and reverse (R). "
             "Negative values mean less time.",
             table(["Engine","vs c4d505b","Original peers","Layouts","Dots","All","1 F","1 R","2 F","2 R"],
                   comparisons(trials)),
             "## All eight filters",
             "Each cell gives the result against c4d505b followed by the comparison against the fastest "
             "original peer. Seven unchanged functions provide a check on variation.",
             table(["Filter",*LABELS.values()],prior.full_results(trials)),
             "## Optimized Node code",
             "Wasm bytes cover the full module. C transpose and C overlap export four filters. The dot "
             "programs in C export only intensity. Other modules contain eight filters. The remaining columns "
             "cover the optimized intensity function with unrolled copies and tails, excluding separate callees. "
             "C and C++ emitted identical binaries.",
             table(["Build","Wasm bytes","Code bytes","vpmulld","vpackssdw","vpackuswb","vpshufb","vpmaddwd"],
                   machine(meta,code)),
             "## Chromium code sizes",
             "The [separate Chromium run](channel_chromium.py) forced TurboFan and compiled all functions "
             "eagerly. This Chromium build printed instruction sizes without a disassembly. Neither diagnostic "
             "establishes which tier ran during each timed block.",
             table(["Program","Optimized intensity bytes"],[[k,v["bytes"]] for k,v in sizes.items()]),
             "## Intensity medians in milliseconds",
             "Each entry includes 32 copies and calls over 131,075 rows. Reset only copies. Original is "
             "c4d505b. Copy duplicates Original for probes and Slop in compiled comparisons. Every block "
             "ends with a full result and suffix check."]
    for tag,title in (("first","Full run 1"),("second","Full run 2"),("matched","Expanded run 1"),
                      ("repeat","Expanded run 2"),("probes","Operations 1"),("again","Operations 2"),
                      ("weights","Preloading 1"),("more","Preloading 2")):
        parts += ["### "+title,measurements(trials,tag)]
    rows = []
    for tag,trial in trials.items():
        host = trial["conditions"]
        rows.append([f"[{tag}](history/channel-dots/{tag}.json)",len(TRIALS[tag]),trial["affinity"][0],
                     host["samples"],", ".join(host["risks"]) or "None recorded"])
    parts += ["## Run conditions",
              ", ".join(LABELS[e]+" "+versions[e] for e in r.ENGINES)+". "
              "Observation files record monitoring gaps. No external acceptance test ran.",
              table(["Raw data","Entries per round","CPU","Samples","Flags"],rows)]
    return "\n\n".join(parts)


def published():
    parts = (SRC/"channel-dots.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Channel dot results changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))

"""Verify the packed rejection probes, optimized code and timed comparisons."""
import argparse
import gzip
from hashlib import sha256
import json
import re
from pathlib import Path

from pair_report import read,check_listings
import cursor_report as previous
import window_report as prior
import reject_runs as b
from reject_runs import c,old,r

ROOT = b.SRC/"history/rejections"
MARK = "<!-- rejection results -->\n\n"
TAGS = dict(probes=b.p,variants=b.v,retry=b.retry,first=b,second=b)
FILES = ("builds.json","code.json.gz","webkit.json.gz",*(f"{s}-{t}.json" for s in old.WIDTHS for t in TAGS))
HASHES = {s:dict(h,above=h["invalid"],intervals=584485845 if s=="i32" else 386944373)
          for s,h in previous.HASHES.items()}
REJECTED = dict(previous.REJECTED,above=old.ROWS,intervals=1076920)
FIELDS = {"f713299":["Prior"],"C groups":["C groups"],"C runs":["C runs"],
          "Previous peers":c.PEERS,"All peers":b.PEERS}
GROUPS = (("First seven",c.KEYS),("All nine",b.KEYS))


def webkit(builds):
    return previous.webkit(builds,b)


def check_build(builds,code,optimized):
    previous.check_modules(builds,code,optimized,b,previous.ROOT,{"Prior":"Slop"},c.PEERS)
    for word,meta in builds.items():
        modules = meta["modules"]
        actual,probe = modules["Slop"],modules["Byte"]
        if actual["maps"]!=probe["maps"] or actual["bytes"]!=probe["bytes"]:
            raise ValueError("Selected probe instructions changed")
        # WABT places the i32 custom section after the code section.
        if (actual["sha256"]==probe["sha256"])!=(word=="i64"):
            raise ValueError("Unexpected probe identity")
        distinct = len({m["sha256"] for m in modules.values()})
        if distinct!=len(b.PROGRAMS)-1-int(word=="i64"):
            raise ValueError("Unexpected duplicate binary")


def relocate_fill(lines):
    """Remove just the randomized page of V8's single memory.fill call."""
    matches = [i for i,line in enumerate(lines)
               if re.fullmatch(r"[0-9a-f]+ REX.W movq rax,0x[0-9a-f]{12}",line)]
    if len(matches)!=1:
        raise ValueError("Expected one V8 fill helper")
    i = matches[0]
    call = ["REX.W leaq r10,[rip+0x10]","REX.W movq [r13+0xa8],r10",
            "REX.W movq [r13+0xb0],rbp","call rax"]
    if [line.partition(" ")[2] for line in lines[i+1:i+5]]!=call:
        raise ValueError("Changed V8 fill call")
    line = lines[i].split("0x")[0]+"<fill-page>+0x"+lines[i][-3:]
    return lines[:i]+[line]+lines[i+1:]


def rebuild(here):
    builds,code = prior.rebuild(here)
    check_listings({(w,n):m for w,meta in builds.items() for n,m in meta["modules"].items()},code)
    for meta in builds.values():
        for name in ("Fill","Sixteen"):
            fn = meta["modules"][name]["maps"]["batch"]
            lines = relocate_fill(code.pop(fn["listing"]))
            fn["listing"] = sha256(("\n".join(lines)+"\n").encode()).hexdigest()
            code[fn["listing"]] = lines
    return builds,code


def check_run(word,tag,data,meta,versions):
    study = TAGS[tag]
    engines = r.ENGINES if study is b else study.ENGINES
    prior.check_samples(word,study,engines,b.PEERS,data,meta,versions,HASHES[word],REJECTED)


def validate(folder=ROOT,rebuilt=False,with_webkit=False):
    if (folder/"SHA256SUMS").read_text()!=prior.manifest(folder,FILES):
        raise ValueError("Changed rejection archive")
    builds = read(folder/"builds.json")
    code,optimized = [json.loads(gzip.decompress((folder/f).read_bytes())) for f in FILES[1:3]]
    check_build(builds,code,optimized)
    if rebuilt and rebuild(b.HERE)!=(builds,code):
        raise ValueError("Rebuild differs")
    if with_webkit and webkit(builds)!=optimized:
        raise ValueError("WebKit disassembly differs")
    runs,versions = prior.read_runs(folder,builds,TAGS,check_run)
    return runs,builds,versions,optimized


def comparisons(runs):
    return previous.comparisons(runs,b,FIELDS)


def interval_paths(second,long):
    """Model complete groups on Intervals. Every high value has bit 16 set."""
    counts = [sum(i%37<19 for i in range(start,start+4)) for start in range(37)]
    end = old.ROWS & ~3
    pos = misses = checked = spans = 0
    while pos < end:
        rejected = counts[pos%37]
        if rejected in (0,4):
            # Combining two rejected groups cannot affect the miss counter.
            if not rejected:
                misses = 0
            pos += 4
        else:
            misses += 1
            stride = (4,second,long)[misses-1]
            stop = min(end,pos+stride-pos%stride)
            checked += stop-pos
            pos = stop
            if misses==3:
                spans += 1
                misses = 0
    return checked,spans


def interval_note():
    slop,long = interval_paths(16,1024)
    grouped,other = interval_paths(4,256)
    return (f"## Why intervals differ\n\n"
            f"Across {old.ROWS & ~3:,} complete rows, a model of the two retry policies sends "
            f"{slop:,} readings through individual checks in Slop and {grouped:,} in C groups. "
            f"Slop starts {long:,} long spans. C groups starts {other:,}. The model omits the three "
            "tail readings. These counts follow from the input pattern.")


def render(folder=ROOT,rebuilt=False,with_webkit=False):
    results = validate(folder,rebuilt,with_webkit)
    rows = list(comparisons(results[0]))
    summary = list(previous.totals(rows,GROUPS,FIELDS))
    return interval_note()+"\n\n"+previous.tables(results,rows,summary,FIELDS,TAGS,ROOT.name)


def published():
    parts = (b.SRC/"rejections.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed rejection tables")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true")
    cli.add_argument("--rebuilt",action="store_true")
    cli.add_argument("--webkit",action="store_true")
    args = cli.parse_args()
    if args.archive:
        prior.archive(args.input,here=b.HERE,tags=TAGS,files=FILES,capture=webkit,collect=rebuild)
    print(render(args.input,args.rebuilt,args.webkit))

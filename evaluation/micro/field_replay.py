"""Replay the local four-field data without toolchains or process inventories."""
import argparse
import gzip
import json
import lzma
from pathlib import Path

from . import ROOT, digest, field_batches as helpers, four_fields as study
from . import prefix_batches as batch, private_replay as archive, two_fields as programs
from ..contract import require
from ..observe.report import audit

PUBLISHED = ROOT/"history/four_fields"
REPORT = "programs.json"


def export(folder,destination):
    destination.mkdir(parents=True)
    notes = {}
    report = json.loads((folder/"fields/results.json").read_bytes())
    with lzma.open(destination/archive.DATA,"xb",preset=2) as out:
        for seed,record in zip(study.SEEDS,report["observations"],strict=True):
            path = folder/"fields"/str(seed)
            raw = gzip.decompress((path/"samples.gz").read_bytes())
            meta = audit(path/"host.json")["metadata"]
            require(meta==dict(inputs=report["inputs"],seed=seed,cpu=record["cpu"],samples=digest(raw)),
                    "changed program records")
            require(len(raw)<archive.PROGRAM_LIMIT and b"\n" not in raw,"invalid program records")
            rows = json.loads(raw)
            programs.pairs(rows,study.programs(),seed)
            for _,_,_,results in rows:
                for _,item in results:
                    keys = {"output","exit","prepared_ns","wall_ns","user_us","system_us","maxrss_kib"}
                    require(set(item)==keys and all(item[k] is None or type(item[k]) is int
                            for k in keys-{"output"}),"unexpected program data")
            out.write(raw+b"\n")
        for profile in helpers.SEEDS:
            for slot,index,key in archive.records(profile):
                plan = list(helpers.schedule(profile,slot,index))
                notes[key] = helpers.trial(folder/key,folder/"fields",profile,slot,index,None)
                raw = (folder/key/"samples").read_bytes()
                packed = archive.pack_times(raw,plan)
                require(archive.unpack_times(packed,plan)==raw,"lossy sample export")
                out.write(packed)
    manifest = dict(sha256=digest((destination/archive.DATA).read_bytes()),helpers=notes)
    (destination/archive.MANIFEST).write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
    (destination/REPORT).write_bytes((folder/"fields/results.json").read_bytes())


def program_replay(source,report):
    cases = study.programs()
    require(report["inputs"]["cases"]=={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()},
            "changed program fixture")
    runs = []
    for seed,notes in zip(study.SEEDS,report["observations"],strict=True):
        raw = source.readline(archive.PROGRAM_LIMIT)
        require(raw.endswith(b"\n") and notes["seed"]==seed and digest(raw[:-1])==notes["samples"],
                "changed timing sample")
        runs.append(programs.estimate(programs.pairs(json.loads(raw),cases,seed),seed))
    cells = {k:[r[k] for r in runs] for k in runs[0]}
    require(cells==report["measurements"] and
            {k:programs.verdict(v) for k,v in cells.items()}==report["verdicts"],"changed verdicts")


def replay(folder,write):
    manifest = json.loads((folder/archive.MANIFEST).read_bytes())
    path = folder/archive.DATA
    require(digest(path.read_bytes())==manifest["sha256"],"changed archive")
    with lzma.open(path,"rb") as source:
        program_replay(source,json.loads((folder/REPORT).read_bytes()))
        print("program checks, intervals and verdicts matched",flush=True)
        for profile in helpers.SEEDS:
            results = {}
            for slot,index,key in archive.records(profile):
                plan = list(helpers.schedule(profile,slot,index))
                data = source.read(archive.ROW.size*len(plan))
                raw = archive.unpack_times(data,plan)
                require(digest(raw)==manifest["helpers"][key]["samples"],"changed helper records")
                for family,cells in batch.pairs(raw,plan,slot).items():
                    estimates = batch.copy_intervals.estimates(cells,list(cells))["cells"]
                    results.setdefault(family,{}).setdefault(slot,[None,None])[index-1] = estimates
            table = batch.table(results,details=True)
            path = folder/f"{profile}.csv"
            if write:
                path.write_bytes(table)
            else:
                require(path.read_bytes()==table,"changed "+profile+" intervals")
            print(profile,"checked both placements and controls",flush=True)
        require(source.read(1)==b"","trailing timing data")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",nargs=2,type=Path,metavar=("CAPTURES","NEW_DESTINATION"))
    args = cli.parse_args()
    if args.export:
        export(*args.export)
        replay(args.export[1],True)
    else:
        replay(PUBLISHED,False)


if __name__=="__main__":
    main()

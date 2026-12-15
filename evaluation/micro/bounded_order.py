"""Repeat the same helper packets with shuffled and adjacent lengths."""
import argparse
import json
import lzma
import os
from pathlib import Path
import subprocess

from . import bounded_helpers as helpers, bounded_search as study, digest
from . import prefix_batches as batch, private_replay as archive, scan_checks, scan_dispatch
from ..contract import require
from ..observe import Capture
from ..observe.report import audit


def plans(n,slot,i):
    shuffled = helpers.schedule(n,slot,i)
    # Keep block membership, addresses and target order identical. Within
    # each block group widths in the order they originally appeared.
    ranks = {}
    for block,_,row in shuffled:
        ranks.setdefault((block,row[2]),len(ranks))
    grouped = sorted(shuffled,key=lambda item:ranks[item[0],item[2][2]])
    return {"shuffle":shuffled,"group":grouped}


def capture(work,folder,cpu):
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"CPU unavailable")
    pins = json.loads((folder/"helpers.json").read_bytes())["helpers"]
    for n,slot,i,key in helpers.runs():
        root = work/key
        probe = root/"probe"
        require(digest(probe.read_bytes())==pins[key]["binary"] and
                digest(Path("/usr/lib/libc.so.6").read_bytes())==pins[key]["libc"],"probe drift")
        packets = {k:scan_dispatch.packet(plan) for k,plan in plans(n,slot,i).items()}
        order = list(packets) if i==1 else list(reversed(packets))
        path = root/"order"
        path.mkdir()
        try:
            with Capture(path/"host.json",exclude=[cpu]) as observer:
                os.sched_setaffinity(0,{cpu})
                for variant in order:
                    with observer.trial("search",variant,0):
                        raw = subprocess.check_output([probe],input=packets[variant],timeout=90)
                    (path/variant).write_bytes(raw)
                observer.metadata.update(**receipt(path,packets,pins[key],cpu,order))
        finally:
            os.sched_setaffinity(0,saved)


def receipt(path,packets,pins,cpu,order):
    require(digest(packets["shuffle"])==pins["plan"],"changed schedule")
    return dict(binary=pins["binary"],libc=pins["libc"],cpu=cpu,order=order,
                runner=digest(Path(__file__).read_bytes()),
                plans={k:digest(v) for k,v in packets.items()},
                samples={k:digest((path/k).read_bytes()) for k in packets})


def export(work,folder):
    pins = json.loads((folder/"helpers.json").read_bytes())["helpers"]
    receipts = {}
    with lzma.open(folder/"order.xz","xb",preset=2) as stream:
        for n,slot,i,key in helpers.runs():
            path = work/key/"order"
            schedule = plans(n,slot,i)
            packets = {k:scan_dispatch.packet(v) for k,v in schedule.items()}
            host = audit(path/"host.json")
            meta = host["metadata"]
            order = list(packets) if i==1 else list(reversed(packets))
            require(meta==receipt(path,packets,pins[key],meta["cpu"],order),"different inputs")
            require(host["window"]["completed"] and host["observer"]["target_cpus"]==[meta["cpu"]]
                    and len(host["trials"])==2 and all(t["completed"] for t in host["trials"]),
                    "incomplete observation")
            receipts[key] = dict(**meta,host=scan_checks.conditions(path/"host.json"))
            for variant,plan in schedule.items():
                raw = (path/variant).read_bytes()
                batch.pairs(raw,plan,slot)
                stream.write(archive.pack_times(raw,plan))
    manifest = dict(sha256=digest((folder/"order.xz").read_bytes()),helpers=receipts)
    (folder/"order.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")


def replay(folder,write=False):
    data = json.loads((folder/"order.json").read_bytes())
    require(digest((folder/"order.xz").read_bytes())==data["sha256"],"modified archive")
    results = {"shuffle":{},"group":{}}
    with lzma.open(folder/"order.xz","rb") as stream:
        for n,slot,i,key in helpers.runs():
            meta = data["helpers"][key]
            for name,plan in plans(n,slot,i).items():
                raw = archive.unpack_times(stream.read(len(plan)*archive.ROW.size),plan)
                require(digest(scan_dispatch.packet(plan))==meta["plans"][name] and
                        digest(raw)==meta["samples"][name],"changed measurement")
                for group,cells in batch.pairs(raw,plan,slot).items():
                    estimates = batch.copy_intervals.estimates(cells,list(cells))["cells"]
                    results[name].setdefault(group,{}).setdefault(slot,[None,None])[i-1] = estimates
            print(key,"replayed",flush=True)
        require(stream.read(1)==b"","extra samples")
    for name,rows in results.items():
        table = batch.table(rows,details=True)
        path = folder/(name+".csv")
        if write:
            path.write_bytes(table)
        require(path.read_bytes()==table,"different verdicts")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--collect",type=int,metavar="CPU")
    group.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=study.PUBLISHED)
    args = cli.parse_args()
    if args.export or args.collect is not None:
        require(args.work,"specify the original capture folder")
    if args.collect is not None:
        capture(args.work.resolve(),args.archive,args.collect)
    else:
        if args.export:
            export(args.work.resolve(),args.archive)
        replay(args.archive,args.export)

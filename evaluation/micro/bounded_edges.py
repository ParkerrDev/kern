"""Check early matches around each bounded search cutoff in the original binaries."""
import argparse
from itertools import product
import json
import lzma
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace

from . import bounded_search as base, canonical, digest, images, mask_replay
from . import scan_checks, scan_records, single_search, two_fields
from ..contract import require


def cases(count):
    end = base.LIMITS[count]
    return {f"{n}-{p}":(n,p) for n,p in product((end,end+1,131072),(128,2048))}


def programs(count):
    return {(mode,key):scan_records.payload(n,[p]*count,offset=37,key=255)
            for mode in images.MODES for key,(n,p) in cases(count).items()}


def metadata(archive,count):
    inputs = programs(count)
    old = (archive/"programs.json").read_bytes()
    pins = json.loads(old)["reports"][str(count)]["inputs"]
    require(pins["study"]==digest(Path(base.__file__).read_bytes()),"parent study drift")
    for m in (base.generate,images,base.measure,two_fields,single_search,scan_records):
        require(pins["modules"][m.__name__]==digest(Path(m.__file__).read_bytes()),"module drift")
    return dict(study=digest(Path(__file__).read_bytes()),parent=digest(old),
                programs=pins["programs"],libc=pins["libc"],
                cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in inputs.items()})


def trace(work,archive,count):
    pair = json.loads((archive/"trace.json").read_bytes())[f"{count}/process"]
    emulator = shutil.which("qemu-x86_64-static") or shutil.which("qemu-x86_64")
    require(emulator,"missing x86 emulator")
    records = {"emulator":digest(Path(emulator).read_bytes()),"cases":{}}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for (mode,key),(request,answer) in programs(count).items():
            if mode!="process":
                continue
            row = {}
            for name in ("Kern","Prior"):
                path = work/mode/name/"program"
                image = path.read_bytes()
                info = pair[name]
                require(digest(image)==info["elf"],"unexpected process image")
                pcs = scan_checks.executed(emulator,path,request,answer,Path(tmp)/"trace")
                start = info["offset"]
                hits = sorted((pc-start,n) for pc,n in pcs.items() if start<=pc<start+info["size"])
                require(pcs[start]==count,"wrong number of calls")
                probes = sum(n for pc,n in hits if image.startswith(b"\x0f\xa2",start+pc))
                row[name] = dict(visits=digest(canonical(hits)),instructions=sum(n for _,n in hits),
                                 calls=pcs[start],cpuid=probes)
            width,_ = cases(count)[key]
            require((row["Kern"]==row["Prior"])==(width>base.LIMITS[count]),"unexpected helper path")
            records["cases"][key] = row
    return records


def run(work,archive,cpu):
    for count in base.LIMITS:
        path = work/"edges"/str(count)
        if cpu is not None:
            path.mkdir(parents=True)
            for mode in images.MODES:
                (path/mode).symlink_to(work/str(count)/mode,target_is_directory=True)
        meta = metadata(archive,count)
        require(digest(Path("/usr/lib/libc.so.6").read_bytes())==meta["libc"],"libc drift")
        for mode,name in product(images.MODES,two_fields.NAMES):
            expected = meta["programs"][mode+"/"+name]["image"]
            require(digest((path/mode/name/"program").read_bytes())==expected,"changed program")
        meta["trace"] = trace(path,archive,count)
        single_search.run(path,programs(count),base.seeds(count),meta,cpu)


def replay(archive):
    folder = archive/"edges"
    data = json.loads((folder/"programs.json").read_bytes())
    require(digest((folder/"samples.xz").read_bytes())==data["sha256"],"changed samples")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for count in base.LIMITS:
            report = data["reports"][str(count)]
            inputs = report["inputs"]
            require(inputs==dict(metadata(archive,count),trace=inputs["trace"]),"changed inputs")
            study = SimpleNamespace(programs=lambda n=count:programs(n),SEEDS=base.seeds(count))
            mask_replay.program_replay(stream,report,study)
            print(count,"field boundary cases replayed")
        require(stream.read(1)==b"","trailing data")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--collect",type=int,metavar="CPU")
    group.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--archive",type=Path,default=base.PUBLISHED)
    args = cli.parse_args()
    if args.export or args.collect is not None:
        require(args.work,"specify the original work folder")
        run(args.work.resolve(),args.archive,args.collect)
        if args.export:
            base.export(args.work/"edges",args.archive/"edges")
    if args.collect is None:
        replay(args.archive)

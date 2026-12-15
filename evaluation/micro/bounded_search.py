"""Fixed-field byte search with paired program timings and offline replay."""
import argparse
import gzip
from itertools import product
import json
import lzma
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

from . import ROOT, digest, generate, images, mask_replay, measure, private_replay
from . import scan_checks, scan_records as records, single_search, two_fields
from ..contract import require

PUBLISHED = ROOT/"history/bounded_search"
LIMITS = {2:65536, 3:43690, 4:32768}


def cases(count):
    limit = LIMITS[count]
    return {
        "below": (8191,[8191]*count),
        "early": (8192,[128]*count),
        "next": (8192,[2048]*count),
        "absent": (8192,[8192]*count),
        "stagger": (12347,[13,7501,12347,2411][:count]),
        "middle": (23071,[10741]*count),
        "late": (limit-1,[limit-2]*count),
        "edge": (limit,[limit]*count),
        "above": (limit+1,[limit+1]*count),
        "large": (131072,[131072]*count),
    }


def programs(count):
    return {(m,k):records.payload(n,hits,offset=37,key=255)
            for m in images.MODES for k,(n,hits) in cases(count).items()}


def source(name,mode,count):
    # Specialize all programs to the same field count. Drop the comparison
    # operation in every language so the dispatch bound counts only searches.
    require(count in LIMITS,"unsupported field count")
    text = records.source(name,mode)
    if name in ("Kern","Prior"):
        text = images.insert(text,"return signed(cmpbytes(left,start,right,start,n));","return 4;")
        begin = text.index("      let count=left[start];")
        end = text.index("      return 0;\n    }",begin)
        body = [f"      if left[start]!={count} || (n-1)%{count}!=0 {{ return 4; }}",
                f"      let width=(n-1)/{count};","      var pos=start+1;"]
        for i in range(count):
            body.extend([f"      let hit{i}=findbyte(left,pos,width,needle);",
                         f"      store64(reply,used,u64(hit{i}-pos));","      used=used+8;"])
            if i+1<count:
                body.append("      pos=pos+width;")
        return text[:begin]+"\n".join(body)+"\n"+text[end:]
    if name=="Rust":
        text = images.insert(text,"""            let order = active.cmp(right.get(req.region.clone()).ok_or(RANGE)?);
            out.extend_from_slice(&(order as i64).to_le_bytes());""","            return Err(SHAPE);")
        return images.insert(text,"let size = usize::from(count);",f"""if count != {count} {{
                return Err(SHAPE);
            }}
            let size = usize::from(count);""")
    text = images.insert(text,"""        int order = memcmp(s, right + offset, n);
        emit((uint64_t)((order > 0) - (order < 0)), 8);""","        return SHAPE;")
    return images.insert(text,"!n || !s[0] || (n-1)%s[0]",f"!n || s[0]!={count} || (n-1)%s[0]")


def build(folder,mode,name,prior,count):
    folder.mkdir(parents=True)
    output = folder/"program"
    src = folder/images.SOURCES["Kern" if name=="Prior" else name].name
    src.write_text(source(name,mode,count))
    if name=="Rust":
        for path in images.rust_files():
            (folder/path).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(images.RUST/path,folder/path)
        (folder/"src/bin").mkdir(parents=True)
        shutil.copyfile(src,folder/"src/bin/micro.rs")
        subprocess.run(["cargo",*images.CARGO],cwd=folder,check=True,timeout=120)
        shutil.copyfile(folder/"target/release/micro",output)
        output.chmod(0o700)
    elif name in ("GCC","Clang"):
        subprocess.run([name.lower(),*images.C,src,"-o",output],check=True,timeout=60)
    else:
        compiler = (prior if name=="Prior" else images.PROJECT)/"slop-cross"
        subprocess.run([compiler,"build",src,*images.KERN,"-o",output],check=True,timeout=30)
        subprocess.run([compiler,"audit",output],capture_output=True,check=True,timeout=30)


def check(output,prepared,count):
    limit = LIMITS[count]
    for width,key in product((0,1,127,256,8192,limit-1,limit,limit+1),(0,255)):
        hits = [width,0,width//2,max(0,width-1)][:count]
        measure.trial(output,*records.payload(width,hits,63,key),prepared)
    for raw in (b"",b"\0",bytes([count+1]),bytes([count,1])):
        measure.trial(output,generate.vector("bad count","byte_scan",raw),b"\4",prepared)
    measure.trial(output,generate.vector("bad slice","byte_scan",b"x",n=2),b"\1",False)


def inputs(folder,prior,count,compile_all):
    rows = programs(count)
    meta = dict(programs={},tools=images.tool_info(),
                compiler=digest((images.PROJECT/"slop-cross").read_bytes()),
                prior=digest((prior/"slop-cross").read_bytes()),
                libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                modules={m.__name__:digest(Path(m.__file__).read_bytes())
                         for m in (generate,images,measure,two_fields,single_search,records)},
                study=digest(Path(__file__).read_bytes()),
                cases={k:[digest(v.packet),digest(a)] for (_,k),(v,a) in rows.items()})
    for mode,name in product(images.MODES,two_fields.NAMES):
        path = folder/mode/name
        if compile_all:
            build(path,mode,name,prior,count)
        src = path/images.SOURCES["Kern" if name=="Prior" else name].name
        require(src.read_text()==source(name,mode,count),"source drift")
        if name=="Rust":
            require(src.read_bytes()==(path/"src/bin/micro.rs").read_bytes(),"Rust source drift")
        check(path/"program",mode=="prepared",count)
        binary = (path/"program").read_bytes()
        meta["programs"][f"{mode}/{name}"] = dict(image=digest(binary),bytes=len(binary),
                                                 source=digest(src.read_bytes()))
    return meta


def seeds(count):
    return (39517019+count,76237067+count)


def run(work,prior,cpu):
    for count in LIMITS:
        folder = work/str(count)
        meta = inputs(folder,prior,count,cpu is not None)
        single_search.run(folder,programs(count),seeds(count),meta,cpu)


def export(work,folder):
    folder.mkdir(parents=True)
    reports = {}
    with lzma.open(folder/"samples.xz","xb",preset=2) as stream:
        for count in LIMITS:
            root = work/str(count)
            report = json.loads((root/"results.json").read_bytes())
            report["host"] = {}
            for seed in seeds(count):
                report["host"][str(seed)] = scan_checks.conditions(root/str(seed)/"host.json")
                raw = gzip.decompress((root/str(seed)/"samples.gz").read_bytes())
                require(len(raw)<private_replay.PROGRAM_LIMIT and b"\n" not in raw,"program archive")
                fields = {"output","exit","prepared_ns","wall_ns","user_us","system_us","maxrss_kib"}
                for _,_,_,group in json.loads(raw):
                    for _,item in group:
                        require(set(item)==fields and all(item[k] is None or type(item[k]) is int
                                for k in fields-{"output"}),"unexpected program data")
                stream.write(raw+b"\n")
            reports[str(count)] = report
    manifest = dict(sha256=digest((folder/"samples.xz").read_bytes()),reports=reports)
    (folder/"programs.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")


def replay(folder):
    data = json.loads((folder/"programs.json").read_bytes())
    require(digest((folder/"samples.xz").read_bytes())==data["sha256"],"changed samples")
    with lzma.open(folder/"samples.xz","rb") as stream:
        for count in LIMITS:
            report = data["reports"][str(count)]
            require(report["inputs"]["study"]==digest(Path(__file__).read_bytes()),"study drift")
            study = SimpleNamespace(programs=lambda n=count:programs(n),SEEDS=seeds(count))
            mask_replay.program_replay(stream,report,study)
            print(count,"field programs replayed")
        require(stream.read(1)==b"","extra records")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--collect",type=int,metavar="CPU")
    action.add_argument("--export",action="store_true")
    cli.add_argument("--work",type=Path)
    cli.add_argument("--prior",type=Path)
    cli.add_argument("--archive",type=Path,default=PUBLISHED)
    args = cli.parse_args()
    if args.collect is not None or args.export:
        require(args.work and args.prior,"specify prior checkout and work folder")
        run(args.work.resolve(),args.prior.resolve(),args.collect)
        if args.export:
            export(args.work,args.archive)
    if args.collect is None:
        replay(args.archive)

"""Check and time a sequence of byte comparisons over moving windows."""
import argparse
from itertools import product
import os
from pathlib import Path
import random
import shutil
import subprocess

from . import digest, images, measure, single_search, two_fields
from .generate import vector
from ..contract import require

SEEDS = (11711291, 74071609)
# Window width, stride, first difference within each stride, number of windows.
# Negative positions mean no difference. The input overlaps for width > stride.
CASES = ((255,256,159,1024), (256,256,159,1024), (513,512,207,512),
         (4096,512,207,512), (8192,512,207,512), (65536,512,207,512),
         (131071,512,207,512), (131072,512,207,512), (131073,512,207,512),
         (131072,256,57,1024), (131072,256,104,1024), (131072,256,128,1024),
         (131072,1024,893,256), (262144,512,335,512),
         (131072,512,-1,32), (262144,512,-1,32))


def source(name, mode):
    key = "Kern" if name=="Prior" else name
    text = images.source_text(images.SOURCES[key],mode)
    if key=="Kern":
        return images.insert(text,"if comparing { return signed(cmpbytes(left,start,right,start,n)); }",
            """if comparing {
      if a!=b || n==0 { return 1; }
      let stride=(needle+1)*16;
      let limit=a-n;
      var pos=start;
      var count=0;
      while pos<=limit {
        reply[count]=cmpbytes(left,pos,right,pos,n)+1;
        pos=pos+stride;
        count=count+1;
      }
      used=count;
      return 0;
    }""")
    if key=="Rust":
        return images.insert(text,
            """let order = active.cmp(right.get(req.region.clone()).ok_or(RANGE)?);
            out.extend_from_slice(&(order as i64).to_le_bytes());""",
            """if left.len() != right.len() || active.is_empty() {
                return Err(RANGE);
            }
            let stride = usize::from(req.needle).checked_add(1)
                .and_then(|n| n.checked_mul(16)).ok_or(RANGE)?;
            let x = left.get(req.region.start..).ok_or(RANGE)?;
            let y = right.get(req.region.start..).ok_or(RANGE)?;
            let pairs = x.windows(active.len()).zip(y.windows(active.len()));
            for (a, b) in pairs.step_by(stride) {
                out.push(match a.cmp(b) {
                    std::cmp::Ordering::Less => 0,
                    std::cmp::Ordering::Equal => 1,
                    std::cmp::Ordering::Greater => 2,
                });
            }""")
    return images.insert(text,
        """int order = memcmp(s, right + offset, n);
        emit((uint64_t)((order > 0) - (order < 0)), 8);""",
        """if (a != b || n == 0) return RANGE;
        size_t stride = (needle+1)*16;
        for (size_t pos = offset; pos <= a-n; pos += stride) {
            int order = memcmp(left+pos, right+pos, n);
            reply[used++] = (byte)(1+(order > 0)-(order < 0));
        }""")


def payload(n,stride,first,count,start=13):
    require(stride%16==0 and 16<=stride<=4096 and -1<=first<min(stride,n) and count>0,"bad windows")
    length = start+n+(count-1)*stride
    require(length<=1048576,"packet too large")
    rng = random.Random(33111+length)
    a = bytearray(rng.randbytes(length))
    b = a.copy()
    if first>=0:
        for k in range(count):
            p = start+k*stride+first
            a[p],b[p] = (0,255) if rng.randrange(2) else (255,0)
            if first+1<min(stride,n):
                a[p+1],b[p+1] = b[p],a[p]
    result = bytearray([0])
    for p in range(start,length-n+1,stride):
        x,y = a[p:p+n],b[p:p+n]
        result.append(1+(x>y)-(x<y))
    label = f"{n}-{stride}-{first}-{count}"
    v = vector(label,"byte_compare",bytes(a),bytes(b),offset=start,n=n,needle=stride//16-1)
    return v,bytes(result)


def programs():
    return {("prepared",v.label):(v,reply) for v,reply in (payload(*case) for case in CASES)}


def build(folder,mode,name,prior):
    folder.mkdir(parents=True)
    output = folder/"program"
    src = folder/images.SOURCES["Kern" if name=="Prior" else name].name
    src.write_text(source(name,mode))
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
        compiler = prior if name=="Prior" else images.PROJECT/"slop-cross"
        subprocess.run([compiler,"build",src,*images.KERN,"-o",output],check=True,timeout=30)
        subprocess.run([compiler,"audit",output],capture_output=True,check=True,timeout=30)
    for n,stride,first,count in ((1,16,0,5),(127,128,19,11),(193,4096,155,2),(301,16,-1,4)):
        measure.trial(output,*payload(n,stride,first,count,0),mode=="prepared")
    for a,b,n in ((b"1",b"12",1),(b"12",b"1",1),(b"",b"",0)):
        measure.trial(output,vector("invalid","byte_compare",a,b,n=n),b"\1",mode=="prepared")


def run(folder,prior,cpu):
    inputs = programs()
    meta = {"programs":{},"prior":digest(prior.read_bytes()),"tools":images.tool_info(),
            "libc":digest(Path("/usr/lib/libc.so.6").read_bytes()),
            "modules":{m.__name__:digest(Path(m.__file__).read_bytes())
                       for m in (images,measure,two_fields,single_search)},
            "study":digest(Path(__file__).read_bytes()),
            "cases":{k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()}}
    for mode,name in product(("prepared",),two_fields.NAMES):
        path = folder/mode/name
        if cpu is not None:
            build(path,mode,name,prior)
        src = path/images.SOURCES["Kern" if name=="Prior" else name].name
        require(src.read_text()==source(name,mode),"source drift")
        if name=="Rust":
            require(src.read_bytes()==(path/"src/bin/micro.rs").read_bytes(),"Rust source drift")
        meta["programs"][f"{mode}/{name}"] = dict(image=digest((path/"program").read_bytes()),
                                                  source=digest(src.read_bytes()))
    single_search.run(folder,inputs,SEEDS,meta,cpu)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    cli.add_argument("--collect",type=int,metavar="CPU")
    args = cli.parse_args()
    if args.collect is not None:
        require(args.collect in os.sched_getaffinity(0),"timing CPU unavailable")
    run(args.folder.resolve(),args.prior.resolve(),args.collect)


if __name__=="__main__":
    main()

"""Three field comparisons and one search with a fresh feature decision."""
import argparse
from itertools import product
import os
from pathlib import Path
import shutil
from struct import pack
import subprocess

from . import digest, images, measure, single_search, two_fields
from .generate import NEEDLE, stream, vector
from ..contract import require

SEEDS = (17194763, 9837517)
CASES = ((255,255), (256,127), (256,128), (509,221), (1025,1025), (2381,1971),
         (4096,128), (4096,4096), (6987,491), (8191,8191), (8192,128), (8192,8192),
         (9773,526), (18201,18201), (65537,211), (131073,131073))


def source(name, mode):
    key = "Kern" if name=="Prior" else name
    text = images.source_text(images.SOURCES[key],mode)
    if key=="Kern":
        return images.insert(text,
            """if comparing { return signed(cmpbytes(left,start,right,start,n)); }
    if is(operation,op,"byte_scan") { return word(u64(findbyte(left,start,n,needle)-start)); }""",
            """if comparing {
      let width=n/4;
      let second=start+width;
      let third=second+width;
      let fourth=third+width;
      let first=cmpbytes(left,start,right,start,width);
      let middle=cmpbytes(left,second,right,second,width);
      let hit=findbyte(left,third,width,needle)-third;
      let last=cmpbytes(left,fourth,right,fourth,n-width*3);
      return signed((first*9+middle*3+last)*(width+1)+hit);
    }""")
    if key=="Rust":
        text = images.insert(text,text[text.index('        "byte_scan" =>'):text.index('        "byte_copy" =>')],"")
        return images.insert(text,
            """let order = active.cmp(right.get(req.region.clone()).ok_or(RANGE)?);
            out.extend_from_slice(&(order as i64).to_le_bytes());""",
            """let other = right.get(req.region.clone()).ok_or(RANGE)?;
            let width = active.len() / 4;
            let (a, rest) = active.split_at_checked(width).ok_or(RANGE)?;
            let (b, rest) = rest.split_at_checked(width).ok_or(RANGE)?;
            let (field, d) = rest.split_at_checked(width).ok_or(RANGE)?;
            let (x, rest) = other.split_at_checked(width).ok_or(RANGE)?;
            let (y, rest) = rest.split_at_checked(width).ok_or(RANGE)?;
            let (_, z) = rest.split_at_checked(width).ok_or(RANGE)?;
            let first = a.cmp(x) as i64;
            let middle = b.cmp(y) as i64;
            let hit = field.iter().position(|v| *v == req.needle).map_or(width, |p| p);
            let last = d.cmp(z) as i64;
            let stride = i64::try_from(width).map_err(|_| RANGE)?.checked_add(1).ok_or(RANGE)?;
            let order = first.checked_mul(3).and_then(|v| v.checked_add(middle))
                .and_then(|v| v.checked_mul(3)).and_then(|v| v.checked_add(last))
                .and_then(|v| v.checked_mul(stride))
                .and_then(|v| v.checked_add(i64::try_from(hit).ok()?)).ok_or(RANGE)?;
            out.extend_from_slice(&order.to_le_bytes());""")
    return images.insert(text,
        """int order = memcmp(s, right + offset, n);
        emit((uint64_t)((order > 0) - (order < 0)), 8);
    } else if (!strcmp(name, "byte_scan")) {
        const byte *found = memchr(s, needle, n);
        emit(found ? (size_t)(found-s) : n, 8);""",
        """const byte *t = right + offset;
        size_t w = n/4;
        int a = memcmp(s, t, w);
        int b = memcmp(s+w, t+w, w);
        const byte *found = memchr(s+2*w, needle, w);
        int d = memcmp(s+3*w, t+3*w, n-3*w);
        int64_t order = 9*((a>0)-(a<0)) + 3*((b>0)-(b<0)) + (d>0)-(d<0);
        emit((uint64_t)order*(w+1) + (found ? (size_t)(found-(s+2*w)) : w), 8);""")


def payload(width,first,orders=(1,-1,1),tail=0,offset=13):
    require(0<=first<=width and 0<=tail<4,"invalid field width")
    n = width*4+tail
    raw = stream(51841,"fields",n+offset+1).replace(bytes([NEEDLE]),b"\0")
    a,b = bytearray(raw),bytearray(raw)
    i,j,k,end = [offset+width*m for m in (1,2,3,4)]
    if first<width:
        for start,sign in zip((offset,i,k),orders,strict=True):
            if sign:
                a[start+first],b[start+first] = (255,0) if sign>0 else (0,255)
        a[j+first] = NEEDLE
    a[end] = NEEDLE
    def compare(lo,hi):
        x,y = a[lo:hi],b[lo:hi]
        return (x>y)-(x<y)
    hit = a[j:k].find(bytes([NEEDLE]))
    order = 9*compare(offset,i)+3*compare(i,j)+compare(k,end+tail)
    result = order*(width+1)+(width if hit<0 else hit)
    request = vector(f"{width}-{first}","byte_compare",bytes(a),bytes(b),offset=offset,n=n)
    return request,b"\0"+pack("<q",result)


def programs():
    return {(mode,v.label):(v,reply) for mode in images.MODES
            for v,reply in (payload(w,p) for w,p in CASES)}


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
    for index,signs in enumerate(product((-1,0,1),repeat=3)):
        measure.trial(output,*payload(257,129,signs,index%4,index),mode=="prepared")
    for size in (0,1,63,8191):
        measure.trial(output,*payload(size,size),mode=="prepared")
    for a,b in ((b"1",b"12"),(b"12",b"1")):
        measure.trial(output,vector("bad slice","byte_compare",a,b,n=2),b"\1",False)


def run(folder,prior,cpu):
    inputs = programs()
    meta = {"programs":{},"prior":digest(prior.read_bytes()),"tools":images.tool_info(),
            "libc":digest(Path("/usr/lib/libc.so.6").read_bytes()),
            "modules":{m.__name__:digest(Path(m.__file__).read_bytes())
                       for m in (images,measure,two_fields,single_search)},
            "study":digest(Path(__file__).read_bytes()),
            "cases":{k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in inputs.items()}}
    for mode,name in product(images.MODES,two_fields.NAMES):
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

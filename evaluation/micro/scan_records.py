"""Measure the first match in each of a variable number of fixed-width records."""
from itertools import product
from pathlib import Path
import shutil
from struct import pack
import subprocess

from . import digest, generate, images, measure, single_search, two_fields
from ..contract import require

SEEDS = (61730351, 19933789)
# Record count, field width, first match in each field. Width means a miss.
CASES = ((1,4096,128),(2,4096,128),(3,4096,128),(4,4096,128),(5,4096,128),
         (8,4096,128),(16,4096,128),(4,255,255),(4,256,128),(4,521,127),
         (4,4096,4096),(4,8191,8191),(4,8192,128),(4,8192,8192),
         (4,32769,1593),(5,8191,8191))


def source(name,mode):
    key = "Kern" if name=="Prior" else name
    text = images.source_text(images.SOURCES[key],mode)
    if key=="Kern":
        return images.insert(text,"{ return word(u64(findbyte(left,start,n,needle)-start)); }",
            """{
      if n==0 { return 4; }
      let count=left[start];
      if count==0 || (n-1)%count!=0 { return 4; }
      let width=(n-1)/count;
      var pos=start+1;
      var i=0;
      while i<count {
        let hit=findbyte(left,pos,width,needle);
        store64(reply,used,u64(hit-pos));
        used=used+8;
        pos=pos+width;
        i=i+1;
      }
      return 0;
    }""")
    if key=="Rust":
        start = text.index("            let pos = active")
        end = text.index('        "byte_copy" =>',start)
        return images.insert(text,text[start:end],"""            let (&count, mut records) = active.split_first().ok_or(SHAPE)?;
            let size = usize::from(count);
            if records.len().checked_rem(size) != Some(0) {
                return Err(SHAPE);
            }
            let width = records.len().checked_div(size).ok_or(SHAPE)?;
            for _ in 0..count {
                let (field, rest) = records.split_at_checked(width).ok_or(SHAPE)?;
                let pos = field.iter().position(|v| *v == req.needle).unwrap_or(width);
                out.extend_from_slice(&pos.to_le_bytes());
                records = rest;
            }
        }
""")
    return images.insert(text,"""const byte *found = memchr(s, needle, n);
        emit(found ? (size_t)(found-s) : n, 8);""",
        """if (!n || !s[0] || (n-1)%s[0]) return SHAPE;
        size_t count = s[0], width = (n-1)/count;
        const byte *field = s+1;
        for (size_t i=0; i<count; i++, field+=width) {
            const byte *hit = memchr(field, needle, width);
            emit(hit ? (size_t)(hit-field) : width, 8);
        }""")


def payload(width,hits,offset=13,key=165):
    require(0<len(hits)<256 and all(0<=p<=width for p in hits),"invalid fields")
    body = bytearray(generate.stream(3923,"records",width*len(hits)))
    body = body.replace(bytes([key]),bytes([key^1]))
    for i,p in enumerate(hits):
        if p<width:
            body[i*width+p] = body[(i+1)*width-1] = key
    data = bytes([key])*offset+bytes([len(hits)])+body+bytes([key])
    request = generate.vector("records","byte_scan",data,needle=key,offset=offset,n=len(body)+1)
    return request,b"\0"+b"".join(pack("<Q",p) for p in hits)


def programs():
    return {(m,f"{count}-{width}-{hit}"):payload(width,[hit]*count)
            for m,(count,width,hit) in product(images.MODES,CASES)}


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
        compiler = (prior if name=="Prior" else images.PROJECT)/"slop-cross"
        subprocess.run([compiler,"build",src,*images.KERN,"-o",output],check=True,timeout=30)
        subprocess.run([compiler,"audit",output],capture_output=True,check=True,timeout=30)
    for width,key in product((0,1,127,256,8191,8192),(0,255)):
        hits = (width,0,width//2,max(0,width-1),min(width,128))
        measure.trial(output,*payload(width,hits,63,key),mode=="prepared")
    measure.trial(output,*payload(257,range(255),0),mode=="prepared")
    for raw in (b"",b"\0",b"\x02a"):
        measure.trial(output,generate.vector("bad shape","byte_scan",raw),b"\4",mode=="prepared")
    measure.trial(output,generate.vector("bad slice","byte_scan",b"x",n=2),b"\1",False)


def inputs(folder,prior,compile_all):
    rows = programs()
    meta = {"programs":{},"tools":images.tool_info(),
            "compiler":digest((images.PROJECT/"slop-cross").read_bytes()),
            "prior":digest((prior/"slop-cross").read_bytes()),
            "libc":digest(Path("/usr/lib/libc.so.6").read_bytes()),
            "modules":{m.__name__:digest(Path(m.__file__).read_bytes())
                       for m in (generate,images,measure,two_fields,single_search)},
            "study":digest(Path(__file__).read_bytes()),
            "cases":{k:[digest(v.packet),digest(reply)] for (_,k),(v,reply) in rows.items()}}
    for mode,name in product(images.MODES,two_fields.NAMES):
        path = folder/mode/name
        if compile_all:
            build(path,mode,name,prior)
        src = path/images.SOURCES["Kern" if name=="Prior" else name].name
        require(src.read_text()==source(name,mode),"source drift")
        if name=="Rust":
            require(src.read_bytes()==(path/"src/bin/micro.rs").read_bytes(),"Rust source drift")
        binary = (path/"program").read_bytes()
        meta["programs"][f"{mode}/{name}"] = dict(image=digest(binary),bytes=len(binary),
                                                 source=digest(src.read_bytes()))
    return meta

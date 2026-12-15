"""Build the original and padded window implementations for all four toolchains."""
import shutil
import subprocess

from . import digest, images, split_hints, window_comparisons as windows
from ..contract import require

NAMES = ("Slop","GCC","Clang","Rust")
PROGRAMS = (*NAMES,*("Old"+name for name in NAMES))
PINS = {"Old"+name:split_hints.IMAGES["Kern" if name=="Slop" else name] for name in NAMES}
PINS.update({
    "Slop":"a9d2bb3476f98c12bb31927c166b1f58554e441b862aff60c35197a5c8b366df",
    "GCC":"ea38f3067fc2faea189401cb32625f34ac35e1d698d2543f4b22ec23684451c3",
    "Clang":"d57433838731d3f01cd4dd8aa5ac058fe442824229ce038cb235248e1248fdd6",
    "Rust":"f0275036fb0afc1831add729908c8d72bb00b6336cd2f3ea56fc178af241a180",
})


def slop(src):
    for operand in ("left","right"):
        src = images.insert(src,f"buf {operand}[1048576]",f"buf {operand}[1048640]")
        src = images.insert(src,f"len({operand})","1048576")
    src = images.insert(src,"copybytes(left,0,packet,48,a);","""# Each operand starts at byte 16 of a line in this native layout.
    # Put the first window at its original position modulo 16.
    var pad=0;
    if comparing { pad=48-bit(start,48); }
    copybytes(left,pad,packet,48,a);""")
    src = images.insert(src,"copybytes(right,0,packet,48+a,b);","copybytes(right,pad,packet,48+a,b);")
    src = images.insert(src,"let limit=a-n;","let limit=a-n+pad;")
    return images.insert(src,"var pos=start;","var pos=start+pad;")


def c_source(src):
    src = images.insert(src,"_Alignas(16) byte left[CAP], right[CAP]",
                       "_Alignas(64) byte left[CAP+64], right[CAP+64]")
    src = images.insert(src,"memcpy(left, packet+HEADER, a);","""size_t pad = 0;
    if (!strcmp(name, "byte_compare")) pad = (64 - (offset & 48)) & 48;
    memcpy(left+pad, packet+HEADER, a);""")
    src = images.insert(src,"memcpy(right, packet+HEADER+a, b);","memcpy(right+pad, packet+HEADER+a, b);")
    return images.insert(src,"work(name, offset, n, a, b, (byte)needle)",
                         "work(name, offset+pad, n, a+pad, b+pad, (byte)needle)")


def rust(src):
    src = images.insert(src,"fn new(input: &[u8])","fn new(input: &[u8], column: Option<usize>)")
    src = images.insert(src,"""        let mut storage = space::<u8>(input.len().checked_add(15).ok_or(SHAPE)?)?;
        let padding = storage.as_ptr().align_offset(16);
        if padding > 15 {
            return Err(RESOURCE);
        }""","""        let alignment: usize = if column.is_some() { 64 } else { 16 };
        let spare = alignment.checked_sub(1).ok_or(SHAPE)?;
        let mut storage = space::<u8>(input.len().checked_add(spare).ok_or(SHAPE)?)?;
        let offset = storage.as_ptr().align_offset(alignment);
        if offset > spare {
            return Err(RESOURCE);
        }
        let padding = if let Some(target) = column {
            offset.checked_add(target).ok_or(SHAPE)? & spare
        } else {
            offset
        };""")
    return images.insert(src,"""    Ok(Request {
        left: Operand::new(left)?,
        right: Operand::new(right)?,""","""    let column = if name == "byte_compare" {
        Some(64_usize.checked_sub(start & 0x30).ok_or(SHAPE)? & 0x30)
    } else {
        None
    };
    Ok(Request {
        left: Operand::new(left, column)?,
        right: Operand::new(right, column)?,""")


def source(name):
    require(name in PROGRAMS,"unknown program")
    tag = name.removeprefix("Old")
    base = windows.source("Kern" if tag=="Slop" else tag,"prepared")
    if name!=tag:
        return base
    return {"Slop":slop,"Rust":rust,"Clang":c_source,"GCC":c_source}[tag](base)


def compile_one(root,name):
    path = root/name
    path.mkdir(parents=True)
    tag = name.removeprefix("Old")
    output = path/"program"
    src = path/images.SOURCES["Kern" if tag=="Slop" else tag].name
    src.write_text(source(name))
    if tag=="Rust":
        for item in images.rust_files():
            (path/item).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(images.RUST/item,path/item)
        (path/"src/bin").mkdir(parents=True)
        shutil.copyfile(src,path/"src/bin/micro.rs")
        subprocess.run(["cargo",*images.CARGO],cwd=path,check=True,timeout=180)
        shutil.copyfile(path/"target/release/micro",output)
        output.chmod(0o700)
    elif tag=="Slop":
        tool = images.PROJECT/"slop-cross"
        subprocess.run([tool,"build",src,*images.KERN,"-o",output],check=True,timeout=30)
        subprocess.run([tool,"audit",output],capture_output=True,check=True,timeout=30)
    else:
        subprocess.run([tag.lower(),*images.C,src,"-o",output],check=True,timeout=60)
    return output


def check(root):
    stamps = {}
    for name in PROGRAMS:
        tag = name.removeprefix("Old")
        folder = root/name
        src = folder/images.SOURCES["Kern" if tag=="Slop" else tag].name
        require(src.read_text()==source(name),"source changed")
        if tag=="Rust":
            require((folder/"src/bin/micro.rs").read_bytes()==src.read_bytes(),"changed cargo source")
        image = digest((folder/"program").read_bytes())
        require(PINS[name]==image,"unexpected executable for "+name)
        stamps[name] = dict(source=digest(src.read_bytes()),image=image,size=(folder/"program").stat().st_size)
    return stamps

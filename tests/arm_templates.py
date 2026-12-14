"""Extract exact AArch64 instruction blocks, including macros and nested includes."""
import struct
import subprocess

from loop_registers import ROOT, require


def template_blocks(work, names):
    obj = work/"templates.o"
    raw = work/"templates.bin"
    subprocess.run(["clang","--target=aarch64-linux-gnu","-c","native/aarch64/templates.s",
                    "-o",obj],cwd=ROOT,check=True,timeout=30)
    subprocess.run(["llvm-objcopy","-O","binary","-j",".text",obj,raw],check=True,timeout=30)
    symbols = subprocess.check_output(["llvm-nm","--defined-only",obj],text=True,timeout=30)
    starts = {label.removeprefix("op_"):int(value,16) for value,kind,label in
              (line.split() for line in symbols.splitlines()) if kind=="t" and label.startswith("op_")}
    blob = raw.read_bytes()
    require(blob==(ROOT/"build/arm-templates.bin").read_bytes(),"stale compiler templates")
    # Each offset names the beginning of a block. The final offset is the end
    # of the section. Check the index and all pair boundaries before slicing.
    size, = struct.unpack_from("<I",blob)
    require(0<size<=len(blob) and size%4==0,"template index size")
    offsets = [n for n, in struct.iter_unpack("<I",blob[:size])]
    require(offsets==sorted(starts.values()) and offsets[-1]==len(blob) and
            all(n%4==0 for n in offsets),"template index and symbols disagree")
    blocks = {}
    for name in names:
        start = starts[name]
        end = offsets[offsets.index(start)+1]
        require(start<end,(name,"empty template"))
        blocks[name] = blob[start:end]
    return blocks

"""Source and ELF inventory for the five ordinary KERNMIC1 executables."""
import argparse
import csv
import io
import json
from pathlib import Path
import struct
import subprocess

from . import ROOT, digest, images
from .candidate import PROJECT
from ..contract import require

TABLE = PROJECT/"docs/cpu-programs.csv"
LABELS = {"Kern":"Kern", "Previous":"Previous Kern", "Rust":"Rust", "GCC":"C (GCC)", "Clang":"C (Clang)"}


def elf(raw):
    require(raw[:6]==b"\x7fELF\2\1" and raw[18:20]==b"\x3e\x00","expected x86-64 ELF")
    offset, = struct.unpack_from("<Q",raw,32)
    width,count = struct.unpack_from("<HH",raw,54)
    require(width==56 and 0<count<=128 and offset+width*count<=len(raw),"program header table")
    interpreter = False
    for n in range(count):
        kind, = struct.unpack_from("<I",raw,offset+n*width)
        interpreter |= kind==3
    return interpreter


def measure(folder):
    import tiktoken
    tokens = tiktoken.get_encoding("o200k_base")
    pins = json.loads((ROOT/f"history/{images.CURRENT}-images.json").read_bytes())["images"]["process"]
    for name,path in images.SOURCES.items():
        program = (folder/"process"/name/"program").read_bytes()
        source = path.read_bytes()
        require(pins[name]==dict(bytes=len(program),source=digest(source),sha256=digest(program)),
                f"unmatched {name} build")
        count = len(tokens.encode(source.decode()))
        formatted = ""
        if path.suffix==".kn":
            code = subprocess.check_output([PROJECT/"build/kernfmt",path],timeout=30)
            formatted = len(tokens.encode(code.decode()))
        yield dict(program=name,source_path=str(path.relative_to(PROJECT)),source_sha256=digest(source),
                   source_bytes=len(source),o200k_base=count,kernfmt_o200k_base=formatted,
                   elf_bytes=len(program),elf_sha256=digest(program),elf_interpreter=elf(program),scored=False)


def chart(revision=images.CURRENT):
    sources = images.sources(revision)
    pins = json.loads((ROOT/f"history/{revision}-images.json").read_bytes())["images"]["process"]
    path = TABLE if revision==images.CURRENT else PROJECT/f"bench/micro-{revision}-programs.csv"
    with path.open() as table:
        rows = list(csv.DictReader(table))
    result = []
    for (name,src),row in zip(sources.items(),rows,strict=True):
        original = images.SOURCES[name] if name=="Kern" else src
        require(row["program"]==name and row["scored"]=="False" and
                row["source_path"]==str(original.relative_to(PROJECT)) and
                int(row["source_bytes"])==src.stat().st_size and
                row["source_sha256"]==pins[name]["source"]==digest(src.read_bytes()) and
                row["elf_sha256"]==pins[name]["sha256"] and int(row["elf_bytes"])==pins[name]["bytes"],
                "different CPU source or binary")
        formatted = row["kernfmt_o200k_base"]
        require(bool(formatted)==(src.suffix==".kn"), "missing or unexpected formatted token count")
        result.append([LABELS[name],int(row["o200k_base"]),int(row["elf_bytes"]),
                       int(formatted) if formatted else None])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,help="output of evaluation.micro.rebuild")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    records = list(measure(args.directory))
    out = io.StringIO()
    writer = csv.DictWriter(out,fieldnames=list(records[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    if args.check:
        require(TABLE.read_text()==out.getvalue(),"stale program sizes")
    else:
        TABLE.write_text(out.getvalue())
    for row in chart():
        print(*row)


if __name__=="__main__":
    main()

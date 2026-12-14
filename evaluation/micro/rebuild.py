"""Rebuild a CPU trial's binaries and challenge the packed decimal and range paths."""
import argparse
from pathlib import Path
from struct import pack
import subprocess

from . import answer
from . import compare, images, measure
from .candidate import PROJECT
from .generate import vector
from ..contract import require


def sweep():
    # Each input differs at exactly one position in the first full word.
    # Put an LF after each number so the reference decides embedded LF cases.
    for pos in range(8):
        for byte in range(256):
            line = bytearray(b"123456789012345\n")
            line[pos] = byte
            yield vector(f"digit-{pos}-{byte}", "integer_parse", bytes(line))
    # End each active slice on the final allocated byte. Include empty slices
    # at one past the end and maximal payloads for decimal and byte copying.
    cap = 1 << 20
    left = bytes([42])*cap
    right = left[:-1]+b"!"
    for n in (0,1,3,4,7,8,9,15,16,17,31,32,33,cap):
        for op in ("byte_scan","byte_copy","byte_compare"):
            yield vector(f"end-{n}",op,left,right,offset=cap-n)
    yield vector("max-output","integer_parse",b"0\n"*(cap//2))
    for key in (0,2**32-1):
        row = pack("<IIII",key,2**32-1,key,key^1)
        yield vector(f"repeated-{key}","hash_map_lookup",row*(cap//16))
    for bound,step in ((-(2**63),-1),(2**63-1,1)):
        words = bytes(cap-24)+pack("<qqq",bound,step,-step)
        for op in ("checked_add_loop","modular_add_loop"):
            yield vector(f"prefix-{step}",op,words)


def format_check(work, revision, compiler):
    formatter = PROJECT/"build/kernfmt"
    source = images.sources(revision)["Kern"]
    clean = work/"formatted.kn"
    clean.write_bytes(subprocess.check_output([formatter,source],timeout=30))
    subprocess.run([formatter,"--check",clean],check=True,timeout=30)
    for target in ("x86_64","aarch64"):
        for opt in (False,True):
            built = []
            for path in (source,clean):
                output = work/f"{path.stem}-{target}-{'opt' if opt else 'fast'}"
                cmd = [compiler,"build",path,"--io","--no-solver","--target",target]
                subprocess.run([*cmd,*(["--opt"] if opt else []),"-o",output],check=True,timeout=30)
                built.append(output.read_bytes())
            require(built[0]==built[1], "formatting changed machine code")


def study_compiler(work,revision):
    """Select the exact compiler recorded by this CPU study."""
    from ..builds.prior_compiler import CROSS, build
    if revision == images.CURRENT and revision not in CROSS:
        return PROJECT/"kern-cross"
    compiler = work/"kern-cross"
    build(compiler,cross=True,**{"pool" if revision=="fold" else revision:True})
    return compiler


def rebuild(work,record,revision=images.CURRENT):
    work.mkdir(parents=True)
    # A proof-only revision can leave the latest CPU trial unchanged.
    # The fresh host comparison also accepts the current checkout when
    # the complete tool inventory matches its fresh record exactly.
    compiler = PROJECT/"kern-cross"
    if revision!=images.CURRENT or record["tools"]!=images.tool_info(compiler):
        compiler = study_compiler(work,revision)
    require(record["tools"]==images.tool_info(compiler),"different build tools")
    programs = {mode:{n:images.build(work,mode,n,revision=revision,compiler=compiler) for n in images.SOURCES} for mode in images.MODES}
    require(record["images"]==images.describe(programs,revision),"different executable or source")
    if revision==images.CURRENT and compiler!=PROJECT/"kern-cross":
        for mode in images.MODES:
            live = images.build(work/"live",mode,"Kern",revision=revision)
            require(live.read_bytes()==programs[mode]["Kern"].read_bytes(),"current Kern program differs")
    format_check(work,revision,compiler)
    require(compare.preflight(programs)==record["checks"],"replayed streams differ")
    print("10 binaries reproduced, both target profiles match after formatting, preflight passed",flush=True)
    for count,item in enumerate(sweep(),1):
        out = answer(item.operation,item.packet)
        for image in programs["process"].values():
            measure.trial(image,item,out,False)
    require(record["images"]==images.describe(programs,revision),"program changed during replay")
    print(count,"additional inputs passed for each of the five ordinary executables")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--replay",type=Path,default=compare.BENCH)
    images.add_revisions(parser)
    args = parser.parse_args()
    record,_ = compare.read(args.replay.resolve(),revision=args.revision)
    rebuild(args.work.resolve(),record,revision=args.revision)


if __name__=="__main__":
    main()

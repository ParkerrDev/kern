"""Verify repeated calls against the prior Slop compiler on Linux x86-64."""
import argparse
from pathlib import Path
import subprocess

from . import byte_prefix, digest, images, measure, repeated_search
from ..contract import require


def changed_slots(old,new):
    """Each task includes both helpers. Only five cache writes and the seal may change."""
    require(len(old)==len(new),"changed program size")
    body = old[:-4]
    for src,dst,count in (
            ("f0 41 0f b0 11","66 90 41 88 11",1),
            ("f0 41 0f b0 0b","66 90 41 88 0b",2),
            ("45 86 11","45 88 11",1),
            ("41 86 0b","41 88 0b",1)):
        before = bytes.fromhex(src)
        require(body.count(before)==count,"unexpected cache instruction count")
        body = body.replace(before,bytes.fromhex(dst))
    require(body==new[:-4],"unrelated instruction changes")


def check(folder,mode,count,prior):
    src = folder/"repeat.kn"
    src.write_text(repeated_search.source(mode,count))
    programs = []
    for compiler,label in ((prior,"Prior"),(images.PROJECT/"slop-cross","Kern")):
        directory = folder/mode/label
        directory.mkdir(parents=True)
        dest = directory/"program"
        subprocess.run([compiler,"build",src,*images.KERN,"-o",dest],check=True,timeout=10)
        subprocess.run([compiler,"audit",dest],check=True,capture_output=True,timeout=10)
        for n,pos in repeated_search.CASES:
            v,expected = byte_prefix.payload("byte_scan",n,pos)
            measure.trial(dest,v,expected,mode=="prepared")
        programs.append(dest.read_bytes())
    changed_slots(*programs)
    print(mode,count,*(digest(b) for b in programs))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    args = cli.parse_args()
    for count in repeated_search.COUNTS:
        folder = args.folder/str(count)
        folder.mkdir(parents=True)
        for mode in images.MODES:
            check(folder,mode,count,args.prior.resolve())


if __name__=="__main__":
    main()

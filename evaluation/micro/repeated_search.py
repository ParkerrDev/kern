"""Check repeated searches in actual Slop tasks against a prior compiler."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from . import byte_prefix, digest, images, measure
from ..contract import require

COUNTS = (2,3,4,16,128,2048)
CASES = ((8192,2048),(8192,2203),(8359,2081),(131072,2971),(131072,2081),
         (131072,131072),(131073,131073))


def source(mode,count):
    require(count in COUNTS,"unsupported repeat count")
    code = images.source_text(images.SOURCES["Kern"],mode)
    return images.insert(code,
        "return word(u64(findbyte(left,start,n,needle)-start));",
        f"""var first=0;
      var i=0;
      while i<{count} {{
        let pos=findbyte(left,start,n,needle);
        if i!=0 && pos!=first {{ return 4; }}
        first=pos;
        i=i+1;
      }}
      return word(u64(first-start));""")


def compare(work,prior):
    for mode in images.MODES:
        for count in COUNTS:
            src = work/"repeat.kn"
            src.write_text(source(mode,count))
            binaries = []
            for compiler,name in [(prior,"before"),(images.PROJECT/"slop-cross","after")]:
                dest = work/name
                subprocess.run([compiler,"build",src,*images.KERN,"-o",dest],check=True,timeout=10)
                binaries.append(dest.read_bytes())
                for n,pos in CASES:
                    v,expected = byte_prefix.payload("byte_scan",n,pos)
                    measure.trial(dest,v,expected,mode=="prepared")
            require(binaries[0]==binaries[1],f"changed repeated search {mode}/{count}")
            print(mode,count,digest(binaries[0]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--prior",type=Path,required=True)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        compare(Path(folder),args.prior.resolve())


if __name__=="__main__":
    main()

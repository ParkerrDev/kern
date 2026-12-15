"""Compare executable sizes under the default and optimized x86-64 profiles."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from . import digest
from ..contract import require


NAMES = ("lgrep","ljson","lfields","lls","lfind","ldu")


def target(tag):
    path = Path("utilities",tag+(".pig" if tag=="ldu" else ".kn"))
    return path,["--workers"] if tag in ("lgrep","lfind","ldu") else []


def build(work,tool,source,flags):
    output = work/"program"
    subprocess.run([tool,"build",source,"--io","--no-solver",*flags,"-o",output],
                   check=True,timeout=30)
    subprocess.run([tool,"audit",output],capture_output=True,check=True,timeout=30)
    return output.read_bytes()


def compare(before,after):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for tag in NAMES:
            path,flags = target(tag)
            plain = [build(work,tool,path,flags) for tool in (before,after)]
            require(plain[0]==plain[1],"different default image for "+tag)
            old,new = [build(work,tool,path,[*flags,"--opt"]) for tool in (before,after)]
            yield tag,dict(source=digest(path.read_bytes()),original=digest(old),adjusted=digest(new),
                           plain=digest(plain[0]),before=len(old),after=len(new))


def table(rows):
    lines = ["| Utility | Original bytes | Adjusted bytes | Change |","| --- | ---: | ---: | ---: |"]
    for tag,r in rows:
        delta = r["after"]-r["before"]
        lines.append(f'| {tag} | {r["before"]:,} | {r["after"]:,} | {delta} |')
    return "\n".join(lines)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("before",type=Path)
    cli.add_argument("after",type=Path)
    args = cli.parse_args()
    rows = list(compare(args.before.resolve(),args.after.resolve()))
    print(table(rows))
    for name,info in rows:
        print(name,info)

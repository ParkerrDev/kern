"""Repeat Chromium's five-field comparison one cache line later for every peer."""
import argparse

from counter_memory import identity
import wide_build as b
import wide_repeat as repeat

BASE = 131072+64
TAGS = ("offset","shift")


def sources():
    path = b.SRC/"wide_offset.py"
    return {**repeat.sources(),str(path):identity(path.read_bytes())}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    cli.add_argument("--trial",choices=TAGS,required=True)
    args = cli.parse_args()
    files = b.build("compiled")
    for f in files.values():
        if f["base"]:
            f["base"] = BASE
    folder = b.HERE/args.trial
    folder.mkdir()
    b.r.harness = b.driver
    b.r.ROWS = b.STUDIES["compiled"][3]
    b.r.PASSES = repeat.PASSES
    b.r.ENGINES = ("chromium",)
    b.r.study(folder,args.cpu,repeat.KEYS,files,sources())


if __name__=="__main__":
    main()

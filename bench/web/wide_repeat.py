"""Retime the shortest f32 case on every engine with eight times as many passes."""
import argparse

from counter_memory import identity
import wide_build as b

KEYS = {"len5f32":5}
PASSES = 768
TAGS = ("long","longer")


def sources():
    path = b.SRC/"wide_repeat.py"
    return {**b.sources(),str(path):identity(path.read_bytes())}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    cli.add_argument("--trial",choices=TAGS,required=True)
    args = cli.parse_args()
    files = b.build("compiled")
    folder = b.HERE/args.trial
    folder.mkdir()
    b.r.harness = b.driver
    b.r.ROWS = b.STUDIES["compiled"][3]
    b.r.PASSES = PASSES
    b.r.study(folder,args.cpu,KEYS,files,sources())


if __name__=="__main__":
    main()

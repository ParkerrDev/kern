"""Run the same checked field scans on the updated compiler, 1744eaf and five peers."""
import argparse
import os

from build import SRC
from counter_memory import identity
import row_comparison as rows
import long_probes as probes
import long_pairs as pairs
import long_tail as tail
import long_exits as exits

HERE = probes.HERE / "compiled"
NAMES = rows.peers.NAMES
SHORT = {"one":(0,16),"two":(0,32),"aligned":(0,64),"six":(0,96),"mixed":(127,0),
         "tiny":(15,0),"three":(0,48),"five":(0,80),"seven":(0,112),"upper":(63,64)}
EXTRA = {"even":(0,256),"large":(127,1024)}
MODES = {**probes.MODES,**EXTRA,**SHORT}
ROUNDS = 13
SELECTED = "Direct"


def sources():
    return {**rows.sources(), **exits.sources(),
            "long_runs.py":identity((SRC/"long_runs.py").read_bytes())}


def study():
    return rows.Comparison(HERE,probes.BASE,probes.OLD,probes.ARCHIVE,SELECTED,sources())


def candidates():
    result = {}
    for test in (probes,pairs,tail,exits):
        for name,spec in test.variants()[1].items():
            if result.setdefault(name,spec)!=spec:
                raise ValueError("Changed control")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--repeat",action="store_true")
    args = cli.parse_args()
    trial = study()
    files, specs = trial.replay() if args.repeat else trial.build(candidates())
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        folder = probes.HERE / "repeat" if args.repeat else HERE
        folder.mkdir(parents=True,exist_ok=True)
        rows.p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)

"""Compare the compiler with the checked loop from d851506 and five peers."""
import argparse
import os

from build import SRC
from counter_memory import identity
import row_comparison as rows
import placement_probes as probes
import placement_guard as guard

HERE = probes.HERE / "compiled"
NAMES = rows.peers.NAMES
MODES = {"one":(0,16),"two":(0,32),"aligned":(0,64),"six":(0,96),"mixed":(127,0),
         "tiny":(15,0),"middle":(127,128),"wide":(127,384),"three":(0,48),
         "five":(0,80),"seven":(0,112),"upper":(63,64)}
ROUNDS = 13
SELECTED = "Cold"


def sources():
    return {**rows.sources(), **guard.sources(),
            "placement_runs.py":identity((SRC/"placement_runs.py").read_bytes())}


def study():
    return rows.Comparison(HERE,probes.BASE,probes.OLD,probes.ARCHIVE,SELECTED,sources())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--repeat",action="store_true")
    args = cli.parse_args()
    trial = study()
    files, specs = trial.replay() if args.repeat else trial.build(guard.variants()[1])
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        folder = probes.HERE / "repeat" if args.repeat else HERE
        folder.mkdir(parents=True,exist_ok=True)
        rows.p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)

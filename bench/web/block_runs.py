"""Repeat the compiled field scans with the same drivers and two schedules."""
import argparse
import os

from build import SRC
from counter_memory import identity
import row_comparison as rows
import block_probes as probes
import block_tails as tails
import block_order as order

HERE = probes.HERE/"compiled"
NAMES = rows.peers.NAMES
EXTRA = {"midpoint":(0,192),"cross":(31,240),"byte":(255,0)}
SHORT = {"one":(0,16),"two":(0,32),"six":(0,96),"tiny":(15,0),
         "three":(0,48),"five":(0,80),"seven":(0,112),"upper":(63,64)}
LONG = {"wide":(127,384),"triple":(0,384),"prefix":(127,512),
        "even":(0,256),"large":(127,1024)}
# Start with the old call boundary in one schedule and a helper call
# in the other. Keep the six probed workloads in their original order.
MODES = {**probes.MODES,**EXTRA,**SHORT,**LONG}
MODES["double"] = MODES.pop("double")
ROUNDS = 13
SELECTED = "Outside"


def sources():
    return {**rows.sources(),**tails.sources(),**order.sources(),
            "block_runs.py":identity((SRC/"block_runs.py").read_bytes())}


def study():
    return rows.Comparison(HERE,probes.BASE,probes.OLD,probes.ARCHIVE,SELECTED,sources())


def candidates():
    result = {}
    for test in (probes,tails,order):
        for name,spec in test.variants()[1].items():
            if result.setdefault(name,spec)!=spec:
                raise ValueError("Changed control")
    return result


if __name__=="__main__":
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
        folder = probes.HERE/"repeat" if args.repeat else HERE
        folder.mkdir(parents=True,exist_ok=True)
        rows.p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)

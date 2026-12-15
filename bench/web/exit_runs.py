"""Compare the new count dispatch with its predecessor and five peers."""
import argparse
import json
import os
import platform

from build import SRC
from counter_memory import identity
from records import body
import records_native
import row_comparison as rows
import reduce_runs as last
import exit_probes as probes
import exit_bands as bands
import exit_align as align
import exit_groups as groups

HERE = probes.HERE/"compiled"
NAMES, ROUNDS = last.NAMES, last.ROUNDS
EXTRA = {"couple":(16,16),"stepped":(48,16),"complete":(112,16),"fringe":(31,8),
         "at768":(127,768),"around":(31,2032),"limit":(0,2048),"twice":(127,2048)}
MODES = {**last.MODES,**EXTRA}
MODES["double"] = MODES.pop("double")
SELECTED = "Inside"
TRIALS = {"probes":probes,"bands":bands,"align":align,"groups":groups}


def sources():
    return {**last.sources(),**groups.sources(),
            "exit_runs.py":identity((SRC/"exit_runs.py").read_bytes())}


def driver(name,exe):
    batch = probes.caller(exe,name)
    code,spec,wrapped = rows.p.driver(name,[batch],probes.inline.WRAPPER,0)
    if body(wrapped,0)!=batch:
        raise ValueError("Changed Slop loop")
    return code,spec


class Comparison(rows.Comparison):
    def build(self):
        variants = {}
        for test in TRIALS.values():
            for name,spec in test.variants()[1].items():
                if variants.setdefault(name,spec)!=spec:
                    raise ValueError("Changed control")
        HERE.mkdir(parents=True,exist_ok=True)
        saved = rows.p.HERE,rows.peers.HERE,records_native.HERE
        try:
            rows.p.HERE = rows.peers.HERE = records_native.HERE = HERE
            specs,files = {},{}
            for name,symbol in rows.peers.build_peers().items():
                files[name],specs[name] = rows.peers.peer(name,symbol)
            for name,exe in (("Slop","./slop"),("Copy","./slop"),("Prior",self.previous)):
                files[name],specs[name] = driver(name,exe)
            if specs["Slop"]!=variants[self.selected]:
                raise ValueError("Compiler differs from probe")
            modules = {n:specs[n] for n in NAMES}
            originals = {n:identity((HERE/(n+".wasm")).read_bytes()) for n in NAMES}
            build = dict(baseline=self.baseline,versions=rows.peers.compilers(),machine=platform.machine(),
                         sources=self.sources,original=originals,modules=modules)
            self.controls(build)
            build["native"] = {n:records_native.inspect(n,spec) for n,spec in modules.items()}
            (HERE/"builds.json").write_text(json.dumps(build,indent=2)+"\n")
            return {n:files[n] for n in NAMES}, modules
        finally:
            rows.p.HERE,rows.peers.HERE,records_native.HERE = saved


def study():
    return Comparison(HERE,probes.BASE,probes.OLD,probes.ARCHIVE,SELECTED,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--repeat",action="store_true")
    args = cli.parse_args()
    trial = study()
    files,specs = trial.replay() if args.repeat else trial.build()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        folder = probes.HERE/"repeat" if args.repeat else HERE
        folder.mkdir(parents=True,exist_ok=True)
        rows.p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)

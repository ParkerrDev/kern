"""Compare the compiled single-site count with the previous 22 workloads."""
import argparse
import json
import os
import platform

from build import SRC,run
from counter_memory import identity
from records import body
import records_native
import row_comparison as rows
import block_runs as last
import reduce_probes as probes
import reduce_steps as steps
import reduce_inline as inline

HERE = probes.HERE/"compiled"
NAMES, MODES, ROUNDS = last.NAMES, last.MODES, last.ROUNDS
SELECTED = "InWords"
TRIALS = {"probes":probes,"steps":steps,"inline":inline}


def sources():
    return {**last.sources(),**steps.sources(),**inline.sources(),
            "reduce_runs.py":identity((SRC/"reduce_runs.py").read_bytes())}


def driver(name,exe):
    p = rows.p
    if name=="Prior":
        batch,leaf = p.compile_slop(exe,name)
        code,spec,result = p.slop(name,batch,leaf)
    else:
        path = HERE/(name+".wasm")
        run(exe,"build",SRC/"scan_rows.kn","--target","wasm32","--io","--stream","--simd","-o",path)
        wat = run("wasm2wat",path)
        path.with_suffix(".wat").write_text(wat+"\n")
        batch = body(wat,0)
        if wat.count("\n  (func (;")!=5 or "call " in batch or "i8x16.sub" not in batch:
            raise ValueError("Unexpected single-site counter")
        code,spec,wrapped = p.driver(name,[batch],inline.WRAPPER,0)
        result = body(wrapped,0)
    if result!=batch:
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

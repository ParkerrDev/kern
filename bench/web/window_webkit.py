"""Capture optimized WebKit code separately from the timed runs."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from bench import measure
import rolling_runs as old


def dump(folder,word,name):
    path = folder/(name+".wasm")
    target = "C" if name.startswith("C ") else name
    file = dict(wasm=old.r.encoded(path.read_bytes()),base=131072 if target in old.PEERS else 0,
                exports=old.symbols(target,{}))
    payload = dict(files={name:file},arity=dict(scattered=old.WIDTHS[word]),
                   rows=old.ROWS,passes=1,reverse=False,orders=[[name]]*6)
    env = dict(os.environ,DEBUG="pw:browser",JSC_dumpOMGDisassembly="true",JSC_useConcurrentJIT="false")
    out = path.with_suffix(".webkit.asm")
    with out.open("w") as f:
        subprocess.run([sys.executable,__file__,"--single"],env=env,input=json.dumps(payload),
                       text=True,stdout=f,stderr=f,check=True,timeout=90)
    if "Generated OMG " not in out.read_text():
        raise ValueError("Missing WebKit optimized listing")
    print(word,name,out,flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["--single"]:
        measure("webkit",json.load(sys.stdin),"rolling.js")
    else:
        cli = argparse.ArgumentParser(description=__doc__)
        cli.add_argument("folder",type=Path)
        cli.add_argument("names",nargs="+")
        args = cli.parse_args()
        for word in old.WIDTHS:
            for name in args.names:
                dump(args.folder/word,word,name)

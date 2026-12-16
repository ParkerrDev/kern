"""A post-study source control. No substitution of timings or ranked programs."""
import argparse
from pathlib import Path
import subprocess
import tempfile

import tiktoken

from .cases import TASKS, NUMERIC, fixtures
from .report import ENCODINGS, require, serialize, solver
from .run import example, sha, source, validate


def alternative(name):
    raw = source(name,"Metal").read_text()
    before, body = raw.split("  proc main() {")
    # Keep the existing names, input capacity, numeric parsing and output contract.
    body = body.replace("      let size = arg(pos, data);\n","")
    body = body.replace("size", "arg(pos, data)").replace("byte(1, 10);", 'say("");')
    shorter = before+"  proc main() {"+body
    require("arg(pos, data)" in body and 'say("");' in body, "missing changes")
    require(("parse64(" in body) == (name in NUMERIC), "argument type changed")
    return shorter


def collect():
    require(tiktoken.__version__=="0.14.0","expected tiktoken 0.14.0")
    rows=[]
    for name in TASKS:
        code=alternative(name)
        row=dict(task=name,sha256=sha(code.encode()))
        for key in ENCODINGS:
            row[key]=len(tiktoken.get_encoding(key).encode(code))
        rows.append(row)
    return serialize(rows)


def verify():
    with tempfile.TemporaryDirectory(dir="build") as temp:
        path=Path(temp)/"main.kn"
        binary=Path(temp)/"driver"
        for name in TASKS:
            original=source(name,"Metal")
            path.write_text(alternative(name))
            for f in (path,original):
                canonical=subprocess.check_output(["build/metalfmt",f])
                require(canonical==f.read_bytes(),f"format changed for {f}")
            require(solver("Metal",path.read_text())==solver("Metal",original.read_text()),"solver changed")
            subprocess.run(["./kern","build",path,"--io","--opt","-o",binary],check=True,timeout=20)
            validate(binary,[],0)
            for arg,answer in fixtures(name):
                validate(binary,[arg],answer)
            validate(binary,*example(name,"Batch",0,3))
    print("2,016 matched outputs across 48 source alternatives")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    verify()
    table=Path("docs/program-control.csv")
    if args.check:
        require(table.read_bytes()==collect(),"control counts changed")
    else:
        table.write_bytes(collect())

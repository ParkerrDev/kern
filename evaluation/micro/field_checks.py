"""Check independent field positions in the ten timed x86-64 programs."""
import argparse
from itertools import product
import json
from pathlib import Path
import random
from struct import pack
import subprocess
import tempfile

from . import digest, images, measure, two_fields
from .generate import vector
from ..contract import require


def fixtures():
    rng = random.Random(52198471)
    widths = (0,1,64,129,255,256,257,2048,4096,8191,8192,8193,32769,131071,131072,131073)
    signs = list(product((-1,0,1),repeat=3))
    for i in range(128):
        w = 301 if i<len(signs) else widths[i%len(widths)]
        directions = signs[i%len(signs)] if w else (0,0,0)
        start,tail,needle = rng.randrange(64),i%4,rng.randrange(256)
        n = 4*w+tail
        left = bytearray(rng.randbytes(n+start+1))
        right = left.copy()
        for field,sign in zip((0,1,3),directions,strict=True):
            if not sign:
                continue
            size = w+(tail if field==3 else 0)
            first = rng.randrange(size)
            pos = start+field*w+first
            left[pos],right[pos] = (255,0) if sign>0 else (0,255)
            if first+1<size:
                left[pos+1],right[pos+1] = right[pos],left[pos]
        a = start+2*w
        left[a:a+w] = left[a:a+w].replace(bytes([needle]),bytes([needle^1]))
        hit = w if i%3==0 else rng.randrange(w+1)
        if hit<w:
            left[a+hit] = left[a+w-1] = needle
        x,y,z = directions
        v = vector(str(i),"byte_compare",bytes(left),bytes(right),n=n,offset=start,needle=needle)
        yield v,b"\0"+pack("<q",((x*3+y)*3+z)*(w+1)+hit)


def check(folder):
    programs = json.loads((folder/"results.json").read_bytes())["inputs"]["programs"]
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for mode,name in product(images.MODES,two_fields.NAMES):
            directory = folder/mode/name
            path = directory/"program"
            require(digest(path.read_bytes())==programs[f"{mode}/{name}"]["image"],"different image")
            if name=="Kern":
                compiler = images.PROJECT/"slop-cross"
                dest = Path(tmp)/"current"
                subprocess.run([compiler,"build",directory/"kernels.kn",*images.KERN,"-o",dest],
                               check=True,timeout=10)
                subprocess.run([compiler,"audit",dest],check=True,capture_output=True,timeout=10)
                require(dest.read_bytes()==path.read_bytes(),"changed native program")
            for request,expected in fixtures():
                measure.trial(path,request,expected,mode=="prepared")
            print(mode,name,"128 mixed inputs matched")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    check(cli.parse_args().folder.resolve())

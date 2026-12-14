"""Stability, byte boundaries, source preservation on failure and mutable access."""
from collections import Counter
from pathlib import Path
import random
from struct import pack
import subprocess
import tempfile

from call_registers import TARGETS
from loop_registers import ROOT, execute, require
from slices import compile_task

SIZE = 521
PROGRAM = """task {
  buf args[32];
  buf result[521];
  buf work[521];

  proc move() {
    try radix64(result,bitcast_i64(load64(args,0)),work,bitcast_i64(load64(args,8)),
                bitcast_i64(load64(args,16)),bitcast_i64(load64(args,24))) else {
      return errno();
    }
    return 0;
  }

  proc main() {
    var left=CASES;
    while left>0 {
      if read(0,args,0,32)!=32 { return 3; }
      if read(0,result,0,521)!=521 { return 3; }
      if read(0,work,0,521)!=521 { return 3; }
      byte(1,move());
      write(1,result,0,521);
      write(1,work,0,521);
      left=left-1;
    }
    return 0;
  }
}"""


def inputs():
    # All byte offsets, long ties and noncontiguous varying digits.
    rng = random.Random(8305759)
    for width in range(1,9):
        modulus = 1 << (8*width)
        for i in range(512):
            n = (i*37) % 65
            keys = [rng.randrange(modulus) for _ in range(n)]
            pattern = i%8
            if pattern == 0:
                keys.sort()
            elif pattern == 1:
                keys = list(range(n,0,-1))
            elif pattern == 2:
                keys = [modulus-1]*(n-1)+[0] if n else []
            elif pattern == 3:
                keys = [k//2 for k in reversed(range(n))]
            elif pattern == 4:
                keys = [(k%7) << (8*(width-1)) for k in keys]
            elif pattern == 5:
                keys = [modulus-1]*n
            elif pattern == 6:
                keys = [k & 0xff00ff00ff00ff00 for k in keys]
            raw = b"".join(pack("<Q",k | (rng.getrandbits(64) & -modulus)) for k in keys)
            start,at = (SIZE-len(raw),0) if i%3==0 else (i%8,SIZE-len(raw))
            yield at,start,n,width,raw
    for x in (-2**63,-1,2**61,2**63-1):
        for i in range(4):
            fields = [0,0,1,4]
            fields[i] = x
            yield *fields,b""
    for at,start,count,width in ((521,521,0,8),(522,0,0,1),(0,522,0,1),(0,0,0,0),
                                 (0,0,0,9),(2,0,65,8),(0,2,65,8),(513,513,1,4),
                                 (0,0,66,1),(7,0,2**61+1,8)):
        yield at,start,count,width,b""


def vectors():
    data,checks = bytearray(),[]
    rng = random.Random(605803)
    for at,start,n,width,raw in inputs():
        dst = bytearray(rng.randbytes(SIZE))
        work = bytearray(rng.randbytes(SIZE))
        valid = (1<=width<=8 and n>=0 and min(start,at)>=0 and max(start,at)+8*n<=SIZE)
        if raw:
            require(valid and len(raw)==8*n,"bad fixture")
            work[start:start+len(raw)] = raw
        data += pack("<4q",at,start,n,width)+dst+work
        if valid:
            rows = [work[i:i+8] for i in range(start,start+8*n,8)]
            dst[at:at+8*n] = b"".join(sorted(rows,key=lambda row:row[:width][::-1]))
        checks.append((0 if valid else 22,dst,work,start,n))
    return data,checks


def replay(path,runner,data,checks):
    with tempfile.TemporaryFile() as stream:
        stream.write(data)
        stream.seek(0)
        result = subprocess.run([*runner,path],stdin=stream,capture_output=True,timeout=30)
    size = 2*SIZE+1
    require((result.returncode,len(result.stdout),result.stderr)==(0,len(checks)*size,b""),
            (result.returncode,len(result.stdout),result.stderr))
    for i,(code,dst,work,start,n) in enumerate(checks):
        out = result.stdout[i*size:(i+1)*size]
        require(out[0]==code and out[1:1+SIZE]==dst,("status or stable output",i))
        source = out[1+SIZE:]
        if code:
            require(source==work,("input changed on failure",i))
        else:
            stop = start+8*n
            require(source[:start]==work[:start] and source[stop:]==work[stop:],("canary",i))
            def bag(buf):
                return Counter(bytes(buf[p:p+8]) for p in range(start,stop,8))
            require(bag(work)==bag(source),("lost work record",i))


def effects(work,arch,runner,opt):
    def body(code,err=None):
        text = "task {buf a[8];buf b[8];proc main(){"+code+"return 0;}}"
        return compile_task(work,arch,text,opt,err)
    for code in ("radix64(a,1,b,0,1,1);","radix64(a,0,b,0,0,0);","radix64(a,0,b,0,-1,8);"):
        execute([body(code)],runner,None)
    for err,code in (
        (b"E74","radix64(a,0,a,0,0,1);"),
        (b"E74","borrow var x=a {radix64(x,0,x,0,0,1);}"),
        (b"E97","borrow x=a {radix64(x,0,b,0,1,1);}"),
        (b"E97","borrow x=b {radix64(a,0,x,0,1,1);}"),
        (b"E96","borrow x=b {radix64(a,0,b,0,1,1);number(1,x[0]);}"),
        (b"E10","radix64(a,0,b,0,1u,1);"),
        (b"E10","radix64(a,0,b,0,1,true);"),
        (b"E78","try let k=radix64(a,0,b,0,0,1) else {return 1;} number(1,k);")):
        body(code,err)
    source = """layout Options {radix64:i64}
    task {buf a[16];buf b[16];buf info:Options[1];
      proc mark(i){number(1,i);return i;}
      proc sort(){radix64(a,0,b,0,1,4);return 0;}
      proc main(){
        info[0].radix64=4;
        borrow var x=a {borrow var y=b {
          radix64(x,mark(0),y,mark(1),mark(1),mark(info[0].radix64));
        }}
        return sort();
      }}"""
    execute([compile_task(work,arch,source,opt)],runner,b"0114")
    for buf in ("a","b"):
        broken = source.replace("return sort();",f"borrow x={buf} {{sort();number(1,x[0]);}}return 0;")
        compile_task(work,arch,broken,opt,b"E98")


def test_radix(work):
    data,checks = vectors()
    sample = (ROOT/"examples/radix.kn").read_text()
    for arch,runner in TARGETS:
        for opt in (False,True):
            text = PROGRAM.replace("CASES",str(len(checks)))
            replay(compile_task(work,arch,text,opt),runner,data,checks)
            effects(work,arch,runner,opt)
            execute([compile_task(work,arch,sample,opt)],runner,b"[BAC]\n")
        print(arch,len(checks),"packed record cases per profile, access and failure checks passed")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        test_radix(Path(tmp))

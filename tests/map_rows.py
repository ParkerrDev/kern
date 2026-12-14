"""Independent little-endian loads, strided map inserts and exact failure prefixes."""
from collections import Counter
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from call_registers import TARGETS
from loop_registers import ROOT, execute, require
from slices import compile_task

CASES = 4096
MAX = 2**32-1
LIMIT = 2**63-1
PROGRAM = """task {
  buf control[32];
  buf src[256];
  buf keys[128];
  buf out[265];
  map32 m[64];
  proc apply() {
    reset32(m,i64(load64(control,24)));
    put32(m,0,0);
    try put32s(m,src,bitcast_i64(load64(control,0)),bitcast_i64(load64(control,8)),bitcast_i64(load64(control,16))) else {
      return errno();
    }
    return 0;
  }
  proc reply() {
    var i=0;
    while i<32 {
      let k=load32(keys,i*4);
      let v=get32(m,k,-34);
      store64(out,i*8+9,bitcast_u64(v));
      i=i+1;
    }
    return 0;
  }
  proc main() {
    var left=4096;
    while left>0 {
      if read(0,control,0,32)!=32 {return 4;}
      if read(0,src,0,256)!=256 {return 4;}
      if read(0,keys,0,128)!=128 {return 4;}
      store32(out,1,apply());
      store32(out,5,count32(m));
      reply();
      write(1,out,0,265);
      left=left-1;
    }
    return 0;
  }
}
"""


def vectors():
    rng = random.Random(125863)
    data, expected = bytearray(), bytearray()
    results = Counter()
    for i in range(CASES):
        start,step,cap = rng.randrange(32),rng.randrange(8,24),1<<rng.randrange(7)
        n = rng.randrange(1+(248-start)//step)+1
        if i%7==0:
            start,n,step = rng.choice(((256,0,8),(257,0,8),(-1,0,8),(0,-1,8),(249,1,8),
                (0,1,7),(0,0,-1),(0,1,LIMIT),(0,LIMIT,8),(0,2**61+1,8),(1,4,2**62)))
        raw = bytearray(rng.randbytes(256))
        valid = 0<=start<=len(raw) and n>=0 and step>=8 and (
            n==0 or start+(n-1)*step+8<=len(raw))
        queries = [0,MAX]
        state = {0:0}
        status = 0 if valid else 22
        if valid:
            for j in range(n):
                key = rng.choice((0,MAX,cap*rng.randrange(32),rng.getrandbits(32)))
                value = rng.choice((0,MAX,rng.getrandbits(32)))
                struct.pack_into("<II",raw,start+j*step,key,value)
                queries.append(key)
                if status:
                    continue
                if key not in state and len(state)==cap:
                    status = 28
                else:
                    state[key] = value
        queries += [rng.getrandbits(32) for _ in range(32-len(queries))]
        queries = queries[:32]
        results[status] += 1
        data += struct.pack("<4q",start,n,step,cap)+raw+struct.pack("<32I",*queries)
        expected += struct.pack("<xII32q",status,len(state),*(state.get(k,-34) for k in queries))
    require(set(results)=={0,22,28},results)
    return data,expected,results


def boundaries(work,arch,runner,opt):
    def body(text,error=None):
        return compile_task(work,arch,"task {buf a[7]; map32 t[2]; proc main(){if argc()==2 {number(1,count32(t));number(1,a[0]);}"+text+"return 0;}}",opt,error)
    for text in ("store32(a,4,0);","store32(a,-1,0);","store32(a,0,-1);","store32(a,0,4294967296);",
                 "number(1,load32(a,4));","number(1,load32(a,-1));","number(1,load32(a,9223372036854775807));",
                 "put32s(t,a,0,1,8);","number(1,get32(t,-1,-34));"):
        execute([body(text)],runner,None)
    for err,text in ((b"E96","borrow x=t {put32s(t,a,0,0,8);number(1,count32(x));}"),
                     (b"E97","borrow x=t {put32s(x,a,0,0,8);}"),
                     (b"E96","borrow var x=a {put32s(t,a,0,0,8);x[0]=0;}"),
                     (b"E97","borrow x=a {store32(x,0,0);}"),
                     (b"E10","put32s(t,a,0,1u,8);"),(b"E10","number(1,load32(a,true));"),
                     (b"E12","store32(a,0,1u);"),(b"E10","store32(a,false,0);"),
                     (b"E10","put32s(t,a,false,0,8);"),(b"E10","put32s(t,a,0,0,true);"),
                     (b"E74","put32s(t,t,0,0,8);"),(b"E74","put32s(a,a,0,0,8);"),
                     (b"E74","number(1,load32(t,0));"),(b"E74","store32(t,0,1);"),
                     (b"E78","try let n=put32s(t,a,0,1,8) else {return 0;}number(1,n);")):
        body(text,err)
    for borrow in ("borrow x=t {fill();number(1,count32(x));}",
                   "borrow var x=a {fill();x[0]=1;}"):
        source = ("task {buf a[8];map32 t[2];proc fill(){put32s(t,a,0,1,8);return 0;}"
                  "proc main(){"+borrow+"return 0;}}")
        compile_task(work,arch,source,opt,b"E98")
    for n in (1,2,3):
        tiny = "task {buf b[%d]; proc main(){return load32(b,0);}}"%n
        execute([compile_task(work,arch,tiny,opt)],runner,None)
    order = """layout Field { load32:i64, store32:i64, put32s:i64 }
    task {buf a[10];buf row:Field[1];map32 t[2];
      proc mark(n){number(1,n);return n;}
      proc main(){
        row[0].load32=0;row[0].store32=1;row[0].put32s=8;
        store32(a,mark(2),mark(7));store32(a,6,4294967295);
        borrow var m=t {borrow b=a {
          put32s(m,b,mark(2),mark(row[0].store32),mark(row[0].put32s));
          number(1,get32(m,load32(b,2),-2));
        }}
        return row[0].load32;
      }}"""
    execute([compile_task(work,arch,order,opt)],runner,b"272184294967295")
    loop = """task {buf octets[260];
      proc populate() {
        var i=0;
        while i<257 {store32(octets,i,4294967295-i); i=i+1;}
        return load32(octets,256);
      }
      proc main(){number(1,populate());write(1,octets,0,260);return 0;}
    }"""
    raw = bytearray(260)
    for i in range(257):
        struct.pack_into("<I",raw,i,MAX-i)
    execute([compile_task(work,arch,loop,opt)],runner,str(MAX-256).encode()+raw)


def example(work,arch,runner,opt):
    text = (ROOT/"examples/join32.kn").read_text()
    path = compile_task(work,arch,text,opt)
    records = struct.pack("<11I",3,0,77,MAX,0,0,MAX,0,MAX,1,0)
    execute([path],runner,b"4294967295\n0\n-1\n4294967295\n",records)
    for data in (b"",records[:-1],bytes(65537),struct.pack("<I",MAX)):
        r = subprocess.run([*runner,path],input=data,capture_output=True,timeout=10)
        require((r.returncode,r.stdout,r.stderr)==(2,b"",b""),(arch,len(data),r.stderr))


def test_rows(work):
    data,expected,counts = vectors()
    for arch,runner in TARGETS:
        for opt in (False,True):
            path = compile_task(work,arch,PROGRAM,opt)
            # Use a regular file so a pipe boundary cannot split a fixture.
            with tempfile.TemporaryFile() as f:
                f.write(data)
                f.seek(0)
                r = subprocess.run([*runner,path],stdin=f,capture_output=True,timeout=20)
            require((r.returncode,r.stdout,r.stderr)==(0,expected,b""),(arch,opt,r.returncode,r.stderr))
            boundaries(work,arch,runner,opt)
            example(work,arch,runner,opt)
        print(arch,"both profiles, strided batches per profile",dict(counts))


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        test_rows(Path(tmp))

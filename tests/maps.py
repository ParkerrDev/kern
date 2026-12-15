"""Differential map workloads, ownership checks and exact protected native helpers."""
from pathlib import Path
import json
import random
import struct
import subprocess
import tempfile

from arm_templates import template_blocks
from call_registers import TARGETS
from loop_registers import ROOT, execute, require
from slices import compile_task

PROGRAM = """layout Change { op:i64, a:i64, b:i64 }
task {
  buf events:Change[8192];
  map32 m[128];
  buf packed[8];
  buf answer[5];
  proc event(i) {
    let k=events[i].a;
    let v=events[i].b;
    if events[i].op==0 {
      try put32(m,k,v) else {return -errno();}
      return count32(m);
    }
    if events[i].op==1 {
      try let found=get32(m,k) else {return -errno();}
      return found;
    }
    if events[i].op==2 {
      try reset32(m,k) else {return -errno();}
      return count32(m);
    }
    if events[i].op==3 {return get32(m,k,v);}
    return count32(m);
  }
  proc main() {
    if argc()==2 {reset32(m,len(m)); put32s(m,packed,0,1,8); put32(m,1,0); number(1,get32(m,1));
      number(1,get32s(m,answer,0,packed,0,1,4,1));}
    var n=0;
    while n<len(events)*Change.size {
      let size=read(0,events,n,len(events)*Change.size-n);
      if size==0 {return 1;}
      n=n+size;
    }
    var i=0;
    while i<len(events) {
      number(1,event(i)); byte(1,10);
      i=i+1;
    }
    return 0;
  }
}
"""

MAX = 2**32-1
ENDS = (-(1<<63),-34,-2,-1,0,1,MAX,MAX+1,1<<48,(1<<63)-1)


def workload():
    rng = random.Random(410021)
    state = {}
    data = bytearray()
    results = []
    capacity = 128

    def event(op,k,v):
        nonlocal capacity
        data.extend(struct.pack("<qqq",op,k,v))
        if op==0:
            if not (0<=k<=MAX and 0<=v<=MAX):
                return -34
            if k not in state and len(state)==capacity:
                return -28
            state[k] = v
        if op==1:
            return state.get(k,-2) if 0<=k<=MAX else -34
        if op==2:
            if not 1<=k<=128 or k&(k-1):
                return -22
            state.clear()
            capacity = k
        if op==3:
            return state.get(k,v)
        return len(state)

    for i in range(8192):
        key = rng.choice((0,MAX,127+128*rng.randrange(130),rng.randrange(1000)))
        value = rng.choice((0,MAX,rng.getrandbits(32)))
        if i%197==196:
            args = 2,1<<rng.randrange(8),0
        elif i%17==16:
            args = 2,rng.choice((0,3,127,256,-1)),0
        else:
            op = rng.choice((0,0,0,1,1,3,4))
            if state and rng.randrange(3)==0:
                key = rng.choice(list(state))
            if op==3 or rng.randrange(7)==0:
                value = rng.choice(ENDS)
            if op in (0,1) and rng.randrange(6)==0:
                key = rng.choice(ENDS)
            args = op,key,value
        results.append(event(*args))
    return bytes(data),b"".join(f"{n}\n".encode() for n in results)


def protect(work,arch,runner,images):
    names = ("get32","count32","put32","reset32","put32s","get32s")
    arm = arch=="aarch64"
    clang = ["clang","--target="+arch+"-linux-gnu","-c"]
    def run(*args):
        subprocess.run(args,cwd=work,check=True,timeout=30)
    if arm:
        blocks = template_blocks(work,["T"+k.upper() for k in names])
        entry = "_start: bl check; mov x8,#93; svc #0\nprotect: mov x8,#226; svc #0; ret\n"
    else:
        names += ("default32",)
        src = (ROOT/"native/task/runtime.s").read_text()
        entry = ".intel_syntax noprefix\n_start: call check; mov edi,eax; mov eax,60; syscall\n"
        entry += "protect: mov eax,10; syscall; ret\n"
    for name in names:
        if arm:
            raw = blocks["T"+name.upper()]
        else:
            block = src.split(f"tx_{name}:")[1].split(f"tx_{name}_end:")[0]
            if name in ("get32","default32"):
                block = src[src.index(".macro tx_probe32"):src.index("tx_get32:")]+block
            if name in ("get32","default32","get32s","put32s"):
                block = src[src.index(".macro tx_candidates4"):src.index(".endm",src.index(".macro tx_candidates4"))+5]+"\n"+block
            (work/"block.s").write_text(".intel_syntax noprefix\n.text\n"+block)
            run("as","--64","block.s","-o","block.o")
            run("llvm-objcopy","-O","binary","-j",".text","block.o","block.bin")
            raw = (work/"block.bin").read_bytes()
        # Only the optimized task inlines the default probe.
        expected = [0,1] if name=="default32" else [1,1]
        require(raw and [blob.count(raw) for blob in images]==expected,(arch,name,"helper identity"))
        (work/f"{name}.bin").write_bytes(raw)
        # The seventh task argument is passed in R10, not on the C stack.
        prefix = "mov r10,[rsp+8]; " if not arm and name=="put32s" else ""
        # The inlined default lookup receives an already checked key and
        # the caller's fallback in R10. Supply the return for this harness.
        if name=="default32":
            prefix = "mov r10,rcx; "
        entry += f'.global {name}\n{name}: {prefix}.incbin "{name}.bin"\n'
        if name=="default32":
            entry += "ret\n"
    (work/"entry.s").write_text(".text\n.global _start,protect\n"+entry)
    run(*clang,"entry.s","-o","entry.o")
    run(*clang,"-O2","-ffreestanding","-fno-stack-protector","-Wall","-Wextra","-Werror",
        ROOT/"tests/maps.c","-o","check.o")
    run("ld.lld","-static","-z","noexecstack","entry.o","check.o","-o","guard")
    run(*runner,"./guard")


def language(work,arch,runner,opt):
    def compile_body(body,error=None):
        src = "task {map32 m[8];proc write_key(){put32(m,1,2);return 0;}proc main(){"
        return compile_task(work,arch,src+"if argc()==3 {write_key();}"+body+"return 0;}}",opt,error)

    for err,body in (
        (b"E96","borrow x=m {number(1,count32(x));put32(m,1,1);}"),
        (b"E97","borrow x=m {reset32(x,1);}"),
        (b"E98","borrow x=m {write_key();number(1,count32(x));}"),
        (b"E96","borrow var x=m {put32(x,1,1);number(1,len(m));}"),
        (b"E74","number(1,m);"),(b"E74","m=0;"),(b"E74","write(1,m,0,8);"),
        (b"E74","number(1,load64(m,0));"),(b"E10","put32(m,1u,0);"),
        (b"E10","put32(m,0,false);"),(b"E10","number(1,get32(m,1,0u));"),
        (b"E78","try let n=get32(m,0,1) else {return 2;} number(1,n);"),
        (b"E78","try let n=put32(m,0,1) else {return 2;} number(1,n);"),
        (b"E78","try get32(m,0) else {return 2;}")):
        compile_body(body,err)
    for storage,error in (("map32 q[3]",b"E75"),("map32 q[0]",b"E75"),
                          ("map32 q[67108864]",b"E75"),("words q[8]",b"E74"),("buf q[8]",b"E74")):
        compile_task(work,arch,"task {"+storage+";proc main(){return count32(q);}}",opt,error)
    for body in ("number(1,get32(m,2));","number(1,get32(m,-1,-2));","reset32(m,3);",
                 "reset32(m,1);put32(m,0,0);put32(m,1,2);","put32(m,0,4294967296);"):
        execute([compile_body(body)],runner,None)
    shared = """task {map32 m[4];
      proc stamp(n){number(1,n);return n;}
      proc main(){
        borrow var w=m {put32(w,stamp(1),stamp(2));}
        borrow r=m {
          number(1,get32(r,stamp(1),stamp(3)));
          number(1,get32(r,0,get32(m,1)));
          number(1,get32(r,2,-34));
        }
        return 0;
      }}"""
    execute([compile_task(work,arch,shared,opt)],runner,b"121322-34")
    rows = subprocess.check_output([ROOT/"kern-cross","symbols",work/"test.kn","--io",
                                    "--no-solver","--target",arch],timeout=10)
    symbols = {r["name"]:(r["kind"],r["type"],r["count"]) for r in map(json.loads,rows.splitlines())}
    for k,kind in (("m","map32"),("r","borrow"),("w","borrow var")):
        require(symbols[k]==(kind,"u32 => u32",4),(k,symbols[k]))


def queries(work,arch,runner,opt):
    def compile_body(body,error=None):
        src = "task {map32 m[16]; buf a[64]; buf b[64]; proc main(){"
        return compile_task(work,arch,src+body+"return 0;}}",opt,error)

    for err,body in (
        (b"E74","number(1,get32s(m,a,0,a,1,1,4,1));"),
        (b"E74","borrow var w=b {number(1,get32s(m,w,0,w,1,1,4,1));}"),
        (b"E97","borrow x=a {number(1,get32s(m,x,0,b,0,1,4,1));}"),
        (b"E96","borrow var x=b {number(1,get32s(m,a,0,b,0,1,4,1)); x[0]=1;}"),
        (b"E96","borrow var x=m {number(1,get32s(m,a,0,b,0,1,4,1)); put32(x,0,1);}"),
        (b"E74","number(1,get32s(m,m,0,b,0,1,4,1));"),
        (b"E74","number(1,get32s(m,a,0,m,0,1,4,1));"),
        (b"E10","number(1,get32s(m,a,0,b,0,1,4,1u));"),
        (b"E78","try get32s(m,a,0,b,0,1,4,1) else {return 1;}")):
        compile_body(body,err)
    execute([compile_body("number(1,get32s(m,a,0,b,0,1,4,0));")],runner,None)
    steps = """layout Row { get32s:u8 }
    task {map32 m[16];buf a[25];buf b[24];buf row:Row[1];
      proc mark(n) {number(1,n); return n;}
      proc main(){
        row[0].get32s=7;
        a[1]=99;
        put32(m,0,4294967295);
        try let bad=get32s(m,a,1,b,0,5,4,1) else {
          number(1,errno()); number(1,a[1]);
          borrow r=m {borrow var w=a {borrow s=b {
            try let end=get32s(r,w,mark(1),s,mark(2),mark(2),mark(9),mark(2))
              else {return 3;}
            number(1,end);number(1,load32(w,17));
          }}}
          number(1,get32s(m,a,25,b,24,0,4,1)+row[0].get32s);
          return 0;
        }
        return bad;
      }}"""
    execute([compile_task(work,arch,steps,opt)],runner,b"22991229221429496729532")

    # Vary both widths and strides. Unaligned queries, clustered keys,
    # misses, zero values and upper-half values share the same fixture.
    rng = random.Random(8765)
    src = ["task {map32 m[64];buf a[4000];buf b[4000];proc main(){"]
    data = bytearray(rng.randbytes(4000))
    expected = bytearray()
    src.append("if read(0,b,0,4000)!=4000 {return 1;}")
    for i in range(0,4000-3,4):
        struct.pack_into("<I",data,i,rng.choice([0,MAX,1,31,53,63,127,191,255,319,383,447,511]))
    for keys in ([64,1,31,MAX],[0,1,31,53,MAX],[0]+[63+64*i for i in range(63)]):
        src.append("reset32(m,64);")
        values = {k:rng.getrandbits(32) if k else 0 for k in keys}
        for k,v in values.items():
            src.append(f"put32(m,{k},{v});")
        for width in range(1,10):
            for pad in (0,4,3):
                stride = 4*width+pad
                start = int(pad==3)
                src.append(f"let end{len(src)}=get32s(m,a,1,b,{start},37,{stride},{width});")
                src.append(f"write(1,a,1,end{len(src)-1}-1);")
                for i in range(37):
                    for j in range(width):
                        key, = struct.unpack_from("<I",data,start+i*stride+4*j)
                        expected.extend(struct.pack("<BI",key in values,values.get(key,0)))
    src.append("return 0;}}")
    execute([compile_task(work,arch,"".join(src),opt)],runner,bytes(expected),data)


def example(work,arch,runner,opt):
    exe = compile_task(work,arch,(ROOT/"examples/count32.kn").read_text(),opt)
    for data,code,out,err in (
        (b"",0,b"",b""),(bytes(65536),0,b"0 16384\n",b""),
        (struct.pack("<6I",MAX,0,MAX,256,0,0),0,b"4294967295 2\n0 3\n256 1\n",b""),
        (struct.pack("<257I",*range(257)),3,b"",b"too many distinct keys\n"),
        (b"123",2,b"",b"incomplete sample\n"),
        (bytes(65537),2,b"",b"too many samples\n")):
        p = subprocess.run([*runner,exe],capture_output=True,input=data,timeout=15)
        require((p.returncode,p.stdout,p.stderr)==(code,out,err),(arch,code,p.stderr))


def test_maps(work):
    data,expected = workload()
    for arch,runner in TARGETS:
        images = []
        for opt in (False,True):
            path = compile_task(work,arch,PROGRAM,opt)
            images.append(path.read_bytes())
            execute([path],runner,expected,data)
            language(work,arch,runner,opt)
            queries(work,arch,runner,opt)
            example(work,arch,runner,opt)
        protect(work,arch,runner,images)
        print(arch,"8192 map operations per profile, 14985 bulk lookups, ownership and guarded capacities passed")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        test_maps(Path(tmp))

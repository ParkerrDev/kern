"""Exercise scalar decimal conversion and the exact integer representation boundary."""
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile

from call_registers import TARGETS
from loop_registers import ROOT, execute, require
from slices import compile_task


PROGRAM = """task {
  buf data[4194304];
  buf out[2097152];
  proc field(i,j) {
    borrow input=data {
      try let value=parse64(input,i+1,input[i]) else {
        store64(out,j,u64(errno()));
        return 0;
      }
      return value;
    }
  }
  proc main() {
    var size=0;
    var more=1;
    while more!=0 {
      let n=read(0,data,size,len(data)-size);
      size=size+n;
      if n==0 {more=0;}
    }
    var i=0;
    var j=0;
    while i<size {
      store64(out,j+8,bitcast_u64(field(i,j)));
      i=i+32;
      j=j+16;
    }
    write(1,out,0,j);
    return 0;
  }
}"""

BITS = """task {
  buf data[65536];
  proc main() {
    var n=0;
    while n<len(data) {
      let got=read(0,data,n,len(data)-n);
      if got==0 { return 1; }
      n=n+got;
    }
    var i=0;
    while i<n {
      let x=load64(data,i);
      let v=bitcast_i64(x);
      if bitcast_u64(v)!=x { return 2; }
      if bitcast_i64(bitcast_u64(v))!=v { return 3; }
      number(1,v);
      byte(1,10);
      i=i+8;
    }
    return 0;
  }
}"""

ORDER = """layout Names { parse64:i64, bitcast_u64:u64, bitcast_i64:i64 }
task {
  buf text[8];
  buf row:Names[1];
  proc pos(n) {number(1,n);return n;}
  proc main() {
    text[3]=45;
    text[4]=55;
    text[5]=53;
    borrow data=text {
      try let value=parse64(data,pos(3),pos(3)) else { return errno(); }
      row[0].parse64=value;
      row[0].bitcast_u64=bitcast_u64(row[0].parse64);
      row[0].bitcast_i64=bitcast_i64(row[0].bitcast_u64);
      number(1,row[0].bitcast_i64);
      number(1,parse64(data,4,2));
    }
    return 0;
  }
}"""


def cases():
    yield from (b"", b"-", b"0", b"-0", b"-22", b"-75", b"+9", b"12\n", b" \t", b"9"*31)
    for sign in (b"",b"-"):
        for offset in range(-16,17):
            yield sign+str(2**63+offset).encode()
        for width in range(1,21):
            yield sign+b"0"*width
            yield sign+b"9"*width
        # Every byte in every digit position, including the seam between
        # overlapping loads, both exact blocks and every scalar prefix.
        for width in (1,7,8,9,12,15,16,17,18,19):
            digits = (b"1234567890"*2)[:width]
            for i in range(width):
                for b in range(256):
                    yield sign+digits[:i]+bytes([b])+digits[i+1:]
    rng = random.Random(839205)
    for _ in range(8192):
        value = rng.randrange(-(1<<63),1<<63)
        yield str(value).encode()
        width = rng.randrange(1,20)
        yield str(rng.randrange(10**width)).zfill(width).encode()


def vectors():
    request,expected = bytearray(),bytearray()
    for token in cases():
        request.extend(struct.pack("<B31s",len(token),token))
        if not re.fullmatch(rb"-?[0-9]{1,19}",token):
            result = (22,0)
        else:
            n = int(token)
            result = (0,n) if -(1<<63)<=n<(1<<63) else (75,0)
        expected.extend(struct.pack("<qq",*result))
    require(len(request)<=4194304,"fixture capacity")
    return bytes(request),bytes(expected)


def rejects(work,arch,runner,opt):
    for error,body in (
        (b"E10","number(1,parse64(b,0u,2));"),
        (b"E10","number(1,parse64(b,0,true));"),
        (b"E12","number(1,parse64(b,0,2)+1u);"),
        (b"E12","number(1,bitcast_i64(0));"),
        (b"E12","number(1,bitcast_u64(0u));"),
        (b"E12","number(1,bitcast_i64(true));"),
        (b"E12","number(1,bitcast_u64(f64(1)));"),
        (b"E78","try parse64(b,0,1) else {return 3;}"),
        (b"E78","try let v=parse64(b,0,1) else {number(1,errno());} number(1,v);"),
        (b"E96","borrow var x=b {number(1,parse64(b,0,1)); x[0]=4;}")):
        compile_task(work,arch,"task {buf b[32];proc main(){"+body+"return 0;}}",opt,error)
    for decl in ("map32 b[8]","words b[8]","buf b:Row[8]"):
        source="layout Row {v:u8} task {"+decl+";proc main(){return parse64(b,0,1);}}"
        compile_task(work,arch,source,opt,b"E74")
    for body in ("number(1,parse64(b,0,0));","number(1,parse64(b,0,1));",
                 "number(1,i64(bitcast_u64(-1)));","number(1,u64(bitcast_i64(9223372036854775808u)));",
                 "try let v=parse64(b,32,1) else {return 1;} number(1,v);",
                 "try let v=parse64(b,-1,0) else {return 1;} number(1,v);",
                 "try let v=parse64(b,0,-1) else {return 1;} number(1,v);"):
        code="task {buf b[32];proc main(){b[0]=45;if b[0]!=45 {return 9;}"+body+"return 0;}}"
        execute([compile_task(work,arch,code,opt)],runner,None)


def example(work,arch,runner,opt):
    path = compile_task(work,arch,(ROOT/"examples/pack64.kn").read_text(),opt)
    limits = (-(1<<63),-75,-22,0,(1<<63)-1)
    for args,code,out,err in (
        ([],0,b"",b""), (list(map(str,limits)),0,struct.pack("<5q",*limits),b""),
        (["-0","0009"],0,struct.pack("<qq",0,9),b""),
        (["2","9"*19],3,b"",b"integer out of range\n"),
        (["1","-","3"],2,b"",b"invalid decimal field\n"),
        (["1","9"*21],2,b"",b"field too long\n"),
        (["0"]*8192,0,bytes(65536),b""),
        (["0"]*8193,2,b"",b"too many integers\n")):
        r = subprocess.run([*runner,path,*args],capture_output=True,timeout=15)
        require((r.returncode,r.stdout,r.stderr)==(code,out,err),(arch,len(args),r.returncode,r.stderr))


def test_decimal(work):
    data,expected = vectors()
    bits = random.Random(88093).randbytes(65504)+struct.pack("<4Q",0,2**63-1,2**63,2**64-1)
    signed = b"".join(f"{s}\n".encode() for (s,) in struct.iter_unpack("<q",bits))
    for arch,runner in TARGETS:
        for opt in (False,True):
            execute([compile_task(work,arch,PROGRAM,opt)],runner,expected,data)
            execute([compile_task(work,arch,BITS,opt)],runner,signed,bits)
            execute([compile_task(work,arch,ORDER,opt)],runner,b"33-7575")
            rejects(work,arch,runner,opt)
            example(work,arch,runner,opt)
        print(arch,len(data)//32,"decimal fields and 8192 bitcasts per profile, error and CLI checks passed")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        test_decimal(Path(tmp))

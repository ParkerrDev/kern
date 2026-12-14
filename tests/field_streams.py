"""Independent grammar, error ordering and whole-buffer checks for parse64s."""
from pathlib import Path
from random import Random
import re
from struct import pack
import subprocess
import tempfile

from call_registers import TARGETS
from loop_registers import ROOT, execute, require
from slices import compile_task

PROGRAM = """task {
  buf packets[16777216];
  buf result[512];
  buf replies[8519680];
  proc parse(i) {
    let n=bitcast_i64(load64(packets,i));
    let sep=bitcast_i64(load64(packets,i+8));
    let at=bitcast_i64(load64(packets,i+16));
    borrow input=packets {
      borrow var output=result {
        try let end=parse64s(output,at,input,i+24,n,sep) else {return -errno();}
        return end;
      }
    }
  }
  proc main() {
    var size=0;
    var more=1;
    while more!=0 {
      let n=read(0,packets,size,len(packets)-size);
      size=size+n;
      if n==0 {more=0;}
    }
    var i=0;
    var j=0;
    while i<size {
      copybytes(result,0,packets,i+512,512);
      store64(replies,j,bitcast_u64(parse(i)));
      copybytes(replies,j+8,result,0,512);
      i=i+1024;
      j=j+520;
    }
    write(1,replies,0,j);
    return 0;
  }
}"""

ORDER = """layout Names { parse64s:i64 }
task {
  buf a[9];
  buf b[4];
  buf c[9];
  buf names:Names[1];
  proc pos(n) {number(1,n);return n;}
  proc main() {
    b[1]=45;
    b[2]=55;
    b[3]=33;
    let n=parse64s(a,pos(1),b,pos(1),pos(3),pos(33));
    names[0].parse64s=parse64s(c,parse64s(a,1,b,0,0,0),b,1,3,33);
    number(1,n);
    number(1,names[0].parse64s);
    number(1,sum64(a,1,8));
    number(1,sum64(c,1,8));
    return 0;
  }
}"""


def reference(raw,sep,at,before):
    if not 0<=sep<=255 or sep in b"-0123456789":
        return -22,before
    *parts,tail = raw.split(bytes([sep]))
    if tail:
        return -22,before
    words = bytearray()
    for field in parts:
        if re.fullmatch(rb"-?[0-9]{1,19}",field) is None:
            return -22,before
        number = int(field)
        if not -2**63 <= number < 2**63:
            return -75,before
        words.extend(pack("<q",number))
    end = at+len(words)
    if end>len(before):
        return -28,before
    return end,before[:at]+words+before[end:]


def cases():
    for sep in (*range(256),-1,256,-2**63,2**63-1):
        yield b"",sep,512
        yield (b"-9"+bytes([sep%256]))*48,sep,1
    for pad in range(32):
        prefix = b"9\n"*pad
        if pad%2:
            prefix += b"-1\n"
        for token in (b"",b"-",b"-0",b"1-1",b"00-",b"1"*20,b"9"*19,b"9"*18+b"x",
                      b"9223372036854775807",b"-9223372036854775808",b"9223372036854775808",
                      b"-9223372036854775809",b"9223372036854776000",b"9223372036854700000",
                      b"9223371999999999999",b"9223372100000000000"):
            for tail in (b"\n",b"\n1\n"*8,b"\n!",b"\ninvalid\n",b"\n"+b"9"*19+b"\n"):
                yield prefix+token+tail,10,pad
    for n in range(1,122):
        for at in (0,1,7,8,511,512):
            yield b"7;"*n,59,at
    rng = Random(297741)
    for i in range(7500):
        sep = rng.choice([0,1,10,32,44,46,47,58,127,128,254,255])
        mark = bytes([sep])
        raw = bytearray()
        for _ in range(rng.randrange(1,23)):
            width = rng.randrange(1,20)
            v = rng.randrange(min(10**width,2**63))
            raw += rng.choice([b"-",b""])+str(v).zfill(width).encode()+mark
        if i%2:
            raw[rng.randrange(len(raw))] = rng.choice([45,sep,rng.randrange(256)])
        yield bytes(raw),sep,rng.choice([i%32,512-8*raw.count(mark),rng.randrange(513)])


def vectors():
    rng = Random(6103)
    request,reply = bytearray(),bytearray()
    for raw,sep,at in cases():
        require(len(raw)<=488 and 0<=at<=512,"invalid fixture")
        before = rng.randbytes(512)
        status,after = reference(raw,sep,at,before)
        request.extend(pack("<qqq488s",len(raw),sep,at,raw)+before)
        reply.extend(pack("<q",status)+after)
    require(len(request)<=16777216,"packet capacity")
    return bytes(request),bytes(reply)


def effects(work,arch,runner,opt):
    # Record both effects through a second procedure. Even an empty
    # conversion must respect the loans at the outer call site.
    header = """task {
      buf a[32];
      buf b[32];
      proc decode() { return parse64s(a,0,b,0,0,10); }
      proc outer() { return decode(); }
      proc main() {
    """
    for loan in ("borrow held=a", "borrow var held=a", "borrow var held=b"):
        body = loan+" {number(1,outer()+held[0]);} return 0;}}"
        compile_task(work,arch,header+body,opt,b"E98")
    body = "borrow held=b {number(1,outer()+held[0]);} return 0;}}"
    execute([compile_task(work,arch,header+body,opt)],runner,b"0")


def rejects(work,arch,runner,opt):
    header = "task {buf a[32];buf b[32];proc main(){"
    for code,body in (
        (b"E74","number(1,parse64s(a,0,a,0,2,10));"),
        (b"E74","borrow var c=a {borrow var d=c {number(1,parse64s(d,0,d,0,2,10));}}"),
        (b"E96","borrow var c=b {number(1,parse64s(a,0,b,0,2,10));c[1]=0;}"),
        (b"E97","borrow c=a {number(1,parse64s(c,0,b,0,2,10));}"),
        (b"E10","number(1,parse64s(a,0,b,0,2,10u));"),
        (b"E78","try parse64s(a,0,b,0,2,10) else {return 1;}")):
        compile_task(work,arch,header+body+"return 0;}}",opt,code)
    for args in ("a,-1,b,0,0,0","a,33,b,0,0,0","a,0,b,1,32,0","a,0,b,-1,0,0",
                 "a,0,b,33,0,0","a,0,b,1,-1,0","a,0,b,1,9223372036854775807,0"):
        body="try let n=parse64s("+args+") else {return 0;} return n;"
        execute([compile_task(work,arch,header+body+"}}",opt)],runner,None)
    for args in ("a,0,b,0,1,10","a,0,b,0,0,45","a,32,b,0,2,0"):
        body="b[0]=49;return parse64s("+args+");"
        execute([compile_task(work,arch,header+body+"}}",opt)],runner,None)


def test_streams(work):
    data,expected = vectors()
    for arch,runner in TARGETS:
        for opt in (False,True):
            execute([compile_task(work,arch,PROGRAM,opt)],runner,expected,data)
            execute([compile_task(work,arch,ORDER,opt)],runner,b"1133399-7-7")
            effects(work,arch,runner,opt)
            rejects(work,arch,runner,opt)
            exe = compile_task(work,arch,(ROOT/"examples/sumtext.kn").read_text(),opt)
            for text,status,out,err in (
                (b"",0,b"0\n",b""),(b"1\n"*32768,0,b"32768\n",b""),
                (b"1\n"*32768+b"9",2,b"",b"input exceeds 65536 bytes\n"),
                (b"9223372036854775807\n-9223372036854775808\n",0,b"-1\n",b""),
                (b"9223372036854775807\n1\n-1\n",3,b"",b"signed sum overflow\n"),
                (b"9223372036854775808\n",3,b"",b"integer out of range\n"),
                (b"1\n2",2,b"",b"expected one decimal integer and LF per line\n")):
                run = subprocess.run([*runner,exe],input=text,capture_output=True,timeout=10)
                require((run.returncode,run.stdout,run.stderr)==(status,out,err),
                        (arch,len(text),run.returncode,run.stderr))
        print(arch,len(data)//1024,"streams per profile, atomicity, borrow and CLI checks passed")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        test_streams(Path(tmp))

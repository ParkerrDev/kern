"""Direct probes, tag transitions, packed fields and checked literal shifts."""
from pathlib import Path
import random
import struct
import tempfile

from call_registers import TARGETS
from loop_registers import HIGH, LOW, execute, require
from slices import compile_task

MASK = 2**32-1
SELECT = """task {
  buf input[32];
  map32 table[4];
  proc show(key) {
    number(1,get32(table,key,-4294967296));byte(1,10);
    try let v=get32(table,key) else {number(1,-errno());byte(1,10);return 0;}
    number(1,v);byte(1,10);return 0;
  }
  proc attempt(){try put32s(table,input,24,1,8) else {return errno();}return 0;}
  proc main(){
    if read(0,input,0,32)!=32 {return 1;}
    show(0);show(3);
    put32(table,3,0);
    put32s(table,input,0,1,8);
    show(3);show(7);show(0);
    put32s(table,input,8,1,8);
    show(7);show(0);show(4);
    put32(table,0,0);
    put32s(table,input,16,1,8);
    show(7);show(0);show(11);
    number(1,attempt());byte(1,10);
    show(7);show(0);show(4);
    reset32(table,4);
    put32s(table,input,24,1,8);
    put32(table,0,0);
    show(0);show(4);show(3);
    number(1,count32(table));byte(1,10);
    return 0;
  }
}"""


def transitions(work,arch,runner,opt):
    # A zero payload at key 3, its replacement, then displacement across
    # the end of the table, including the tagged (0,0) pair at slot 1.
    rows = [(3,MASK),(7,57),(11,19),(4,12)]
    values = [None,None,MASK,None,None,57,None,None,57,0,19]
    def output(vals):
        return b"".join(b"-4294967296\n-2\n" if v is None else (str(v)+"\n").encode()*2 for v in vals)
    expected = output(values)+b"28\n"+output([57,0,None,0,12,None])+b"2\n"
    data = b"".join(struct.pack("<II",*row) for row in rows)
    execute([compile_task(work,arch,SELECT,opt)],runner,expected,data)


def shifts(work,arch,runner,opt):
    rng = random.Random(80361)
    values = [LOW,LOW+1,-2**32,-1,0,1,MASK,2**32,HIGH]+[rng.randrange(LOW,HIGH+1) for _ in range(55)]
    exprs = [f"{op}({arg},{n})" for n in range(64) for op,arg in
             (("shr","x"),("ushr","x"),("shr","y"),("ushr","y"))]
    exprs.extend(("bit(x,4294967295)","bit(y,4294967295u)","bit(x,4294967296)",
                  "bit(x,4294967294)","shr(bit(x,4294967295),31)","shr(x,one())"))
    code = """task {buf data[512]; var calls;
        proc one(){calls=calls+1;return 1;}
        proc main(){
          if read(0,data,0,512)!=512 {return 2;}
          var i=0;
          while i<512 {
            let y=load64(data,i);let x=bitcast_i64(y);
    """ + "".join(f"number(1,{e});byte(1,10);" for e in exprs) + """
            i=i+8;
          }
          number(1,calls);byte(1,10);return 0;
        }}"""
    out = []
    for x in values:
        y = x%(1<<64)
        for n in range(64):
            out.extend((x>>n,x if n==0 else y>>n,y>>n,y>>n))
        out.extend((x&MASK,y&MASK,x&(MASK+1),x&(MASK-1),(x&MASK)>>31,x>>1))
    out.append(len(values))
    program = compile_task(work,arch,code,opt)
    execute([program],runner,"".join(f"{x}\n" for x in out).encode(),struct.pack("<64q",*values))
    if opt:
        image = program.read_bytes()
        if arch=="x86_64":
            ops = [bytes.fromhex(x) for x in ("48 c1 f8 1f","48 c1 e8 1f","89 c0")]
        else:
            ops = [struct.pack("<I",x) for x in (0x935ffc00,0xd35ffc00,0x2a0003e0)]
        require(all(op in image for op in ops),(arch,"missing literal forms"))
    for count in (-1,64,65,2048,2**32,2**63-1):
        for op in ("shr","ushr"):
            text = "task {proc main(){return "+op+"(-5,"+str(count)+");}}"
            execute([compile_task(work,arch,text,opt)],runner,None)


def test_direct(work):
    for arch,runner in TARGETS:
        for opt in (False,True):
            transitions(work,arch,runner,opt)
            shifts(work,arch,runner,opt)
        print(arch,"both profiles passed map transitions, 16768 field results and 12 rejected shifts per profile")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=Path("build").resolve()) as tmp:
        test_direct(Path(tmp))

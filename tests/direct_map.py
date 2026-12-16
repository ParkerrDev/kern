"""Direct probes, tag transitions, packed fields and checked literal shifts."""
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from call_registers import TARGETS
from loop_registers import HIGH, LOW, TRAP, execute, require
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


def scalar_keys(work,arch,runner,opt):
    # The same zero key can be absent, displaced, reset and replaced.
    # Every literal size is exercised on a hit and a miss.
    defaults = (LOW,-4294967296,-2147483648,-34,-2,0,2147483647,2147483648,MASK,HIGH)
    calls = "".join(f"number(1,get32(t,load32(bufin,i+1),{v}));byte(1,10);" for v in defaults)
    code = """task {
      map32 t[8]; buf bufin[21]; buf bufout[8];
      proc probe(i){
        CALLS
        let n=get32(t,bit(load32(bufin,i+1),4294967295),-1);
        store32(bufout,1,bit(n,4294967295));
        number(1,load32(bufout,1));byte(1,10);return 0;
      }
      proc main(){
        if read(0,bufin,0,21)!=21 {return 1;}
        probe(0);put32(t,1,4294967295);probe(4);probe(8);
        put32(t,7,22);put32(t,15,0);put32(t,0,45);
        probe(0);probe(12);probe(16);probe(8);
        put32(t,0,0);probe(0);reset32(t,8);probe(0);return 0;
      }
    }""".replace("CALLS",calls)
    expected = []
    for value in (None,MASK,None,45,22,0,None,0,None):
        expected.extend(defaults if value is None else [value]*len(defaults))
        expected.append(MASK if value is None else value)
    path = compile_task(work,arch,code,opt)
    execute([path],runner,"".join(f"{n}\n" for n in expected).encode(),b"!" + struct.pack("<5I",0,1,9,7,15))
    if opt and arch=="x86_64":
        image = path.read_bytes()
        # CMP uses the index before MOV overwrites EAX. CMOVNE reads all of R10.
        for op in ("39 54 c7 10 8b 44 c7 14 49 0f 45 c2", "48 89 c2 49 c7 c2",
                   "48 89 c2 49 ba", "48 89 c1 8b 85"):
            require(bytes.fromhex(op) in image,("missing scalar form",op))


def high_words(work,arch,runner,opt):
    rng = random.Random(91027)
    values = [LOW,LOW+1,-2**32-1,-2**32,-1,0,1,MASK,2**32,HIGH]
    values += [rng.randrange(LOW,HIGH+1) for _ in range(54)]
    # Compare signed and logical reads on the same frame value. The
    # neighboring counts must retain their own shift semantics.
    terms = [f"7-shr(x,{i})" for i in (31,32,33)] + [
        "7+ushr(x,32)", "9*shr(x,32)", "9*ushr(x,32)", "shr(x,32)+ushr(x,32)"]
    constants = (-2**31,-129,-128,-1,0,1,127,128,2**31-1)
    for c in constants:
        terms.extend((f"({c})+shr(x,32)",f"({c})+ushr(x,32)",
                      f"({c})*shr(x,32)",f"({c})*ushr(x,32)"))
    body = "".join(f"number(1,{term});byte(1,10);" for term in terms)
    code = """task {buf a[512];
      proc main(){
        if read(0,a,0,512)!=512 {return 2;}
        var i=0;
        while i<512 {
          let x=bitcast_i64(load64(a,i));
          BODY
          i=i+8;
        }
        return 0;
      }
    }""".replace("BODY",body)
    expected = []
    for x in values:
        high = x >> 32
        unsigned = high & MASK
        expected.extend(7-(x >> i) for i in (31,32,33))
        expected.extend((7+unsigned,9*high,9*unsigned,high+unsigned))
        for c in constants:
            expected.extend((c+high,c+unsigned,c*high,c*unsigned))
    program = compile_task(work,arch,code,opt)
    execute([program],runner,"".join(f"{x}\n" for x in expected).encode(),struct.pack("<64q",*values))
    if opt and arch=="x86_64":
        image = program.read_bytes()
        for opcode in ("48 63 8d","8b 8d","48 c1 f9 1f","48 c1 f9 21",
                       "48 8d 41 80","48 8d 81 80 00 00 00",
                       "48 6b c1 7f","48 69 c1 00 00 00 80"):
            require(bytes.fromhex(opcode) in image,("high word encoding",opcode))


def narrow_checks(work,arch,runner,opt):
    def task(body):
        return compile_task(work,arch,"""task {
          map32 t[4];buf a[8];
          proc mark(){byte(1,88);return 3;}
          proc main(){store32(a,0,4294967295);let x=9223372036854775807;
            if argc()==3 {number(1,x);number(1,count32(t));return mark();}
            BODY return 0;}
        }""".replace("BODY",body),opt)

    # Recover valid addresses from negative bases. Include both sides
    # of the signed byte cutoff and both ends of the legal store range.
    for delta in (0,1,6,127,128):
        program = task(f"let i={-delta};let j={4-delta};"
                       f"store32(a,i+{delta},bit(x,4294967295));"
                       f"store32(a,j+{delta},bit(i,4294967295));"
                       "number(1,load32(a,0));byte(1,10);number(1,load32(a,4));")
        execute([program],runner,f"{MASK}\n{-delta & MASK}".encode())
        if opt and arch=="x86_64" and delta in (1,6,127):
            marker = bytes.fromhex("48 83 c1")+bytes([delta])+bytes.fromhex("8b 85")
            require(program.read_bytes().count(marker)==2,("store offset encoding",delta))
    for base in ("-2","4","9223372036854775807"):
        execute([task(f"let i={base};store32(a,i+1,bit(x,4294967295));")],runner,None)
    execute([task("store32(a,x+1,bit(mark(),4294967295));")],runner,None)
    run = subprocess.run([*runner,task("let i=4;store32(a,i+1,bit(mark(),4294967295));")],
                         capture_output=True,timeout=15)
    require((run.returncode,run.stdout,run.stderr)==(2,b"X",TRAP),"store RHS order")
    for wide in ("load32(a,0)+1","bit(-1,-1)","bit(-1,4294967296)",
                 "bit(-1,4294967295)+1","shr(-1,32)","-load32(a,0)","bit(-1,-2147483648)"):
        for op in (f"store32(a,0,{wide});",f"number(1,get32(t,{wide},0));"):
            execute([task(op)],runner,None)
    execute([task("let y=-4294967296;number(1,1+shr(y,32));byte(1,10);"
                  "number(1,x-ushr(y,32));byte(1,10);number(1,bit(x,y));")],runner,
            f"0\n{HIGH-MASK}\n{HIGH-MASK}".encode())
    for op in ("number(1,load32(a,x+1));","number(1,load64(a,x+7));",
               "number(1,x+shr(x,32));","number(1,x+ushr(x,32));",
               "let y=-1;number(1,x-shr(y,32));","number(1,x*ushr(x,32));",
               "number(1,get32(t,load32(a,5),mark()));",
               "number(1,9223372036854775807+shr(x,32));",
               "number(1,(x+0)+shr(x,32));",
               "let y=-1;number(1,2147483649*ushr(y,32));",
               "let y=-1;number(1,2147483647*ushr(y,30));",
               "store32(a,x+1,mark());"):
        execute([task(op)],runner,None)
    # An invalid key is checked after fallback evaluation. A failed key
    # expression above must still fail before any fallback side effect.
    run = subprocess.run([*runner,task("number(1,get32(t,load32(a,0)+1,mark()));")],
                         capture_output=True,timeout=15)
    require((run.returncode,run.stdout,run.stderr)==(2,b"X",TRAP),"fallback order")
    execute([task("put32(t,1,7);number(1,get32(t,1,mark()));"
                  "number(1,get32(t,2,mark()));")],runner,b"X7X3")


def test_direct(work):
    for arch,runner in TARGETS:
        for opt in (False,True):
            transitions(work,arch,runner,opt)
            scalar_keys(work,arch,runner,opt)
            narrow_checks(work,arch,runner,opt)
            high_words(work,arch,runner,opt)
            shifts(work,arch,runner,opt)
        print(arch,"both profiles passed map transitions, 2752 high words, 16768 field results and 12 rejected shifts per profile")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=Path("build").resolve()) as tmp:
        test_direct(Path(tmp))

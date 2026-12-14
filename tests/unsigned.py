"""Check the unsigned arithmetic model, emitted instructions and type boundaries."""
from itertools import product
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MAX = 2**64-1
HIGH = MAX//2
TRAP = b"kern: task failed (I/O, range or overflow)\n"
OPS = (
    ("x+y", lambda x,y: x+y), ("x-y", lambda x,y: x-y), ("x*y", lambda x,y: x*y),
    ("x/y", lambda x,y: x//y if y else -1), ("x%y", lambda x,y: x%y if y else -1),
    ("bit(x,y)", lambda x,y: x&y), ("bor(x,y)", lambda x,y: x|y),
    ("bxor(x,y)", lambda x,y: x^y), ("bnot(x)", lambda x,y: MAX^x),
    ("wrap_add(x,y)", lambda x,y: (x+y)&MAX), ("wrap_sub(x,y)", lambda x,y: (x-y)&MAX),
    ("wrap_mul(x,y)", lambda x,y: (x*y)&MAX),
    ("shl(x,i64(y))", lambda x,y: x<<y if y<64 else -1),
    ("shr(x,i64(y))", lambda x,y: x>>y if y<64 else -1),
    ("ushr(x,i64(y))", lambda x,y: x>>y if y<64 else -1),
    ("u64(i64(x))", lambda x,y: x if x<=HIGH else -1),
)
COMPARE = (("==",int.__eq__), ("!=",int.__ne__), ("<",int.__lt__), (">",int.__gt__),
           ("<=",int.__le__), (">=",int.__ge__))


def require(ok, info):
    if not ok:
        raise AssertionError(info)


def replay(work):
    lean = Path(shutil.which("lean")).resolve()
    name = "Unsigned"
    source = (ROOT/"proofs/Unsigned.lean").read_text()
    props = re.findall(r"^theorem (\w+)",source,re.M)
    axioms = {
        "": ["modular", "order"],
        "propext": ["multiplication", "division", "logical", "left"],
        "propext, Quot.sound": ["addition", "subtraction"],
        "propext, Classical.choice, Quot.sound": ["masks", "conversion", "count", "slice"],
    }
    require(sorted(props)==sorted(p for group in axioms.values() for p in group), props)
    audit = "".join(f"#print axioms {name}.{p}\n" for p in props)
    (work/"Unsigned.lean").write_text(source + audit)
    opts = dict(cwd=work, env=dict(os.environ, LEAN_PATH=str(work)), text=True, timeout=60)
    log = subprocess.check_output([lean,"-j1","-t0","-DwarningAsError=true","-o","Unsigned.olean",
                                   "Unsigned.lean"], **opts)
    for deps, group in axioms.items():
        tail = f"depends on axioms: [{deps}]" if deps else "does not depend on any axioms"
        for prop in group:
            require(f"'{name}.{prop}' {tail}" in log.splitlines(), (prop,log))
    log = subprocess.check_output([lean.with_name("leanchecker"), "-v", name], stderr=subprocess.STDOUT, **opts)
    require("replaying Unsigned" in log, "no kernel replay")
    print(len(props), "unsigned theorems replayed")


def program():
    arms = [f"if op=={i} {{ return {expr}; }}" for i,(expr,_) in enumerate(OPS)]
    arms += [f"if op=={len(OPS)+i} {{ return match x{op}y {{ true:1u, false:0u }}; }}"
             for i,(op,_) in enumerate(COMPARE)]
    return """task {
      buf data[17];
      words table:u64[2];
      var latest:u64;
      proc evaluate(op:i64,x:u64,y:u64):u64 {
        """+"\n".join(arms)+"""
        return 0u;
      }
      proc main() {
        while true {
          let n=read(0,data,0,len(data));
          if n==0 { return 0; }
          if n!=17 { return 1; }
          table[1]=load64(data,9);
          latest=evaluate(data[0],load64(data,1),table[1]);
          store64(data,3,latest);
          write(1,data,3,8);
          number(1,latest);
          byte(1,10);
        }
        return 0;
      }
    }
"""


def requests():
    rng = random.Random(0x1a083)
    edges = [0,1,2,7,31,32,63,64,2**32-1,2**32,HIGH,HIGH+1,MAX-1,MAX]
    pairs = [*product(edges,repeat=2), *((rng.getrandbits(64),rng.getrandbits(64)) for _ in range(96))]
    for i in range(64):
        pairs.extend([(MAX>>i,i), ((MAX>>i)+1 if i else MAX,i)])
    data, reply, errors = bytearray(), bytearray(), []
    for op,(_,func) in enumerate(OPS+COMPARE):
        failures = []
        for x,y in pairs:
            raw = struct.pack("<BQQ",op,x,y)
            value = int(func(x,y))
            if 0 <= value <= MAX:
                data.extend(raw)
                reply.extend(struct.pack("<Q",value)+f"{value}\n".encode())
            else:
                failures.append(raw)
        # Run isolated failing processes. Always include both domain endpoints.
        if failures:
            errors.extend([failures[0],failures[-1],*rng.sample(failures,min(len(failures),14))])
    return bytes(data),bytes(reply),list(dict.fromkeys(errors))


def build(work, arch, code, error=None, tool="kern-cross"):
    src = work/"probe.kn"
    src.write_text(code)
    image = work/"probe"
    image.unlink(missing_ok=True)
    cmd = [ROOT/tool, "build", src,"--target",arch,"--io","--no-solver","-o",image]
    run = subprocess.run(cmd,capture_output=True,timeout=10)
    if error:
        require(run.returncode != 0 and error.encode() in run.stderr and not image.exists(),
                (code, error,run.stderr))
    else:
        require(run.returncode==0,(code,run.stderr))
    return image


def fail(command, packet=b""):
    run = subprocess.run(command, input=packet, capture_output=True, timeout=10)
    require((run.returncode,run.stdout,run.stderr)==(2,b"",TRAP),(packet,run))


def errors(work,arch,runner):
    for expr in ["u64(-1)","i64(9223372036854775808u)","shl(0u,-1)","shr(1u,64)","1u/0u",
                 "1u%0u","0u-1u",f"{MAX}u+1u",f"{MAX}u*2u","shl(2u,63)"]:
        fail([*runner,build(work,arch,"task { proc main() { number(1,"+expr+"); return 0; } }")])
    for n,start in [(7,0),(8,1),(16,-1),(17,10),(64,HIGH)]:
        for action in [f"number(1,load64(data,{start}));", f"store64(data,{start},0u);"]:
            code = f"task {{ buf data[{n}]; proc main() {{ {action} return 0; }} }}"
            fail([*runner,build(work,arch,code)])
    for bad, diag in [
        ("return 0u;","E10"), ("number(1,-1u);","E10"), ("number(1,18446744073709551616u);","E90"),
        ("number(1,0u+1);","E12"), ("number(1,bit(0,1u));","E12"), ("number(1,bnot(0));","E12"),
        ("number(1,shl(1u,1u));","E10"), ("number(1,wrap_mul(1,2));","E12"),
        ("number(1,match true {true:1u,false:1});","E12"),("number(1,u64(false));","E12"),
        ("if 0u==0 { return 0; }","E12"),("if 1u { return 0; }","E12"),
        ("byte(1,1u);","E10"), ("var w=0u; w=1;","E12"),
    ]:
        build(work,arch,"task { proc main() { "+bad+" return 0; } }",diag)
    for bad,diag in [
        ("proc main():u64 { return 0u; }","E76"),
        ("proc f(x:u64):u64 { return x; } proc main() { number(1,f(0)); return 0; }","E12"),
        ("proc f():u64 { return 0; } proc main() { return 0; }","E12"),
        ("var x:u32; proc main() { return 0; }","E89"),
        ("words w:u64[10]; proc main() { w[1]=0; return 0; }","E12"),
        ("words w:u64[10]; proc main() { try dirmeta(1,w) else { return 2; } return 0; }","E12"),
        ("buf b[10]; proc main() { store64(b,0,1); return 0; }","E12"),
    ]:
        build(work,arch,"task { "+bad+" }",diag)


def optimized(work,arch,runner):
    # Right operands in a register, a parameter, a spilled slot or an immediate.
    answers, calls, bodies = [], [], []
    for i,(name,func) in enumerate(OPS):
        if i not in (5,6,7,9,10):
            continue
        for j,right in enumerate(("y","argword","spill","37u","4294967295u","18446744073709551615u")):
            expr = name.replace(",y",","+right)
            body = f"""proc f{i}b{j}(argword:u64):u64 {{
              var x={HIGH+1}u; var y=3u; var k=0;
              let a=0u; let b=0u; let c=0u; let spill=5u;
              while k<1 {{
                if a+b+c+y+argword+spill!=15u {{ return 0u; }}
                x={expr}; k=k+1;
              }}
              return x;
            }}"""
            bodies.append(body)
            calls.append(f"number(1,f{i}b{j}(7u)); byte(1,10);")
            answers.append(str(func(HIGH+1,[3,7,5,37,4294967295,MAX][j])))
    source = "task {\n"+"\n".join(bodies)+"\nproc main() {\n"+"\n".join(calls)+"\nreturn 0; }\n}"
    for tool in ("kern-cross","build/kern-frame"):
        binary = build(work,arch,source,tool=tool)
        result = subprocess.check_output([*runner,binary],timeout=10,text=True)
        require(result.splitlines()==answers,(arch,tool,result))


def backend(work,arch,runner):
    binary = build(work,arch,program())
    required = ("4801c80f82","4829c80f82","48f7e10f82","31d248f7f1","498b8407","4989840f") if not runner else (
        "000001ab43000054","000001eb42000054","027cc19b","0008c19a","406860f8","406821f8")
    raw = binary.read_bytes()
    for code in required:
        require(bytes.fromhex(code) in raw,(arch,code))
    rows = subprocess.check_output([ROOT/"kern-cross","symbols",work/"probe.kn","--io","--target",arch])
    types = {s["name"]:s["type"] for s in map(json.loads,rows.splitlines())}
    require(all(types[k]=="u64" for k in ("table","latest","evaluate","x","y")),types)
    data,reply,failures = requests()
    with tempfile.TemporaryFile(dir=work) as stream:
        stream.write(data)
        stream.seek(0)
        run = subprocess.run([*runner,binary],stdin=stream,capture_output=True,timeout=30)
        require((run.returncode,run.stdout,run.stderr)==(0,reply,b""),(arch,len(run.stdout),run.stderr))
    for packet in failures:
        fail([*runner,binary],packet)
    errors(work,arch,runner)
    optimized(work,arch,runner)
    print(arch,len(data)//17,"exact arithmetic replies,",len(failures),"dynamic checked failures")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp)
        replay(work)
        backend(work,"x86_64",[])
        backend(work,"aarch64",["qemu-aarch64-static"])

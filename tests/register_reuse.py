"""Check register-only storage, recycling, indexed loads and source metadata."""
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile

from loop_registers import ROOT, compile_pair, execute, require

REGS = {"x86_64":"r8 r9 r10 r11 rdi rsi rbx r12 r13 r14".split(),
        "aarch64":"x9 x10 x11 x12 x13 x14 x4 x5 x6 x7".split()}
MASK = 2**64-1


def replay(work):
    lean = Path(shutil.which("lean")).resolve()
    text = (ROOT/"proofs/RegisterReuse.lean").read_text()
    names = ["covered","retire","acquire","update","source_ok","chain","retarget"]
    require(re.findall(r"^theorem (\w+)", text, re.M) == names, "unexpected proof inventory")
    audit = "".join(f"#print axioms RegisterReuse.{key}\n" for key in names)
    (work/"RegisterReuse.lean").write_text(text + audit)
    opts = dict(cwd=work, env=dict(os.environ, LEAN_PATH=str(work)), text=True, timeout=60)
    result = subprocess.check_output([lean, "-j1", "-t0", "-DwarningAsError=true", "-o",
                                      "RegisterReuse.olean", "RegisterReuse.lean"], **opts)
    for i, key in enumerate(names):
        allowed = "propext" if i < 4 else "propext, Quot.sound"
        require(f"'RegisterReuse.{key}' depends on axioms: [{allowed}]" in result.splitlines(), result)
    log = subprocess.check_output([lean.with_name("leanchecker"), "-v", "RegisterReuse"],
                                  stderr=subprocess.STDOUT, **opts)
    require("replaying RegisterReuse" in log, "missing kernel replay")
    print(len(names), "register lifetime and expression theorems replayed")


def compare(work, arch, src, expected):
    targets = compile_pair(work, arch, src)
    compiler = ROOT/"build/kern-mirror"
    dest = work/"prior"
    args = [work/"program.kn", "--io", "--no-solver", "--target", arch]
    subprocess.run([compiler,"build",*args,"-o",dest], check=True, timeout=10)
    execute([*targets,dest], [] if arch=="x86_64" else ["qemu-aarch64-static"], expected)
    rows = subprocess.check_output([ROOT/"kern-cross","symbols",*args],timeout=10)
    return {row["name"]:row for row in map(json.loads,rows.splitlines()) if row["owner"]=="f"}


def pressure(work, arch):
    # All initial bindings are live. The final declaration must spill.
    # A last read in an initializer then frees a register at the same level.
    decl = "".join(f"let x{i}={i+1};\n" for i in range(11))
    src = f"""task {{
      proc f(n) {{
        {decl}
        let y=x0+x10;
        var j=0;
        var total=0;
        while j<n {{
          let v0=x1+j;
          {" ".join(f"let v{k}=v{k-1}+1;" for k in range(1,28))}
          total=total+v27;
          j=j+1;
        }}
        return total+y+{"+".join(f"x{i}" for i in range(2,10))};
      }}
      proc main() {{ number(1,f(5)); return 0; }}
    }}"""
    answer = sum(2+i+27 for i in range(5))+12+sum(range(3,11))
    symbols = compare(work,arch,src,str(answer).encode())
    for i, reg in enumerate(REGS[arch]):
        row = symbols[f"x{i}"]
        require(row["register"]==reg and row["frame"] is None,row)
    require(symbols["y"]["register"]==REGS[arch][0], symbols["y"])
    require(symbols["x10"]["register"] is None and symbols["x10"]["frame"]==-88,symbols["x10"])
    require(all(symbols[f"v{i}"]["register"] is None for i in range(28)),"outer value lost")
    require(symbols["n"]["frame"]==16 and symbols["n"]["register"] is None,"parameter moved")


def recycle(work, arch):
    # The same slot is repeatedly a signed array index. A new binding
    # must invalidate the preceding bound.
    for index in (2,3,-1):
        src = f"""task {{
          buf b[3];
          proc f(n) {{
            var j=0;
            var total=0;
            while j<n {{
              let i=0;
              let x=b[i];
              {" ".join(f"let t{k}={k};" for k in range(6))}
              let nextIndex=i+({index});
              let y=b[nextIndex];
              total=total+x+y+t0+t1+t2+t3+t4+t5;
              j=j+1;
            }}
            return total;
          }}
          proc main() {{ number(1,f(2)); return 0; }}
        }}"""
        rows = compare(work,arch,src,b"30" if index==2 else None)
        require(rows["nextIndex"]["register"]==rows["i"]["register"],rows["nextIndex"])
        if index==2:
            # i and aH both hash to bucket 158. A later reference to aH
            # can delay reuse of i but must never make it expire sooner.
            other = src.replace("total=total+x", "let aH=5; total=total+aH+x")
            rows = compare(work,arch,other,b"40")
            require(rows["nextIndex"]["register"]!=rows["i"]["register"],rows["nextIndex"])


def chains(work, arch):
    values = random.Random(9847).sample(range(1,10**12),10)
    for i in range(10):
        # Reuse after the initial move is allowed. Reading the old
        # destination later in a noncommutative chain requires a temporary.
        j,k = (i+3)%10,(i+9)%10
        decl = " ".join(f"var x{m}={x}u;" for m,x in enumerate(values))
        for right in (i,k):
            value = (~((values[k] ^ values[j]) + values[j]) - values[right]) & MASK
            answer = value
            for m,x in enumerate(values):
                if m!=i:
                    answer ^= x
            tail = "".join(f"x{i}=bxor(x{i},x{m});" for m in range(10) if m!=i)
            src = f"""task {{
              proc f(n):u64 {{
                {decl}
                while n>0 {{
                  x{i}=wrap_sub(bnot(wrap_add(bxor(x{k},x{j}),x{j})),x{right});
                  {tail}
                  return x{i};
                }}
                return 0u;
              }}
              proc main() {{ number(1,f(1)); return 0; }}
            }}"""
            compare(work,arch,src,str(answer).encode())


def indexed(work, arch):
    for i in range(6):
        decl = " ".join(f"let t{m}={m};" for m in range(i))
        total = "".join(f"+t{m}" for m in range(i))
        for n,expression,result in [
                (2,"(n+b[j])*b[j]-b[j]",20), (5,"n/b[j]+n%b[j]",2),
                (2**63-1,"n+b[j]",None), (-(2**63),"n-b[j]",None)]:
            src = f"""task {{
              buf b[3]; words w:u64[3];
              proc f(n) {{
                {decl}
                var j=1;
                while j<2 {{
                  let init=w[j];
                  let a=wrap_sub(bor(1u,init),w[j]);
                  let x=wrap_add(bit(a,w[j]),w[j]);
                  let same=n==b[j];
                  if same {{return -1;}}
                  return {expression}+i64(bxor(x,w[j])){total};
                }}
                return 0;
              }}
              proc main() {{ b[1]=4; w[1]=8u; number(1,f({n})); return 0; }}
            }}"""
            compare(work,arch,src,None if result is None else str(result+sum(range(i))).encode())
            if arch=="x86_64":
                image = (work/"kern").read_bytes()
                reg = (0,1,2,3,7,6)[i] << 3
                rex = 2 if i < 4 else 0
                require(bytes([0x41+rex,0x0f,0xb6,0x8c,7+reg]) in image,("byte fusion",i))
                require(bytes([0x49+rex,0x2b,0x84,0xc7+reg]) in image,("word fusion",i))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp).resolve()
        replay(work)
        for target in REGS:
            for check in (pressure, recycle, chains, indexed):
                check(work, target)
            print(target, "49 programs agreed under frame, mirror and register allocation")

"""Check reuse across writes, joins, short circuits, scope exits and nested expressions."""
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile

from loop_registers import compile_pair, execute
from unsigned import ROOT, build, require


def replay(work):
    lean = Path(shutil.which("lean")).resolve()
    source = (ROOT/"proofs/TaskScalars.lean").read_text()
    axioms = {"": ["clear","record","kill","reuse","address","doubleRounding"], "propext": ["canonical"],
              "propext, Quot.sound": ["sticky","fitsSigned"],
              "propext, Classical.choice, Quot.sound": ["classify32","classify64","midpoint","roundChoice",
                                                        "high32","high64"]}
    props = re.findall(r"^theorem (\w+)",source,re.M)
    require(sorted(props)==sorted(p for group in axioms.values() for p in group),props)
    audit = "".join(f"#print axioms TaskScalars.{name}\n" for name in props)
    (work/"TaskScalars.lean").write_text(source+audit)
    opts = dict(cwd=work,env=dict(os.environ, LEAN_PATH=str(work)),text=True,timeout=90)
    out = subprocess.check_output([lean,"-j1","-t0","-DwarningAsError=true","-o","TaskScalars.olean",
                                   "TaskScalars.lean"],**opts)
    for allowed,names in axioms.items():
        phrase = f"depends on axioms: [{allowed}]" if allowed else "does not depend on any axioms"
        for name in names:
            require(f"'TaskScalars.{name}' {phrase}" in out.splitlines(),(name,out))
    log = subprocess.check_output([lean.with_name("leanchecker"),"-v","TaskScalars"],
                                  stderr=subprocess.STDOUT,**opts)
    require("replaying TaskScalars" in log,"missing replay")
    print(len(props),"index and scalar theorems replayed")


def bounds(work,arch,runner):
    for slot in range(6):
        names = [f"t{i}" for i in range(slot)]
        prefix = "".join(f"let {k}=0; " for k in names)
        total = "+".join(["x","y",*names])
        body = f"""task {{
          words w[5]; buf b[6]; words v[7];
          proc f(k) {{
            {prefix}var i=k;
            while i<5 {{
              let x=w[i];
              b[(i)]=42;
              v[i]=w[i]+b[i];
              let y=v[i];
              if y==42 {{return {total};}}
              i=i+1;
            }}
            return 0;
          }}
          proc main() {{ number(1,f(4)); return 0; }}
        }}"""
        pair = compile_pair(work,arch,body)
        execute(pair,runner,b"42")
        base = build(work,arch,body,tool="build/kern-narrow")
        require(pair[0].stat().st_size < base.stat().st_size,("no index reuse",slot,arch))
        execute([base],runner,b"42")

    # Each bad path must stop before the caller can print a result.
    tests = [
        "let x=w[i]; i=5; return w[i]+x;",
        "let x=w[i]; i=-1; w[i]=x; return 0;",
        "let x=w[i]; i=5; w[i]=w[i]+x; return 0;",
        "let x=w[i]; b[i]=256; return x;",
        "let x=w[i]; b[i]=-1; return x;",
        "let x=w[i]; return x+tiny[i];",
        "let x=w[i]; tiny[i]=x; return 0;",
        "i=5; if false { return w[i]; } return w[i];",
        "i=5; if false && w[i]==0 {return 1;} return w[i];",
        "i=5; if true || w[i]==0 {return w[i];} return 1;",
        "i=5; let x=match false {true:w[i],false:0}; return w[i]+x;",
        "i=5; return match false {true:w[i],false:w[i]};",
        "let x=w[i]; while w[i]==0 {i=i+1;} return x;",
        "let x=w[i]; if i==4 {i=i+1;} return w[i]+x;",
        "let x=w[i]; if i==3 {return x;} else {i=i+1;} return w[i];",
        "let x=w[i]; w[i]=w[i+1]+x; return 0;",
        "let x=w[i]; w[i]=x/0; return 0;",
        "let x=w[i]; b[i]=9223372036854775807-x+1; return 0;",
    ]
    for code in tests:
        source = """task {words w[5]; buf b[6]; words tiny[4];
          proc f() { var i=4; while i>=0 {""" + code + """} return -1; }
          proc main() {number(1,f()); return 0;} }"""
        # Kern also rejects unused task globals. Keep every declared array live.
        source = source.replace("var i=4;", "var i=4; if tiny[0]+b[0]+w[0]!=0 {return 9;}")
        execute(compile_pair(work,arch,source),runner,None)
    print(arch,"six index slots and",len(tests),"failure paths")


def extended(work,arch,runner):
    rng = random.Random(9351)
    cases = []
    for bank in range(6,13):
        for kind in ("bit","bor","bxor","wrap_add","wrap_sub"):
            terms = [rng.getrandbits(64) for _ in range(13)]
            decl = "".join(f"let t{i}={v}u; " for i,v in enumerate(terms))
            combine = {"bit":int.__and__,"bor":int.__or__,"bxor":int.__xor__,
                       "wrap_add":int.__add__,"wrap_sub":int.__sub__}[kind]
            right = terms[0]^terms[5]^terms[9]
            answer = combine(terms[bank],right) & (2**64-1)
            # Force both early and final returns, preserving argc across them.
            check = "+".join(f"i64(bit(t{i},0u))" for i in range(13))
            body = f"""task {{
              proc f(z):u64 {{
                {decl}
                while z>0 {{
                  if {check}==0 {{ return {kind}(t{bank},bxor(t0,bxor(t5,t9))); }}
                  return 1u;
                }}
                return 0u;
              }}
              proc main() {{
                number(1,f(1)); byte(1,10); number(1,f(0)); number(1,argc()); return 0;
              }}
            }}"""
            cases.append((body,f"{answer}\n01".encode()))
    for src,answer in cases:
        execute(compile_pair(work,arch,src),runner,answer)
    print(arch,len(cases),"extended bank and deferred operand checks")


def decimal(work,arch,runner):
    rng = random.Random(4191)
    tests = [0,1,9,10,-1,-10,-2**63,2**63-1,2**63,2**64-1]
    tests.extend(rng.randrange(-2**63,2**64) for _ in range(128))
    values = [str(v)+("u" if v>=2**63 or (v>=0 and i%2) else "") for i,v in enumerate(tests)]
    writes = "".join(f"p=putnum(b,p,{v}); b[p]=10; p=p+1;" for v in values)
    output = b"!"+b"".join(f"{v}\n".encode() for v in tests)
    source = "task {buf b["+str(len(output))+"]; proc main(){var p=1; b[0]=33;"+writes+"""
      write(1,b,0,p); return 0; }}"""
    execute(compile_pair(work,arch,source),runner,output)
    for off,n in ((-1,"0"),(7,"10"),(8,"1u"),(2**63-1,"1"),(0,"-9223372036854775808")):
        source = f"task {{buf b[8]; proc main(){{return putnum(b,{off},{n});}}}}"
        execute(compile_pair(work,arch,source),runner,None)
    print(arch,len(values),"decimal values and five bounds failures")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp).resolve()
        replay(work)
        for arch,runner in (("x86_64",[]),("aarch64",["qemu-aarch64-static"])):
            bounds(work,arch,runner)
            extended(work,arch,runner)
            decimal(work,arch,runner)

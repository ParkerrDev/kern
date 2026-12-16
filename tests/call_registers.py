"""Differential tests for caller saves, delayed store guards and x86 bit tests."""
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
import tempfile

from loop_registers import HIGH, LOW, ROOT, compile_pair, execute, require

LEAF = ROOT/"build/kern-leaf"
TARGETS = (("x86_64", []), ("aarch64", ["qemu-aarch64-static"]))


def replay(work):
    groups = {
        "propext": "restore untouched nested delayed rejected count ioSuccess",
        "propext, Quot.sound": "distinct bitTest entryStack",
        "propext, Classical.choice, Quot.sound": "homes safeStep",
        "": "wider ioTrap",
    }
    replay_model(work, "CallRegisters", groups)


def replay_model(work, model, groups):
    lean = Path(shutil.which("lean")).resolve()
    code = (ROOT/f"proofs/{model}.lean").read_text()
    names = {key: axioms for axioms, keys in groups.items() for key in keys.split()}
    require(sorted(names) == sorted(re.findall(r"^theorem (\w+)", code, re.M)), "proof inventory")
    (work/f"{model}.lean").write_text(code+"".join(f"#print axioms {model}.{n}\n" for n in names))
    opts = dict(cwd=work, env=dict(os.environ, LEAN_PATH=str(work)), text=True, timeout=60)
    logs = subprocess.check_output([lean, "-j1", "-t0", "-DwarningAsError=true", "-o",
                                    f"{model}.olean", f"{model}.lean"], **opts)
    for key, axioms in names.items():
        suffix = f"depends on axioms: [{axioms}]" if axioms else "does not depend on any axioms"
        require(f"'{model}.{key}' {suffix}" in logs.splitlines(), logs)
    log = subprocess.check_output([lean.with_name("leanchecker"), "-v", model],
                                  stderr=subprocess.STDOUT, **opts)
    require(f"replaying {model}" in log, "missing kernel replay")
    print(len(names), model, "theorems replayed")


def compare(work, arch, source, expected):
    images = compile_pair(work, arch, source)
    prior = work/"leaf"
    subprocess.run([LEAF,"build",work/"program.kn","--io","--no-solver","--target",arch,
                    "-o",prior], check=True, timeout=10)
    execute([*images,prior], dict(TARGETS)[arch], expected)
    return images[0].read_bytes(), prior.read_bytes()


def transfers(arch, width, load):
    result = bytearray()
    for i in range(min(10,width)):
        offset = -8*(i+1)
        if arch == "x86_64":
            reg = (8,9,10,11,7,6,3,12,13,14)[i]
            result.extend((72+4*(reg>=8),139 if load else 137,69+8*(reg%8),offset&255))
        else:
            reg = (9,10,11,12,13,14,4,5,6,7)[i]
            op = 0xf8400000 if load else 0xf8000000
            result.extend(struct.pack("<I",op | (offset&511)<<12 | 29<<5 | reg))
    return result


def calls(work, arch):
    # Both nested calls use every register in the first bank. The caller
    # has up to ten registers, two spilled locals and a saved left operand.
    for width in range(1,13):
        decl = "".join(f"let x{i}={i+7};" for i in range(width))
        total = "+".join(f"x{i}" for i in range(width))
        src = f"""task {{
          proc step(x) {{
            var i=0; var a=2; var b=3; var c=7; var d=11; var e=13;
            while i<2 {{ a=a+b; c=c+d; e=e+1; i=i+1; }}
            return x+a+c+e;
          }}
          proc add(x,y) {{ return x+y; }}
          proc f(k) {{
            {decl}
            while k>0 {{
              return k+add(step(x0),step(step(x{width-1})))+{total};
            }}
            return 0;
          }}
          proc main() {{ number(1,f(4)); return 0; }}
        }}"""
        expected = 4+7+(6+width)+3*(8+29+15)+sum(range(7,7+width))
        image, prior = compare(work,arch,src,str(expected).encode())
        save, load = (transfers(arch,width,direction) for direction in (False,True))
        length = 5 if arch=="x86_64" else 4
        pattern = re.escape(save) + b"."*length + re.escape(load)
        require(len(re.findall(pattern,image,re.S)) == 4, (arch,width,"unpaired transfers"))
        require(not re.search(pattern,prior,re.S), "unexpected control transfer")


def effects(work,arch):
    # Includes a deferred u64 operand, a direct call as the whole store
    # value, a pure import, a borrowed buffer and a callee with I/O.
    source = """fn identity(x)=x
    task {
      buf b[4]; var ticks;
      proc visit(v){ ticks=ticks+1; return v+1; }
      proc word(w:u64):u64{ return wrap_add(w,1u); }
      proc f(n){
        var i=0; var sum=0u;
        borrow var edit=b {
          while i<n {
            edit[i]=visit(identity(i));
            sum=wrap_add(sum,word(u64(edit[i])));
            i=i+1;
          }
        }
        return i64(sum)+ticks;
      }
      proc main(){ number(1,f(4)); return 0; }
    }"""
    compare(work, arch, source, b"18")
    compare(work, arch, source.replace("f(4)", "f(5)"), None)
    # Even a failed store must evaluate the RHS before trapping.
    source = source.replace("ticks=ticks+1;", "byte(1,65); ticks=ticks+1;").replace("f(4)", "f(5)")
    for path in compile_pair(work,arch,source):
        run = subprocess.run([*dict(TARGETS)[arch],path],capture_output=True,timeout=10)
        require((run.returncode,run.stdout,run.stderr)==(2,b"AAAAA",b"kern: task failed (I/O, range or overflow)\n"),run)


def increments(work, arch):
    for slot in range(6):
        decl = "".join(f"let a{k}={k};" for k in range(slot))
        use = "".join(f"+a{k}" for k in range(slot))
        for op,edge in (("+",HIGH),("-",LOW)):
            for init,body,answer in [
                    (edge,"",None), (0,f"data[i]=0; i={edge};",None),
                    (0,"data[i]=0;",1 if op=="+" else -1),
                    (0,"i=i+1; i=i-1; data[i]=0;",1 if op=="+" else -1),
                    (0,"data[i]=0; i=i+1; return data[i];",None)]:
                tail = "" if "return" in body else f"i=(i){op}(1); return i{use};"
                if not tail:
                    body = body.replace("return data[i]", "return data[i]"+use)
                src = f"""task {{words data[1];
                  proc f(){{ {decl}var i={init}; while true {{ {body}{tail} }} return data[0]; }}
                  proc main(){{number(1,f());return 0;}} }}"""
                expect = None if answer is None else str(answer+sum(range(slot))).encode()
                compare(work,arch,src,expect)


def shifts(work,arch):
    # Exercise all ten source registers, then all 32 parameter positions.
    for slot in range(10):
        value = (0xd4e071598cac93ef ^ (1<<slot))
        decl = "".join(f"let a{i}={i}u;" for i in range(slot))
        use = "".join(f"+a{i}" for i in range(slot))
        for count in (0,slot+1,63,64,-1):
            src = f"""task {{
                proc bits(n):u64 {{
                  {decl}let v={value}u;
                  while true {{
                    let a=bit(shr(v,n),1u);
                    let b=bit(ushr(v,n),1u);
                    return a+b{use};
                  }}
                  return 0u;
                }}
                proc main(){{ number(1,bits({count})); return 0; }}
            }}"""
            answer = None if not 0<=count<64 else str(2*((value>>count)&1)+sum(range(slot))).encode()
            image, prior = compare(work,arch,src,answer)
            if arch=="x86_64":
                reg = (8,9,10,11,7,6,3,12,13,14)[slot]
                bt = bytes((72+(reg>=8),15,163,200+reg%8,15,146,192))
                check = bytes.fromhex("4883f9400f83")
                require(image.count(bt)==2 and bt not in prior,("bit extraction",slot))
                require(image.count(check)==1 and prior.count(check)==2,"wrong shift checks")
    for skip in ("if false {return shr(x,n);}", "while false {return shr(x,n);}",
                 "if false && shr(x,n)==0u {return 2u;}",
                 "let y=match false {true:shr(x,n),false:0u}; if y!=0u {return y;}"):
        src = f"""task {{proc f(n):u64 {{let x=3u; {skip} return shr(x,n);}}
                  proc main(){{number(1,f(64)); return 0;}} }}"""
        compare(work,arch,src,None)
    for k in range(32):
        params = ",".join(f"p{i}" for i in range(32))
        args = ",".join("64" if i == k else "0" for i in range(32))
        expr = "+".join(f"shr(1u,p{i})" for i in range(32))
        src = f"""task {{proc f({params}):u64 {{return {expr};}}
                  proc main(){{number(1,f({args})); return 0;}} }}"""
        compare(work,arch,src,None)



def argument_loops(work, arch):
    from loop_registers import TRAP

    for width in (1, 5, 6, 7, 10, 14):
        decl = "".join(f"var x{i}={i+2};" for i in range(width))
        update = "".join(f"x{i}+=v;" for i in range(width))
        total = "+".join(f"x{i}" for i in range(width))
        src = f"""task {{
          buf b[16];
          proc step(n) {{return n+1;}}
          proc main() {{
            var pos=1; {decl}
            while pos<argc() {{
              var j=0;
              while j<pos {{j+=1;}}
              let v=step(arg(pos,b));
              say(v+argc()); say("x"); say(42u);
              {update}
              pos+=1;
            }}
            number(1,{total}); byte(1,10);
            return 0;
          }}
        }}"""
        images = compile_pair(work, arch, src, profiles=True)
        code = images[-1].read_bytes()
        for load in (False, True):
            pattern = transfers(arch, min(6, width+3), load)
            require(pattern in code, (arch, width, load))
            require(transfers(arch, 7, load) not in code, "entry stack register borrowed")
        base = sum(range(2, width+2))
        for args in ([], ["a", "bb", "", "c"*16], ["x", "c"*17]):
            output = b""
            value = base
            for arg in args:
                if len(arg) > 16:
                    want = (2, output, TRAP)
                    break
                v = len(arg)+1
                output += f"{v+len(args)+1}\nx\n42\n".encode()
                value += v*width
            else:
                want = (0, output+f"{value}\n".encode(), b"")
            for image in images:
                proc = subprocess.run([*dict(TARGETS)[arch], image, *args],
                                      capture_output=True, timeout=10)
                require((proc.returncode, proc.stdout, proc.stderr) == want, (image, want, proc))


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp).resolve()
        replay(work)
        for target,_ in TARGETS:
            for case in (calls,effects,increments,shifts,argument_loops):
                case(work, target)
                print(target,case.__name__,"passed")

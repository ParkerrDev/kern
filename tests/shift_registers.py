"""Compare optimized shifts and versioned loops with three complete controls."""
from pathlib import Path
import subprocess
import tempfile

from call_registers import TARGETS, replay_model
from loop_registers import HIGH, LOW, ROOT, TRAP, compile_pair, execute, require

TABLE = bytes.fromhex("498d94d7")
COUNT = bytes.fromhex("488b8d")
MASK = (1 << 64)-1


def compare(work, arch, source, expected, prefix=b""):
    images = compile_pair(work, arch, source, profiles=True)
    prior = work/"prior"
    subprocess.run([ROOT/"build/kern-vector", "build", work/"program.kn", "--io", "--opt",
                    "--no-solver", "--target", arch, "-o", prior], timeout=10, check=True)
    runner = dict(TARGETS)[arch]
    if prefix:
        for path in [prior, *images]:
            result = subprocess.run([*runner, path], capture_output=True, timeout=10)
            require((result.returncode, result.stdout, result.stderr) == (2, prefix, TRAP), result)
    else:
        execute([prior, *images], runner, expected)
    return images[-1].read_bytes(), prior.read_bytes()


def powers(work, arch):
    valid = []
    for sign, width, suffix in ((1,63,""),(-1,64,""),(1,64,"u")):
        for k in range(width):
            x = sign * (1 << k)
            for n in sorted({0, (width-k)//2, width-k-1}):
                valid.append((f"shl({x}{suffix},{n})", str(x<<n)))
    body = "".join(f"number(1,{expr});byte(1,10);" for expr,_ in valid)
    source = "task {proc main(){" + body + "return 0;}}"
    expected = "".join(v+"\n" for _,v in valid).encode()
    now, old = compare(work, arch, source, expected)
    guard = "4883f8" if arch == "x86_64" else "2020c09a"
    require(now.count(bytes.fromhex(guard)) >= len(valid) and len(now)<len(old), (arch,len(valid)))
    for x, n in (("1",63),("-1",64),("1u",64),("1u",-1),("2",62),("-2",63),
                 ("4294967296u",32), (str(LOW),1), ("2147483648",32),
                 (str(1<<63)+"u",1), ("8",HIGH), ("-8",LOW), ("32u",1<<32)):
        source = f"""task {{proc mark(){{byte(1,46);return {n};}}
            proc main(){{number(1,shl({x},mark()));return 0;}}}}"""
        compare(work,arch,source,None,b".")
    # Only the literal is erased. A call producing the count happens once.
    compare(work, arch, """task { proc mark(){byte(1,46);return 3;}
        proc main(){number(1,shl(-8,mark()));return 0;}}""", b".-64")


def promoted(work, arch):
    # Keep all ten promoted slots live while a checked shift uses its scratch.
    for signed in (True, False):
        tail = "" if signed else "u"
        sort = "" if signed else ":u64"
        for slot in range(1,10):
            x = -7 if signed else 13
            variables = "".join(f"var v{j}={(x if j==slot else j)}{tail};" for j in range(1,10))
            checks = "".join(f"if v{j}!={j}{tail} {{return 0{tail};}}" for j in range(1,10) if j!=slot)
            src = f"""task {{proc f(k){sort}{{var i=0; {variables}
                while i<2 {{v{slot}=shl(v{slot},k);i=i+1;}}
                {checks} return v{slot};}}
                proc main(){{number(1,f(3));return 0;}}}}"""
            now, old = compare(work, arch, src, str(x<<6).encode())
            require(now != old, ("ignored shift loop", slot))
            if arch == "x86_64":
                op = "fa" if signed else "ea"
                seq = bytes.fromhex("4889c248d3e248d3"+op+"4839c20f85")
                require(seq in now and seq not in old, ("lost reverse shift",slot))
            if slot == 5:
                for n in (-1,32,63,64):
                    compare(work,arch,src.replace("f(3)",f"f({n})"),None)


def lookup(work, arch):
    # Both the byte row and the table row have nonzero origins.
    for base, start, stop in ((0,0,8), (7,1,8), (-1,0,8), (8,0,7), (8,0,8),
                              (-2,0,8), (HIGH,0,1), (LOW,0,1), (HIGH,1,1),
                              (0,-1,2), (0,0,9), (0,8,3), (0,0,-2)):
        data = [1,2,4,8,16,32,64,255]
        init = "".join(f"b[{j}]={v};" for j,v in enumerate(data))
        init += "".join(f"table[{k}]={k+1}u;" for k in range(263))
        src = f"""task {{buf b[8]; words table:u64[263]; words y:u64[8];
          proc f(base,start,stop) {{
            var i=start;
            while i<stop {{
              let previous=y[i];
              let v=table[base+b[i]];
              y[i]=bor(v,previous);
              i=i+1;
            }}
            return i;
          }}
          proc main(){{{init} number(1,f({base},{start},{stop}));
            var j=0;while j<8 {{byte(1,44); number(1,y[j]);j=j+1;}} return 0;}}
        }}"""
        values = [0]*8
        ok = True
        for j in range(start,stop):
            if not 0 <= j < 8 or not 0 <= base+data[j] < 263:
                ok = False
                break
            values[j] = base+data[j]+1
        expected = ",".join(map(str,[max(start,stop),*values])).encode() if ok else None
        now,old = compare(work, arch, src, expected)
        if arch == "x86_64":
            require(TABLE in now and TABLE not in old, "missing byte table path")


def bits(work, arch):
    for shift, stop in ((0,5),(1,5),(63,5),(64,0),(64,5),(-1,5),(0,6),(HIGH,-2)):
        src = f"""task {{words a:u64[5];words b:u64[5];
          proc f(n,k){{var i=0;
            while i<n {{let x=a[i]; b[i]=bit(shr(x,k),1u); i=i+1;}}
            return i;}}
          proc main(){{a[0]=2u;a[4]={MASK}u;number(1,f({stop},{shift}));
            number(1,b[0]);number(1,b[4]);return 0;}}
        }}"""
        expected = b"000" if stop<=0 else (None if shift<0 or shift>=64 or stop>5
                                         else f"5{(2>>shift)&1}1".encode())
        now,old = compare(work,arch,src,expected)
        if arch=="x86_64":
            require(now.count(COUNT) == old.count(COUNT)+1, "missing parameter guard")


def counts(work, arch):
    guard = bytes.fromhex("4883f9400f83")
    for slot, reg in enumerate((8,9,10,11,7,6,3,12,13,14)):
        variables = "".join(f"var v{i}={'k' if i==slot else i};" for i in range(10))
        checks = "".join(f"if v{i}!={i} {{return 1u;}}" for i in range(10) if i!=slot)
        src = f"""task {{proc f(k):u64{{{variables}
            while k>=0 {{
                let x=bor(shr(1u,v{slot}),ushr({MASK}u,v{slot}));
                {checks} return x;
            }}return 0u;}}
            proc main(){{number(1,f(0));number(1,f(1));number(1,f(63));return 0;}}}}"""
        now, old = compare(work, arch, src, f"{MASK}{MASK>>1}1".encode())
        if arch == "x86_64":
            move = bytes([0x4c if reg>=8 else 0x48, 0x89, 0xc1+8*(reg%8)])
            require(now.count(move+guard)==1 and now.count(move+bytes.fromhex("48d3e8"))==1
                    and old.count(guard)==2, ("count",slot))
        else:
            require(now==old, "changed Arm shift")
    # A successful shift may justify a later access to 64 elements,
    # but a wider table cannot justify a shift. Keep each effect in order.
    for k, body in [
        (63, "a[i]=shr(1u,i);i+=1;"),
        (63, "a[i]=shr(1u,i);if i==63 {i=64;}"),
        (64, "if i<64 {a[i]=shr(1u,i);}"),
        (64, "if i<64 && shr(1u,i)==1u {return 0u;}"),
        (64, "a[i]=1u;"),
        (64, "a[0]=a[i];"),
        *[(n, "") for n in (LOW,-1,1<<32,HIGH)],
    ]:
        src = f"""task {{words a:u64[65];
            proc mark(){{byte(1,46);return 0;}}
            proc f(k):u64{{var i=k;while k!=0 {{{body}
                mark();return shr(1u,i);}}return a[0];}}
            proc main(){{number(1,f({k}));return 0;}}}}"""
        compare(work,arch,src,None,b".")


def lifetime(work, arch):
    for body in (
        "while i<65 {a[0]=shr(1u,i);mark();i=i+1;}",
        "while i<65 {let x=shr(1u,i);mark();i=64;return shr(x,i);}",
        "while i<65 {let x=shr(1u,i);mark();return bor(x,a[i]);}",
    ):
        src = f"""task {{words a:u64[63];proc mark(){{byte(1,46);return 0;}}
            proc f(k):u64{{var i=k;{body}return a[0];}}
            proc main(){{number(1,f(63));return 0;}}}}"""
        compare(work,arch,src,None,b".")


def exclusions(work, arch):
    # Extra control flow, different counts, non-unit steps and a second
    # index must keep all their original checks in their original order.
    for extra,step,want in (
        ("if i==2 {mark();}", "i=i+1;", b".50"),
        ("mark();", "i=i+1;", b".....50"),
        ("", "i=i+2;", b"60"),
        ("b[i]=bit(shr(x,other),1u);", "i=i+1;", b"51"),
        ("let pos=i; b[pos]=bit(shr(x,other),1u);", "i=i+1;", b"51"),
        ("if i==3 {mark(); i=i+1;}", "i=i+1;", b".50"),
    ):
        src = f"""task {{words a:u64[5];words b:u64[5];
          proc mark(){{byte(1,46);return 0;}}
          proc f(n,k,other){{var i=0;
            while i<n {{let x=a[i]; b[i]=bit(shr(x,k),1u); {extra} {step}}}
            return i+other-1;}}
          proc main(){{if b[0]!=0u {{mark();}} a[0]=2u; number(1,f(5,0,1));
            number(1,b[0]);return 0;}}
        }}"""
        now,old = compare(work,arch,src,want)
        require(now==old, ("unexpected loop version", extra, step))
    # Preserve exactly the markers preceding the first invalid shift or access.
    for k in (-1,0,64):
        src = f"""task {{words a:u64[5];
          proc mark(){{byte(1,46);return 0;}}
          proc f(n,k){{var i=0;while i<n {{let x=a[i]; mark();
              a[i]=bit(shr(x,k),1u); i=i+1;}}return 0;}}
          proc main(){{return f(6,{k});}}
        }}"""
        now,old = compare(work,arch,src,None,b"."*(5 if k==0 else 1))
        require(now==old, "effectful loop changed")


def run(work):
    for arch,_ in TARGETS:
        for test in (powers, promoted, lookup, bits, counts, lifetime, exclusions):
            test(work, arch)
            print(arch,test.__name__,"passed",flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        replay_model(work, "ShiftLoops", {
            "propext, Classical.choice, Quot.sound":
                "magnitude positive negative unsigned effectiveCount counter step table countBound",
            "propext, Quot.sound": "shiftPower address version",
        })
        run(work)

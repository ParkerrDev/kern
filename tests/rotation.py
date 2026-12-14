"""Replay the models and compare optimized, prior and frame-only builds."""
from itertools import permutations, product
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from call_registers import TARGETS, replay_model
from loop_registers import HIGH, LOW, REG, ROOT, TRAP, compile_pair, execute, require
from evaluation.conformance.arithmetic import div


def replay(work):
    replay_model(work, "Rotation", {
        "": "signedStep",
        "propext": "rotate",
        "propext, Quot.sound": "operand remainderState stripEven stripOdd trailingNeg stripRight",
        "propext, Classical.choice, Quot.sound": (
            "noWrap quotient remainder negative unsigned signMask lowBits signedShift "
            "normalized shiftBound commonFactor reduceCorrect binaryCorrect firstCorrect hybridState"
        ),
    })


def verify(work, arch, source, expected, prefix=b""):
    products = compile_pair(work, arch, source, profiles=True)
    prior = work/"head"
    subprocess.run([ROOT/"build/kern-head", "build", work/"program.kn", "--io", "--no-solver",
                    "--target", arch, "-o", prior], check=True, timeout=10)
    runner = dict(TARGETS)[arch]
    if prefix:
        for path in [*products, prior]:
            got = subprocess.run([*runner, path], capture_output=True, timeout=15)
            require((got.returncode, got.stdout, got.stderr) == (2, prefix, TRAP), got)
    else:
        execute([*products, prior], runner, expected)
    return products[0].read_bytes(), prior.read_bytes()


def divides(work, arch, suffix, values, block):
    sig = "(x:u64)" if suffix else "(x)"
    expr = "".join(f"number(1,x{op}{d}{suffix}); byte(1,10);" for d in block for op in "/%")
    calls = "".join(f"part({x}{suffix});" for x in values)
    source = f"task {{ proc part{sig}{{{expr}return 0;}} proc main(){{{calls}return 0;}} }}"
    expected = "".join(f"{y}\n" for x in values for d in block for y in div(x, d))
    return verify(work, arch, source, expected.encode())


def powers(work, arch):
    rng = random.Random(31771)
    total = 0
    for suffix, upper, lower in (("", HIGH, LOW), ("u", 2**64-1, 0)):
        divisors = [1 << k for k in range(64) if 1 << k <= upper]
        if not suffix:
            divisors.extend(-(1 << k) for k in range(1, 64))
        values = {lower, lower+1, upper-1, upper, 0, 1, 2, 3, 65}
        for d in divisors:
            values.update(x for x in (d-1, d, d+1) if lower <= x <= upper)
        values.update(rng.randint(lower, upper) for _ in range(32))
        for start in range(0, len(divisors), 32):
            block = divisors[start:start+32]
            code, control = divides(work, arch, suffix, sorted(values), block)
            require(len(code) < len(control), ("no strength reduction", arch, suffix, start))
            if not suffix and not start:
                bias = (bytes.fromhex("489948c1ea3a4801d048c1f806") if arch == "x86_64" else
                        struct.pack("<IIII",0x937ffc01,0xd37afc21,0x8b010000,0x9346fc00))
                require(bias in code and bias not in control, "missing signed division by 64")
            total += 2 * len(values) * len(block)
    print(arch, total, "power-of-two results per compiler")


def neighbors(work, arch):
    # An adjacent integer can have the same low word as a small power.
    # No such divisor may select the shift or discard the original traps.
    for suffix, upper, lower in (("", HIGH, LOW), ("u", 2**64-1, 0)):
        divisors = sorted({(1 << k) + d for k in range(2,65) for d in (-1,1)
                           if (1 << k) + d <= upper})
        if not suffix:
            divisors += [-d for d in divisors]
        values = (lower, lower+1, upper-1, upper)
        for start in range(0, len(divisors), 40):
            block = divisors[start:start+40]
            code, control = divides(work, arch, suffix, values, block)
            require(code == control, ("changed fallback", arch, suffix, start))


def loops(work, arch):
    ops = (("==",0,1), ("!=",2,2), ("<",2,2), (">",-2,-2), ("<=",2,3), (">=",-2,-3))
    for i,j in product(range(6), repeat=2):
        op,limit,end = ops[(i+j)%6]
        bound = f"a{j}" if i != j else str(limit)
        init = "".join(f"var a{k}={0 if i == k else limit};" for k in range(6))
        live = "".join(f"+a{k}" for k in range(6) if k != i)
        delta = "+1" if end > 0 else "-1"
        source = f"""task {{ proc f(){{
          {init}
          while a{i}{op}{bound} {{
            a{i}=a{i}{delta};
          }}
          return a{i}{live};
        }} proc main(){{ number(1,f()); return 0; }} }}"""
        code, prior = verify(work, arch, source, str(end+5*limit).encode())
        if i == j:
            continue
        if arch == "x86_64":
            l, r = REG[i], REG[j]
            test = bytes([72+4*(l>=8)+(r>=8), 59, 192+8*(l%8)+r%8,
                          (116,117,124,127,126,125)[(i+j)%6]])
        else:
            test = struct.pack("<I", 0xeb00001f | ((9+j)<<16) | ((9+i)<<5))
        require(test in code and test not in prior, ("missing comparison", arch,i,j))
    for n in (-2147483648,-129,-128,-1,0,1,127,128,4095,4096,2147483647):
        source = f"""task {{ proc f(x){{ var i=x; while i<{n} {{ i=i+1; }} return i; }}
          proc main(){{ number(1,f({n-1})); number(1,f({n+1})); return 0; }} }}"""
        verify(work, arch, source, f"{n}{n+1}".encode())
    for count in (1,14,15,32):
        args = ",".join(f"p{k}" for k in range(count))
        inputs = ",".join(str(10+k) for k in range(count))
        rest = "".join(f"+p{k}*0" for k in range(1,count))
        source = f"""task {{ proc f({args}){{ var i=0; while i<p0 {{ i=i+1; }} return i{rest}; }}
        proc main(){{ number(1,f({inputs})); return 0; }} }}"""
        verify(work, arch, source, b"10")


def remainders(work, arch):
    # The guard, all three final values and unrelated live registers matter.
    values = (LOW, LOW+1, -2, -1, 0, 1, 2, 3, 1 << 31, (1 << 32)-1,
              1 << 32, (1 << 32)+1, 1 << 62, HIGH)
    traps = ((LOW, -1), (-1, LOW))
    pairs = [pair for pair in product(values, repeat=2) if pair not in traps]
    for x in (191, 192, 193):
        pairs.extend(((3, x), (x, 3)))
    rng = random.Random(753401)
    pairs.extend((rng.randint(1, HIGH), rng.randint(1, HIGH)) for _ in range(128))
    calls = "".join(f"show({a},{b});" for a, b in pairs)
    expected = []
    for a, b in pairs:
        t = 91
        while b:
            t = div(a, b)[1]
            a, b = b, t
        expected.append(f"{a},{b},{t},234\n")
    body = "while b!=0 { t=a%b; a=b; b=t; }"
    marker = bytes.fromhex("f3480fbcc9 660f6ec1 f3480fbcc8")
    for order in (*permutations("abt"), "pqrsabt", "pbqrsat"):
        init = dict(a="x", b="y", t=91, p=98, q=71, r=19, s=46)
        defs = "".join(f"var {k}={init[k]};" for k in order)
        live = "p+q+r+s" if "p" in order else "234"
        src = f"""task {{ proc f(x,y,pick) {{
          {defs}
          {body}
          if pick==0 {{return a;}}
          if pick==1 {{return b;}}
          if pick==2 {{return t;}}
          return {live};
        }} proc show(x,y) {{
          number(1,f(x,y,0)); byte(1,44); number(1,f(x,y,1)); byte(1,44);
          number(1,f(x,y,2)); byte(1,44); number(1,f(x,y,3)); byte(1,10); return 0;
        }} proc main(){{ {calls} return 0; }} }}"""
        verify(work, arch, src, "".join(expected).encode())
        image = (work/"optimized").read_bytes()
        require((marker in image) == (arch == "x86_64"), ("missing reduction", arch, order))
        if arch == "x86_64":
            require(marker not in (work/"kern").read_bytes(), order)
    for a, b in traps:
        verify(work, arch, src.replace(calls, f"show({a},{b});"), None)
    # Compile only. Several of these loops deliberately do not terminate.
    if arch == "x86_64":
        for old, new in (("b!=", "a!="), ("b!=", "b>"), ("b!=0", "b!=1"),
                         ("a%b", "b%a"), ("a%b", "a/b"), ("a%b", "b%b"),
                         ("a=b", "a=t"), ("b=t", "b=a"), ("b=t", "b=t+1"),
                         ("t=a%b", "a=a%b"), ("a=b", "byte(1,33); a=b")):
            other = src.replace(body, body.replace(old, new))
            optimized = compile_pair(work, arch, other, profiles=True)[-1]
            require(marker not in optimized.read_bytes(), ("false GCD match", new))


def edges(work, arch):
    src = """task {var calls; proc tick(){ calls=calls+1; return calls; }
      proc f(n){
        var i=0; var sum=0;
        while i<n {
          var j=0;
          while j<=i && tick()<10 { sum=sum+1; j=j+1; }
          if i==2 {return sum;}
          i=i+1;
        }
        return sum;
      }
      proc main(){ number(1,f(0)); number(1,f(5)); number(1,calls); return 0; }
    }"""
    verify(work, arch, src, b"066")
    # Branch spans exceed the signed byte and ARM conditional range.
    count = 48000 if arch == "aarch64" else 30
    src = ("task {proc f(n){var i=0;var x=0;while i<n {" + "x=x+17;"*count +
           "i=i+1;}return x;} proc main(){ number(1,f(2));return 0;}}")
    code, _ = verify(work, arch, src, str(count*34).encode())
    far = bytes.fromhex("0f8c") if arch == "x86_64" else struct.pack("<I",0x5400004a)
    require(far in code, ("long branch",arch,len(code)))


def operands(work, arch):
    template = """task { words a[3]; words b:u64[2]; words c[4097];
      proc announce(){byte(1,46); return 11;}
      proc f(index){
        var i=index; var j=0; var x=11;
        while j<1 { BODY j=j+1; }
        return x+i*0;
      }
      proc main(){ if false {return announce()+a[0]+i64(b[0])+c[0];} a[1]=-3; b[1]=7u; c[1]=9; number(1,f(1)); return 0; }
    }"""
    for body, answer in [
            ("x=x+a[i]-i64(b[i])+c[i];", b"10"),
            ("x=x*a[i]+11/a[i]+11%a[i];", b"-34"),
            ("x=x+a[i]; i=2; x=x+i64(b[i]);", None),
            ("i=2; x=x+a[i]+i64(b[i]);", None),
            ("i=-1; x=x+c[i];", None),
            ("i=-1; if i>=0 && x>c[i] { return 0; }", b"11"),
            ("x=x+i64(u64(a[i]));", None),
            ("b[i]=9223372036854775808u; x=x+i64(b[i]);", None),
            ("b[i]=9223372036854775807u; x=x+i64(b[i]);", None),
            ("x=x/(i64(b[i])-7);", None),
            ("x=x/(i64(b[i])+1);", b"1"),
            ("x=x/1+x%1+x/-1+x/3+x%7;", b"7"),
            ("x=x/(-2+4)+x/(2*2);", b"7"),
            ("x=x/(i+1)+x/len(a);", b"8"),
            ("x=x/(announce()-3);", b".1"),
            ("x=announce()%1;", b".0")]:
        code, prior = verify(work, arch, template.replace("BODY", body), answer)
        if answer == b"10":
            pattern = bytes.fromhex("4b8b8cc7") if arch == "x86_64" else struct.pack("<I",0xf8697841)
            require(pattern in code and pattern not in prior, ("second operand",arch))
    for op in "/%":
        for rhs in ("-1","0","(announce()-11)"):
            body = f"x={LOW}{op}{rhs};"
            verify(work, arch, template.replace("BODY", body), None, b"." if "announce" in rhs else b"")
    verify(work, arch, template.replace("BODY","i=3; x=announce()+a[i];"), None, b".")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        replay(work)
        for arch,_ in TARGETS:
            for test in (powers, neighbors, loops, remainders, edges, operands):
                test(work, arch)
                print(arch, test.__name__, "passed")

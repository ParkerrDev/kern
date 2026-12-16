"""Replay the models and compare optimized, prior and frame-only builds."""
from itertools import permutations, product
from math import gcd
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
        "propext": "rotate sumJoin fillOrder reuseStep reuseLoop",
        "propext, Quot.sound": (
            "operand fillBounds remainderState stripEven stripOdd trailingNeg stripRight "
            "gcdPiece tableLane tableBlock nextResidue sumBound"
        ),
        "propext, Classical.choice, Quot.sound": (
            "noWrap quotient half affine remainder negative unsigned signMask lowBits signedShift "
            "normalized shiftBound commonFactor reduceCorrect binaryCorrect firstCorrect hybridState "
            "packedBounds batchBound rangePrefix"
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


def self_updates(work, arch):
    def program(slot, assignment, values):
        init = "".join(f"var p{i}={i};" for i in range(slot))
        live = "".join(f"if p{i}!={i} {{return 7;}}" for i in range(slot))
        calls = "".join(f"say(f({x}));" for x in values)
        return f"""task {{
          proc f(n){{{init} var x=n;
            while x!=77 {{
              {assignment}
              {live} return x;
            }}
            return x;
          }}
          proc main(){{byte(1,65);{calls}return 0;}}
        }}"""

    def check(slot, assignment, values, expected):
        src = program(slot, assignment, values)
        reply = "A"+"".join(f"{v}\n" for v in expected)
        verify(work, arch, src, reply.encode())
        return (work/"optimized").read_bytes()

    samples = [LOW, LOW+1, -5, -2, -1, 0, 1, 2, 5, HIGH-1, HIGH]
    for slot, reg in enumerate((*REG, 3, 12, 13, 14)):
        half = check(slot, "x/=2;", samples, [div(x,2)[0] for x in samples])
        rex = 0x48 + reg//8
        rm = reg % 8
        if arch == "x86_64":
            marker = bytes([0x48, 0x99, rex, 0x29, 0xd0+rm, rex, 0xd1, 0xf8+rm])
            require(marker in half, ("half", slot))
        k = (2,3,4,5,6,7,8,11,64,127)[slot]
        room = HIGH % k
        for b in {1, max(1,room), room+1}:
            values = [-(HIGH//k), -1, 0, 1, (HIGH-b)//k]
            expr = f"x=x*{k}+{b};"
            image = check(slot, expr, values, [x*k+b for x in values])
            if arch == "x86_64":
                marker = bytes([0x48+5*(reg//8), 0x6b, 0xc0+9*rm, k, 0x0f, 0x80])
                require((marker in image) == (b <= room), (slot,k,b))
            # Preserve the product trap even if the addition would repair it.
            for x in (HIGH//k+1, -((-LOW)//k)-1):
                verify(work, arch, program(slot, expr, [x]), None, b"A")
            if b > room:
                verify(work, arch, program(slot, expr, [HIGH//k]), None, b"A")
    for expr, result in (("x=x/(-2);", 2), ("x=x%2;", -1), ("x=x*3-1;", -16),
                         ("x=x*(-3)+1;", 16), ("x=x*3+128;", 113)):
        check(0, expr, [-5], [result])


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


def periodic(work, arch):
    # I, sum and all three inner registers can be live after the loop.
    # The last iteration must overwrite all three inner values.
    marker = bytes.fromhex("c4a17df50453")
    slots = "stabipq"
    initial = dict(s="start", t=77, a=88, b=99, i="first", p=19, q=7)
    cases = [(1, n, 5, 10) for n in (0, 1, 255, 256, *range(257, 275), 10513)]
    cases.extend([(17, 289, HIGH-300, LOW), (5, 384, 0, LOW), (-2, 329, 5, -13),
                  (0, 468, -7, 0), (0, LOW, 5, -1), (2**31, 2**31+311, 10, 8)])
    # Exercise a full batch, both sides of the boundary and a partial
    # second batch. The two guards differ by one final scalar step.
    cases.extend((1, 1 + n, 13, -9) for n in (8176, 8192, 8193, 8208, 16385))
    for d, order, guard, offset in (
        (2, slots, "i<n", "i+y"), (81, "pbsaitq", "i<=n", "i+y"),
        (128, slots, "i<=n", "i+y"), (117*88*35, "psbiqat", "i<=n", "i+y"),
        (127*113*109, "piqsbat", "i<n", "i+y"), (97*101, slots, "i<=n", "i"),
        (64, "itbsapq", "i<n", "i"), (2*3*5*7*11*13, slots, "i<=n", "i+y"),
    ):
        defs = "".join(f"var {k}={initial[k]};" for k in order)
        body = (f"while {guard} {{ a={d}; b={offset}; "
                "while b!=0 { t=a%b; a=b; b=t; } s=s+a; i=i+1; }")
        result = "".join(f"if pick=={j} {{ return {k}; }}" for j,k in enumerate(slots))
        source = f"""task {{ proc f(first,n,y,start,pick) {{
          {defs} {body} {result} return y+n;
        }} proc main() {{ CALLS return 0; }} }}"""
        calls, want = [], []
        for first, n, y, start in cases:
            v = dict(s=start, t=77, a=88, b=99, i=first, p=19, q=7)
            for i in range(first, n + int(guard == "i<=n")):
                v["a"], v["b"] = d, i + (y if offset == "i+y" else 0)
                while v["b"]:
                    v["t"] = div(v["a"], v["b"])[1]
                    v["a"], v["b"] = v["b"], v["t"]
                v["s"] += v["a"]
                v["i"] += 1
            for pick, name in enumerate(slots):
                calls.append(f"number(1,f({first},{n},{y},{start},{pick}));byte(1,10);")
                want.append(f"{v[name]}\n")
        program = source.replace("CALLS", "".join(calls))
        verify(work, arch, program, "".join(want).encode())
        active = arch == "x86_64" and d != 128
        image = (work/"optimized").read_bytes()
        require((marker in image) == active, ("periodic GCD entry", arch, order, d))
        if active:
            # Each period has 15 extra words for a load at its last residue.
            # The expected pieces here are independent of the compiler.
            factors = {2: (2,), 81: (81,), 360360: (117, 88, 35),
                       127*113*109: (127, 113, 109), 97*101: (101, 97),
                       64: (64,), 30030: (110, 91, 3)}[d]
            pieces = (*factors, *(1 for _ in range(3-len(factors))))
            tables = bytearray()
            offsets = []
            for piece in pieces:
                offsets.append(len(tables))
                period = piece
                while period < 16:
                    period *= 2
                for j in range(period + 15):
                    tables.extend(struct.pack("<H", gcd(piece, j)))
            start = image.index(tables)
            # Decode the three RIP-relative LEAs consumed by the loop.
            for opcode, offset in zip(("488d3d", "488d35", "488d1d"), offsets):
                at = image.index(bytes.fromhex(opcode), start + len(tables), image.index(marker))
                disp, = struct.unpack_from("<i", image, at + 3)
                require(at + 7 + disp == start + offset, ("incorrect GCD table address", d))
            for cpu in ("qemu64,avx=off", "max,avx2=off", "max"):
                execute([work/"optimized"], ["qemu-x86_64-static", "-cpu", cpu],
                        "".join(want).encode())
    for first,n,y,start in ((1, 300, 1, HIGH-17), (1, 300, HIGH-77, LOW), (1, 300, HIGH, 0),
                            (HIGH, HIGH, 0, 0)):
        trial = f"byte(1,65); number(1,f({first},{n},{y},{start},0));"
        verify(work, arch, source.replace("CALLS", trial), None, b"A")
    if arch != "x86_64":
        return
    short = source.replace("CALLS", "number(1,f(1,513,1,0,0));")
    # Observe the vector commit through an instrumented compiler. The
    # normal loop still executes its last step. A CPU without AVX2
    # must take the unmodified checked path for the entire calculation.
    original = (ROOT/"src/task_vector.s").read_text()
    hook = ".Lgcd_done:"
    require(original.count(hook) == 1, "missing range commit")
    (work/"src").mkdir(exist_ok=True)
    (work/"src/task_vector.s").write_text(original.replace(hook, "    xor eax,eax\n"+hook))
    (work/"range.kn").write_text(short)
    for command in (["as", "--64", "-I", ROOT, ROOT/"src/kern.s", "-o", "range.o"],
                    ["ld", "-z", "noexecstack", "range.o", "-o", "compiler"],
                    [work/"compiler", "build", "range.kn", "--io", "--opt", "-o", "probe"]):
        subprocess.run(command, cwd=work, check=True, timeout=10)
    require(marker in (work/"probe").read_bytes(), "missing periodic probe")
    execute([work/"probe"], ["qemu-x86_64-static", "-cpu", "max"],
            str(gcd(30030, 514)).encode())
    execute([work/"probe"], ["qemu-x86_64-static", "-cpu", "max,avx2=off"],
            str(sum(gcd(30030, j) for j in range(2, 515))).encode())
    for old, new in (("i<=n", "i<=255"), ("i<=n", "i<=s"), ("a=30030", "a=30031"),
                     ("a=30030", "a=2*3*5"), ("s=s+a", "s=s+b"), ("s=s+a", "s=s-a"),
                     ("b=i+y", "b=s+y"), ("b=i+y", "b=i+y+1"), ("t=a%b", "t=b%a"),
                     ("i=i+1", "i=i+2"), ("s=s+a", "byte(1,1);s=s+a")):
        require(old in short, old)
        paths = compile_pair(work, arch, short.replace(old,new), profiles=True)
        require(marker not in paths[-1].read_bytes(), ("false periodic match", new))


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



def fills(work, arch):
    template = """task {
  words cells[65];
  proc main() {
    var i=START;
    cells[0]=41;
    cells[64]=99;
    byte(1,65);
    while i>0 {
      cells[i]=VALUE;
      i-=1;
    }
    say(i);
    var j=0;
    while j<65 {
      say(cells[j]);
      j+=1;
    }
    return 0;
  }
}"""
    runner = dict(TARGETS)[arch]
    marker = bytes.fromhex("f348ab48894d")
    for value in (0, 1, 2147483647):
        text = template.replace("START", "argc()-1").replace("VALUE", str(value))
        images = compile_pair(work, arch, text, profiles=True)
        for exe in images:
            code = exe.read_bytes()
            fast = arch == "x86_64" and exe == images[-1]
            require((marker in code) == fast, (arch, exe, value))
            if fast:
                rows = dict(struct.iter_unpack("<QQ", exe.with_suffix(".kmap").read_bytes()[48:-8]))
                pos = code.index(marker)
                require(rows[pos-29] == 9 and rows[pos+3] == 10, ("fill locations", rows))
            for n in (0, 1, 2, 7, 8, 15, 16, 31, 32, 63, 64, 65, 66):
                run = subprocess.run([*runner, exe, *(["x"]*n)], capture_output=True, timeout=10)
                cells = [41] + [0]*63 + [99]
                cells[1:n+1] = [value]*n
                answer = b"A0\n" + b"".join(f"{v}\n".encode() for v in cells)
                want = (2, b"A", TRAP) if n >= 65 else (0, answer, b"")
                require((run.returncode, run.stdout, run.stderr) == want, (exe, arch, value, n))
    # Nonpositive guards preserve the index. An oversized first index
    # traps before any store. Do not subtract from either signed extreme.
    for start in (LOW, -1, HIGH):
        text = template.replace("START", str(start)).replace("VALUE", "7")
        want = b"A"+f"{start}\n41\n".encode()+b"0\n"*63+b"99\n"
        verify(work, arch, text, None if start == HIGH else want, b"A" if start == HIGH else b"")
    if arch == "x86_64":
        original = template.replace("START", "3").replace("VALUE", "7")
        for before, after in (("i>0", "i>1"), ("i-=1", "i-=2"), ("cells[i]", "cells[i-1]"),
                              ("=7;", "=i;"), ("=7;", "=2147483648;"),
                              ("i-=1;", "byte(1,66); i-=1;")):
            files = compile_pair(work, arch, original.replace(before, after), profiles=True)
            require(marker not in files[-1].read_bytes(), ("unexpected bulk store", after))
            outputs = [subprocess.check_output([p], timeout=10) for p in files]
            require(len(set(outputs)) == 1, ("changed fallback", after))


def factor_mutations(work):
    # Probe the actual matcher after lowering one known loop. Only the
    # four bytes of the exit hole remain unpatched. Restore each flipped
    # bit before trying the next, then require the untouched fast path.
    folder = work/"factor"
    (folder/"src").mkdir(parents=True)
    original = (ROOT/"src/task_repeat.s").read_text()
    hook = "t_order_loop:\n"
    require(original.count(hook) == 1, "missing factor probe")
    probe = """
    lea rax,[r13+66]
    cmp rax,r14
    jne .Lbad_probe
    add rax,64
    cmp rax,[code_end]
    jne .Lbad_probe
    push r12
    xor r12d,r12d
.Lmutate:
    btc qword ptr [r13],r12
    call t_quotient_loop
    test eax,eax
    jnz .Lbad_probe
    btc qword ptr [r13],r12
    inc r12d
    cmp r12d,66*8
    jne 1f
    add r12d,4*8
1:  cmp r12d,130*8
    jb .Lmutate
    pop r12
    jmp .Ltested
.Lbad_probe:
    mov eax,60
    mov edi,111
    syscall
.Ltested:
"""
    (folder/"src/task_repeat.s").write_text(original.replace(hook, hook+probe))
    (folder/"probe.kn").write_text("""task {
      proc strip(x,y) {
        var a=x; var b=y;
        while a%b==0 {
          a=a/b;
        }
        return a;
      }
      proc main() { say(strip(12,2)); return 0; }
    }""")
    for command in (["as", "--64", "-I", ROOT, ROOT/"src/kern.s", "-o", "probe.o"],
                    ["ld", "-z", "noexecstack", "probe.o", "-o", "instrument"]):
        subprocess.run(command, cwd=folder, check=True, timeout=10)
    for tool, out in ((ROOT/"kern", "control"), (folder/"instrument", "tested")):
        subprocess.run([tool, "build", "probe.kn", "--io", "--opt", "--map", "-o", out],
                       cwd=folder, check=True, timeout=10)
    for suffix in ("", ".kmap"):
        require((folder/("tested"+suffix)).read_bytes() == (folder/("control"+suffix)).read_bytes(),
                "factor probe changed output")
    require((folder/"tested").read_bytes().count(bytes.fromhex("4885d27505")) == 1,
            "missing factor optimization")
    execute([folder/"tested"], [], b"3\n")
    print("1008 single-bit factor loop mutations rejected")


def factor_loops(work, arch):
    runner = dict(TARGETS)[arch]
    prefix = bytes.fromhex("4885d27505")
    procs, calls = [], []
    for i in range(10):
        for j in range(10):
            if i == j:
                continue
            name = f"p{i}{j}"
            decl = "".join(f"var v{k}={'x' if k == i else 'y' if k == j else 0};"
                           for k in range(10))
            live = "".join(f"+v{k}" for k in range(10) if k not in (i, j))
            procs.append(f"""proc {name}(x,y) {{
              {decl}
              while v{i}%v{j}==0 {{
                v{i}=v{i}/v{j};
              }}
              if v{j}!=y {{ return 42; }}
              return v{i}{live};
            }}""")
            calls.append(f"say({name}(-360,-3));")
    source = "task {\n"+"\n".join(procs)+"\nproc main(){\n"+"".join(calls)+"return 0; }}\n"
    images = compile_pair(work, arch, source, profiles=True)
    execute(images, runner, b"-40\n"*90)
    for index, image in enumerate(images):
        count = 90 if arch == "x86_64" and index == 2 else 0
        code = image.read_bytes()
        require(code.count(prefix) == count, ("factor loops", arch, index, code.count(prefix)))
        if count:
            rows = list(struct.iter_unpack("<QQ", image.with_suffix(".kmap").read_bytes()[48:-8]))
            lines = source.splitlines()
            bodies = [(a, b) for a, b in rows if "=v" in lines[b-1]]
            require(len(bodies) == count, ("factor map count", len(bodies)))
            for pos, line in bodies:
                require(code[pos-5:pos] == prefix and code[pos+3:pos+5] == b"\xeb\xbd",
                        ("factor map", line, pos))

    template = """task {
      proc strip(x,y) {
        var a=x; var b=y;
        while a%b==0 { a=a/b; }
        return a;
      }
      proc main() { CALLS return 0; }
    }"""
    pairs = [(LOW, 2), (LOW, LOW), (LOW, -2), (HIGH, HIGH), (LOW+1, -3),
             (2**32-1, 3), (2**32, 2), (2**32+1, -2), (3**39, -3)]
    pairs.extend(product((-72, -21, -1, 1, 21, 72), (-7, -4, -2, 2, 4, 7)))
    calls = "".join(f"say(strip({x},{d}));" for x, d in pairs)
    expected = []
    for x, d in pairs:
        while x % d == 0:
            x //= d
        expected.append(f"{x}\n")
    images = compile_pair(work, arch, template.replace("CALLS", calls), profiles=True)
    execute(images, runner, "".join(expected).encode())
    for x, d in [(LOW, -1), (0, 0), (1, 0)]:
        text = template.replace("CALLS", f"byte(1,65); say(strip({x},{d}));")
        for image in compile_pair(work, arch, text, profiles=True):
            p = subprocess.run([*runner, image], capture_output=True, timeout=10)
            require((p.returncode, p.stdout, p.stderr) == (2, b"A", TRAP), (x, d, p))
    # With aliased operands, zero traps in the guard. Nonzero inputs
    # would continue at one indefinitely, so do not run them here.
    alias = template.replace("a%b", "a%a").replace("a=a/b", "a=a/a")
    alias = alias.replace("return a;", "return a+b;").replace("CALLS", "say(strip(0,2));")
    images = compile_pair(work, arch, alias, profiles=True)
    require((prefix in images[-1].read_bytes()) == (arch == "x86_64"), "aliased factor")
    execute(images, runner, None)
    for x, guard, body, expected in [
        (12, "a%b!=0", "a=a/b;", b"12\n"),
        (2, "a%b==0", "a=b/a;", b"1\n"),
        (12, "a%b==0", "a=a/3;", b"1\n"),
        (12, "a%b==0", "b=a/b; b=b+1;", b"12\n"),
        (12, "a%b==0", "a=a/b; byte(1,65);", b"AA3\n"),
        (12, "a%b==0", "a=a/b; b=b+1;", b"2\n"),
    ]:
        text = template.replace("CALLS", f"say(strip({x},2));")
        text = text.replace("a%b==0", guard).replace("a=a/b;", body)
        images = compile_pair(work, arch, text, profiles=True)
        require(prefix not in images[-1].read_bytes(), (guard, body))
        execute(images, runner, expected)
    # Same instruction widths but a different dividend, divisor or
    # target. Changing only the target would make the loop infinite.
    for body, expected in [("a=a/c;", b"1\n"), ("a=c/b;", b"1\n"), ("c=a/b;", b"11\n")]:
        x = 11 if body.startswith("c=") else 12
        text = template.replace("CALLS", f"say(strip({x},2));")
        text = text.replace("var b=y;", "var b=y; var c=3;").replace("a=a/b;", body)
        text = text.replace("return a;", "return a+c-3;")
        images = compile_pair(work, arch, text, profiles=True)
        require(prefix not in images[-1].read_bytes(), body)
        execute(images, runner, expected)
    print(arch, "90 register pairs,", len(pairs), "signed cases, 4 traps and 9 controls")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        replay(work)
        factor_mutations(work)
        for arch,_ in TARGETS:
            for test in (factor_loops, powers, self_updates, neighbors, loops, remainders, periodic, edges, operands, fills):
                test(work, arch)
                print(arch, test.__name__, "passed")

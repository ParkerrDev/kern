"""Exercise the SIMD entry, failure and scalar tail on both targets."""
from itertools import product
from pathlib import Path
import subprocess
import tempfile

from call_registers import TARGETS, replay_model
from loop_registers import HIGH, LOW, ROOT, TRAP, compile_pair, execute, require

# SSE2 movdqu store / load, NEON stp / ldp with post-index.
PATTERNS = {
    "x86_64": ("f3410f7f84cf", "f3410f6f94cf"),
    "aarch64": ("400081ac", "420cc1ac"),
}


def compare(work, arch, source, expected, kind="", prefix=b""):
    paths = compile_pair(work, arch, source, profiles=True)
    scalar = work/"scalar"
    subprocess.run([ROOT/"build/kern-scalar", "build", work/"program.kn", "--io",
                    "--opt", "--no-solver", "--target", arch, "-o", scalar], check=True, timeout=10)
    controls = [scalar, *paths[:-1]]
    code = paths[-1].read_bytes()
    for mode, seq in zip("fr", PATTERNS[arch], strict=True):
        signature = bytes.fromhex(seq)
        require((signature in code) == (mode in kind), (arch, mode, kind, source[:300]))
        require(all(signature not in path.read_bytes() for path in controls), "control used SIMD")
    if arch == "x86_64":
        series = bytes.fromhex("480fafca48d1e94869c9")
        require((series in code) == ("p" in kind), ("series entry", source[:250]))
        require(all(series not in path.read_bytes() for path in controls), "control used formula")
        stride = bytes.fromhex("c5bdf4c0")
        require((stride in code) == ("s" in kind), ("stride entry", source[:250]))
        require(all(stride not in path.read_bytes() for path in controls), "control used AVX2")
    if not kind:
        require(scalar.read_bytes() == code, "changed ineligible body")
    runner = dict(TARGETS)[arch]
    if prefix:
        for path in [scalar, *paths]:
            run = subprocess.run([*runner, path], capture_output=True, timeout=10)
            require((run.returncode, run.stdout, run.stderr) == (2, prefix, TRAP), run)
    else:
        execute([scalar, *paths], runner, expected)


def reductions(work, arch):
    # A nonzero symbol offset on both operands catches loss of a packed field.
    cases = [(a, n, seed) for a, n, seed in product([0, 1, 3], range(20), [13, -12])]
    cases += [(2, 17, -(2**62)), (1, 18, 2**62-1), (0, 15, 2**62), (7, -1, 4)]
    init = "".join(f"x[{i}]={i*i+1};y[{i}]={2*i+3}u;" for i in range(19))
    calls = "".join(f"number(1,f({a},{n},{s}));byte(1,10);" for a,n,s in cases)
    for first, second in product([1,-1], [0,1,-1]):
        expr = "s" + ("+" if first>0 else "-") + "x[i]"
        if second:
            expr += ("+" if second>0 else "-") + "i64(y[i])"
        program = f"""task {{buf pad[3]; words x[21]; words y:u64[19];
            proc f(a,n,seed) {{
              var s=seed; var i=a;
              while i<n {{ s={expr}; i=i+1; }}
              if i<a || i<n {{return 999;}} return s;
            }}
            proc main(){{ pad[0]=99; {init} if pad[0]+i64(y[0])!=102 {{return 1;}} {calls} return 0; }}
        }}"""
        def result(a,n,s):
            total = sum(first*(i*i+1)+second*(2*i+3) for i in range(a,n))
            return f"{s+total}\n"
        compare(work, arch, program, "".join(result(*case) for case in cases).encode(), "r")


def fills(work, arch):
    # Each cell is visible, including both sides of every unaligned group.
    for rhs in ("x[i]=8;y[i]=3;", "x[i]=8;x[i]=3;", "x[i]=8;"):
        for guard, end in (("n",17), ("stop",16), ("15",15)):
            source = f"""task {{ words x[19]; words y[18];
              proc f(n){{var i=2; let stop=n;
                while i<{guard} {{ {rhs} i=i+1; }}
                return i+stop;}}
              proc main(){{number(1,f({end}));var i=0;
                while i<18 {{number(1,x[i]); number(1,y[i]); i=i+1;}}
                return 0;}}
            }}"""
            token = "83" if "y" in rhs else "30" if "=3" in rhs else "80"
            expect = str(end*2) + "00"*2 + token*(end-2) + "00"*(18-end)
            compare(work, arch, source, expect.encode(), "f")


def boundaries(work, arch):
    for start, n, seed, x, y, want in (
        (0,8,HIGH,1,1,None), (0,8,LOW,0,1,None), (0,8,0,HIGH,HIGH,0),
        (0,8,1,HIGH,HIGH,None), (0,8,0,LOW,0,LOW), (0,8,0,-1,1,-2),
        (0,8,0,2**32,1,2**32-1), (0,8,0,2**32-1,1,2**32-2),
        (0,8,0,0,2**63,None), (0,8,0,0,2**64-1,None), (0,9,0,2,3,None),
        (-1,7,0,2,3,None), (-1,-1,0,2,3,0), (HIGH,LOW,1,2,3,1),
    ):
        program = f"""task {{ words x[10]; words y:u64[8];
          proc f(n){{ var i={start};var s={seed};
            while i<n {{s=s+x[i]-i64(y[i]); i=i+1;}}
            return s;}}
          proc main(){{x[5]={x};y[5]={y}u;number(1,f({n}));return 0;}}
        }}"""
        compare(work, arch, program, None if want is None else str(want).encode(), "r")
    for a, n in [(-1,7), (0,9), (0,HIGH)]:
        program = f"""task {{words x[10]; words y[8];
          proc f(n){{ var i={a}; while i<n {{ x[i]=1; y[i]=2; i=i+1; }}return x[0]+y[0];}}
          proc main(){{byte(1,65);return f({n});}} }}"""
        compare(work, arch, program, None, "f", b"A")


def registers(work, arch):
    # Exercise every ModRM / AArch64 register pair with live neighbours.
    for i, s in product(range(6), repeat=2):
        if i == s:
            continue
        init = "".join(f"var v{k}={k};" for k in range(6))
        total = "+".join(f"v{k}" for k in range(6))
        src = f"""task {{words x[21];
          proc f(n){{ {init} while v{i}<n {{ x[v{i}]=13; v{i}=v{i}+1; }}
            v{i}={i};
            while v{i}<n {{ v{s}=v{s}+x[v{i}]; v{i}=v{i}+1; }}
            return {total};}}
          proc main(){{number(1,f(21));return 0;}}
        }}"""
        compare(work, arch, src, str(15+(21-i)*14).encode(), "fr")


def nested(work, arch):
    # Compiling an eligible inner loop must invalidate its enclosing candidate.
    src = """task { words a[21]; words b[20];
      proc f(n) { var i=0; var s=0;
        while i<n {
          a[i]=7;
          var j=i;
          while j<n {b[j]=4; j=j+1;}
          s=s+a[i]+b[i];
          i=i+1;
        }
        return s;
      }
      proc main() {number(1,f(20));return 0;}
    }"""
    compare(work, arch, src, b"220", "f")
    # A marker before a late, failing conversion must remain observable.
    src = """task { words a:u64[16];
      proc f(n) { var i=0; var s=0;
        while i<n { s=s+i64(a[i]); i=i+1; }
        return s;
      }
      proc main() {a[15]=9223372036854775808u;byte(1,77);number(1,f(16));return 0;}
    }"""
    compare(work, arch, src, None, "r", b"M")


def exclusions(work, arch):
    for guard, body, want in (
        ("i<3", "s=s+x[i];i=i+1;", "3"), ("i<12", "s=s+x[i];i=i+1;", None),
        ("i<i", "s=s+x[i];i=i+1;", "1"), ("i<s", "s=s-x[i];i=i+1;", "0"),
        ("i<=6", "s=s+x[i];i=i+1;", "3"), ("i<n", "s=s+x[i];i=i+2;", "2"),
        ("i<n", "s=s+x[i]+x[i]+x[i];i=i+1;", "7"),
        ("i<n", "s=s+x[0];i=i+1;", "9"), ("i<n", "s=s+x[i]*2;i=i+1;", "5"),
        ("i<n", "s=s+x[i+0];i=i+1;", "3"), ("i<n", "i=i+1;s=s+x[i];", "2"),
        ("i<n", "s=s+x[i];i=i+1;mark();", "."*8+"3"),
        ("i<n", "mark();x[i]=1;i=i+1;", "."*8+"1"),
        ("i<n", "x[i]=mark();i=i+1;", "."*8+"1"),
        ("i<n", "s=s+x[i];if i==2 {mark();} i=i+1;", ".3"),
        ("i<n", "s=s+x[i];s=s-1;i=i+1;", "-5"),
    ):
        program = f"""task {{words x[9];
          proc mark(){{byte(1,46);return 0;}}
          proc f(n){{var i=0;var s=1;while {guard} {{ {body} }}return s+n-8;}}
          proc main(){{if x[2]!=0 {{mark();}}x[0]=1;x[1]=1;number(1,f(8));return 0;}} }}"""
        compare(work, arch, program, want.encode() if want else None)


def stride_source(multiplier, modulus, cases, order="xi", limit="n"):
    names = dict(x="seed", i="start", p=11, q=13, r=17, s=19, t=23)
    defs = "".join(f"var {c}={names[c]};" for c in order)
    live = "+".join(c for c in order if c not in "xi") or "0"
    calls, expected = [], []
    for seed, start, stop in cases:
        n = stop if limit == "n" else int(limit)
        count = max(0, n - start)
        result = seed
        if count:
            result = abs(seed) * pow(multiplier, count, modulus) % modulus
            if seed < 0:
                result = -result
        for pick, value in enumerate((result, start + count, sum(names[c] for c in order if c not in "xi"))):
            calls.append(f"number(1,f({seed},{start},{stop},{pick}));byte(1,10);")
            expected.append(f"{value}\n")
    program = f"""task {{ proc f(seed,start,n,pick) {{
        {defs}
        while i<{limit} {{ x=x*{multiplier}%{modulus}; i=i+1; }}
        if pick==0 {{return x;}} if pick==1 {{return i;}}
        return {live}+n*0;
      }} proc main(){{ {''.join(calls)} return 0; }} }}"""
    return program, "".join(expected).encode()


def strides(work, arch):
    marker = bytes.fromhex("c5bdf4c0")  # vpmuludq ymm0,ymm8,ymm0
    cases = [(7, 10, 5), (7, 10, 10), (-13, 0, 4111), (17, -1, 4098),
             (0, 2, 4098), (1, HIGH-4096, HIGH), (33, 9, 4104)]
    cases += [(n+1, 47, 47+4096+n) for n in range(64)]
    for mul, k, order in ((17, 16, "xi"), (48271, 31, "ix"), (3, 2, "pqxirs"),
                          (HIGH >> 32, 29, "ipqrstx"), (129, 15, "pqrsix")):
        d = 2**k - 1
        probes = cases + [(v, 0, 8224) for v in (d-1, d, d+1)]
        src, want = stride_source(mul, d, probes, order)
        active = arch == "x86_64"
        compare(work, arch, src, want, "s" if active else "")
        if active:
            for cpu in ("qemu64,avx=off", "max,avx2=off", "max"):
                execute([work/"optimized"], ["qemu-x86_64-static", "-cpu", cpu], want)
    src, want = stride_source(48271, 2**31-1, [(123, 0, 4128)], limit="4128")
    compare(work, arch, src, want, "s" if arch == "x86_64" else "")
    for seed in (HIGH, LOW):
        bad, _ = stride_source(48271, 2**31-1, [(seed, 0, 8192)])
        compare(work, arch, bad, None, "s" if arch == "x86_64" else "")
    if arch != "x86_64":
        return
    # Instrument the compiler before it seals the output. With no scalar
    # tail, a successful vector commit is observable as a zero state.
    # Corrupting just the last vector must instead force a complete replay.
    source = (ROOT/"src/task_vector.s").read_text()
    (work/"src").mkdir(exist_ok=True)
    for corrupt in (False, True):
        if corrupt:
            code = source.replace("    sub rsp,256", "    vpxor ymm7,ymm7,ymm7\n    sub rsp,256")
            expected = want
        else:
            code = source.replace("    movq rdx,xmm13", "    xor eax,eax\n    movq rdx,xmm13")
            expected = b"0\n4128\n0\n"
        require(code != source and not want.startswith(b"0\n"), "missing vector probe")
        (work/"src/task_vector.s").write_text(code)
        (work/"probe.kn").write_text(src)
        for command in (["as", "--64", "-I", ROOT, ROOT/"src/kern.s", "-o", "probe.o"],
                        ["ld", "-z", "noexecstack", "probe.o", "-o", "compiler"],
                        [work/"compiler", "build", "probe.kn", "--io", "--opt", "-o", "probe"]):
            subprocess.run(command, cwd=work, check=True, timeout=10)
        require(marker in (work/"probe").read_bytes(), "missing vector entry")
        execute([work/"probe"], ["qemu-x86_64-static", "-cpu", "max"], expected)
    # Deliberately include nonterminating near misses. Only compile these.
    for old, new in (("i<4128", "i<=4128"), ("i<4128", "i<x"), ("4128", "4095"),
                     ("x=x*", "x=i*"), ("i=i+1", "i=i+2"), ("i=i+1", "i=x+1"),
                     ("x=x*", "i=x*"), ("48271", "-48271"), ("2147483647", "2147483646"),
                     ("i=i+1", "byte(1,1); i=i+1")):
        other = src.replace(old, new, 1)
        opt = compile_pair(work, arch, other, profiles=True)[-1]
        require(marker not in opt.read_bytes(), ("false stride match", new))


def progressions(work, arch):
    code = """task {
      var final;
      proc total(a,b,start) {
        var i=a; var s=start;
        while i<b { s=s+i*FACTOR; i=i+1; }
        final=i; return s;
      }
      proc main() { number(1,total(ARGS)); byte(1,32); number(1,final); return 0; }
    }"""
    pattern = bytes.fromhex("480fafca48d1e94869c9")
    cases = [(0, 79, 13, 2), (7, 32, -130, 127), (12, 1000, 3, 128),
             (1, 502, -520, 2147483647), (-8, 8, 8, 5), (7, 7, 3, 9),
             (18, -3, 79, 17), (-10, -4, 9, 32), (0, 4, HIGH-12, 2),
             (0, 4, HIGH-11, 2), (HIGH-3, HIGH, 0, 3),
             (2**31-3, 2**31, 0, 2), (2**31-4, 2**31-1, -HIGH, 2147483647),
             (2**31-5, 2**31-1, -HIGH, 2147483647)]
    for a, b, seed, factor in cases:
        src = code.replace("FACTOR", str(factor)).replace("ARGS", f"{a},{b},{seed}")
        value = seed
        expected = None
        for j in range(a, b):
            if not LOW <= j*factor <= HIGH or not LOW <= value+j*factor <= HIGH:
                break
            value += j*factor
        else:
            expected = f"{value} {max(a,b)}".encode()
        compare(work, arch, src, expected, "p" if arch == "x86_64" else "")
    if arch != "x86_64":
        return
    # Move both slots across register banks, including the two legacy registers.
    for k in range(1, 5):
        extra = "".join(f"let x{j}=1;" for j in range(k))
        body = code.replace("var i=a; var s=start;", extra + "var s=start; var i=a;")
        body = body.replace("final=i;", "final=i" + "".join(f"+x{j}" for j in range(k)) + ";")
        src = body.replace("FACTOR", "201").replace("ARGS", "3,73,0")
        compare(work, arch, src, f"{sum(range(3,73))*201} {73+k}".encode(), "p")
    # Check the literal bound too. The second use of b keeps the parameter live.
    src = code.replace("FACTOR", "3").replace("ARGS", "8,0,9").replace("i<b", "i<65").replace("i=a", "i=a+b")
    compare(work, arch, src, b"6165 65", "p")
    for left, right in (("i<65", "i<=65"), ("i<65", "i<s"), ("i*3", "s*3"),
                        ("i*3", "i*128+1"), ("i*3", "i*-3"), ("i*3", "i/3"),
                        ("s=s+", "s=s-"), ("s=s+", "s=i+"), ("i=i+1", "i=i+2"),
                        ("i=i+1", "i=s+1"), ("i=i+1", "byte(1,42); i=i+1")):
        other = src.replace(left, right, 1)
        opt = compile_pair(work, arch, other, profiles=True)[-1]
        require(pattern not in opt.read_bytes(), ("false progression match", right))


def run(work):
    for arch, _ in TARGETS:
        for test in (reductions, fills, boundaries, registers, nested, exclusions, strides, progressions):
            test(work, arch)
            print(arch, test.__name__, "passed", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        replay_model(work, "Progression", {
            "propext, Quot.sound": "twice formula productFits partialSum",
            "propext, Classical.choice, Quot.sound": "termFits accumulator",
        })
        replay_model(work, "VectorLoops", {
            "": "stepJoin",
            "propext": "statePower",
            "propext, Classical.choice, Quot.sound": "enter doubling growth intermediates commit maskShift",
            "propext, Quot.sound": (
                "groups highHalf signedTerm subtraction modular reorder distinct "
                "foldResidue foldBound factorBound factorSquare strideBound machineBounds "
                "boundedLane laneResidue evenFactor lastBlock adjacent strideTail"
            ),
        })
        run(work)

"""Replay signed quotient and remainder models and exercise x86 literal paths."""
from pathlib import Path
import random
import tempfile
import subprocess

from call_registers import replay_model
from loop_registers import HIGH, LOW, TRAP, compile_pair, execute, require
from evaluation.conformance.arithmetic import div


def compare(work, d, rng):
    values = {LOW, HIGH, 0}
    for k in (LOW // d + 1, -2, -1, 0, 1, 2, HIGH // d):
        values.update(k*d+i for i in (-1, 0, 1) if LOW <= k*d+i <= HIGH)
    values.update(rng.randint(LOW, HIGH) for _ in range(32))
    inputs = sorted(values)
    calls = "".join(f"part({x});" for x in inputs)
    source = f"""task {{
      proc part(n) {{
        var a=n; var b=0; var i=0;
        while i<1 {{
          let r=(a+b)%{d};
          say(a/{d});
          say((a+b)/{d});
          number(1,r); byte(1,10);
          number(1,a%{d}); byte(1,10);
          i+=1;
        }}
        return 0;
      }}
      proc main() {{ {calls} return 0; }}
    }}"""
    expected = "".join(f"{div(x,d)[0]}\n"*2 + f"{div(x,d)[1]}\n"*2 for x in inputs).encode()
    images = compile_pair(work, "x86_64", source, profiles=True)
    execute(images, [], expected)
    code = images[-1].read_bytes()
    reciprocal = 3 <= d < 2**31 and bool(d & (d-1))
    remainder = reciprocal and bool(d & (d+1))
    patterns = {"4829ca480f42d04839ca": int(remainder),
                "48f7ea4801ca48c1fa": int(remainder) + 2*int(reciprocal)}
    for pattern, count in patterns.items():
        require(code.count(bytes.fromhex(pattern)) == count, (d, pattern))
    quotient = bytes.fromhex("48c1e83f4801c24889d0")
    for i, image in enumerate(images):
        applies = i == 2 and reciprocal
        require(image.read_bytes().count(quotient) == (2 if applies else 0), (d, i))
    return 4*len(inputs)


def exclusions(work):
    source = """task {
      proc divisor() { byte(1,65); return 6; }
      proc part(x,d,u:u64) {
        say(x/divisor());
        say(x/d);
        say(x/2147483649);
        say(u/6u);
        return 0;
      }
      proc main() { part(-43,6,18446744073709551615u); return 0; }
    }"""
    images = compile_pair(work, "x86_64", source, profiles=True)
    execute(images, [], b"A-7\n-7\n0\n3074457345618258602\n")
    require(bytes.fromhex("48c1e83f4801c24889d0") not in images[-1].read_bytes(), "divisor shape")


def zero_tests(work, rng):
    count = 0
    for k in range(1, 33):
        for d in (1 << k, -(1 << k)):
            values = [LOW, LOW+1, HIGH, -1, 0, 1, -d-1, -d, -d+1, d-1, d, d+1]
            values.extend(rng.randint(LOW, HIGH) for _ in range(8))
            calls = "".join(f"part({x});" for x in values)
            source = f"""task {{
              proc part(x) {{
                if x%{d} == 0 {{ byte(1,65); }}
                if (x%{d}) != 0 {{ byte(1,66); }}
                if x%{d} < 0 {{ byte(1,67); }}
                if x%{d} == 1 {{ byte(1,68); }}
                if (x%{d})+1 == 0 {{ byte(1,69); }}
                return 0;
              }}
              proc main() {{ {calls} return 0; }}
            }}"""
            residues = [div(x, d)[1] for x in values]
            expected = "".join(("A" if r == 0 else "B") + "C"*(r < 0) +
                               "D"*(r == 1) + "E"*(r == -1) for r in residues)
            images = compile_pair(work, "x86_64", source, profiles=True)
            execute(images, [], expected.encode())
            pattern = b"\xa9" + ((1 << k)-1).to_bytes(4, "little")
            for index, image in enumerate(images):
                hits = sum(image.read_bytes().count(pattern + op) for op in (b"\x0f\x84", b"\x0f\x85"))
                require(hits == (2 if index == 2 and k <= 31 else 0), (k, d, index, hits))
            count += 5*len(values)
    print(count, "signed power comparisons per profile")
    for expr in ("(x+1)%2", "x%0", "(-9223372036854775808)%-1"):
        source = f"""task {{ proc main() {{
          let x={HIGH}; byte(1,65);
          if {expr} == 0 {{ byte(1,66); }}
          return x-x;
        }} }}"""
        for exe in compile_pair(work, "x86_64", source, profiles=True):
            result = subprocess.run([exe], capture_output=True, timeout=5)
            require((result.returncode, result.stdout, result.stderr) == (2, b"A", TRAP), expr)


def indexed_words(work):
    d = 1000003
    pattern = bytes.fromhex("490384cf")
    correction = bytes.fromhex("4829ca480f42d04839ca")
    # Every ordered pair of distinct promoted slots, including REX.R
    # and base registers. Read the same j under two different capacities.
    procs, calls = [], []
    for j in range(10):
        for i in range(10):
            if i == j:
                continue
            name = f"p{j}{i}"
            decl = "".join(f"var k{n}={3 if n == j else 1 if n == i else 0};" for n in range(10))
            live = "".join(f"+k{n}" for n in range(10) if n not in (i, j))
            procs.append(f"""proc {name}() {{
              {decl}
              while true {{ return (a[k{j}]+b[k{j}-k{i}])%{d}{live}; }}
              return 0;
            }}""")
            calls.append(f"say({name}());")
    source = ("task { words a[8]; words b[5]; " + "".join(procs) +
              "proc main() { a[3]=999999; b[2]=72;" + "".join(calls) + "return 0; }}")
    for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
        images = compile_pair(work, arch, source, profiles=True)
        execute(images, runner, b"68\n"*len(calls))
        if arch == "x86_64":
            for index, image in enumerate(images):
                code = image.read_bytes()
                count = len(calls) if index == 2 else 0
                require(code.count(pattern) == count, ("indices", index, code.count(pattern)))
                require(code.count(correction) == count, ("corrections", index))
    print(len(calls), "ordered register pairs per target and profile")


def indexed_controls(work):
    d = 1000003
    probe = """task {
      words a[8]; words b[5];
      proc effect() {byte(1,66); return 1;}
      proc probe(x,y,u,v) {
        var j=x; var i=y;
        a[3]=u; b[2]=v;
        while true { return EXPR; }
        return 0;
      }
      proc main() {byte(1,65); CALLS return 0;}
    }"""
    marker = bytes.fromhex("490384cf")
    def check(expr, calls, expected, folded):
        source = probe.replace("CALLS", calls).replace("EXPR", expr)
        if "effect()" not in expr:
            source = source.replace("proc effect() {byte(1,66); return 1;}", "")
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            images = compile_pair(work, arch, source, profiles=True)
            for n, exe in enumerate(images):
                if arch == "x86_64":
                    require((marker in exe.read_bytes()) == (folded and n == 2), expr)
                r = subprocess.run([*runner, exe], capture_output=True, timeout=10)
                want = (2, b"A", TRAP) if expected is None else (0, b"A"+expected, b"")
                require((r.returncode, r.stdout, r.stderr) == want, (expr, arch, n, r))

    expr = "(a[j]+b[j-i])%1000003"
    values = [LOW, LOW+1, -2*d, -d, -1, 0, 1, d-1, d, d+1, 2*d-1, 2*d, HIGH]
    rng = random.Random(3517)
    values.extend(rng.randint(LOW, HIGH) for _ in range(128))
    calls = "".join(f"say(probe(3,1,{v},0));" for v in values)
    check(expr, calls, "".join(f"{div(v,d)[1]}\n" for v in values).encode(), True)
    for j, i, a, b in ((3, LOW, 0, 0), (3, HIGH, 0, 0), (3, 4, 0, 0), (3, -2, 0, 0),
                       (8, 6, 0, 0), (-1, -1, 0, 0), (3, 1, HIGH, 1), (3, 1, LOW, -1)):
        check(expr, f"say(probe({j},{i},{a},{b}));", None, True)
    call = "say(probe(3,1,8,9));"
    check("a[j]+b[j-i]", call, b"17\n", True)
    check("a[j]-b[j-i]", call, b"-1\n", False)
    check("a[i]+b[j-i]", call, b"9\n", False)
    check("a[j]+b[j+i]", call, b"8\n", False)
    check("a[j]+b[j-i+1]", call, b"8\n", False)
    check("a[j]+b[j-i*effect()]", call, b"B17\n", False)
    check("a[j]+b[j-i*effect()]", "say(probe(8,1,0,0));", None, False)
    print(len(values), "signed residues, 8 trap cases and 7 matching controls per target and profile")


def main(work):
    replay_model(work, "LiteralRemainder", {
        "propext, Classical.choice, Quot.sound": "multiplier bracket quotient_eq remainder attempt_eq corrected product zeroMask "
                                             "difference_guard difference_value indexed_remainder",
    })
    indexed_words(work)
    indexed_controls(work)
    exclusions(work)
    zero_tests(work, random.Random(812))
    rng = random.Random(3452)
    divisors = {2**k+i for k in range(2, 32) for i in (-2, -1, 0, 1, 2)}
    divisors.update(rng.randrange(3, 2**31) for _ in range(32))
    divisors.update((-10, 3, 6, 7, 10, 1000003))
    print(sum(compare(work, d, rng) for d in sorted(divisors)), "literal division and remainder results")
    for term in ("(x+1)/6", "x/0", "(0-x-1)/-1", "(x+1)%10", "x%0", "(0-x-1)%-1"):
        source = f"task {{ proc f(x) {{ return {term}; }} proc main() {{ f({HIGH}); return 0; }} }}"
        execute(compile_pair(work, "x86_64", source, profiles=True), [], None)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        main(Path(folder))

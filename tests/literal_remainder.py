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


def main(work):
    replay_model(work, "LiteralRemainder", {
        "propext, Classical.choice, Quot.sound": "multiplier bracket quotient_eq remainder attempt_eq corrected product zeroMask",
    })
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

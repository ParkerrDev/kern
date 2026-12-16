"""Replay the signed remainder model and exercise both x86 literal paths."""
from pathlib import Path
import random
import tempfile

from call_registers import replay_model
from loop_registers import HIGH, LOW, compile_pair, execute, require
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
          number(1,r); byte(1,10);
          number(1,a%{d}); byte(1,10);
          i+=1;
        }}
        return 0;
      }}
      proc main() {{ {calls} return 0; }}
    }}"""
    expected = "".join(f"{div(x,d)[1]}\n"*2 for x in inputs).encode()
    images = compile_pair(work, "x86_64", source, profiles=True)
    execute(images, [], expected)
    code = images[-1].read_bytes()
    for pattern in ("4829ca480f42d04839ca", "48f7ea4801ca48c1fa"):
        applies = 3 <= d < 2**31 and d & (d-1) and d & (d+1)
        require((bytes.fromhex(pattern) in code) == bool(applies), (d, pattern))
    return 2*len(inputs)


def main(work):
    replay_model(work, "LiteralRemainder", {
        "propext, Classical.choice, Quot.sound": "multiplier bracket quotient_eq remainder attempt_eq corrected product",
    })
    rng = random.Random(3452)
    divisors = {2**k+i for k in range(2, 32) for i in (-2, -1, 0, 1, 2)}
    divisors.update(rng.randrange(3, 2**31) for _ in range(32))
    divisors.update((-10, 10, 1000003))
    print(sum(compare(work, d, rng) for d in sorted(divisors)), "literal remainder results")
    for term in ("(x+1)%10", "x%0", "(0-x-1)%-1"):
        source = f"task {{ proc f(x) {{ return {term}; }} proc main() {{ f({HIGH}); return 0; }} }}"
        execute(compile_pair(work, "x86_64", source, profiles=True), [], None)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        main(Path(folder))

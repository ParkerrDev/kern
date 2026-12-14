"""Compare independent solver answers with bounded checking on seeded source programs."""
from collections import Counter
from pathlib import Path
from random import Random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TERMS = ["x","y","-9223372036854775808","-1","0","1","17","9223372036854775807"]


def programs():
    rng = Random(82119)

    def expr(depth):
        if depth == 0 or rng.randrange(5) < 2:
            return rng.choice(TERMS)
        if rng.randrange(4):
            return rng.choice(["min","max"]) + f"({expr(depth-1)},{expr(depth-1)})"
        return f"(if {condition(depth-1)} {{ {expr(depth-1)} }} else {{ {expr(depth-1)} }})"

    def condition(depth):
        if depth and rng.randrange(4) == 0:
            return f'!({condition(depth-1)} {rng.choice(["&&","||"])} {condition(depth-1)})'
        return f'{expr(depth)}{rng.choice(["<",">",">=","<=","==","!="])}{expr(depth)}'

    for index in range(480):
        body = f"if x<y {{ {expr(2)} }} else {{ {expr(2)} }}"
        program = f"fn choose(x,y)={body}\nfn main(y,x)=choose(y,x)\n"
        x,y = rng.choice(["x","y"]),rng.choice(["x","y"])
        rhs = rng.choice([f"choose({x},{y})",expr(3),"x","y","main(y,x)"])
        op = rng.choice(["<",">","==","==","<=",">=","!="])
        guard = rng.choice(["","",f" req {condition(1)}"])
        yield program, f"law test(x,y){guard} = main(x,y){op}{rhs}\n", index%2 == 1


def verdict(args, *flags, arm=False):
    tool = ROOT/("kern-cross" if arm else "kern")
    target = ["--target","aarch64"] if arm else []
    result = subprocess.run([tool,"check",*args,*flags,*target],timeout=10,capture_output=True)
    if result.returncode == 0 and result.stderr == b"checked\n":
        return "ok"
    if result.returncode == 1:
        return result.stderr.decode().split(": ")[-1][:3]
    raise AssertionError(result)


def check(work):
    program = work/"subject.kn"
    spec = work/"contract.kn"
    counts = Counter()
    for index,(body,law,strict) in enumerate(programs()):
        program.write_text(body)
        spec.write_text(law)
        args = [program,"--laws",spec] + (["--strict"] if strict else [])
        expected = verdict(args)
        local = verdict(args,"--order","--no-solver")
        cross = verdict(args,"--order","--no-solver",arm=True)
        combined = verdict(args,"--order")
        if (expected not in ("ok","E34","E37","E52") or local not in ("E47","ok")
                or (local=="ok" and expected!="ok") or cross!=local or combined!=expected):
            raise AssertionError((index,body,law,strict,expected,local,cross,combined))
        counts[expected,local] += 1
    if min(counts["ok","ok"],counts["E34","E47"],counts["E37","E47"],counts["E52","E47"])==0:
        raise AssertionError("incomplete coverage of success and rejection paths")
    for (expected,local),count in sorted(counts.items()):
        print(f"Z3 {expected}, local {local}, {count} cases")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))

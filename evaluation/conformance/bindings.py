"""Local ownership transfer, lexical lifetime and initialization witnesses."""
from . import Execution, IO, literal, number, paired, task


def ownership(seed):
    for width in (1, 2, 5, 17, 64):
        values = literal(seed, "move", width)
        mid = width // 2
        start = f"fn main()={{let a={values}; let b=a; "
        variants = [
            ("moved-index", f"b[{mid}]", f"a[{mid}]", values[mid]),
            ("moved-length", "len(b)", "len(a)", width),
            ("second-move", "let c=b; c[0]", "let c=a; c[0]", values[0]),
        ]
        for rule, ok, bad, answer in variants:
            yield paired(f"{rule}/length-{width}", start + ok + "}", [number(answer)], start + bad + "}", "E18")
        start = f"fn main(x)={{let a={values}; "
        ok = start + "let b=a; if x==0 {b[0]} else {b[len(b)-1]}}"
        bad = start + "if x==0 {let b=a; b[0]} else {a[len(a)-1]}}"
        yield paired(f"conditional-transfer/length-{width}", ok, [number(values[0], 0), number(values[-1], 1)],
                     bad, "E19")


def lifetimes(seed):
    bound = abs(literal(seed, "scope", 1)[0]) + 1
    expressions = [("x", lambda x: x), (f"min(x,{bound})", lambda x: min(x, bound)),
                   (f"max(x,-{bound})", lambda x: max(x, -bound)),
                   (f"if x>0 {{{bound}}} else {{0}}", lambda x: bound if x > 0 else 0)]
    for index, (expr, evaluate) in enumerate(expressions):
        block = "{let t=" + expr + "; t}"
        contexts = [
            ("nested-block", "fn main(x)={let v=" + block + "; ", evaluate),
            ("then-branch", "fn main(x)={let v=if x>0 " + block + " else {x}; ",
             lambda x: evaluate(x) if x > 0 else x),
            ("else-branch", "fn main(x)={let v=if x>0 {x} else " + block + "; ",
             lambda x: x if x > 0 else evaluate(x)),
            ("initializer", "fn main(x)={let a=[" + block + ",x]; let v=a[0]; ", evaluate),
            ("call-frame", "fn local(x)=" + block + " fn main(x)={let v=local(x); ", evaluate),
        ]
        for name, head, fn in contexts:
            runs = [number(fn(x), x) for x in (-bound-1, 0, bound+1)]
            yield paired(f"{name}/value-{index}", head + "v}", runs, head + "t}", "E17")

    yield from loop_lifetimes(seed)


def loop_lifetimes(seed):
    # Exercise names used early on every back edge, sibling declarations
    # with the same spelling and final reads inside the next initializer.
    for index, raw in enumerate(literal(seed, "loop-lifetimes", 16)):
        depth = 8 + index
        values = literal(seed, f"chain/{index}", depth)
        steps = "".join(f"let v{k+1}=v{k}+({value}); " for k, value in enumerate(values))
        rounds = 2 + index % 4
        name = f"v{depth}"
        src = f"""task {{
          proc total(n) {{
            var sum=0;
            var i=0;
            while i<n {{
              let carry={raw}+i;
              var j=0;
              while j<{rounds} {{
                let v0=carry+j;
                {steps}
                if j%2==0 {{
                  let out={name}+1;
                  sum=sum+out;
                }} else {{
                  let out={name}-1;
                  sum=sum+out;
                }}
                j=j+1;
              }}
              i=i+1;
            }}
            return sum;
          }}
          proc main() {{ number(1,total(argc()-1)); return 0; }}
        }}
"""
        runs = []
        for count in (0, 1, 5):
            answer = sum(raw + i + j + sum(values) + (-1)**j
                         for i in range(count) for j in range(rounds))
            runs.append(Execution(("arg",)*count, stdout=str(answer)))
        escaped = ("carry", "j", name, "out")[index % 4]
        bad = src.replace("return sum;", f"return sum+{escaped};")
        yield paired(f"loop-lifetime/{depth}/{escaped}", src, runs, bad, "E17", IO)


def initialization(seed):
    n = abs(literal(seed, "init", 1)[0]) % 200 + 13
    for tag, decl, init, value in [
        ("zero-byte", "buf b[3];", "b[2]", 0),
        ("zero-word", "words w[2];", "w[1]", 0),
        ("zero-global", "var g;", "g", 0),
        ("local", "", str(n), n),
        ("call", "proc double(x){return x+x;}", f"double({n})", n*2),
    ]:
        for op, calc in [("+3", value+3), ("-7", value-7), ("*9", value*9), ("%5", value % 5)]:
            rest = op + "; number(1,y); return 0;"
            ok = task("var y=" + init + rest, decl)
            bad = task("var y=(" + init + op + ")+y; number(1,y); return 0;", decl)
            yield paired(f"{tag}/self-initializer/{op}", ok, [Execution(stdout=str(calc))], bad, "E17", IO)


FAMILIES = dict(ownership=ownership, lifetimes=lifetimes, initialization=initialization)

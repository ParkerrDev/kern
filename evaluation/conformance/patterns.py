"""Public closed-domain controls. Expected results use named lookup, independent of tag order."""
from . import Execution, IO, literal, number, paired, task


def tables(seed):
    for n in (1, 2, 3, 5, 8, 17, 32, 64):
        names = [f"V{i}" for i in range(n)]
        scores = literal(seed, f"order-{n}", n)
        order = sorted(names, key=dict(zip(names, scores)).get)
        # Distinct results for every arm. Select by input in declaration order.
        values = {name: n*101 - 97*i for i, name in enumerate(names)}
        decl = "enum K {" + ",".join(names) + "}\n"
        choose = "K." + names[-1]
        for i in reversed(range(n-1)):
            choose = f"if x=={i} {{K.V{i}}} else {{{choose}}}"
        args = "x" if n > 1 else ""
        arms = [f"{k}:{values[k]}" for k in order]
        head = f"fn select({args}):K={choose}\nfn main({args})=match select({args}) {{"
        source = decl + head + ",".join(arms) + "}\n"
        runs = [number(values[k], i) if args else number(values[k]) for i, k in enumerate(names)]
        if n in (1, 3, 8, 32):
            invalid = source.replace("}", ",Added}", 1)
            rule = "extend"
        else:
            del arms[n//2]
            invalid = decl + head + ",".join(arms) + "}\n"
            rule = "omit"
        yield paired(f"{rule}/{n}", source, runs, invalid, "E87", ("--no-solver",))


def patterns(seed):
    yield from tables(seed)
    prefix = "enum Kind{A,B} enum Other{A,B}\n"
    binary = "fn main(i)=match if i==0 {Kind.A} else {Kind.B} {A:7,B:9}\n"
    both = [number(7, 0), number(9, 1)]
    cases = (
        ("duplicate", "A:7,B:9", "A:7,Kind.A:9", "E86"),
        ("extra-after-complete", "A:7,B:9", "A:7,B:9,A:0", "E86"),
        ("wrong-owner", "Kind.A:7,B:9", "Other.A:7,B:9", "E84"),
        ("undeclared-case", "A:7,Kind.B:9", "A:7,Kind.C:9", "E84"),
        ("empty-match", "B:9,A:7,", "", "E87"),
        ("wrong-result", "B:9,A:7", "B:9,A:Kind.A", "E12"),
        ("wildcard", "Kind.B:9,Kind.A:7", "_:9,Kind.A:7", "E84"),
    )
    for name, good, bad, code in cases:
        source = prefix + binary.replace("A:7,B:9", good)
        # Give each repeated positive a distinct, semantically relevant declaration order.
        if name == "extra-after-complete":
            source = source.replace("Kind{A,B}", "Kind{B,A}")
        yield paired(name, source, both, source.replace(good, bad), code)

    def mutation(rule, body, old, new, code, runs=both, erased=None):
        source = prefix + body + "\n"
        assert source.count(old) == 1
        return paired(rule, source, runs, source.replace(old, new), code, erased=erased)

    yield mutation("nested", "fn main(i)=match i==0 {false:9,true:match Kind.A {B:0,A:7}}",
                   "B:0,A:7", "A:7", "E87")
    yield mutation("boolean", "fn main(i)=match i!=0 {true:9,false:7}", ",false:7", "", "E87")
    yield mutation("static-dead-arm", "fn main(i)=match true {true:i,false:match Kind.B {A:1,B:2}}",
                   "A:1,B:2", "A:1", "E87", [number(-11, -11)])
    yield mutation("nominal", "fn take(x:Kind)=match x {A:7,B:9} fn main()=take(Kind.B)",
                   "take(Kind.B)", "take(Other.B)", "E12", [number(9)])
    yield mutation("subject", "fn main()=match Kind.A {A:17,B:19}",
                   "Kind.A", "0", "E85", [number(17)])
    yield mutation("arm-path", "fn main(i)=match i==0 {true:7,false:9/i}", "i==0", "i==1", "E31")
    yield mutation("sibling-guard",
                   "fn check(k:Kind) req k==Kind.A = 7 fn main(i)=match if i==0 {Kind.A} else {Kind.B} "
                   "{A:check(Kind.A),B:9}", "B:9", "B:check(Kind.B)", "E32")
    theorem = "law exact(k:Kind)=match k {A:k==Kind.A,B:k==Kind.B}"
    yield mutation("exhaustive-law", binary + theorem, "B:k==Kind.B", "B:k==Kind.A", "E34",
                   erased=prefix+binary)
    helper = "fn select(c:Kind,x):Kind=match x==0 {true:c,false:Kind.B}\n"
    src = prefix + helper + task(
        "var c=Kind.A; c=select(c,0); let v=match select(c,0) {B:9/0,A:7}; number(1,v); return 0;")
    yield paired("task-boundary", src, [Execution(stdout="7")],
                 src.replace("select(c,0)", "select(0,0)", 1), "E12", IO)


FAMILIES = {"pattern_exhaustiveness": patterns}

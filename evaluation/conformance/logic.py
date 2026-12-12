"""Proof and authority boundaries that can be exercised by the shipped compiler."""
from . import MAX, MIN, literal, number, paired


def transforms(k):
    return [
        (f"min(x,{k})", lambda x: min(x, k)),
        (f"max(x,-{k})", lambda x: max(x, -k)),
        (f"if x<{k} {{x}} else {{0}}", lambda x: x if x < k else 0),
        (f"if x=={k} {{1}} else {{0}}", lambda x: int(x == k)),
        (f"max(-{k},min(x,{k}))", lambda x: max(-k, min(x, k))),
    ]


def inputs(k, fn):
    return [number(fn(x), x) for x in (MIN, -k, 0, k, MAX)]


def effects(seed):
    k = abs(literal(seed, "boundary", 1)[0])+1
    for i, (expr, fn) in enumerate(transforms(k)):
        ident = lambda x: x
        for position, body, expected in [
            ("direct", "fn main(x)=helper(x)", fn),
            ("nested", "fn relay(x)=helper(x) fn main(x)=relay(x)", fn),
            ("law", "fn main(x)=x law same(x)=helper(x)==(" + expr + ")", ident),
            ("never", "fn main(x)=x never different(x)=helper(x)!=(" + expr + ")", ident),
        ]:
            safe = "fn helper(x)=" + expr + "\n" + body
            yield paired(f"raw-{position}/{i}", safe, inputs(k, expected), "raw " + safe, "E62", ("--raw",))


def proof_holes(seed):
    # The same true proposition must fail closed when symbolic proof
    # obligations remain open and the external solver is disabled.
    for prop in ("x+1>x", "x*x>=0", "x-x==0", "x+7==7+x", "(x-2)*(x+2)==x*x-4"):
        for position, form in [
            ("law", "fn main(x)=x law fact(x:int)=" + prop),
            ("never", "fn main(x)=x never falsehood(x:int)=!(" + prop + ")"),
            ("prove", "fn main(x)={prove " + prop + "; x}"),
            ("ens", "fn main(x) ens " + prop.replace("x", "out") + " = x"),
        ]:
            yield paired(f"unresolved/{position}/{prop}", form, [number(x, x) for x in (MIN, 0, MAX)],
                         form, "E47", bad_flags=("--no-solver",))


def diverging_proofs(seed):
    for k in (1, 3, 23, 128, 65536):
        base = f"def prior(x:int)=x+{k}\n"
        for kind, body in [("unconditional", f"prior(x+{k})"),
                           ("branch", f"if x=={k} {{prior(x)}} else {{x}}"),
                           ("compound", f"prior(x)+prior(x*{k})"),
                           ("decreasing-unbounded", f"prior(x-{k})")]:
            proof = "def step(x:int)=" + body
            rest = "\nlaw result(x:int)=step(x)==(" + body + ")\nfn main(x)=x"
            # Integer descent alone does not terminate over unbounded Int.
            yield paired(f"recursive-definition/{kind}/{k}", base + proof + rest,
                         [number(k, k)], base + proof.replace("prior(", "step(") + rest, "E17")


def preconditions(seed):
    for k in (1, 2, 17, 257, 65535):
        for kind, good, bad, f in [
            ("lower", f"x>={k}", f"x>={k-1}", lambda x: x >= k),
            ("upper", f"x<={k}", f"x<={k+1}", lambda x: x <= k),
            ("exclude", f"x!={k}", f"x!={k+1}", lambda x: x != k),
            ("interval", f"x>=-{k} && x<{k}", f"x>=-{k} && x<={k}", lambda x: -k <= x < k),
        ]:
            head = f"fn restricted(x) req {good} = x\nfn main(x)=if "
            tail = " {restricted(x)} else {-77}"
            runs = [number(x if f(x) else -77, x) for x in (-k-1, -k, k-1, k, k+1)]
            yield paired(f"caller/{kind}/{k}", head+good+tail, runs, head+bad+tail, "E32")


def erasure(seed):
    for k in (1, 7, 255, 65536):
        for i, (body, fn) in enumerate(transforms(k)):
            erased = "fn main(x)=" + body
            math = "def model(x:int)=" + body + "\n"
            law = "\nlaw exact(x)=main(x)==model(x)"
            # Both compile the executable expression; the extra definition
            # and law must add no machine bytes. Ghost calls at runtime fail.
            yield paired(f"ghost/{k}/{i}", math + erased + law, inputs(k, fn),
                         math + "fn main(x)=model(x)" + law, "E22", erased=erased)


FAMILIES = dict(effects=effects, proof_holes=proof_holes, diverging_proofs=diverging_proofs,
                preconditions=preconditions, erasure=erasure)

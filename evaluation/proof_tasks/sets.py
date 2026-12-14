"""Independently reconstruct the Boolean list and index proof subset in Lean."""
import re

from . import ROOT, canonical, digest, fixtures, replay
from .naturals import Translation
from .sequences import RESERVED

EXAMPLE = ROOT.parents[1]/"examples/sets.kn"
BRIDGE = ROOT/"SetBridge.lean.inc"
TOKEN = re.compile(r"\s+|#[^\n]*|//[^\n]*|[a-zA-Z_][a-zA-Z_0-9]*|[0-9]+|==|\|\||&&|[!{}()=,|;:\[\]]")
BITS = "List Bool"
BOOL = "Bool"


def tokens(source):
    if len(source.encode()) > 1 << 20:
        raise ValueError("oversized module")
    cursor = 0
    while cursor < len(source):
        match = TOKEN.match(source,cursor)
        if not match:
            raise ValueError(f"unexpected byte at {cursor}")
        cursor = match.end()
        word = match[0]
        if not word.isspace() and not word.startswith(("#","//")):
            yield word


class Sets(Translation):
    def __init__(self, source):
        self.input = iter(tokens(source))
        self.current = next(self.input, None)
        self.defs = {}
        self.laws = {}

    def parameter(self):
        name = self.name()
        self.take(":")
        if self.current == "[":
            self.take()
            self.take("bool")
            self.take("]")
            return name,BITS
        if self.current not in ("nat","bool"):
            raise ValueError("expected a bit list, Boolean or natural")
        return name, (BOOL if self.take()=="bool" else "Nat")

    def atom(self, env, depth):
        if self.current == "!":
            self.take()
            arg,kind = self.expr(env,depth+1,3)
            if kind!=BOOL:
                raise ValueError("expected Boolean operand")
            return f"(Bool.not {arg})",BOOL
        if self.current == "(":
            self.take()
            value = self.expr(env,depth+1)
            self.take(")")
            return value
        if self.current in ("true","false"):
            return self.take(),BOOL
        if self.current and self.current.isdecimal():
            value = int(self.take())
            if value>255:
                raise ValueError("literal too large")
            return str(value),"Nat"
        name = self.name()
        if self.current != "(":
            if name not in env:
                raise ValueError("unbound variable")
            return env[name]
        if name=="nil":
            self.take("(")
            self.take("bool")
            self.take(")")
            return "(@List.nil Bool)",BITS
        params = self.arguments(lambda:self.expr(env,depth+1))
        if name=="cons":
            op,domain,result = "List.cons",(BOOL,BITS),BITS
        elif name in self.defs:
            op = "k_"+name
            domain,result = self.defs[name]
        else:
            raise ValueError("unknown function")
        if tuple(t for _,t in params)!=domain:
            raise ValueError("wrong argument types")
        return "("+" ".join([op,*(x for x,_ in params)])+")",result

    def expr(self, env, depth=0, minimum=1):
        if depth>=256:
            raise ValueError("term too deep")
        lhs,kind = self.atom(env,depth)
        levels = {"||":1,"&&":2}
        while levels.get(self.current,0)>=minimum:
            op = self.take()
            rhs,other = self.expr(env,depth+1,levels[op]+1)
            if kind!=BOOL or other!=BOOL:
                raise ValueError("expected Boolean operands")
            lhs = f"({lhs} {op} {rhs})"
        return lhs,kind

    def induction(self, env):
        self.take("by")
        axis = self.name()
        if axis not in env or env[axis][1]!=BITS:
            raise ValueError("expected list axis")
        extra = []
        while self.current==",":
            self.take()
            p = self.name()
            if p not in env or p==axis or p in extra:
                raise ValueError("invalid split")
            extra.append(p)
        # Generalize every split variable before induction. The kernel
        # reconstructs each branch, including both unequal-length cases.
        variables = [env[p][0] for p in extra]
        general = " generalizing "+" ".join(variables) if extra else ""
        splits = "".join(f"cases {v} <;> " for v in variables)
        rules = [f"k_{n}.eq_{i}" for n in self.defs for i in (1,2,3)]
        rules += ["Bool.or_self","Bool.false_or","Bool.or_false","Bool.and_self",
                  "Bool.true_and","Bool.and_true","Bool.false_and","Bool.and_false","Bool.not_not"]

        def branch(step):
            steps = rules + (["ih"] if step else [])
            return splits+"(iterate 32 (all_goals first | rfl"+"".join(f" | rw [{r}]" for r in steps)+"))"

        x = env[axis][0]
        return (f"  induction {x}{general} with\n  | nil => {branch(False)}\n"
                f"  | cons vHead {x} ih => {branch(True)}")

    def declaration(self):
        kind,name = self.take(),self.name()
        params = self.arguments(self.parameter)
        env = {p:("v_"+p,t) for p,t in params}
        names = {name,*env}
        forbidden = RESERVED | {"peer","true","false","law","def"} | self.defs.keys() | self.laws.keys()
        if len(names)!=len(params)+1 or names & forbidden:
            raise ValueError("ambiguous binding")
        self.take("=")
        if kind=="law":
            left,t = self.expr(env)
            self.take("==")
            right,u = self.expr(env)
            if t!=u:
                raise ValueError("equation types differ")
            body = self.induction(env)
            self.laws[name] = params
            binders = "".join(f" ({v} : {t})" for v,t in env.values())
            return f"theorem k_{name}{binders} : {left} = {right} := by\n{body}"
        if kind!="zip" or len(params)!=2 or params[0][1]!=BITS or params[1][1] not in (BITS,"Nat"):
            raise ValueError("expected paired recursion")
        (xs,_),(ys,ty) = params
        (x,_),(y,_) = env.values()
        nil = ("(@List.nil Bool)",BITS)
        empty,result = self.expr(env | {xs:nil})
        self.take("|")
        heads = {"head":("vHead",BOOL)}
        zero = nil if ty==BITS else ("0","Nat")
        stop,a = self.expr(env | heads | {ys:zero})
        self.take("|")
        if ty==BITS:
            heads["peer"] = ("vPeer",BOOL)
        step,b = self.expr(env | heads | {"prev":(f"(k_{name} {x} {y})",result)})
        if a!=result or b!=result:
            raise ValueError("branch types differ")
        self.defs[name] = (BITS,ty),result
        def binder(pattern,body):
            return re.sub(r"\b[a-zA-Z_]\w*\b",
                          lambda m:m[0] if re.search(r"\b"+m[0]+r"\b",body) else "_",pattern)

        end = "[]" if ty==BITS else "0"
        more = binder(f"vPeer :: {y}",step) if ty==BITS else "Nat.succ "+binder(y,step)
        cons = f"vHead :: {x}"
        return (f"def k_{name} : List Bool → {ty} → {result}\n"
                f"  | [], {binder(y,empty)} => {empty}\n  | {binder(cons,stop)}, {end} => {stop}\n"
                f"  | {binder(cons,step)}, {more} => {step}")

    def module(self):
        self.take("seq")
        self.take("{")
        lines = ["import Tasks","namespace ProofTasks","set_option maxHeartbeats 800000"]
        while self.current!="}":
            lines.append(self.declaration())
            if self.current==";":
                self.take()
        self.take("}")
        if self.current is not None or not self.laws:
            raise ValueError("expected one complete proof block")
        return "\n".join(lines)+"\n"


def certificate(source):
    return Sets(source).module()+BRIDGE.read_text()+"end ProofTasks\n"


def verify(source):
    model,_,rows = fixtures()
    cases = [rows[key][0] for key in ("PT-007","PT-008")]
    audit = replay(model,certificate(source),cases)
    return dict(source_sha256=digest(source.encode()),bridge_sha256=digest(BRIDGE.read_bytes()),
                cases=[{k:r[k] for k in ("id","task","status","recipe_sha256")} for r in cases],
                audit=audit,scored=False)


if __name__=="__main__":
    print(canonical(verify(EXAMPLE.read_text())).decode())

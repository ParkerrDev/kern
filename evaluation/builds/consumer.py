"""Source-bound verification conditions for one successful receive in lfetch.

The unchanged prefix selects a positive chunk and calls charge. Translate the
remaining straight-line code, including conditional updates, in program order.
No implementation equation for charge is used. Unsupported statements fail.
"""
import re

from . import sha
from .verify import require

BEGIN = b"      let residual into remaining=charge(remaining,n);\n"
END = b"    }\n    return 0;\n  }\n\n  proc skip_space"
NAME = r"(?:remaining|cursor|received|needed|residual|save|n)"
VALUE = rf"(?:{NAME}|0|1)"
GUARD = rf"({NAME})(!=|==|>=|<=|<|>)({VALUE})"
STOP = re.compile(rf"if {GUARD} {{ return 63 without residual; }}")
SINK = re.compile(rf"if {GUARD} {{ try net\(7,wire,({VALUE}),({VALUE})\) else {{ return errno\(\) without residual; }} }}")
STORE = re.compile(rf"(remaining|cursor|needed)=({VALUE})(?:([-+])({VALUE}))?;")
BRANCH = re.compile(rf"if {GUARD} {{ (.*) }}")
EXPECTED = b"unsat\n"*4 + b"sat\n"*4


def section(source):
    require(source.count(BEGIN)==1 and source.count(END)==1,"unrecognized consume body")
    before,body = source.split(BEGIN)
    body,after = body.split(END)
    return before,body,after


# Include the supplier, chunk selection, buffer declaration, loop and
# surrounding code. Only the statements after charge may vary.
CONTEXTS = {
    "eed0eaf974c69b0e43adaa52e10be24e7931b061a37920bc978bfd450d621991":False,
    "e2a20e2166b7686f4489baa8bae4f9bb9412d367a69f21e4c380b1346ed96297":True,
}


def context(source):
    before,body,after = section(source)
    require(len(body)<=8192 and all(b in (9,10) or 32<=b<=126 for b in body),"unsupported consume body")
    signature = sha(before+BEGIN+END+after)
    require(signature in CONTEXTS,"changed charge, selection or loop boundary")
    return CONTEXTS[signature]


def guard(env,match):
    a,op,b = match.groups()[:3]
    symbol = {"!=":"distinct","==":"="}.get(op,op)
    return f"({symbol} {env[a]} {env[b]})"


def translate(body):
    # Kern evaluates each RHS before assigning its destination. Bind a new
    # integer for each write so later updates observe the correct version.
    env = {k:k for k in ("remaining","cursor","needed","received","save","residual","n","0","1")}
    emit = []
    safe = []
    reject = "false"
    sink = None
    lines = [s.strip() for s in body.decode("ascii").split("\n") if s.strip()]
    require(0<len(lines)<=24,"consumer statement limit")
    for i,line in enumerate(lines):
        if m:=STOP.fullmatch(line):
            require(i==0,"late refusal")
            reject = guard(env,m)
            continue
        if m:=BRANCH.fullmatch(line):
            condition = guard(env,m)
            line = m.group(4)
        elif line.endswith(" {"):
            require(i+2<len(lines),"incomplete sink")
            call = " ".join(lines[i:i+3])
            m = SINK.fullmatch(call)
            require(m is not None and sink is None,"unknown or repeated sink")
            sink = guard(env,m),env[m.group(4)],env[m.group(5)],i
            continue
        elif sink and i in (sink[3]+1,sink[3]+2):
            continue
        else:
            condition = "true"
        update = STORE.fullmatch(line)
        require(update is not None,"unsupported consumer statement")
        name,a,op,b = update.groups()
        rhs = f"({op} {env[a]} {env[b]})" if op else env[a]
        new = f"step_{i}"
        emit.append(f"(define-fun {new} () Int (ite {condition} {rhs} {env[name]}))")
        safe.append(f"(fits {new})")
        env[name] = new
    require(sink is not None,"missing sink")
    return emit,env,reject,sink[:3]," ".join(safe) or "true"


def obligations(source,edited,client):
    require(context(source) is edited,"wrong transfer contract")
    _,body,_ = section(source)
    emit,env,reject,(enabled,width,offset),safe = translate(body)
    contract,marker,_ = client.partition(b"; The successful path")
    require(marker and b"(check-sat)" not in contract,"unrecognized charge premise")
    setup = """(declare-const cursor Int)
(declare-const received Int)
(declare-const needed Int)
(declare-const save Int)
(define-fun fits ((x Int)) Bool (and (<= (- 9223372036854775808) x) (<= x 9223372036854775807)))
(assert (and (fits remaining) (>= remaining 0) (fits needed) (distinct needed 0)
             (fits save) (<= 0 cursor) (< cursor received) (<= received 65536)))
(define-fun available () Int (- received cursor))
(assert (= n (ite (and (> needed 0) (> available needed)) needed available)))"""
    # The sink may fail and leave the procedure. The post-state obligations
    # apply on continuation. Its arguments are checked before the call.
    queries = [
        f"(distinct {reject} (> n remaining))",
        f"""(and (not {reject}) (or (distinct {enabled} (distinct save 0))
             (and {enabled} (or (distinct {width} n) (distinct {offset} cursor)
              (> (+ {offset} {width}) received) (> {width} remaining)))))""",
        f"""(and (not {reject}) (not (and {safe} (> n 0) (>= {env['remaining']} 0)
             (= (+ {env['remaining']} n) remaining) (< {env['remaining']} remaining))))""",
        f"""(and (not {reject}) (not (and (= {env['cursor']} (+ cursor n))
             (<= {env['cursor']} received) (> {env['cursor']} cursor)
             (= {env['needed']} (ite (> needed 0) (- needed n) needed)))))""",
        f"(and (not {reject}) {enabled} (= n remaining) (> needed 0) (< n available))",
        f"(and (not {reject}) (not {enabled}) (> needed available) (> remaining needed))",
        f"(and (not {reject}) {enabled} (< needed 0) (< n remaining))",
        f"(and {reject} (< needed 0) (= remaining 0))",
    ]
    checks = [f"(push)\n(assert {query})\n(check-sat)\n(pop)" for query in queries]
    return contract + ("\n".join([setup,*emit,*checks])+"\n").encode("ascii")

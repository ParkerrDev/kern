"""Eager snapshot predicates and public uses alongside an opaque input capability."""
from dataclasses import dataclass

from . import Execution, MAX, MIN, Witness, literal, number, paired

PARALLEL = ("--parallel",)
NETWORK = ("--io", "--net", "--no-solver")


@dataclass(frozen=True)
class AutoReap(Execution):
    auto_reap: bool = True


def concurrency(seed):
    k = 2 + abs(literal(seed, "join", 1)[0]) % 23
    # Each operand sees the original x and y. The shared selector consumes
    # the Boolean conjunction after the join. No arithmetic wraps in the oracle.
    points = [(MIN, MAX), (-1, -1), (0, 0), (1, 1), (k, 0), (k+1, -1), (MAX, MIN), (0, k)]
    checks = [
        ("explicit-authority", f"x>=-{k},x<={k}", lambda x, y: (-k <= x, x <= k), ()),
        ("one-permission", "x<y,y>0", lambda x, y: (x < y, y > 0), PARALLEL * 2),
        ("exclude-io", "x==0,y!=0", lambda x, y: (x == 0, y != 0), PARALLEL + ("--io",)),
        ("exclude-raw", "x!=y,x>=0", lambda x, y: (x != y, x >= 0), PARALLEL + ("--raw",)),
    ]
    for label, args, reference, forbidden in checks:
        # Use both arguments even when the inequalities only involve x.
        src = f"fn main(x,y)=if both({args}) {{x}} else {{y}}\n"
        runs = [number(x if all(reference(x, y)) else y, x, y) for x, y in points]
        yield paired(label, src, runs, src, "E81", PARALLEL, forbidden)

    def choose(args, prefix=""):
        return prefix + f"fn main(x,y)=if both({args}) {{1}} else {{0}}\n"

    def sample(name, src, reference, bad, diagnostic="E81"):
        runs = [number(int(all(reference(x, y))), x, y) for x, y in points]
        return paired(name, src, runs, bad, diagnostic, PARALLEL)

    yield sample("left-boolean", choose("x>0,y>=0"), lambda x, y: (x > 0, y >= 0),
                 choose("x,y>=0"), "E11")
    yield sample("right-boolean", choose("x>=0,y>0"), lambda x, y: (x >= 0, y > 0),
                 choose("x>=0,y"), "E11")
    yield sample("nested", choose("x<0 && y>0,x<y"), lambda x, y: (x < 0 and y > 0, x < y),
                 choose("both(x<0,y>0),x<y"))
    yield sample("second-split", choose("x>0 || y<0,x!=y"), lambda x, y: (x > 0 or y < 0, x != y),
                 "fn main(x,y)={let a=both(x>0,y<0);let b=both(x!=y,y>0);if a && b {1} else {0}}")
    yield sample("conditional", choose("x<=y,x!=0"), lambda x, y: (x <= y, x != 0),
                 "fn main(x,y)=if x!=0 {if both(x<=y,x!=0) {1} else {0}} else {0}")
    yield sample("short-circuit", choose("x!=0,y!=0"), lambda x, y: (x != 0, y != 0),
                 "fn main(x,y)=if x!=0 && both(x!=0,y!=0) {1} else {0}")
    yield sample("helper", choose("positive(x),positive(y)", "fn positive(z):bool=z>0\n"),
                 lambda x, y: (x > 0, y > 0),
                 "fn pair(x,y):bool=both(x>0,y>0) fn main(x,y)=if pair(x,y) {1} else {0}")
    yield sample("proof-purity", choose("x>=y,y!=0"), lambda x, y: (x >= y, y != 0),
                 "fn main(x,y)=if x>=y && y!=0 {1} else {0} law p(x,y)=both(x>=y,y!=0)")
    yield sample("no-borrowed-divisor", choose("x!=0 && y>=0,if x!=0 {10/x>0} else {false}"),
                 lambda x, y: (x != 0 and y >= 0, 0 < x <= 10),
                 choose("x!=0 && y>=0,10/x>0"), "E31")
    yield sample("no-borrowed-overflow-guard", choose(f"if x<{MAX} {{x+1>0}} else {{false}},x<{MAX} && y<=0"),
                 lambda x, y: (0 <= x < MAX, x < MAX and y <= 0),
                 choose(f"x+1>0,x<{MAX} && y<=0"), "E30")
    arrays = "fn main(x,y)={let a=[y,1];if both("
    tail = ") {1} else {0}}"
    yield sample("no-borrowed-index", arrays + "x==0,if x==0 {a[x]>0} else {false}" + tail,
                 lambda x, y: (x == 0, x == 0 and y > 0),
                 arrays + "x==0,a[x]>0" + tail, "E20")
    proc = "fn checked(z) req z>=0 = z\n"
    yield sample("no-borrowed-precondition", choose("x>=0,if x>=0 {checked(x)==y} else {false}", proc),
                 lambda x, y: (x >= 0, x >= 0 and x == y),
                 choose("x>=0,checked(x)==y", proc), "E32")
    snapshot = "fn main(x,y)={let a=[x,y];if both("
    yield sample("left-cannot-take", snapshot + "{let v=a[0];v>0},a[1]>=0" + tail,
                 lambda x, y: (x > 0, y >= 0),
                 snapshot + "{let b=a;b[0]>0},a[1]>=0" + tail, "E19")
    yield sample("right-cannot-take", snapshot + "a[0]<=0,{let v=a[1];v<0}" + tail,
                 lambda x, y: (x <= 0, y < 0),
                 snapshot + "a[0]<=0,{let b=a;b[1]<0}" + tail, "E19")
    base = choose("x>y,y<0")
    yield sample("joined-postcondition", base + "law p(x,y)=main(x,y)==if x>y && y<0 {1} else {0}",
                 lambda x, y: (x > y, y < 0), base + "law p(x,y)=main(x,y)==1", "E34")
    base = choose("x==y,y==0")
    yield sample("joined-impossibility", base + "never p(x,y)=main(x,y)==2",
                 lambda x, y: (x == y, y == 0), base + "never p(x,y)=main(x,y)==0", "E35")
    # A serial substitution would produce a value in the auto-reap case.
    source = ("fn main(x,y)={let a=[x,y];let ok=both(a[0]!=0,a[1]>=0);"
              "if ok {a[0]} else {a[1]}}\n")
    good = Witness(source, PARALLEL, (number(k, k, 0), number(-1, k, -1)))
    bad = Witness(source, PARALLEL, (AutoReap((str(k), "0"), status=74),))
    yield "join-requires-status", good, bad


@dataclass(frozen=True)
class OpaqueInput(Execution):
    # Only lengths are part of a recipe. The runner never logs these input bytes.
    opaque_length: int = 0


def secret_logging(seed):
    code = 65 + abs(literal(seed, "public", 1)[0]) % 26
    # The actual assembly host denies bearer before reading any bytes if
    # the initial verified TLS connection is absent. errno() is then 2.
    def program(handler):
        return ("task net { secret key; buf wire[128]; buf b[128]; words w[2]; "
                "proc echo(x){return x;} proc main(){ b[0]=" + str(code) + "; w[0]=echo(b[0]); "
                'let h=put(wire,0,"GET /x HTTP/1.1"); wire[5]=w[0]; wire[h]=13; wire[h+1]=10; '
                'let k=put(wire,h+2,"Host: localhost"); wire[k]=13; wire[k+1]=10; '
                'let n=put(wire,k+2,"Authorization: Bearer "); '
                "try bearer(key,wire,n) else {" + handler + " return 0;} return 99; }}\n")

    digit = str(code)
    tests = [
        ("decimal-stdout", "number(1,b[0]);", "number(1,key);", digit, ""),
        ("decimal-stderr", "number(2,b[0]);", "number(2,key);", "", digit),
        ("byte-stdout", "byte(1,b[0]);", "byte(1,key);", chr(code), ""),
        ("byte-stderr", "byte(2,b[0]);", "byte(2,key);", "", chr(code)),
        ("serialize-stdout", "write(1,b,0,1);", "write(1,key,0,1);", chr(code), ""),
        ("serialize-stderr", "write(2,b,0,1);", "write(2,key,0,1);", "", chr(code)),
        ("byte-container", "b[1]=b[0];byte(1,b[1]);", "b[1]=key;byte(1,b[1]);", chr(code), ""),
        ("word-container", "w[1]=w[0];number(2,w[1]);", "w[1]=key;number(2,w[1]);", "", digit),
        ("nested-copy", "w[1]=b[0];b[1]=w[1];byte(2,b[1]);", "w[1]=key;b[1]=w[1];byte(2,b[1]);", "", chr(code)),
        ("index", "number(1,w[0]);", "number(1,key[0]);", digit, ""),
        ("length", "number(2,len(b));", "number(2,len(key));", "", "128"),
        ("copy", "let a=w[0];number(1,a);", "let a=key;number(1,a);", digit, ""),
        ("mutable-copy", "var a=b[0];number(2,a);", "var a=key;number(2,a);", "", digit),
        ("procedure", "byte(1,echo(w[0]));", "byte(1,echo(key));", chr(code), ""),
        ("error", "number(2,errno());", "number(2,errno()+key);", "", "2"),
        ("branch", 'if w[0]>0 {say("ok");}', 'if key>0 {say("ok");}', "ok\n", ""),
        ("diagnostic", 'if errno()!=0 {warn("denied");}', 'if key==key {warn("denied");}', "", "denied\n"),
        ("derived", "number(1,w[0]+1);", "number(1,key+1);", str(code+1), ""),
        ("offset", "write(1,b,0,errno()-1);", "write(1,b,0,key);", chr(code), ""),
        ("nested-call", "number(1,echo(echo(w[0])));", "number(1,echo(echo(key)));", digit, ""),
    ]
    for rule, safe, forbidden, stdout, stderr in tests:
        runs = [OpaqueInput(stdout=stdout, stderr=stderr, opaque_length=n) for n in (0, 1, 1024, 1025)]
        yield paired(rule, program(safe), runs, program(forbidden), "E82", NETWORK)


FAMILIES = dict(concurrency=concurrency, secret_logging=secret_logging)

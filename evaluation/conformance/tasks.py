"""Checked effect admission, error propagation and task interruption."""
from . import Execution, IO, Witness, paired, task


def error_handling(seed):
    setup = 'let n=put(p,0,"absent"); '
    path = "buf p[16]; "
    operations = [
        ("open", path, setup, "let fd=open(p,n)", "close(fd);", 2),
        ("directory", path, setup, "let fd=dir(p,n,0)", "close(fd);", 2),
        ("metadata", path+"words info[10];", setup, "meta(p,n,0,info)", "number(1,info[0]);", 2),
        ("link", path+"buf dest[64];", setup, "let size=target(p,n,dest)", "number(1,size);", 2),
        ("entries", "buf data[512];", "", "let size=entries(-1,data)", "number(1,size);", 9),
        ("read", "buf data[1];", "", "let size=read(-1,data,0,1)", "number(1,size);", 9),
        ("close", "", "", "close(-1)", "", 9),
    ]
    for op, decl, before, call, after, error in operations:
        for mode, handler, want in [
            ("propagate", "return errno();", Execution(status=error)),
            ("report", 'warn("failed"); return 1;', Execution(status=1, stderr="failed\n")),
            ("recover", "number(1,errno()); return 0;", Execution(stdout=str(error))),
        ]:
            head = before + "try " + call + " else {"
            tail = "} " + after + " return 0;"
            invalid = handler.split("return")[0]
            yield paired(f"try/{op}/{mode}", task(head+handler+tail, decl), [want],
                         task(head+invalid+tail, decl), "E78", IO)


def capabilities(seed):
    for kind, decl, body, result in [
        ("stdout", "", 'say("line");', Execution(stdout="line\n")),
        ("stderr", "", 'warn("note");', Execution(stderr="note\n")),
        ("byte", "", "byte(1,255);", Execution(stdout="\xff")),
        ("number", "", "number(1,-1);", Execution(stdout="-1")),
        ("argument", "buf b[8];", "let n=arg(1,b); write(1,b,0,n);", Execution(("ok",), stdout="ok")),
        ("arity", "", "number(1,argc());", Execution(("a", "b"), stdout="3")),
        ("input", "buf b[8];", "let n=read(0,b,0,8); write(1,b,0,n);", Execution(stdin="ab", stdout="ab")),
        ("slice", "buf b[4];", 'let n=put(b,1,"ok"); write(1,b,1,n-1);', Execution(stdout="ok")),
        ("error", "", 'fail("halt");', Execution(status=2, stderr="halt\n")),
        ("directory", 'buf b[2];', 'let n=put(b,0,"."); try let fd=dir(b,n,0) else {return 1;} close(fd);',
         Execution()),
    ]:
        procedure = body if kind == "error" else body + " return 0;"
        for path in ("direct", "helper"):
            if path == "direct":
                src = task(procedure, decl)
            else:
                src = task("action(); return 0;", decl+"proc action(){"+procedure+"}")
            yield paired(f"io-admission/{kind}/{path}", src, [result], src, "E70", IO, ("--no-solver",))


def cancellation(seed):
    # An acknowledged marker lets the harness interrupt a process while
    # its input pipe remains open. No sleep or guessed startup time.
    for phase, start, capacity, use, output in [
        ("count", 0, 1, "number(1,n);", "1"),
        ("payload", 1, 6, "write(1,b,1,n);", "Z"),
        ("test", 2, 3, 'if n>0 && b[2]==90 {say("ok");}', "ok\n"),
        ("mutate", 6, 1, "if n>0 {b[6]=b[6]+1; byte(1,b[6]);}", "["),
    ]:
        body = f"byte(1,33); let n=read(0,b,{start},{capacity}); " + use
        decl = "buf b[8];"
        for position, program in [
            ("direct", task(body+" return 0;", decl, "(1)")),
            ("helper", task("child(); return 0;", decl+"proc child(){"+body+" return 0;}", "(1)")),
            ("branch", task("if argc()==1 {"+body+"} return 0;", decl, "(1)")),
            ("loop", task("var i=0; while i<1 {"+body+" i=i+1;} return 0;", decl, "(1)")),
            ("after-store", task("b[7]=65; "+body+" byte(1,b[7]); return 0;", decl, "(1)")),
        ]:
            normal = Execution(stdin="Z", stdout="!"+output+("A" if position == "after-store" else ""))
            interrupted = Execution(stdout="!", stderr="kern: interrupted\n", status=1, interrupt=True)
            yield f"sigint/{position}/{phase}", Witness(program, IO, (normal,)), Witness(program, IO, (interrupted,))


FAMILIES = dict(error_handling=error_handling, capabilities=capabilities, cancellation=cancellation)

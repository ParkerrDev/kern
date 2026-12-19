"""Additional backends for the edition 1 control-flow and expression trees."""

import ast
from functools import cache
from pathlib import Path
import re

from . import catalogue, emit, fire, functional, koru, omega, short
from .emit import OPS, body, TASKS, NUMERIC
from .drivers import driver

FUNCTIONAL = {"Alien": "aln", "Gig": "gig"}
ADDED = {
    "ZeroLang": "0",
    "Blood (bawk)": "bawk",
    "Zig": "zig",
    "R": "R",
    "Haskell": "hs",
    "Nim": "nim",
    "Fortran": "f90",
    "Objective-C": "m",
    "AWK": "awk",
    "Tcl": "tcl",
    "Bash/Shell": "sh",
    "Pascal": "pas",
    "Visual Basic (.NET)": "vb",
    "F#": "fs",
    "OCaml": "ml",
    "Common Lisp": "lisp",
    "Scheme": "scm",
    "Vala": "vala",
    "Ada": "adb",
    "Crystal": "cr",
    "Kova": "kova",
    "Pomarlang": "pmr",
    "Scala": "scala",
    **FUNCTIONAL,
    "Fire": "fire",
    "Omega": "om",
    "Koru": "k",
}
# Entries from the agentlanguages.dev catalogue, one module each (edition 6).
CATALOGUE = catalogue.load()
ADDED.update({name: module.KEY for name, module in CATALOGUE.items()})
LANGS = {**emit.LANGS, **ADDED}
LOGIC = {
    "zig": ("and", "or"),
    "nim": ("and", "or"),
    "pmr": ("and", "or"),
    "adb": ("and then", "or else"),
    "pas": ("and", "or"),
    "vb": ("AndAlso", "OrElse"),
    "f90": (".and.", ".or."),
    "lisp": ("and", "or"),
    "scm": ("and", "or"),
}
OPERATORS = {
    "R": {"/": "%/%", "%": "%%"},
    "nim": {"/": "div", "%": "mod"},
    "adb": {"%": "rem", "==": "=", "!=": "/="},
    "pas": {"/": "div", "%": "mod", "==": "=", "!=": "<>"},
    "vb": {"/": "\\", "%": "Mod", "==": "=", "!=": "<>"},
    "fs": {"==": "=", "!=": "<>"},
    "ml": {"==": "=", "!=": "<>", "%": "mod"},
    "f90": {"!=": "/="},
    "cr": {"/": "//"},
    "lisp": {"==": "=", "!=": "/=", "/": "truncate", "%": "rem"},
    "scm": {"==": "=", "/": "quotient", "%": "remainder"},
    "hs": {"!=": "/=", "/": "`quot`", "%": "`rem`"},
}
LISP = {"lisp", "scm"}


class Kernel:
    def __init__(self, ext, task):
        self.lang = ext
        self.task = task
        self.num = task in NUMERIC
        self.nodes = body(task)
        self.lines = []
        self.level = 1
        self.locals = sorted(
            {
                e.id
                for s in self.nodes
                for e in ast.walk(s)
                if isinstance(e, ast.Name)
                and isinstance(e.ctx, ast.Store)
                and e.id != "table"
            }
        )
        self.temp = any(
            n.id == "table"
            for s in self.nodes
            for n in ast.walk(s)
            if isinstance(n, ast.Name)
        )
        self.seen = set()
        self.mutable = emit.Kernel(ext, task).mutated
        self.counter = 0

    def put(self, line):
        self.lines.append(self.level * "  " + line)

    def var(self, name):
        key = "v" + name
        if self.lang == "ml" and name != "n":
            return "(!" + key + ")"
        if self.lang == "tcl":
            return "$" + key
        return key

    def binary(self, x, op, y):
        l = self.lang
        op = OPERATORS.get(l, {}).get(op, op)
        if l == "zig" and op in ("/", "%"):
            fn = "@divTrunc" if op == "/" else "@rem"
            return f"{fn}({x},{y})"
        if l == "f90" and op == "%":
            return f"mod({x},{y})"
        if l == "awk" and op == "/":
            return f"int({x}/{y})"
        if l in LISP:
            if op == "!=":
                return f"(not (= {x} {y}))"
            return f"({op} {x} {y})"
        return f"({x} {op} {y})"

    def subscript(self, table, i):
        l = self.lang
        if table:
            return {
                "0": f"temp[({i}) as usize]",
                "zig": f"temp[@intCast({i})]",
                "R": f"temp[({i})+1]",
                "f90": f"temp({i})",
                "tcl": f"$temp([expr {{{i}}}])",
                "vb": f"temp(CInt({i}))",
                "fs": f"temp[int ({i})]",
                "ml": f"temp.({i})",
                "lisp": f"(aref temp {i})",
                "scm": f"(vector-ref temp {i})",
                "adb": f"temp({i})",
                "kova": f"temp[usize({i})]",
                "scala": f"temp(({i}).toInt)",
                "vala": f"temp[(int)({i})]",
            }.get(l, f"temp[{i}]")
        return {
            "0": f"(s[({i}) as usize] as i64)",
            "zig": f"@as(i64,s[@intCast({i})])",
            "R": f"s[({i})+1]",
            "hs": f"(fromIntegral (B.index s {i}))",
            "nim": f"ord(s[{i}])",
            "f90": f"ichar(s({i}+1:{i}+1),kind=8)",
            "m": f"s[{i}]",
            "awk": f"ascii[substr(s,({i})+1,1)]",
            "tcl": f"[lindex $s {i if i.isdigit() else '[expr {' + i + '}]'}]",
            "sh": f"data[{i}]",
            "pas": f"ord(s[({i})+1])",
            "vb": f"CLng(AscW(s(CInt({i}))))",
            "fs": f"(int64 s[int ({i})])",
            "ml": f"(Char.code s.[{i}])",
            "lisp": f"(char-code (char s {i}))",
            "scm": f"(char->integer (string-ref s {i}))",
            "vala": f"((int64)s[(int)({i})])",
            "adb": f"Long_Long_Integer(Character'Pos(s(Positive({i}+1))))",
            "cr": f"s.byte_at({i}).to_i64",
            "kova": f"i64(s[usize({i})])",
            "pmr": f"int(s[{i}])",
            "scala": f"s.charAt(({i}).toInt).toLong",
        }[l]

    def expr(self, node):
        l = self.lang
        if isinstance(node, ast.Name):
            return self.var(node.id)
        if isinstance(node, ast.Constant):
            return str(node.value) + {
                "fs": "L",
                "vb": "L",
                "f90": "_8",
                "scala": "L",
                "cr": "_i64",
                "vala": "LL",
            }.get(l, "")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return self.binary(self.expr(ast.Constant(0)), "-", self.expr(node.operand))
        if isinstance(node, ast.Subscript):
            return self.subscript(node.value.id == "table", self.expr(node.slice))
        if isinstance(node, ast.Call) and ast.unparse(node) == "len(s)":
            return {
                "0": "(std.mem.len(s) as i64)",
                "zig": "@as(i64,@intCast(s.len))",
                "R": "length(s)",
                "hs": "(B.length s)",
                "nim": "s.len",
                "f90": "len(s,kind=8)",
                "m": "((long)strlen(s))",
                "awk": "length(s)",
                "tcl": "[llength $s]",
                "sh": "vlength",
                "pas": "length(s)",
                "vb": "CLng(s.Length)",
                "fs": "(int64 s.Length)",
                "ml": "(String.length s)",
                "lisp": "(length s)",
                "scm": "(string-length s)",
                "vala": "((int64)s.length)",
                "adb": "Long_Long_Integer(s'Length)",
                "cr": "s.bytesize.to_i64",
                "kova": "i64(s.len())",
                "pmr": "s.len()",
                "scala": "s.length.toLong",
            }[l]
        if isinstance(node, ast.BoolOp):
            op = LOGIC.get(l, ("&&", "||"))[int(isinstance(node.op, ast.Or))]
            if l in LISP:
                return f"({op} {' '.join(map(self.expr, node.values))})"
            return "(" + (" " + op + " ").join(map(self.expr, node.values)) + ")"
        if isinstance(node, ast.BinOp):
            return self.binary(
                self.expr(node.left), OPS[type(node.op)], self.expr(node.right)
            )
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            return self.binary(
                self.expr(node.left),
                OPS[type(node.ops[0])],
                self.expr(node.comparators[0]),
            )
        raise ValueError(ast.dump(node))

    def assign(self, target, value):
        l = self.lang
        idx = self.expr(target.slice) if isinstance(target, ast.Subscript) else None
        key = self.subscript(True, idx) if idx else "v" + target.id
        if l in ("pmr", "kova", "0"):
            if idx or key in self.seen:
                prefix = "set " if l == "pmr" else ""
            else:
                self.seen.add(key)
                mutable = target.id in self.mutable
                prefix = (
                    ("let mut " if mutable else "let ")
                    if l == "pmr"
                    else ("var " if mutable else "let ")
                )
                if l in ("kova", "0"):
                    key += ": i64"
            return prefix + key + " = " + value
        if l == "ml":
            return key + (" <- " if idx else " := ") + value + ";"
        if l == "tcl":
            key = "temp([expr {" + idx + "}])" if idx else key
            return f"set {key} [expr {{{value}}}]"
        if l == "sh":
            return f"{key}=$(({value}))"
        if l == "scm":
            return (
                f"(vector-set! temp {idx} {value})" if idx else f"(set! {key} {value})"
            )
        if l == "lisp":
            return f"(setf {key} {value})"
        if l == "fs":
            return key + " <- " + value
        if l in ("adb", "pas"):
            return key + " := " + value + ";"
        return key + " = " + value + (";" if l in ("zig", "m", "vala") else "")

    def branch(self, test, loop):
        key = "while" if loop else "if"
        l = self.lang
        if l in ("zig", "m", "scala", "R", "awk", "vala", "pmr", "kova", "0"):
            if l == "kova" and loop:
                key = "for"
            if l in ("kova", "pmr"):
                test = test[1:-1]
            return key + " " + test + " {", "} else {", "}"
        sep = "do" if loop else "then"
        return {
            "nim": (f"{key} {test}:", "else:", ""),
            "f90": (
                ("do while " + test) if loop else ("if " + test + " then"),
                "else",
                "end do" if loop else "end if",
            ),
            "tcl": (key + " {" + test + "} {", "} else {", "}"),
            "sh": (f"{key} (({test})); {sep}", "else", "done" if loop else "fi"),
            "pas": (f"{key} {test} {sep} begin", "end else begin", "end;"),
            "vb": (
                f"While {test}" if loop else f"If {test} Then",
                "Else",
                "End While" if loop else "End If",
            ),
            "fs": (f"{key} {test} {sep}", "else", ""),
            "ml": (
                f"while {test} do" if loop else f"if {test} then begin",
                "end else begin",
                "done;" if loop else "end;",
            ),
            "lisp": (
                f"(loop while {test} do" if loop else f"(if {test} (progn",
                ") (progn",
                ")" if loop else "))",
            ),
            "scm": (
                f"(do () ((not {test}))" if loop else f"(if {test} (begin",
                ") (begin",
                ")" if loop else "))",
            ),
            "adb": (
                f"while {test} loop" if loop else f"if {test} then",
                "else",
                "end loop;" if loop else "end if;",
            ),
            "cr": (f"{key} {test}", "else", "end"),
        }[l]

    def block(self, nodes):
        for e in nodes:
            if isinstance(e, ast.Return):
                v = self.expr(e.value)
                self.put(
                    {
                        "f90": f"answer = {v}; return",
                        "sh": f"printf '%d\\n' $(({v})); return",
                        "tcl": f"return [expr {{{v}}}]",
                        "R": f"return({v})",
                        "pas": f"exit({v});",
                        "fs": f"raise (Answer ({v}))",
                        "ml": f"raise (Answer ({v}));",
                        "lisp": f"(return-from q{self.index} {v})",
                        "scm": f"(answer {v})",
                    }.get(
                        self.lang,
                        "return "
                        + v
                        + (";" if self.lang in ("zig", "vala", "m", "adb") else ""),
                    )
                )
            elif isinstance(e, ast.Assign):
                if isinstance(e.targets[0], ast.Name) and e.targets[0].id == "table":
                    continue
                self.put(self.assign(e.targets[0], self.expr(e.value)))
            elif isinstance(e, ast.AugAssign):
                self.put(
                    self.assign(
                        e.target,
                        self.binary(
                            self.expr(e.target), OPS[type(e.op)], self.expr(e.value)
                        ),
                    )
                )
            elif isinstance(e, (ast.If, ast.While)):
                first, alt, end = self.branch(
                    self.expr(e.test), isinstance(e, ast.While)
                )
                self.put(first)
                self.level += 1
                self.block(e.body)
                self.level -= 1
                if e.orelse:
                    self.put(alt)
                    self.level += 1
                    self.block(e.orelse)
                    self.level -= 1
                if end:
                    self.put(end)
            else:
                raise ValueError(ast.dump(e))

    def generate(self, idx):
        l = self.lang
        self.index = idx
        name = "q" + str(idx)
        a = "vn" if self.num else "s"

        def arg(n, t):
            return a + (": " + n if self.num else ": " + t)

        names = ["v" + n for n in self.locals]
        joined = ",".join(names)
        if l == "hs":
            return self.haskell(name, a)
        if l in LISP:
            bindings = [f"({n} 0)" for n in names]
            if self.temp:
                init = (
                    "(make-array 257 :initial-element 0)"
                    if l == "lisp"
                    else "(make-vector 257 0)"
                )
                bindings.append("(temp " + init + ")")
            head = (
                f"(defun {name} ({a})"
                if l == "lisp"
                else f"(define ({name} {a}) (call/cc (lambda (answer)"
            )
            self.lines = [head + " (let (" + " ".join(bindings) + ")"]
            self.block(self.nodes)
            return "\n".join(self.lines + ["))" if l == "lisp" else "))))"])
        starts = {
            "0": f"fn {name}({arg('i64', 'Span<u8>')}) -> i64 {{",
            "m": f"+ (long){name}:({'long' if self.num else 'const char *'}){a} {{",
            "zig": f"fn {name}({arg('i64', '[]const u8')}) i64 {{",
            "R": f"{name} = function({a}) {{",
            "nim": f"proc {name}({arg('int', 'string')}): int =",
            "f90": f"integer(8) function {name}({a}) result(answer)",
            "tcl": f"proc {name} {{{a}}} {{",
            "sh": f"{name}() {{",
            "awk": f"function {name}({a},   {joined}{',temp' if self.temp else ''}) {{",
            "pas": f"function {name}({arg('Int64', 'AnsiString')}):Int64;",
            "vb": f"Function {name}({'vn As Long' if self.num else 's As String'}) As Long",
            "fs": f"let {name} ({arg('int64', 'string')}) : int64 =",
            "ml": f"let {name} {a} =",
            "vala": f"int64 {name}({'int64 vn' if self.num else 'string s'}) {{",
            "adb": f"function {name}({arg('Long_Long_Integer', 'String')}) return Long_Long_Integer is",
            "cr": f"def {name}({arg('Int64', 'String').replace(': ', ' : ')}) : Int64",
            "kova": f"fn {name}({arg('i64', 'String')}) i64 {{",
            "pmr": f"fn {name}({arg('int', '[]u8')}) -> int {{",
            "scala": f"def {name}({arg('Long', 'String')}): Long = {{",
        }
        self.lines = [starts[l]]
        if l == "f90":
            self.put(
                "integer(8), intent(in) :: vn"
                if self.num
                else "character(*), intent(in) :: s"
            )
        if l == "pas":
            self.put("var")
        if l == "sh":
            self.put("local vn=$1" if self.num else "local vlength=${#1} pos")
            if not self.num:
                self.put("local -a data")
                self.put(
                    """for ((pos=0;pos<vlength;pos++)); do printf -v "data[pos]" '%d' "'${1:pos:1}"; done"""
                )
        if l == "tcl" and not self.num:
            self.put("binary scan $s cu* s")
        if l == "R" and not self.num:
            self.put("s = as.numeric(utf8ToInt(s))")
        if names:
            decl = {
                "m": "long " + joined + ";",
                "vala": "int64 " + ", ".join(n + "=0" for n in names) + ";",
                "sh": "local " + " ".join(names),
                "vb": "Dim " + " , ".join(n + " As Long" for n in names),
                "f90": "integer(8) :: " + joined,
                "pas": joined + ":Int64;",
                "adb": joined + ": Long_Long_Integer;",
                "nim": "var " + joined + ": int",
            }.get(l)
            if decl:
                self.put(decl)
            for n in names:
                decl = {
                    "zig": f"var {n}: i64 = undefined;",
                    "scala": f"var {n}: Long = 0L",
                    "fs": f"let mutable {n} = 0L",
                    "ml": f"let {n} = ref 0 in",
                    "cr": f"{n} = 0_i64",
                }.get(l)
                if decl:
                    self.put(decl)
        if self.temp:
            decl = {
                "0": "var temp: [257]i64 = [0_i64; 257]",
                "zig": "var temp: [257]i64 = @splat(0);",
                "m": "long temp[257]={0};",
                "R": "temp=numeric(257)",
                "nim": "var temp: array[257,int]",
                "f90": "integer(8) :: temp(0:256)",
                "sh": "local -a temp",
                "pas": "temp:array[0..256] of Int64;",
                "vb": "Dim temp(256) As Long",
                "fs": "let temp = Array.zeroCreate<int64> 257",
                "ml": "let temp = Array.make 257 0 in",
                "vala": "int64[] temp = new int64[257];",
                "adb": "temp: array(Long_Long_Integer range 0..256) of Long_Long_Integer := (others=>0);",
                "cr": "temp = Array(Int64).new(257,0_i64)",
                "kova": "var temp: [257]i64 = [257]i64.filled(0)",
                "pmr": "let mut temp = [257]int(fill = 0)",
                "scala": "val temp = new Array[Long](257)",
            }.get(l)
            if decl:
                self.put(decl)
        if l in ("pas", "adb"):
            self.lines.append("begin")
        if self.temp and l == "f90":
            self.put("temp=0")
        if l in ("fs", "ml"):
            self.put("try")
            self.level += 1
        self.block(self.nodes)
        if l == "ml":
            self.put("0")
        if l in ("ml", "fs"):
            self.lines.append("  with Answer value -> value")
        else:
            end = {
                "nim": "",
                "vb": "End Function",
                "cr": "end",
                "f90": "end function",
                "adb": f"end {name};",
                "pas": "end;",
            }.get(l, "}")
            if end:
                self.lines.append(end)
        return "\n".join(self.lines)

    def haskell(self, name, a):
        # Read mutable variables immediately before the statement using them.
        self.lines = [
            f"{name} :: {'Int' if self.num else 'B.ByteString'} -> IO Int",
            f"{name} {a} = fmap (either id id) $ runExceptT $ do",
        ]
        for v in self.locals:
            self.put(f"r{v} <- liftIO (newIORef (0 :: Int))")
        if self.temp:
            self.put("temp <- liftIO (newArray (0,256) 0 :: IO (IOUArray Int Int))")
        self.hs_block(self.nodes)
        return "\n".join(self.lines)

    def hs_value(self, node):
        if isinstance(node, ast.BoolOp):
            # Preserve short-circuit evaluation before any guarded array lookup.
            first, *more = node.values
            initial = self.hs_value(first)
            other = more[0] if len(more) == 1 else ast.BoolOp(op=node.op, values=more)
            conj = isinstance(node.op, ast.And)
            self.counter += 1
            key = f"ok{self.counter}"
            self.put(
                f"{key} <- if " + ("" if conj else "not ") + f"({initial}) then (do"
            )
            self.level += 1
            self.put("pure (" + self.hs_value(other) + "))")
            self.level -= 1
            self.put("  else pure " + ("False" if conj else "True"))
            return key
        reads = sorted(
            {
                v.id
                for v in ast.walk(node)
                if isinstance(v, ast.Name) and v.id in self.locals
            }
        )
        for v in reads:
            self.put(f"v{v} <- liftIO (readIORef r{v})")
        outer = self

        class Lookups(ast.NodeTransformer):
            def visit_Subscript(self, index):
                self.generic_visit(index)
                if index.value.id != "table":
                    return index
                outer.counter += 1
                name = "slot" + str(outer.counter)
                outer.put(
                    f"v{name} <- liftIO (readArray temp ({outer.expr(index.slice)}))"
                )
                return ast.Name(id=name)

        import copy

        return self.expr(Lookups().visit(copy.deepcopy(node)))

    def hs_block(self, nodes):
        for e in nodes:
            if isinstance(e, ast.Return):
                self.put("throwError (" + self.hs_value(e.value) + ")")
            elif isinstance(e, (ast.Assign, ast.AugAssign)):
                t = e.targets[0] if isinstance(e, ast.Assign) else e.target
                if isinstance(t, ast.Name) and t.id == "table":
                    continue
                value = self.hs_value(
                    e.value
                    if isinstance(e, ast.Assign)
                    else ast.BinOp(left=t, op=e.op, right=e.value)
                )
                cmd = (
                    "writeIORef r" + t.id
                    if isinstance(t, ast.Name)
                    else "writeArray temp (" + self.hs_value(t.slice) + ")"
                )
                self.put(f"liftIO ({cmd} $! {value})")
            elif isinstance(e, ast.While):
                self.counter += 1
                loop = "loop" + str(self.counter)
                self.put(f"let {loop} = do")
                self.level += 3
                self.put("when (" + self.hs_value(e.test) + ") $ do")
                self.level += 1
                self.hs_block(e.body)
                self.put(loop)
                self.level -= 4
                self.put(loop)
            elif isinstance(e, ast.If):
                self.put("if " + self.hs_value(e.test) + " then do")
                self.level += 1
                self.hs_block(e.body)
                self.level -= 1
                self.put("else do")
                self.level += 1
                self.hs_block(e.orelse)
                self.put("pure ()")
                self.level -= 1
            else:
                raise ValueError(ast.dump(e))


@cache
def listed(lang):
    return CATALOGUE[lang].kernels()


def raw_kernel(lang, task, i):
    if lang in CATALOGUE:
        return listed(lang)[task]
    if lang in FUNCTIONAL:
        return functional.kernels(lang)[task]
    if lang == "Fire":
        return fire.kernels()[task]
    if lang == "Omega":
        return omega.kernels()[task]
    if lang == "Koru":
        return koru.kernels()[task]
    if lang == "Metal":
        return short.kernels()[task]
    if lang == "Blood (bawk)":
        lang = "AWK"
    impl = Kernel if lang in ADDED else emit.Kernel
    return impl(LANGS[lang], task).generate(i)


@cache
def generated(lang):
    if lang in CATALOGUE:
        return catalogue.source(CATALOGUE[lang])
    if lang in FUNCTIONAL:
        return functional.source(lang)
    if lang == "Fire":
        return fire.source()
    if lang == "Omega":
        return omega.source()
    if lang == "Koru":
        # The complete source includes the Zig facet that reads process arguments.
        return koru.source() + "\n" + koru.FACET
    return driver(
        LANGS[lang],
        [raw_kernel(lang, t, i) for i, t in enumerate(TASKS)],
        [t in NUMERIC for t in TASKS],
    )


@cache
def source(lang):
    if lang == "Blood (bawk)":
        return source("AWK")
    if lang == "Metal":
        # Editions 1 to 7 measured emit.source("Metal"), which stays as it was.
        return short.source()
    if lang not in ADDED:
        return emit.source(lang)
    if lang == "Kova":
        # Release mode requires the compiler formatter. Recheck its exact output at build time.
        text = Path(__file__).with_name("formatted.kova").read_text()

        def normalize(code):
            return re.sub(r"[()\s]+", "", code)

        if normalize(text) != normalize(generated(lang)):
            raise ValueError(
                "Kova formatter snapshot does not match the generated program"
            )
        return text
    return generated(lang)


def kernel(lang, task, i):
    if lang == "Kova":
        return (
            "fn q"
            + str(i)
            + "("
            + source(lang).split("fn q" + str(i) + "(", 1)[1].split("\n}", 1)[0]
            + "\n}"
        )
    return raw_kernel(lang, task, i)

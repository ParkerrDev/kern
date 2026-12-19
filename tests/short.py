"""Short procedures: expansion, register rules, diagnostics and both targets."""
from itertools import product
import json
import random
import subprocess
import unittest

from borrows import ROOT, TARGETS, TaskCase

FLAGS = ((), ("--opt",))
STORAGE = "buf s[16];\nwords t[8];\n"
MAIN = """proc main(){
let n=arg(1,s)+t[0];
number(1,f(parse64(s,0,n)));
return 0;
}
}
"""
HEAD = "E02 short procedure starts with name(a,b) and takes registers in order"
ORDER = "E02 short procedure must bind the lowest free register"
RESULT = "E02 short procedure: only the last expression is its result"
VALUE = "E02 short procedure expected a value"
BODY = "E02 short procedure has a missing body or closing brace"
PAIR = "E02 short procedure has an unclosed bracket or string"
BLOCK = "E02 short block needs one procedure per line and a closing brace line"


def program(*lines):
    return "task {\n" + STORAGE + "short {\n" + "".join(x + "\n" for x in lines) + "}\n" + MAIN


class Maker:
    """Write a random procedure in both forms from one tree."""

    def __init__(self, seed):
        self.rng = random.Random(seed)

    def gap(self):
        return self.rng.choice((" ", " ", "  ", "\t", " \t "))

    def blank(self):
        return self.rng.choice(("", "", "", " ", "\t"))

    def operand(self, live, depth):
        rng = self.rng
        kind = rng.randrange(0 if live else 2, 8 if depth else 5)
        if kind < 2:
            return chr(97 + rng.randrange(live))
        if kind < 4:
            return str(rng.randrange(1000))
        if kind == 4:
            return "t[" + self.expr(live, 0) + "]"
        if kind == 5:
            return "(" + self.blank() + self.expr(live, depth - 1) + self.blank() + ")"
        if kind == 6:
            return "g(" + self.expr(live, depth - 1) + "," + self.blank() + self.expr(live, 0) + ")"
        return rng.choice(("-", "!")) + "(" + self.expr(live, depth - 1) + ")"

    def expr(self, live, depth):
        rng = self.rng
        text = self.operand(live, depth)
        for _ in range(rng.randrange(3) if depth else 0):
            op = rng.choice("+ - * / % == != < <= > >= && || & |".split())
            right = self.operand(live, depth - 1)
            text += self.blank() + op + (" " if op[-1] == right[0] == "-" else self.blank()) + right
        return text

    def body(self, live, params, depth):
        rng = self.rng
        if depth and rng.random() < 0.6:
            short, long = "{", ""
            inner = live
            for _ in range(rng.randrange(1, 4)):
                a, b, inner = self.statement(inner, params, depth - 1)
                short += self.gap() + a
                long += b
            return short + self.gap() + "}", long
        a, b, _ = self.statement(live, params, 0)
        return a, b

    def statement(self, live, params, depth):
        rng = self.rng
        kind = rng.randrange(9 if depth else 6)
        value = self.expr(live, 2)
        target = chr(97 + rng.randrange(params, live)) if live > params else None
        if kind == 0 and live < 26:
            name = chr(97 + live)
            pad = self.blank()
            return f"{name}{pad}={pad}{value}", f"var {name}={value};", live + 1
        if kind == 1 and target:
            return f"{target}={value}", f"{target}={value};", live
        if kind == 2 and target:
            op = rng.choice("+-*/%")
            return f"{target}{op}={self.blank()}{value}", f"{target}{op}={value};", live
        if kind == 3 and target:
            op = rng.choice("+-")
            return f"{target}{op}{op}", f"{target}{op}=1;", live
        if kind == 4:
            index = self.expr(live, 1)
            return f"t[{index}]={value}", f"t[{index}]={value};", live
        if kind == 5 or not depth:
            return f"return {value}", f"return {value};", live
        cond = self.expr(live, 2)
        short, long = self.body(live, params, depth - 1)
        if kind == 6:
            return f"while {cond}{self.gap()}{short}", f"while {cond} {{{long}}}", live
        text, wide = f"if {cond}{self.gap()}{short}", f"if {cond} {{{long}}}"
        if kind == 8:
            short, long = self.body(live, params, depth - 1)
            text += f"{self.gap()}else{self.gap()}{short}"
            wide += f" else {{{long}}}"
        return text, wide, live

    def procedure(self, name):
        rng = self.rng
        params = rng.randrange(4)
        live = params
        letters = ",".join(chr(97 + i) for i in range(params))
        short, long = f"{name}({letters})", f"proc {name}({letters}) {{"
        for _ in range(rng.randrange(1, 6)):
            a, b, live = self.statement(live, params, 3)
            short += self.gap() + a
            long += b
        tail = self.expr(live, 2) if live else str(rng.randrange(9))
        while tail[0] == "-":
            tail = self.expr(live, 2)
        if rng.random() < 0.8:
            short += self.gap() + tail
            long += f"return {tail};"
        return short + self.blank(), long + "}"


class Short(TaskCase):
    def expand(self, source, error=None, line=None):
        self.src.write_text(source)
        result = subprocess.run([ROOT/"kern", "--json", "expand", self.src], capture_output=True, timeout=10)
        self.assertGreaterEqual(result.returncode, 0, source)
        if error is None:
            self.assertEqual((result.returncode, result.stderr), (0, b""), source)
            return result.stdout.decode()
        detail = json.loads(result.stderr)
        self.assertEqual((result.returncode, result.stdout), (1, b""))
        self.assertEqual((detail["code"] + " " + detail["message"], detail["line"]), (error, line), source)

    def test_examples(self):
        cases = [
            ("f(a) b=a c=0 while b>0 {b/=5 c+=b} c", {"123": 28, "0": 0}),
            ("f(a) b=0 c=a+1 while b+1<c {d=(b+c)/2 if d*d<=a b=d else c=d} b", {"99": 9, "100": 10}),
            ("f(a) if a<2 return 0 b=2 while b*b<=a {if a%b==0 return 0 b++} 1", {"97": 1, "91": 0, "1": 0}),
            ("f(a) b=a c=0 while b>1 {if b%2==0 b/=2 else b=3*b+1 c++} c", {"27": 111}),
            ("f(a) t[0]=a t[1]=t[0]*2 b=7 while b>0 {t[b]=b b--} t[1]+t[7]", {"5": 8}),
            ("g(a,b) c=a while c>=b c-=b c\nf(a) g(a,7)", {"100": 2}),
            ("g(a,b) if a>b return a-b b-a\nf(a) b=g(a,10) c=g(10,a) b*c", {"3": 49}),
            ("f(a) b=0 if a>0 {c=a*2 b=c} else {c=a*3 b=c} c=b+1 c", {"4": 9, "0": 1}),
            ("f(a) b=a- -1 if b>0&&(a<5||a>9) return -b 0-a", {"2": -3, "7": -7}),
            ("f(a)\tb = a   c=b*b  # squares\n# a note between procedures\n\n", {"6": 36}),
        ]
        cases[-1] = (cases[-1][0].replace("  # squares", " c  # squares"), cases[-1][1])
        for (lines, runs), arch, flags in product(cases, TARGETS, FLAGS):
            with self.subTest(lines=lines, arch=arch, flags=flags):
                source = program(*lines.split("\n"))
                self.build(source, arch, flags=flags)
                short = self.dest.read_bytes()
                for arg, value in runs.items():
                    self.execute(arch, str(value).encode(), (arg,))
                self.build(self.expand(source), arch, flags=flags)
                self.assertEqual(self.dest.read_bytes(), short)

    def test_expansion_text(self):
        source = program("f(a) b=a c=0 while b>0 {b/=5 c+=b} c",
                         "h(a,b) if a<b return t[a] t[b]=a  g(a,b)\tg(b,a)  // twice")
        expected = ("task {\n" + STORAGE + "\n"
                    "proc f(a) {var b=a;var c=0;while b>0 {b/=5;c+=b;}return c;}\n"
                    "proc h(a,b) {if a<b {return t[a];}t[b]=a;g(a,b);return g(b,a);}\n\n" + MAIN)
        self.assertEqual(self.expand(source), expected)
        plain = "task {\n" + STORAGE + "proc f(a){return a;}\n" + MAIN
        self.assertEqual(self.expand(plain), plain)
        quoted = plain.replace("return 0;", 'say("short {");\nreturn 0;')
        self.assertEqual(self.expand(quoted), quoted)

    def test_random_trees(self):
        for seed in range(400):
            maker = Maker(seed)
            rows = [maker.procedure(f"p{i}") for i in range(8)]
            source = program(*(short for short, _ in rows))
            expected = "task {\n" + STORAGE + "\n" + "".join(long + "\n" for _, long in rows) + "\n" + MAIN
            self.assertEqual(self.expand(source), expected, seed)

    def test_diagnostics(self):
        cases = [
            ("f(a) c=a c", ORDER), ("f(a) b=a if b>0 {d=1 b=d} b", ORDER),
            ("f(a) b=a if b>0 {c=1 b=c} d=c b+d", ORDER),
            ("f(b) b", HEAD), ("f(a,c) a+c", HEAD), ("f a", BLOCK), ("f(a b) a", HEAD), ("f(a,) a", HEAD),
            ("f(,a) a", HEAD), ("f(a,,b) a", HEAD), ("f(a", HEAD), ("f(a,b", HEAD), ("f", HEAD), ("proc f(a){return a;}", BLOCK),
            ("f(A) 1", HEAD), ("f(aa) 1", HEAD), ("(a) 1", HEAD), ("9(a) 1", HEAD),
            ("f(a) a a", RESULT), ("f(a) a+1 b=a b", RESULT), ("f(a) if a>0 a 0", RESULT),
            ("f(a) while a>0 {a} 0", RESULT), ("f(a) while a>0 {a", RESULT), ("f(a) g(a) 1 2", RESULT),
            ("f(a) b=", VALUE), ("f(a) b=a+ ", VALUE), ("f(a) b=a+ # b", VALUE), ("f(a) return", VALUE), ("f(a) if {a} 0", VALUE),
            ("f(a) b=a* /2 b", VALUE), ("f(a) b=a b+=", VALUE), ("f(a) a==", VALUE),
            ("f(a) if a>0", BODY), ("f(a) while a>0 {t[0]=a", BODY), ("f(a) while a>0 {t[0]=a // }", BODY), ("f(a) if a>0 {return 1} else", BODY),
            ("f(a) if a>0 {return 1", BODY),
            ("f(a) b=(a+1 b", PAIR), ("f(a) t[a=1 a", PAIR), ('f(a) say("x) a', PAIR), ("f(a) g(a,(1) a", PAIR),
        ]
        for text, error in cases:
            with self.subTest(text=text):
                source = program("ok(a) a", "", text)
                self.expand(source, error, 7)
                self.assertEqual(self.build(source, "x86_64", "E02"), error[4:])
        opened = "task {\n" + STORAGE + "short {\nf(a) a\n" + MAIN
        self.expand(opened, BLOCK, 6)
        self.expand("task {\nshort {\nf(a) a\n", BLOCK, 4)
        self.expand("task {\nshort {\nf(a) a\n} proc main(){return 0;}\n}\n", BLOCK, 4)

    def test_later_checks_keep_the_line(self):
        cases = [("f(a) b=a 1", "E16"), ("f(a) b=a a=b a", "E73"), ("f(a) b=a b=u 1", "E17"),
                 ("f(a) if a>0 {b=1 t[0]=b} b=c b", "E17"), ("f(a) b=a b+=1u b", "E12")]
        for text, code in cases:
            with self.subTest(text=text):
                self.src.write_text(program("ok(a) a", "# note", "", text))
                result = subprocess.run([ROOT/"kern", "--json", "check", self.src, "--io"], capture_output=True)
                detail = json.loads(result.stderr)
                self.assertEqual((detail["code"], detail["line"]), (code, 8), detail)

    def test_damaged_text_never_faults(self):
        rng = random.Random(7)
        seeds = [Maker(i).procedure("f")[0] for i in range(40)]
        marks = list("(){}[]\"#/=+-*%<>!&|,. \t\nabz019") + ["if ", "while ", "return ", "else ", "short {", "}\n"]
        for _ in range(1500):
            text = rng.choice(seeds)
            for _ in range(rng.randrange(1, 4)):
                at = rng.randrange(len(text) + 1)
                text = text[:at] + rng.choice(marks) + text[at + rng.randrange(3):]
            self.src.write_bytes(program(text).encode()[:rng.randrange(40, 4000)])
            result = subprocess.run([ROOT/"kern", "--json", "check", self.src, "--io", "--no-solver"],
                                    capture_output=True, timeout=10)
            self.assertIn(result.returncode, (0, 1), text)

    def test_manual(self):
        section = (ROOT/"docs/tasks.md").read_text().split("## Short procedures\n", 1)[1].split("\n## ", 1)[0]
        short, long = [part.split("```", 1)[0] for part in section.split("```metal\n")[1:3]]
        fmt = ROOT/"build/kernfmt"
        for arch, flags in product(TARGETS, FLAGS):
            self.build(short, arch, flags=flags)
            image = self.dest.read_bytes()
            self.execute(arch, b"28\n", ("123",))
            head, rest = short.split("  short {\n", 1)
            wide = head + long + "\n" + rest.split("  }\n\n", 1)[1]
            self.build(wide, arch, flags=flags)
            self.assertEqual(self.dest.read_bytes(), image)
        self.src.write_text(short)
        self.assertEqual(subprocess.run([fmt, "--check", self.src]).returncode, 0)
        self.assertEqual(section.count("E02"), 1)

    def test_formatter(self):
        fmt = ROOT/"build/kernfmt"
        loose = program("\tf( a )  b = a  c=0 while b>0{ b /= 5  c+=b }  c   # count  ", "  # note  ", "",
                        "g(a,b) if a>b{return a - -b}else{b ++} t[ a ]=b (a+b)*2")
        tidy = ("    f(a) b=a c=0 while b>0 {b/=5 c+=b} c  # count\n    # note\n"
                "    g(a,b) if a>b {return a- -b} else {b++} t[a]=b (a+b)*2\n")
        self.src.write_text(loose)
        text = subprocess.run([fmt, self.src], capture_output=True, check=True).stdout.decode()
        self.assertIn("  short {\n" + tidy + "  }\n", text)
        squeeze = lambda text: "".join(text.split())
        self.assertEqual(squeeze(self.expand(text)), squeeze(self.expand(loose)))
        self.src.write_text(text)
        self.assertEqual(subprocess.run([fmt, "--check", self.src]).returncode, 0)
        for seed in range(200):
            rows = [Maker(seed).procedure(f"p{i}")[0] for i in range(6)]
            self.src.write_text(program(*rows))
            first = subprocess.run([fmt, self.src], capture_output=True, check=True).stdout
            meaning = self.expand(program(*rows))
            self.src.write_bytes(first)
            self.assertEqual(subprocess.run([fmt, "--check", self.src]).returncode, 0, seed)
            self.assertEqual(squeeze(self.expand(first.decode())), squeeze(meaning), seed)


if __name__ == "__main__":
    unittest.main()

"""Translate every benchmark through the same small integer/byte loop language."""

import ast
from functools import lru_cache
import inspect
from pathlib import Path
import re
from . import programs
from .cases import field, NUMERIC, TASKS

HERE = Path(__file__).resolve().parent
LANGS = {
    "C": "c",
    "C++": "cpp",
    "Metal": "kn",
    "Go": "go",
    "Java": "java",
    "Kotlin": "kt",
    "C#": "cs",
    "D": "d",
    "Dart": "dart",
    "Swift": "swift",
    "JavaScript": "js",
    "TypeScript": "ts",
    "Python": "py",
    "PHP": "php",
    "Lua": "lua",
    "Ruby": "rb",
    "Perl": "pl",
    "Lean": "lean",
    "Rust": "rs",
}


@lru_cache(None)
def body(name):
    if name not in field.TASKS:
        return ast.parse(inspect.getsource(getattr(programs, name))).body[0].body
    # Import the existing, frozen, brace-delimited kernels. Drivers are excluded.
    c = (HERE.parent / "field" / "programs" / name / "main.c").read_text()
    c = c.split("solve(", 1)[1].split("{\n", 1)[1].split("\n}", 1)[0]
    c = c.replace("&&\n        ", "&& ").replace("&&", "and").replace("||", "or")
    c = (
        c.replace("long table[257]", "table = [0]*257")
        .replace("long ", "")
        .replace("strlen(", "len(")
    )
    c = c.replace("++", " += 1").replace("--", " -= 1").replace("/", "//")
    c = (
        c.replace("} else {", "else {")
        .replace(" {", ":")
        .replace("}", "")
        .replace(";", "")
    )
    return ast.parse("if True:\n" + c).body[0].body


OPS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.FloorDiv: "/",
    ast.Mod: "%",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.LtE: "<=",
}
CHECKED = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "rem"}


class Kernel:
    def __init__(self, lang, name):
        self.lang = lang
        self.name = name
        self.lines = []
        self.depth = 1
        self.declared = set()
        self.loop = 0
        self.mutated = set()
        for node in ast.walk(ast.Module(body=body(name), type_ignores=[])):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                if node.id in self.declared:
                    self.mutated.add(node.id)
                self.declared.add(node.id)
        self.declared.clear()

    def var(self, name):
        return ("$" if self.lang in ("php", "pl") else "") + "v" + name

    def binary(self, x, op, y):
        l = self.lang
        if op in CHECKED and l == "rs":
            return f"({x}).checked_{CHECKED[op]}({y})?"
        if op == "/":
            if l in ("py", "lua"):
                op = "//"
            if l == "dart":
                op = "~/"
            if l in ("js", "ts"):
                return f"Math.trunc({x}/{y})"
            if l == "php":
                return f"intdiv({x},{y})"
            if l == "pl":
                return f"int({x}/{y})"
        if op == "!=" and l == "lua":
            op = "~="
        return f"({x} {op} {y})"

    def expr(self, e):
        l = self.lang
        if isinstance(e, ast.Name):
            return self.var(e.id)
        if isinstance(e, ast.Constant):
            return str(e.value) + {"kt": "L", "rs": "_i64"}.get(l, "")
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
            return self.binary(self.expr(ast.Constant(0)), "-", self.expr(e.operand))
        if isinstance(e, ast.Subscript):
            i = self.expr(e.slice)
            if e.value.id == "s":
                return dict(
                    java=f"s.charAt((int){i})",
                    cs=f"(long)s[(int){i}]",
                    kt=f"s[({i}).toInt()].code.toLong()",
                    go=f"int(s[{i}])",
                    js=f"s.charCodeAt({i})",
                    ts=f"s.charCodeAt({i})",
                    php=f"ord($s[{i}])",
                    swift=f"Int(s[{i}])",
                    dart=f"s.codeUnitAt({i})",
                    lua=f"string.byte(s,{i}+1)",
                    rb=f"s.getbyte({i})",
                    pl=f"ord(substr($s,{i},1))",
                    rs=f"i64::from(*s.get(usize::try_from({i}).ok()?)?)",
                    lean=f"(Int.ofNat (s[({i} : Int).toNat]!).toNat)",
                ).get(l, f"s[{i}]")
            if e.value.id != "table":
                raise ValueError(e.value.id)
            if l == "rs":
                return f"*temp.get(usize::try_from({i}).ok()?)?"
            if l == "lean":
                return f"(temp[({i} : Int).toNat]!)"
            if l == "java":
                i = f"(int){i}"
            if l == "kt":
                i = f"({i}).toInt()"
            return ("$" if l in ("php", "pl") else "") + f"temp[{i}]"
        if isinstance(e, ast.Call) and ast.unparse(e) == "len(s)":
            return self.var("length")
        if isinstance(e, ast.BoolOp):
            op = "and" if isinstance(e.op, ast.And) else "or"
            if l not in ("py", "lua"):
                op = {"and": "&&", "or": "||"}[op]
            return "(" + (" " + op + " ").join(map(self.expr, e.values)) + ")"
        if isinstance(e, ast.BinOp):
            return self.binary(self.expr(e.left), OPS[type(e.op)], self.expr(e.right))
        if isinstance(e, ast.Compare) and len(e.ops) == 1:
            return self.binary(
                self.expr(e.left), OPS[type(e.ops[0])], self.expr(e.comparators[0])
            )
        raise ValueError(ast.dump(e))

    def write(self, line, stmt=True):
        if stmt and self.lang in (
            "kn",
            "c",
            "cpp",
            "cs",
            "java",
            "js",
            "ts",
            "php",
            "pl",
            "d",
            "dart",
            "rs",
        ):
            line += ";"
        self.lines.append("  " * self.depth + line)

    def assign(self, t, value):
        l = self.lang
        if isinstance(t, ast.Subscript):
            if l == "lean":
                return self.write(
                    f"temp := temp.set! ({self.expr(t.slice)} : Int).toNat ({value})"
                )
            if l == "rs":
                return self.write(
                    self.expr(t).replace("temp.get(", "temp.get_mut(") + " = " + value
                )
        k = self.expr(t)
        sep = " := " if l == "lean" else " = "
        if isinstance(t, ast.Name) and k not in self.declared:
            self.declared.add(k)
            change = t.id in self.mutated
            k = (
                dict(
                    c="long ",
                    cpp="long ",
                    cs="long ",
                    java="long ",
                    d="long ",
                    dart="int ",
                    go="var ",
                    kn="var " if change else "let ",
                    js="let ",
                    ts="let ",
                    kt="var " if change else "val ",
                    swift="var " if change else "let ",
                    lua="local ",
                    pl="my ",
                    lean="let mut " if change else "let ",
                    rs="let mut " if change else "let ",
                ).get(l, "")
                + k
            )
            k += {"go": " int", "kt": ": Long", "lean": " : Int", "rs": ": i64"}.get(
                l, ""
            )
        self.write(k + sep + value)

    def block(self, nodes):
        l = self.lang
        for e in nodes:
            if isinstance(e, ast.Return):
                v = self.expr(e.value)
                self.write(f"return Some({v})" if l == "rs" else "return " + v)
            elif isinstance(e, ast.Assign):
                t = e.targets[0]
                if isinstance(t, ast.Name) and t.id == "table":
                    if ast.unparse(e.value) != "[0] * 257":
                        raise ValueError(e.value)
                    if l != "kn":
                        self.write(
                            dict(
                                c="long temp[257]",
                                cpp="long temp[257]",
                                go="var temp [257]int",
                                java="long[] temp=new long[257]",
                                cs="long[] temp=new long[257]",
                                kt="val temp=LongArray(257)",
                                swift="var temp=[Int](repeating:0,count:257)",
                                dart="final temp=List<int>.filled(257,0)",
                                d="long[257] temp",
                                py="temp=[0]*257",
                                rb="temp=Array.new(257,0)",
                                lua="local temp={}",
                                php="$temp=array_fill(0,257,0)",
                                pl="my @temp=(0)x257",
                                js="let temp=new Float64Array(257)",
                                ts="let temp=new Float64Array(257)",
                                rs="let mut temp=[0_i64;257]",
                                lean="let mut temp : Array Int := Array.replicate 257 0",
                            )[l]
                        )
                else:
                    self.assign(t, self.expr(e.value))
            elif isinstance(e, ast.AugAssign):
                self.assign(
                    e.target,
                    self.binary(
                        self.expr(e.target), OPS[type(e.op)], self.expr(e.value)
                    ),
                )
            elif isinstance(e, (ast.If, ast.While)):
                loop = isinstance(e, ast.While)
                key = "while" if loop else "if"
                test = self.expr(e.test)
                if loop and l == "rs":
                    self.loop += 1
                    self.write(f"let mut fuel{self.loop}=1000000_u32")
                if loop and l == "lean":
                    self.write("for _ in [:1000000] do")
                    self.write("  if !(" + test + ") then break")
                elif l in ("py", "lua", "rb", "lean"):
                    self.write(
                        f"{key} {test}"
                        + dict(
                            py=":", lua=" do" if loop else " then", lean=" then", rb=""
                        )[l]
                    )
                else:
                    if l == "go" and loop:
                        key = "for"
                    if l in ("kn", "go", "swift", "rs"):
                        test = test[1:-1] if test.startswith("(") else test
                    self.write(key + " " + test + " {", False)
                self.depth += 1
                if loop and l == "rs":
                    self.write(f"fuel{self.loop}=fuel{self.loop}.checked_sub(1)?")
                self.block(e.body)
                self.depth -= 1
                if e.orelse:
                    self.write(
                        dict(py="else:", rb="else", lua="else", lean="else").get(
                            l, "} else {"
                        ),
                        False,
                    )
                    self.depth += 1
                    self.block(e.orelse)
                    self.depth -= 1
                if l not in ("py", "lean"):
                    self.write("end" if l in ("rb", "lua") else "}", False)
            else:
                raise ValueError(ast.dump(e))

    def generate(self, idx):
        l = self.lang
        num = self.name in NUMERIC
        arg = "vn" if num else "s"
        ty = "long" if num else "const char *"
        typ = "long" if num else "String"
        jarg = typ + " " + arg
        head = dict(
            c=f"static long Q({ty} {arg})",
            cpp=f"static long Q({ty} {arg})",
            java=f"static long Q({jarg})",
            cs=f"static long Q({jarg})",
            d=f"long Q({jarg.replace('String', 'string')})",
            kt=f"fun Q({arg}: {'Long' if num else 'String'}): Long",
            go=f"func Q({arg} {'int' if num else 'string'}) int",
            swift=f"func Q(_ {arg}: {'Int' if num else '[UInt8]'}) -> Int",
            dart=f"int Q({jarg.replace('long', 'int')})",
            kn=f"proc Q({'vn' if num else 'vlength'})",
            py=f"def Q({arg}):",
            lua=f"function Q({arg})",
            rb=f"def Q({arg})",
            js=f"function Q({arg})",
            ts=f"function Q({arg}: {'number' if num else 'string'}): number",
            php=f"function Q(${arg})",
            pl="sub Q",
            rs=f"fn Q({arg}: {'i64' if num else '&[u8]'}) -> Option<i64>",
            lean=f"def Q ({arg} : {'Int' if num else 'ByteArray'}) : Int := Id.run do",
        )[l]
        if l == "pl":
            self.write(f"my (${arg})=@_")
        if not num and l != "kn":
            self.assign(
                ast.Name("length"),
                dict(
                    c="strlen(s)",
                    cpp="strlen(s)",
                    cs="s.Length",
                    java="s.length()",
                    kt="s.length.toLong()",
                    js="s.length",
                    ts="s.length",
                    go="len(s)",
                    swift="s.count",
                    dart="s.length",
                    py="len(s)",
                    d="cast(long)s.length",
                    rb="s.bytesize",
                    lua="#s",
                    php="strlen($s)",
                    pl="length($s)",
                    rs="i64::try_from(s.len()).ok()?",
                    lean="Int.ofNat s.size",
                )[l],
            )
        self.block(body(self.name))
        if l == "py" or l == "lean":
            end = ""
        elif l in ("rb", "lua"):
            end = "end"
        else:
            head += " {"
            end = "}"
        return "\n".join([head.replace("Q", f"q{idx}"), *self.lines, end])


# Each driver runs one selected program on every argument. No aggregate checksum:
# verify every output in order. Driver and kernel are built together.
DRIVERS = {
    "c": (
        """#include <stdio.h>
#include <stdlib.h>
#include <string.h>
@
int main(int argc,char **argv){
  int k=atoi(argv[1]);
  for(int i=2;i<argc;i++){
    const char *a=argv[i];
    #
  }
  return 0;
}""",
        'if(k==I) printf("%ld\\n",Q);',
        "atol(a)",
        "a",
    ),
    "kn": (
        """task {
buf s[256];
words temp[257];
@
proc main(){
  let k=arg.i64(s,1);
  var i=2;
  while i<argc(){
    let z=arg(i,s);
    #
    byte(1,10);
    i=i+1;
  }
  return 0;
}
}""",
        "if k==I {number(1,Q);}",
        "parse64(s,0,z)",
        "z",
    ),
    "go": (
        """package main
import ("os"; "fmt"; "strconv")
@
func main(){
  k,_:=strconv.Atoi(os.Args[1])
  for _,a:=range os.Args[2:] {
    #
  }
}
func parse(a string) int { n,_:=strconv.Atoi(a);return n }""",
        "if k==I { fmt.Println(Q) }",
        "parse(a)",
        "a",
    ),
    "java": (
        """class Suite {
@
public static void main(String[] args) {
 int k=Integer.parseInt(args[0]);
 for(int i=1;i<args.length;i++){
    String a=args[i];
    #
 }
}
}""",
        "if(k==I) System.out.println(Q);",
        "Long.parseLong(a)",
        "a",
    ),
    "cs": (
        """using System;
class Suite {
@
public static void Main(String[] args) {
  int k=int.Parse(args[0]);
  for(int i=1;i<args.Length;i++){
    String a=args[i];
    #
  }
}
}""",
        "if(k==I) Console.WriteLine(Q);",
        "long.Parse(a)",
        "a",
    ),
    "kt": (
        """@
fun main(args:Array<String>){
  val k=args[0].toInt()
  for (i in 1 until args.size){
    val a=args[i]
    #
  }
}""",
        "if(k==I) println(Q)",
        "a.toLong()",
        "a",
    ),
    "swift": (
        """@
let k=Int(CommandLine.arguments[1])!
for a in CommandLine.arguments.dropFirst(2) {
    #
}""",
        "if k==I { print(Q) }",
        "Int(a)!",
        "Array(a.utf8)",
    ),
    "dart": (
        """@
void main(List<String> args){
  int k=int.parse(args[0]);
  for(final a in args.skip(1)){
    #
  }
}""",
        "if(k==I) print(Q);",
        "int.parse(a)",
        "a",
    ),
    "d": (
        """import std.stdio;
import std.conv;
@
void main(string[] args){
  int k=to!int(args[1]);
  foreach(a;args[2..$]){
    #
  }
}""",
        "if(k==I) writeln(Q);",
        "to!long(a)",
        "a",
    ),
    "py": (
        """import sys
@
k=int(sys.argv[1])
for a in sys.argv[2:]:
    #""",
        "if k==I: print(Q)",
        "int(a)",
        "a.encode()",
    ),
    "js": (
        """@
const k=Number(process.argv[2]);
for(const a of process.argv.slice(3)){
    #
}""",
        "if(k===I) console.log(String(Q));",
        "Number(a)",
        "a",
    ),
    "rb": (
        """@
k=ARGV.shift.to_i
ARGV.each do |a|
    #
end""",
        "puts Q if k==I",
        "a.to_i",
        "a",
    ),
    "php": (
        """<?php
@
$k=(int)$argv[1];
for($i=2;$i<$argc;$i++){
    $a=$argv[$i];
    #
}""",
        'if($k==I) echo Q,"\\n";',
        "(int)$a",
        "$a",
    ),
    "pl": (
        """use strict;
@
my $k=shift;
for my $a (@ARGV) {
    #
}""",
        'if($k==I){print Q,"\\n";}',
        "int($a)",
        "$a",
    ),
    "lua": (
        """@
local k=tonumber(arg[1])
for i=2,#arg do
    local a=arg[i]
    #
end""",
        "if k==I then print(Q) end",
        "tonumber(a)",
        "a",
    ),
    "lean": (
        """@
def main (args : List String) : IO Unit := do
  let k := args.head!.toNat!
  for a in args.tail do
    #""",
        "if k == I then IO.println (Q)",
        "a.toInt!",
        "a.toUTF8",
    ),
}
DRIVERS["cpp"] = DRIVERS["c"]
DRIVERS["ts"] = DRIVERS["js"]


def rust_driver(kernels):
    calls = [
        f"        {i} => q{i}("
        + ("a.parse().ok()?" if name in NUMERIC else "a.as_bytes()")
        + "),"
        for i, name in enumerate(TASKS)
    ]
    source = [
        """// Keep the shared algebra visible in generated code across all targets.
#![allow(clippy::many_single_char_names, clippy::similar_names, clippy::double_parens,
    clippy::unreadable_literal, clippy::needless_return, clippy::needless_question_mark,
    clippy::manual_range_contains, clippy::collapsible_else_if, unused_parens,
    reason="Mechanical translation keeps variable and operator order identical")]
use std::io::Write;
use anyhow::{Context, Result};
""",
        kernels,
    ]
    for group in range(3):
        source.extend(
            [
                f"fn part{group}(k:usize,a:&str) -> Option<i64> {{",
                "    match k {",
                *calls[group * 32 : (group + 1) * 32],
                "        _ => None,",
                "    }",
                "}",
            ]
        )
    source.append("""fn main() -> Result<()> {
    let mut args=std::env::args().skip(1);
    let k:usize=args.next().context("task")?.parse()?;
    let mut out=std::io::stdout().lock();
    for a in args.take(4096) {
        let v=match k {
            0..=31 => part0(k,&a),
            32..=63 => part1(k,&a),
            _ => part2(k,&a),
        };
        writeln!(out,"{}",v.context("input or arithmetic")?)?;
    }
    Ok(())
}""")
    return "\n".join(source)


@lru_cache(None)
def source(lang):
    l = LANGS[lang]
    kernels = "\n".join(Kernel(l, t).generate(i) for i, t in enumerate(TASKS))
    if l == "rs":
        return rust_driver(kernels) + "\n"
    main, fmt, num, text = DRIVERS[l]
    calls = [
        fmt.replace("I", str(i), 1).replace(
            "Q", f"q{i}({num if t in NUMERIC else text})"
        )
        for i, t in enumerate(TASKS)
    ]
    if l == "lean":
        calls = [re.sub(r"q([0-9]+)\(", r"q\1 (", row) for row in calls]
    return (
        main.replace("    #", "    " + "\n    ".join(calls))
        .replace("\n@\n", "\n" + kernels + "\n")
        .replace("@\n", kernels + "\n")
        + "\n"
    )

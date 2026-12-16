"""Each entry reads a program index then emits one result per argument."""

# The five fields are a file template, dispatch line, number, text and call.
# The two insertion points are the generated functions and dispatch lines.
DRIVERS = {
    "0": (
        """@
fn number(a: String) -> i64 {
    let n: Maybe<i32> = std.parse.parseI32(a)
    if n.has { return n.value as i64 }
    return 0
}
pub fn main(world: World) -> Void raises {
    let k: i64 = number(std.args.getOr(1,"0"))
    var i: usize = 2
    while i < std.args.len() {
        let a: String = std.args.getOr(i,"")
        var value: i64 = 0
#
        if value < 0 {
            check world.out.write("-")
            value = 0 - value
        }
        var buf: [21]u8 = [0_u8; 21]
        let digits: Maybe<Span<u8>> = std.fmt.usize(buf,value as usize)
        if digits.has { check world.out.write(digits.value) }
        check world.out.write("\\n")
        i = i + 1
    }
}""",
        "        if k == I { value = Q }",
        "number(a)",
        "a",
        "qI(A)",
    ),
    "zig": (
        """const std = @import("std");
extern fn printf(fmt: [*:0]const u8, ...) c_int;
@
pub fn main(init: std.process.Init.Minimal) u8 {
  var args = init.args.iterate();
  _ = args.skip();
  const k = std.fmt.parseInt(usize, args.next() orelse return 64, 10) catch return 64;
  while (args.next()) |a| {
    const result = switch(k) {
#
      else => return 64,
    };
    _ = printf("%ld\\n",result);
  }
  return 0;
}""",
        "      I => Q,",
        "std.fmt.parseInt(i64,a,10) catch return 64",
        "a",
        "qI(A)",
    ),
    "R": (
        """@
args = commandArgs(trailingOnly=TRUE)
k = as.integer(args[1])
for (a in args[-1]) {
  result = switch(k+1,
#
    stop("index"))
  cat(sprintf("%.0f\\n",result+0))
}""",
        "    Q,",
        "as.numeric(a)",
        "a",
        "qI(A)",
    ),
    "nim": (
        """import std/[os,strutils]
@
let k = parseInt(paramStr(1))
for i in 2..paramCount():
  let a = paramStr(i)
  case k
#
  else: quit(64)""",
        "  of I: echo Q",
        "parseInt(a)",
        "a",
        "qI(A)",
    ),
    "m": (
        """#include <stdio.h>
#include <stdlib.h>
#include <string.h>
__attribute__((objc_root_class))
@interface Suite
@end
@implementation Suite
@
@end
int main(int argc,char **argv){
  int k=atoi(argv[1]);
  for(int i=2;i<argc;i++){
    const char *a=argv[i];
    switch(k){
#
    }
  }
  return 0;
}""",
        '      case I: printf("%ld\\n",Q); break;',
        "atol(a)",
        "a",
        "[Suite qI:A]",
    ),
    "awk": (
        """@
BEGIN {
  for (i=1;i<128;i++) ascii[sprintf("%c",i)]=i
  k=ARGV[1]+0
  for (i=2;i<ARGC;i++) {
    a=ARGV[i]
#
  }
  exit
}""",
        '    if (k==I) printf "%.0f\\n", (Q)+0',
        "a+0",
        "a",
        "qI(A)",
    ),
    "tcl": (
        """@
set k [lindex $argv 0]
foreach a [lrange $argv 1 end] {puts [q$k $a]}""",
        None,
        None,
        None,
        None,
    ),
    "sh": (
        """@
k=$1
shift
for a in "$@"; do "q$k" "$a"; done""",
        None,
        None,
        None,
        None,
    ),
    "pas": (
        """program Suite;
{$mode objfpc}
uses SysUtils;
@
var k,i:integer; a:AnsiString;
begin
  k:=StrToInt(ParamStr(1));
  for i:=2 to ParamCount do begin
    a:=ParamStr(i);
    case k of
#
    end;
  end;
end.""",
        "      I: writeln(Q);",
        "StrToInt64(a)",
        "a",
        "qI(A)",
    ),
    "vb": (
        """Option Strict On
Module Suite
@
Sub Main(args As String())
  Dim k As Integer = Integer.Parse(args(0))
  For idx As Integer = 1 To args.Length - 1
    Dim a As String = args(idx)
    Select Case k
#
    End Select
  Next
End Sub
End Module""",
        "      Case I\n        Console.WriteLine(Q)",
        "Long.Parse(a)",
        "a",
        "qI(A)",
    ),
    "fs": (
        """open System
exception Answer of int64
@
[<EntryPoint>]
let main (args:string[]) =
  let k = int args[0]
  for idx in 1 .. args.Length-1 do
    let a = args[idx]
    let result =
      match k with
#
      | _ -> invalidArg "k" "index"
    Console.WriteLine(result:int64)
  0""",
        "      | I -> Q",
        "int64 a",
        "a",
        "qI (A)",
    ),
    "ml": (
        """exception Answer of int
@
let () =
  let k = int_of_string Sys.argv.(1) in
  for i=2 to Array.length Sys.argv-1 do
    let a = Sys.argv.(i) in
    print_int (match k with
#
      | _ -> invalid_arg "index");
    print_char '\\n'
  done""",
        "      | I -> Q",
        "int_of_string a",
        "a",
        "qI (A)",
    ),
    "lisp": (
        """@
(defun main ()
  (let ((k (parse-integer (second sb-ext:*posix-argv*))))
    (dolist (a (cddr sb-ext:*posix-argv*))
      (format t "~D~%" (case k
#
      )))))""",
        "        (I Q)",
        "(parse-integer a)",
        "a",
        "(qI A)",
    ),
    "scm": (
        """@
(let* ((args (cdr (command-line))) (k (string->number (car args))))
  (for-each (lambda (a)
    (display (case k
#
    ))
    (newline)) (cdr args)))""",
        "      ((I) Q)",
        "(string->number a)",
        "a",
        "(qI A)",
    ),
    "vala": (
        """@
int main(string[] args) {
  int k = int.parse(args[1]);
  for(int i = 2; i < args.length; i++) {
    string a = args[i];
    switch(k) {
#
    }
  }
  return 0;
}""",
        '      case I: stdout.printf("%s\\n",Q.to_string()); break;',
        "int64.parse(a)",
        "a",
        "qI(A)",
    ),
    "adb": (
        """with Ada.Command_Line; use Ada.Command_Line;
with Ada.Text_IO; use Ada.Text_IO;
with Ada.Strings.Fixed;
procedure Suite is
@
  k : constant Integer := Integer'Value(Argument(1));
  value: Long_Long_Integer;
begin
  for i in 2..Argument_Count loop
    case k is
#
      when others => raise Constraint_Error;
    end case;
    Put_Line(Ada.Strings.Fixed.Trim(Long_Long_Integer'Image(value), Ada.Strings.Both));
  end loop;
end Suite;""",
        "      when I => value := Q;",
        "Long_Long_Integer'Value(Argument(i))",
        "Argument(i)",
        "qI(A)",
    ),
    "cr": (
        """@
k = ARGV.shift.to_i
ARGV.each do |a|
  case k
#
  end
end""",
        "  when I then puts Q",
        "a.to_i64",
        "a",
        "qI(A)",
    ),
    "kova": (
        """import std
import std::stdout
@
fn main(args: []String, io: std::Io) u8!std::IoError {
  let k: i64 = i64.parse(args[1]) ?? 0
  for a in args[2..] {
    var result: i64 = 0
#
    try stdout::print("${result}\\n", io)
  }
  return 0
}""",
        "    if k == I { result = Q }",
        "i64.parse(a) ?? 0",
        "a",
        "qI(A)",
    ),
    "pmr": (
        """import "std/os"
@
#alloc fn main() {
  let args = os::args()
  let mut i = 0
  let mut k = 0
  for a in args {
    if i == 0 { set k = a.parse_int() orelse 0 }
    else {
#
    }
    set i += 1
  }
}""",
        "      if k == I { println(Q) }",
        "a.parse_int() orelse 0",
        "a.as_bytes()",
        "qI(A)",
    ),
    "scala": (
        """object Suite {
@
def main(args: Array[String]): Unit = {
  val k = args(0).toInt
  var i = 1
  while (i < args.length) {
    val a = args(i)
    val value = k match {
#
    }
    System.out.println(value)
    i += 1
  }
}
}""",
        "      case I => Q",
        "a.toLong",
        "a",
        "qI(A)",
    ),
    "f90": (
        """program suite
  implicit none
  integer :: idx,k,n
  integer(8) :: num,value
  character(256) :: a
  call get_command_argument(1,a)
  read(a,*) k
  do idx=2,command_argument_count()
    call get_command_argument(idx,a,n)
    select case(k)
#
    end select
    print '(I0)',value
  end do
contains
@
end program""",
        "    case(I)\n      value = Q",
        "num",
        "a(:n)",
        "qI(A)",
    ),
    "hs": (
        """import System.Environment (getArgs)
import Control.Monad.Except
import Control.Monad (when,forM_)
import Control.Monad.IO.Class (liftIO)
import Data.IORef
import Data.Array.IO
import qualified Data.ByteString.Char8 as C
import qualified Data.ByteString as B
@
main :: IO ()
main = do
  (index:args) <- getArgs
  let k = read index :: Int
  forM_ args $ \\a -> do
    value <- case k of
#
      _ -> fail "index"
    print value""",
        "      I -> Q",
        "read a",
        "C.pack a",
        "qI (A)",
    ),
}


def driver(ext, functions, numeric):
    text, line, num, raw, call = DRIVERS[ext]
    calls = []
    if line:
        for i, number in enumerate(numeric):
            expr = call.replace("I", str(i)).replace("A", num if number else raw)
            code = line.replace("I", str(i), 1).replace("Q", expr)
            if ext == "f90" and number:
                code = code.replace("value =", "read(a,*) num\n      value =")
            calls.append(code)
    return ("\n" + text).replace("\n#\n", "\n" + "\n".join(calls) + "\n").replace(
        "\n@\n", "\n" + "\n".join(functions) + "\n", 1
    )[1:] + "\n"

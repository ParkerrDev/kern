# B-IR (Loom): not ported (stdout always ends with the VM state, loops cap at ~190 calls)

## Toolchain

- B-IR is the catalogue's name. The repository calls the language Loom:
  https://github.com/imjasonh/loom, commit
  c585ab55a3c46202289f97614fe01eaf2ccad2bc. The repository has no LICENSE file.
- Python bootstrap only (`bootstrap/loom/`, 2,401 lines, no dependencies). Its
  one documented way to run a program is `loom run FILE` (pyproject script
  `loom = "loom.cli:main"`, plan.md "`loom run <file>` - Execute program"). It
  was run unmodified from the clone in `src/imjasonh_loom` as
  `PYTHONPATH=bootstrap python3 -m loom.cli run FILE`, on Python 3.14.10. The
  native Mach-O compiler named in plan.md does not exist.

## Result

The port stops before writing a catalogue module, as PORTING.md directs.
`evaluation/matched/catalogue/b_ir.py` was not written and no check was run.
Two problems make it impossible. Neither comes from the amount of work needed
to emit the trees.

1. **`loom run` always prints the whole VM environment after the program.**
   `cli.run_file` ends with `print(vm.execute())`, and `VM.execute` returns
   `self.env.copy()`, the single global variable dictionary. Even a program
   that binds nothing prints `{}`, and its exit code is 0. The study needs
   stdout to be exactly the answers. `loom run --stream` prints one snapshot
   per pipe instead. `check`, `parse` and `query` do not execute the program.
   The language has no exit, abort or output-closing builtin that could stop
   the final print. The only other ways out are a failed guard (`Error:` on
   stderr, exit 1) or a Python exception (traceback on stderr, exit 1). Getting
   around this would need a custom Python host for `loom.vm.VM` or a patched
   CLI, which means modifying the toolchain.
2. **A loop is recursion, and recursion stops at ~190 calls.** Loom has no
   `while`, `loop` or `break`. conversation.md proposes `loop(max_n)`, but the
   lexer and parser do not implement it. The only iteration is `@each`, `@map`,
   `@filter` and `@reduce` over a collection, and none of them can exit early.
   Lowering a `while` to a tail-recursive node (the functional.py idiom) is
   valid Loom, since branches are lazy: `(c) a : b`. But the tree-walking VM
   recurses in Python for every Loom call, about five Python frames per call,
   and it keeps Python's default recursion limit of 1000. 150 calls work; 200
   calls fail with `RecursionError` (exit 1, a 2,831-line traceback on stderr).
   I counted while-loop iterations on the fixtures by running `emit.body`
   trees in Python. **24 of the 96 tasks need more than 150 iterations** on
   some fixture, and the worst needs 8,512: pairs 8,256, balanced 8,384,
   lis 8,256, common 6,946, fibonacci 5,000, josephus 4,999, edit 4,225,
   inversions 2,080, bigrams 1,329, insertion 1,109, palindromes 580,
   diameter 528, reach 306, rotation 294, depth, equilibrium and coins 256,
   border 227, period 218, collatz 172 and others. Rewriting a `while` as an
   `@each` over a large `range` with a done flag would change the control flow
   and choose the bound from the input. Rule 1 forbids that.

Each is enough on its own to stop the port.

## The gaps named for this retry

- **Input: solved.** `file.read("/dev/stdin")` reads the newline-separated
  argument list, so `INPUT = "stdin"` would have worked
  (`str.split(text, "\n")`, then `to_int`).
- **Loops: blocked** by point 2 above.
- **Bytes: no documented way.** `str.char_at` returns a one-character string,
  and `"a" + 1` raises a Python `TypeError`. Comparing characters works
  (`"a" < "b"` is `True`, Python code-point order), but arithmetic on a byte
  (hashes, sums) needs its code. The only route is an undocumented workaround:
  `str.index(<literal of ASCII 9..122>, ch)`. That works because the fixtures
  use bytes 9 to 122 and string literals accept `\t` (the only escapes are `\n`,
  `\t`, `\\` and the quote character).
- **Integers: usable.** Values are Python ints (bignum: `9223372036854775807 + 1`
  prints `9223372036854775808`). That is the language's default behaviour,
  and the fixtures stay in range. `/` is true division (`7 / 2` gives `3.5`),
  so `//` would be `to_int(a / b)`, which truncates (`to_int(-7 / 2)` gives
  `-3`). It is exact for |a| < 2^53. No fixture divides a larger value
  (`to_int(9007199254740993 / 1)` gives `9007199254740992`). `%` is Python's
  floored modulo (`-7 % 2` gives `1`), but no fixture applies `%` to a negative
  operand, so it would agree with C here.
- **Table: usable.** There is no element update, but functional update works:
  `arr.concat(arr.slice(t, 0, i), arr.concat([v], arr.slice(t, i + 1)))`
  gives `[0, 5, 0]`, and a 257-zero literal or `@map(range(257)) | x -> 0`
  makes the table.

Other things a port would have had to handle (not blockers): the VM has one
global environment (parameters are written into it and a call returns
`env["result"]`), which is fine only when every call is a tail call. `&&` and
`||` evaluate both sides, so rule 4 would need the lazy branch form. Newlines
are dropped before parsing, so a statement that starts with `[` is read as an
index into the previous statement.

## Evidence

Minimal reproduction: `<workspace>/probe/B-IR/`
(`run.sh`, `stdin.loom`, `empty.loom`, `loop.loom`, `ops.loom`, output in
`output.txt`). `nice -n 15 sh run.sh` prints:

```
== stdin.loom (stdin: '41')
42
{'text': '41\n', 'args': ['41', '']}
exit 0
== empty.loom (stdin: '41')
{}
exit 0
== loop.loom, 150 tail calls
150
{'text': '150\n', 'vi': 150, 'vn': 150, 'result': 150}
== loop.loom, 200 tail calls
    condition = self._evaluate_expression(expr.condition)
RecursionError: maximum recursion depth exceeded
== ops.loom
  ... vm.py, line 228, in _apply_binop
    return left + right
TypeError: can only concatenate str (not "int") to str
[0, 5, 0]
3.5
1
-3
9007199254740992
9223372036854775808
a
True
```

(The `ops.loom` traceback comes from its last line, `char_at(...) + 1`. Python
writes stderr unbuffered, so it appears before the buffered stdout lines.)

`loop.loom` is the tail-recursive loop as functional.py would lower it:

```
$count(vi: int, vn: int) -> int:
    (vi < vn) count(vi + 1, vn) : vi -> !result
```

`python3 -c 'import sys; print(sys.getrecursionlimit())'` prints `1000`. The
bootstrap never changes it (no `setrecursionlimit` in `bootstrap/loom`).

## Recommendation

Keep B-IR in `excluded.json` under "cannot run the study". The reason should
change: input is no longer the blocker. Suggested text: "`loom run` always
prints the VM's variable dictionary after the program's output, and loops
exist only as recursion, which the Python VM stops at about 190 calls." No
toolchain files were modified, and nothing was changed in the repo.

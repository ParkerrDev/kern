# Clank port

## Toolchain

- Clank, github.com/dalurness/clank at cb913c1f74a4ee695084336e0876def82c8e84c8
  (`clank version` prints `dev`; VERSION is recorded as `dev+cb913c1`). MIT.
- Binary: `tools/Clank/clank`, built by triage with go 1.26.11.
  sha256 aa00a312cf63f4a4a29b224f1f4637f59a3e095172bbb17b1eac46418ba978e3.
- Module: `evaluation/matched/catalogue/clank.py` (slug `clank`).

## Build and launch

- Build: `clank fmt --check suite.clk` (the emitted source is exactly the
  formatter's output) and `clank check suite.clk` (type check).
- Launch: `tools/Clank/clank run suite.clk -- <k> <inputs...>`. `clank run`
  is the only execution route: it parses, checks and compiles to bytecode for
  the Go stack VM at every launch. `--` keeps inputs from being read as
  `clank run` flags.

## Check results

- `check clank`: 0 failing launches, 15360 answers checked, slowest launch
  8.71 s (partition) on a host at load average about 11; a separate timing
  pass gave partition 4.98 s, edit 3.09 s, everything else under 0.6 s,
  median 0.025 s.
- `check clank --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 5.33 s (partition).

## Wrong answers by the language's own semantics

None in the study. Clank's VM does Int `+ - *` (and `/`) through float64, so
results above 2^53 silently round, and integer literals of 2^32 or more are cut
mod 2^32 (`probe/Clank/float.clk`: `2^53 + 1` prints 9007199254740992 and
`4294967296` prints 0). I instrumented the shared trees in Python over every
fixture and every extra input: the largest intermediate value in any program
is 2.5e15 (root, 52 bits), below 2^53, and no tree has a literal of 2^31 or
more. So every answer the study checks is exact. root is the closest to the
limit (one bit of headroom); a larger input domain would break it first, then
catalan, choose and modpower (about 41 bits).

## Departures from the shared conventions

- No loops: each `while` is a tail-recursive helper `qKlN` (the
  `functional.py` lowering as in the AILANG port): parameters are the live
  loop variables, the result is the tuple of variables the rest reads, with an
  `Option<Int>` first when the body can return early (matched with
  `Some(answer)` / `None`). An `if` without a return binds the variables it
  changes from an `if` expression; an `if` that returns continues the rest of
  the kernel in each branch (the rest is duplicated, as in functional.py).
- No mutation, and no shadowing: every assignment is a new binding `vi`,
  `vi1`, `vi2`, ... A `let` that shadows a name inside an `if` branch leaks
  into the other branch (compiler bug below), so the emitter never shadows.
- Table: refs (`ref-new` etc.) are in the spec but the checker reports them
  unbound, and there is no array type. The table is the immutable list
  `col.rep(0, 257)`, read with `get(vtable, i)` and written with the helper
  `put(xs, i, v) = col.take(xs, i) ++ [v] ++ col.drop(xs, i + 1)` (the
  documented list functions; no index-update builtin exists). Each write
  copies 257 elements, which is why partition and edit are the slowest.
- String bytes: `str.ord(str.get(vs, i))`. Both work on code points and
  `str.get` converts the whole string to runes on every call (O(n) per
  access); inputs are ASCII (at most 256 characters), so the values equal the
  bytes. `str.len` is also O(n), so it is bound once as `vlength`.
- `&&` and `||` desugar to `if` and short-circuit, so they are kept as is.
- Unary minus is `-x` (tree operands are only constants and names). The
  emitter refuses a block value that would start a line with `-`, because the
  parser would join it to the previous line; no kernel hits that.
- Driver: `cli.args()` matched as `[k, ..xs]`; integers parsed with
  `str.int` (Option, declared `type Option<a> = Some(a) | None` as the spec
  requires); dispatch is `match k { 0 => q0(...) ... }`; output
  `for a in xs do print(show(run(task, a)))`.
- Layout: `clank fmt` output exactly, including its quirks (a block in an
  `if` branch is printed at column 0 of its branch with lines at 2 spaces, and
  `else` on its own line when the `if` does not fit in 80 columns).

## Compiler bugs found

1. Let-binding scope leak (`probe/Clank/leak.clk`):
   ```
   f : (c: Bool, x: Int) -> <> Int =
     if c then {
       let x = x + 1
       x
     } else x
   ```
   `f(false, 5)` returns `()` (type checks as Int). The compiler's `ExprLet`
   allocates the slot in the enclosing scope (`scope.allocate`, no child
   scope), so the name stays bound to the uninitialised slot in the `else`
   branch. Worked around by never shadowing.
2. Int arithmetic through float64 and literals cut mod 2^32
   (`probe/Clank/float.clk`), documented as 64-bit trapping Int in the spec.
   Not worked around; it does not affect any answer in this study.
3. `clank fmt` drops parentheses around a unary operand (`-(a + b)` becomes
   `-a + b`) and joins a line starting with `-` to the previous expression.
   The emitter raises if either would arise; neither does.

## For the reviewer

- The `put` helper evaluates the index once; `table[i] += v` reads
  `get(vtable, i)` and then calls `put` with the same index expression
  written twice (same as the AILANG port).
- Names restart in each helper function from its parameters (`vi`, then `vi1`), so the same Clank name can appear in a kernel and its helpers.
- Timings vary a lot with host load (partition 5 to 9 s); still well under
  the 20 s limit.

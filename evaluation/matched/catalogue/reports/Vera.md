# Vera port

Module: `evaluation/matched/catalogue/vera.py` (slug `vera`).

## Toolchain

- Vera 0.2.11 (`veralang`), github.com/aallan/vera at
  `0d6437536cfcb8d99fc30410eb52a9a669a01c66`, MIT. It is a Python compiler, installed by
  triage in `tools/Vera/venv` (lark, z3-solver, wasmtime-py 51.0.0).
- wasmtime CLI 51.0.0 (`32656dc48 2026-11-20`), the official Bytecode Alliance release
  `wasmtime-v51.0.0-x86_64-linux.tar.xz` (sha256 `a18020674fac4107f329bc9ed720ea9c88e4b30a61e8a527787bcce051123d32`,
  which matches GitHub's published digest), unpacked to `tools/Vera/wasmtime/` (`wasmtime-min` removed).
  51.0.0 is the version matching the wasmtime-py that `vera run` embeds. The tarball is in `dl/wasmtime-51/`.
- `TOOL = "wasmtime/wasmtime"` (the launched executable, DIGEST
  `64dae1cf5080f3435ed4a06af7a371f9501f4bb459c6af081b28f3a627bf0bf7`). The compiler is a pip
  shim whose digest pins nothing, so `build` checks that `venv/bin/vera --version` prints `vera 0.2.11`.

## Route: compile once, run the component

The triage found arguments only reach a program under `vera run --target wasi-p2 file.vera -- args`,
which compiles the source on every launch (about 0.7 s for the probe, about 1.8 s for the 3,642-line
suite). Vera documents a compile-once route: TOOLCHAIN.md "Recipe: run and compile" and spec
chapter 13 give `vera compile --target wasi-p2 file.vera` then `wasmtime run file.wasm` ("under stock
wasmtime, no flags, no Vera bindings"), and call `vera run --target wasi-p2` "the parity check ...
before handing it to an external host". That is the deployment route, so it is the one used.
`IO.args` works there too (it is a WASI 0.2 `get-arguments` import).

- Build: `vera fmt --check suite.vera`, then `vera compile --target wasi-p2 -o suite.wasm suite.vera`.
  Vera has no optimisation flags; contracts and overflow/bounds traps stay on as shipped.
- Launch: `LAUNCH = ["{tools}/wasmtime/wasmtime", "run", "suite.wasm"]`, no RUN_ENV.
- wasmtime's compilation cache is on by default and is left as shipped. It lives in
  `~/.cache/wasmtime` and is used even under the collector's bare environment (wasmtime falls back to the
  passwd home). Measured on `zeros`: about 5 ms a launch with a warm cache, about 25 ms with `-C cache=n`.
  The first launch after a build pays the Cranelift compile, so the warmup block absorbs it.

## Check results

- `check vera`: 0 failing launches, 15,360 answers checked, slowest launch 0.34 to 0.62 s (partition).
- `check vera --extra`: 0 failing launches, 18,580 answers checked, slowest launch 0.35 to 0.89 s (partition).
  The range comes from runs at different times on a shared, busy machine.
- Build takes about 4 to 7 s.

## How the trees are lowered (departures from shared conventions)

- **No variable names.** Vera has only typed De Bruijn slots (`@Int.0` is the most recent `Int`), so
  the `v` prefix convention cannot apply: no tree name appears in the source. The emitter keeps a
  stack of live `Int` bindings and writes each read as its distance from the top. The string is
  always `@String.0` and the table always `@Array<Int>.0` (only the latest version is ever read).
  Kernel functions are `q0` to `q95`; helpers are `q<k>l<n>` (loops) and `q<k>j<n>` (joins).
- **No loops.** Each `while` becomes a function that calls itself in tail position. Its `else` arm
  runs the rest of the block (continuation-passing, as in `aver.py`), and every function returns
  the kernel's answer, so an early `return` is just the value. Code after an `if` whose branches both
  fall through moves into a join function unless it is a single expression. Vera compiles all of
  these calls to WASM `return_call` (checked in the WAT: no plain `call` between helpers), so loops run in
  constant stack.
- **Termination.** Vera requires a `decreases` measure or the `Diverge` effect on every recursive
  function. A general `while` has no measure the emitter could state mechanically, so loop functions
  declare `effects(<Diverge>)`, documented as "may not terminate ... needs no `decreases`, and compiles
  like any other". The effect propagates (E125) to every caller up to `main`, computed as a fixpoint
  over the call graph. The one loop-free kernel (`clock_time`) stays `pure`.
- **No mutation.** An assignment is a new `let @Int`. A lone guarded assignment `if t: x = e` is
  `let @Int = if t then { e } else { x };` (also for table writes).
- **Table.** `Array<Int>` is immutable and Vera has no element update, so `table[i] = v` is a call of
  one shared helper `put`, `array_mapi` with an index comparison that rebuilds all 257 slots (O(257) per
  write; SKILL.md recommends `array_mapi` for index-dependent rebuilding). `put` carries
  `requires(0 <= i < array_length)`, checked at run time, so an out-of-range write traps as reads do.
  `[0] * 257` is `array_map(array_range(0, 257), fn(@Int -> @Int) effects(pure) { 0 })` inline. `Map<Int, Int>`
  (persistent trie, O(log) insert) was the alternative. I rejected it because the tree's table is an array
  and Vera has arrays. This choice is why `partition` is the slowest program.
- **Strings.** `s[i]` is `string_char_code(s, i)` (O(1) inline byte read, bounds-checked) and `len(s)`
  is `string_length(s)` (O(1), inlined at each use, rule 5).
- **Nat typing.** Both of those builtins return `Nat`, and so does every `%` (spec 4.4). A subtraction
  of two `Nat` operands is a `Nat` subtraction that traps when negative, where the tree means a signed
  result. Following the spec's own advice, the emitter widens the left operand with `nat_to_int(...)`
  exactly where both operands are `Nat` by spec 4.4's rules (literals are `Int`; mixed is `Int`). That
  happens 7 times in the suite (variation, area, diameter twice, manhattan, trades, squared).
- **Arithmetic.** `Int` is signed 64-bit and traps on overflow (default, kept). `/` and `%` are
  Euclidean. They agree with C on every fixture (the checker passed with and without `--extra`).
- **`&&`/`||`** short-circuit natively, so all operands are kept inline (rule 4 needs no rewrite).
- **Layout** is exactly `vera fmt` output; `build` enforces this with `vera fmt --check`. The formatter
  keeps the `put` closure on one line, so that line is long.
- **Driver.** `main` reads `IO.args(())` (without the program name), parses k with `parse_int`,
  and a self-recursive `run` prints `int_to_string(answer) + "\n"` with `IO.print` for each input. `answer`
  dispatches with a `match` on integer literals. Numeric inputs use `result_unwrap_or(parse_int(s), 0)`.
- **Argument size.** The WASI 0.2 component lowers host results into a 64 KiB arena (triage saw
  "Heap exhausted" on a 100,000-byte argument). The largest argument list in the study is about 9 KB
  (`capitals`, 160 inputs), with about 2 KB in the `--extra` sets, so it fits.

## Compiler bugs

None found. (A hang during prototyping was a slot-index mistake in my hand-written test, not Vera.)

## For a reviewer to double-check

- The route choice: compiled component under the stock wasmtime CLI rather than `vera run`. The
  docs support it, but it adds a second binary (wasmtime) that is not Vera's own.
- wasmtime's default on-disk compilation cache (`~/.cache/wasmtime`) stays enabled, as it ships.
- `Diverge` instead of `decreases` on loop functions. This also means no runtime termination guard.
- `put` via `array_mapi` (O(257) per table write) versus a `Map`.
- The 7 `nat_to_int` widenings: a missing one would trap only on a negative difference, and the checks passed.

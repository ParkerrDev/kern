# Lom port

## Toolchain

- Lom 1.18.0 (`lom --version`), built from https://github.com/lom-lang/lom at
  commit `ff8104708b79fcd813f8c789836b6276a28e51bc` (`cargo build --release
  --offline`, zero third-party crates; see the triage record).
- TOOL `tools/Lom/lom`, sha256 `f4a93231c21c23b3357ad26d2a3787fc5fde57df7ba0a854cc1e8d322191cd23`.
- License Apache-2.0.

## Module

`evaluation/matched/catalogue/lom.py` (NAME Lom, KEY lom, ARTIFACT suite.lom, RUN_ENV empty).

- Build: no compilation. `build` runs `lom fmt suite.lom --check` (the emitted
  file must already be formatter output) and `lom suite.lom --check` (static
  diagnostics: 0 errors, 0 warnings). Both offline, well under a second.
- Launch: `tools/Lom/lom suite.lom -- k inputs...` from the build folder.

## Route

The tree-walking interpreter (`lom FILE -- ARGS`). SPEC_FOR_AI 11f: "The
tree-walking interpreter remains the reference implementation and the default
run path; WASM is a second backend". The WASM route needs Node and
`eval/runner/run_wasm.mjs`, which the repo calls a smoke runner, and its Int is
a tagged value with 60 payload bits (11f item 7: values from 2^59 wrap, from
2^60 are truncated, silently), so it does not implement the language's i64 Int.

For the reviewer: I also compiled the same suite with
`lom build suite.lom --target wasm` and ran it under the shipped harness. It
gives correct answers on all 96 tasks, both the fixtures and the `--extra`
inputs (no value in these fixtures reaches 2^59), and it is about 13 times
faster on the heavy tasks (partition 0.73 s against 0.06 s, edit 0.79 s against
0.06 s; light tasks are a little slower under Node's startup). The choice of
route therefore changes Lom's standing a lot. I kept the documented default and
reference route; if the board's policy prefers the fastest documented route
that answers correctly, WASM is the candidate.

## Check results

- `check lom`: 0 failing launches, 15360 answers checked, slowest launch 1.49 s
  (partition); a rerun gave 0.72 s (edit).
- `check lom --extra`: 0 failing launches, 18580 answers checked, slowest launch 1.51 s (partition).
- Audit: the same `--extra` run with the `at` helper's missing-key arm changed to
  a runtime fault (`work/Lom/oob.py`) also passes, so no kernel reads outside
  its table or string and the `None => 0` arm is never taken.

## How the tree maps, and departures from the shared conventions

- Statements: `while ... end`, `if / elif / else ... end`, `return expr` for
  early exits, `let` at the first assignment in tree order (`let mut` when the
  name is assigned more than once), as the C kernels declare. Augmented
  assignments are written out (`x = x op y`) like the other emitters.
- The final top-level `return e` becomes the tail expression `e`: Lom's core
  rule 8 ("last expression = return value; use `return` only for early exit").
- Int is i64 with wrapping `+ - *` (interpreter uses `wrapping_*`); `/` and `%`
  truncate like C; division by zero is a runtime error. `and` / `or`
  short-circuit (SPEC 11h), so they are kept as is.
- Parentheses follow LANGUAGE_SPEC 2.3 precedence (or < and < comparisons <
  `+ -` < `* / %` < unary), only where dropping them would regroup the tree.
- Scratch table: Lom has no mutable array (lists are immutable cons lists with
  O(n) `list_get`). The only mutable container is the string-keyed `Map`
  (reference semantics, a Rust HashMap). `table = [0] * 257` becomes
  `let vtable = zeros(257)` (a shared helper that sets keys "0".."256" to 0),
  `table[i]` reads become `at(vtable, i)` (shared helper: `map_get` with
  `int_to_string(i)` and a `match` to unwrap the Option), and writes become
  `map_set(vtable, int_to_string(i), value)`. Every table access therefore
  formats an integer and hashes a short string.
- String bytes: Lom has no `s[i]` (runtime error, SPEC 11i) and no
  char-to-code builtin. `main` builds a char-to-code Map once from
  `char_from_code(0..127)`; the `bytes` helper turns each string input into a
  Map from decimal index to byte code before the kernel call (the way Kujo's
  and AICore's drivers pass a byte value). String kernels take `vs: Map<Int>`;
  `s[i]` is `at(vs, i)`.
- `len(s)`: `len` on a String counts chars (O(n)), but on the byte Map the
  length is `map_size(vs)`, which is O(1) (HashMap::len), so it is inlined at
  each use and there is no `vlength`.
- Lom's parser attaches an `else` / `elif` to an inner `if` when a branch ends
  with an `if` (or an `if ... elif` chain) that has no `else` of its own
  (SPEC_FOR_AI 4, "Nested-if pitfall"; parser.rs `parse_block` consumes the
  inner `end` and `parse_if` then accepts the `else`). The documented remedy,
  a bare `()` statement after the inner `if`, is added mechanically wherever
  that shape occurs; it occurs once in the suite (`carpark`). Without it the
  file does not parse.
- Driver: `args()` (user arguments after `--`), `string_to_int` for k and for
  numeric inputs, `for a in list_tail(list_tail(argv))` over the inputs, and
  `println(answer(k, codes, a))` where `answer` is a `match k` with one arm
  per kernel (`_ => 0` last).
- Layout: `lom fmt` only normalises indentation (4 spaces per level) and leaves
  tokens alone; the emitted file is unchanged by it, and the build enforces that
  with `lom fmt --check`. Blank line between functions and `from m import { ... }`
  spacing follow the official examples.

## Compiler or interpreter bugs

None that block the port. The dangling-`else` behaviour above is documented
by the project as a pitfall rather than a bug; reproduction:
`work/Lom/t1.lom` (an `if` ending a then-branch followed by `else`) gives
`[PARSE001]` at the next `fn`.

## For a reviewer to double-check

- The route choice (interpreter, about 13 times slower than the WASM backend on
  heavy tasks, see Route).
- Whether the Map-as-array, with an `int_to_string` per access, is the fairest
  stand-in for a mutable array. It is the only mutable container Lom has.
- The per-input conversion of each string into a byte Map happens in the
  driver and is part of the timed launch.

# Pact: blocked (no tail calls, and every call costs time in proportion to the program)

## Toolchain

- Pact v0.6.1, https://github.com/KikotVit/pact-lang, commit
  e21dd167255a7e95ee5a62cd83f7d83ac25cadb6 (the v0.6.1 tag), MIT.
- Official prebuilt `pact-x86_64-unknown-linux-gnu.tar.gz` from the v0.6.1
  release, at `tools/Pact/pact`, sha256
  0af2812f83beb7679ede6201441d4fbbaec844c230a70841868fc1990aa8ad56. The binary
  reports `pact 0.6.0` (its Cargo version was not bumped for the tag).
- Pact is a tree-walking interpreter written in Rust. `pact run FILE` is the
  only execution route, so there is no build step.

## Module

`evaluation/matched/catalogue/pact.py` (slug `pact`, KEY `pact`) is written and
generates all 96 kernels from `emit.body(task)`. It is not registered in
`MODULES`.

- Launch: `{tools}/pact run suite.pact`, `INPUT = "env"`. `pact run` ignores
  everything after the file name, Pact has no argv builtin, and it has no stdin
  reader. `env.get("MATCHED_ARGS")` is the only input, so the driver splits that
  on `"\n"`.
- Output: `print` writes to stderr (`eprintln!` in `call_builtin`). The answers
  are joined with `"\n"` and returned as the program's final value, which
  `pact run` prints to stdout with `println!` (one trailing newline, no quotes).
  Stdout matches exactly and stderr is empty. Every passing launch confirms this.

## Check results

`python3 -m evaluation.matched.catalogue.check pact` (full run, log at
`work/Pact/check-full.log`):

- 35 failing launches, 9,920 answers checked in the 62 passing launches. The
  slowest passing launch took 19.84 s (rise), so the passing launches also sit
  at the 20 s limit.
- 34 failures are 20 s timeouts: totient, divisors, fibonacci, collatz,
  josephus, run_length, ascent, water, maxsum, equilibrium, pairs, balanced,
  alternating, window, palindromes, period, rotation, bigrams, border, common,
  lis, nonadjacent, coins, decode, jumps, edit, insertion, inversions, diameter,
  reach, partition, residue, inverse, pangram.
- One failure was an emitter bug, isbn (see "Departures"). It is fixed:
  `--only isbn` now gives 0 failing launches, 160 answers, 4.77 s.
- Given 600 s instead of 20, fibonacci and josephus do not finish slowly. They
  abort with `thread 'main' has overflowed its stack` (SIGABRT) after 33.7 s and
  46.8 s.
- `--extra` was not run. Its 180 s launches add nothing once the base run fails.

The answers themselves are right. `work/Pact/sample.py` ran every kernel on 6
to 8 fixtures each, chosen to keep loop depth under 1,000. All 96 matched the
specification except isbn, which was fixed as above.

## Why it cannot be done

1. **No tail calls, and a small recursion limit.** Pact has no loops and no
   reassignment (`x = v` is a parse error, and `var` cannot be reassigned), so
   a loop has to be recursion. The interpreter recurses in Rust for every Pact
   call, and the 8 MiB main stack overflows after 1,329 nested calls of a
   one-line function (`probe/Pact/stack.pact` at depth 1,330 aborts). The study
   needs depth 5,000 for fibonacci and 4,999 for josephus, and about 1,000 for
   residue and inverse. Pipelines (`map`, `filter`, `sum`, `each`) have no fold
   that carries state, so no loop-free idiom replaces the recursion.
2. **Every call clones the whole program.** `eval_fn_call` builds each call's
   scope as `Environment::with_parent(self.global.clone())`
   (`src/interpreter/interpreter.rs`, line 928), and `eval_block` clones its
   environment again for every `if` arm (line 2939). The global environment
   holds every function's AST body. It also holds every `let` the program has
   ever run, because `eval_statement` binds each `let` into `self.global` as
   well as the local scope. So a call costs time in proportion to the program.
   The same 1,000 calls take 0.05 s alone and 1.75, 3.13 and 5.14 s next to 75,
   150 and 300 unused filler functions (`probe/Pact/calls-*.pact`), about
   17 microseconds per function per call. The suite has 227 functions (96
   kernels, 128 loop helpers, `zeros`, `number` and `answer`), about 4 ms per call, and a
   batch of 160 inputs makes tens of thousands of calls.

The reproduction is `probe/Pact/blocked.sh`. It prints exit 134 for
`stack.pact` and then about 50 ms for `calls-small.pact` against several
seconds for `calls-large.pact`.

## Departures from the shared conventions (in the module)

- `INPUT = "env"`, and the program's final value stands in for printing (above).
- Integers are parsed by hand (`number`, recursion over `chars()` with
  `code() - 48`). Pact has no string-to-integer conversion.
- Strings become `a.chars()` (a list of one-character strings; the inputs are
  ASCII), with O(1) `length()`. A byte read is `s.get(i).code()`.
- Loops are recursive helpers `qKlN`, following `hot.py`. A helper returns one
  Int when a single value is live afterwards. Otherwise it returns a struct of
  the live values, with `early` set when a `return` inside the loop fired. An
  assignment is a new `let` of the same name, `if t: x = v` is
  `let x: Int = if t { v } else { x }`, and any other `if` carries the rest of
  the block in both arms.
- `and` and `or` evaluate both sides in Pact (`BinaryOp::And` and `Or` evaluate
  both operands first). An operand that indexes, divides or calls becomes
  `(if a { b } else { false })` or `(if a { true } else { b })`.
- The table: Pact has no repeat or fill, so `zeros()` doubles `list(0)` eight
  times with `list(z, z) | flatten` and pushes one more 0. This avoids 257
  costly calls per input. A write is
  `list(t | take first i, list(x), t | skip i + 1) | flatten`. The index is
  bound to a name first when it is not a name or constant.
- Layout follows the official examples (two spaces, `fn ... -> T {` on one
  line), not `pact fmt`, because the formatter breaks programs. It drops needed
  parentheses (`(vlo + vhi) / 2` becomes `vlo + vhi / 2`), turns the `"\n"`
  escape into a raw newline (an unterminated string), and re-indents nested
  `if` arms.
- Pact's lexer drops every newline inside braces, so a statement that starts
  with `(` or `-` continues the previous line. `let w: Int = v + 1` followed by
  `(10 - w) % 7` parses as a call of `1`. A kernel value that starts with `(`
  or `-` is therefore written `return value`, which means the same thing in
  tail position. This was the isbn failure.

## Toolchain bugs found

- No tail-call elimination, and the stack overflows at about 1,330 calls
  (`probe/Pact/stack.pact`).
- Each call deep-clones the global environment, function bodies included
  (`probe/Pact/calls-small.pact` vs `calls-large.pact`).
- `let` inside a function also binds into the global environment, so locals
  leak into every later call's scope (and into its clone cost).
- `pact fmt` drops parentheses (it changes meaning) and unescapes `"\n"`.
- Newlines inside braces are not statement separators, so `(`- or `-`-led
  statements silently continue the previous expression.

## For a reviewer

- Raising the stack limit (`ulimit -s`) in a launcher would fix only the first
  limit, and the brief does not allow launcher changes. The per-call cost
  stays.
- The passing launches show that the emitter and the env and final-value
  driver produce exact stdout with an empty stderr, so the port could be
  collected if a later Pact release adds tail calls and stops cloning the
  global scope per call.

# AICore port

## Toolchain

- AICore `aic` 0.1.0 (`aic --version`), built from https://github.com/keaz/aicore
  at commit `fe402f44bd1ea27e20db94e2dc8a81c09c3e4b49` with `cargo build --release`
  during triage. Emits LLVM IR and links with the host clang (23.1.7).
- TOOL `tools/AICore/aic`, sha256 `9ad4cf2b57a81286ef815191af98bc9aedd4c6899eb87df6d0485b08f949cdb6`.
- License MIT OR Apache-2.0.
- The binary finds `std/` through its compiled-in source path
  (`src/keaz_aicore/std`), so that checkout must stay where it is.

## Module

`evaluation/matched/catalogue/aicore.py` (NAME AICore, KEY aicore, ARTIFACT suite, RUN_ENV empty).

- Build: `aic build suite.aic --release -o suite` in the build folder, about 4 s.
  `--release` is the documented release route (docs/llvm-backend.md,
  docs/cli-contract.md: "defaults optimization level to O2"). No other flags.
  Offline (no dependencies). Clang must be on PATH at build time.
- Launch: `<build>/aicore/suite k inputs...`, a native executable.
- One file, `suite.aic`: `module suite;`, imports, a `zeros(count)` helper, the
  96 kernels `q0`..`q95`, a `run(k, a)` dispatcher (`match k { 0 => q0(...), ... }`)
  and `main`.

## Check results

- `check aicore`: 0 failing launches, 15360 answers checked, slowest launch 0.29 s to 0.63 s
  over several runs (partition; it varies with host load from other builds).
- `check aicore --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.29 s to 0.44 s (partition).
- Peak RSS per fixture launch: partition 960 MB, edit 460 MB, insertion 86 MB,
  everything else under 41 MB (see "Table cost" below).

## How the tree maps, and departures from the shared conventions

- `while`, `if` / `else if` / `else` and early `return` map one to one. Names
  keep the `v` prefix; the first assignment in tree order is `let`, or `let mut`
  when the name is stored more than once (the ports.py rule). Augmented
  assignments are written out as `x = x op y`, like the shared emitters
  (AICore also has `+=`). The final `return` stays a `return` statement.
- Integers: `Int` is 64-bit signed; `+ - *` and unary `-` trap on overflow
  (the default, not switched off); `/` and `%` truncate like C.
- Short-circuit (the main departure). AICore's `&&` and `||` evaluate both
  operands: codegen (src/codegen/generator_core.rs, `BinOp::And | BinOp::Or`)
  emits `and i1` / `or i1` after generating both sides, and const_eval does the
  same. The docs never promise short-circuit. With plain `&&` everywhere, coins
  and insertion panic (`i >= 4 && vtable[i - 4] ...` reads index -3). The port
  applies one mechanical, syntactic rule to every operator site:
  - a chain `a && b && c` is folded left to right, as AICore groups it, and
    each operator is judged by its own right operand;
  - if that right operand contains an index (`vs[i]`, `vtable[i]`), a `/`, a
    `%` or a call (`bytes.byte_len`), anything that could panic when the left
    side would have short-circuited, the operator becomes an if expression:
    `a && b` is `if a { b } else { false }`, `a || b` is
    `if a { true } else { b }`;
  - otherwise the plain `&&` / `||` stays (its right operand is only names,
    constants, `+ - *` and comparisons). Overflow of `+ - *` in such an
    operand could in principle trap; no fixture reaches it.
  Counts over the 96 programs: 16 sites keep the plain operator (8 `&&`, 8
  `||`), 27 sites use the if-expression form, in 21 programs.
- Bytes: kernels take `vs: Bytes` (the driver passes `bytes.from_string(a)`,
  an O(1) wrapper). `s[i]` is `vs[i] as Int`: indexing Bytes is documented
  (docs/reference/expressions.md) to give the UInt8 and panic out of range;
  `as Int` is the documented lossless widening. `len(s)` is inlined as
  `bytes.byte_len(vs)` at each use: it returns the stored length
  (`aic_rt_strlen` returns `len`), O(1), so no `vlength`.
- Grammar rule L2: `x as Int < y` parses `<` as type arguments (E1323), so the
  left operand of `<` is parenthesised when it ends in `as Int`
  (`(vs[vi] as Int) < 53`, 8 places). Other comparisons need no parentheses.
- Table: `let mut vtable = zeros(257);` where `zeros` builds a `Vec[Int]` with
  `vec.new_vec_with_capacity` and 257 `vec.push` calls (std.vec has no filled
  constructor and there are no fixed arrays). Reads `vtable[i]` and writes
  `vtable[i] = x` (place assignment, docs/reference/statements.md) are both
  bounds-checked.
- Numeric inputs: `string.parse_int(a).unwrap_or(0)`. AICore has no `unwrap`;
  `unwrap_or` is the std way out of a Result. argv: `env.arg_count()`,
  `env.arg_at(i).unwrap_or("")`. Output: `println_int`.
- Layout: the emitter's output is exactly `aic fmt` output (4-space indent,
  `;` after an `if`/`while` statement unless it is the block's tail, minimal
  parentheses, if expressions spread over lines, `if if` and `while if` heads).
  Rechecked after the `&&` / `||` rule change.
  Because of the formatter bug below, the check was done on a copy where each
  byte read is spelled `byte(vs, i)`: `aic fmt` leaves that copy byte for byte
  unchanged. The real file differs only in the byte-read text and the eight
  L2 parentheses.

## Table cost (for reviewers)

AICore Vecs are values. Every element write (`v[i] = x` or `vec.set`) copies
the whole buffer through `aic_rt_vec_set` (docs/reference/memory.md: "set ...
copy the vector: O(n)"), and heap memory is never freed in this release
(memory.md, "What is freed today"). So each table write allocates and leaks a
new 2 KiB buffer. That is the language's documented cost model, not something
the port adds, but it makes the table kernels slow and memory-hungry: partition
peaks at about 960 MB RSS per launch. Collection hosts need that much free
memory per concurrent launch. There is no documented mutable integer array
with O(1) writes (Map and ByteBuffer are not arrays; the docs' advice to build
vectors with `push` instead would change the algorithm).

## Compiler bugs found

Reproductions in `probe/AICore/`:

1. `eager_logic.aic`: `if i >= 1 && v[i - 1] > 0` with `i = 0` panics with
   `index_out_of_bounds` at O0 and O2 (`aic run eager_logic.aic`). A call with
   side effects on the right of `&&` also runs. Whether this is a bug or the
   intended semantics is not documented; it is surprising in a Rust-inspired
   language and it is why the port uses if expressions.
2. `fmt_cast_less.aic`: `aic check` accepts `if (vs[0] as Int) < 53 { ... }`,
   but `aic fmt` drops the parentheses that rule L2 requires, its self-check
   then fails ("formatted output does not parse") and it leaves the file
   unchanged. So `aic fmt` cannot format suite.aic itself.

## Anything else to double-check

- The `and`/`or` rule above (source is 38217 characters). It is syntactic
  and applied to every operator site; the fault test is `faults()` in the
  module.
- `run` returns -1 for an unknown selector (never exercised).
- `aic build` writes a `build.json` manifest next to the program; it is not
  part of the source.

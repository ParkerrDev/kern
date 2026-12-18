# Aver port

## Toolchain

- Aver 0.40.0-dev (workspace version), built from source at commit
  `3f4a835ab015b93a7d9b7c7612ab9dffc003c473` of https://github.com/jasisz/aver
  (`cargo build --release --bin aver`, default features, during triage).
- License: MIT.
- Tool: `tools/Aver/aver`, sha256
  `445d9bc220fc8fc4becd80ec33e8b732158464b42e1069d1c2dad4e8de0757f1`.
- Runtime crate: `tools/Aver/aver-rt/`, a plain copy of `aver-rt/` from the same
  commit (version `0.4.24-dev`, no `target/`). It is not covered by DIGEST.
- Host: cargo/rustc 1.99.0. The crates aver-rt depends on (ahash, num-bigint,
  num-integer, num-traits, sha2, signal-hook, polling, socket2 and their
  dependencies) come from the local `~/.cargo` registry cache.
- Module: `evaluation/matched/catalogue/aver.py` (NAME `Aver`, KEY `aver`).

## Execution route and why

Aver has a bytecode VM (`aver run`), a Rust code generator (`aver compile`),
wasm-gc/WASI targets (not in the default build) and Lean export. The README
says: "the bytecode VM runs the code during development, and deployment goes
through Rust code generation or WASM compilation", and docs/rust.md calls Rust
"Aver's deployment backend", with `cargo build --release` as the deploy step
("whole-program LTO and one codegen unit"). So the port uses the Rust backend
in release mode. The LTO and codegen-unit settings are in the Cargo.toml that
`aver compile` generates; nothing was added or changed.

The generated crate pins `aver-rt = "=0.4.24-dev"`, which is not on crates.io.
docs/rust.md documents `AVER_RUNTIME_PATH` for that case (the generated project
then takes a path dependency), so the build sets it to `tools/Aver/aver-rt`.

## Build and launch

```
AVER_RUNTIME_PATH=<tools>/aver-rt <tools>/aver compile suite.av -o rust
cd rust && cargo build --release --offline
cp rust/target/release/suite suite && rm -rf rust/target
launch: <build>/suite <k> <inputs...>
```

ARTIFACT is `suite`, RUN_ENV is empty. `--offline` only stops cargo from
reaching the network (builds must work offline); it does not change the binary.
The build takes 12 to 20 s with `CARGO_BUILD_JOBS=4` in the caller's
environment.

## Check results

- `check aver`: 0 failing launches, 15360 answers checked, slowest launch
  0.01 s (edit; another run gave zeros at 0.01 s).
- `check aver --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 0.01 s (common; another run gave partition at 0.01 s).
- `aver format --check suite.av` passes: the emitter's output is already
  formatted (the formatter is a light normalising pass, docs/formatting.md).

## How the trees map

Aver has no loops, no `if`/`else`, no mutation and no `return`, and a match arm
body must fit on the arm's own line. The emitter lowers each tree in
continuation-passing style, in the spirit of `functional.py`:

- **Loops.** A `while` becomes a tail-recursive function `qNlK` over the names
  the loop and the code after it read. Its body is
  `match test` / `true -> <body>` / `false -> <rest of the enclosing block>`,
  so the code after the loop runs in the exit arm. The body ends by calling
  the loop function again. Aver turns self and mutual tail calls into loops
  (a trampoline, docs/language.md "Tail-call optimization"); the generated Rust
  shows one `loop` per group of mutually tail-calling functions.
- **Every function returns the kernel's answer**, so a `return` (also an early
  exit from inside nested loops) is just the value in tail position. No
  tuples or flags are needed.
- **Branches.** `if` becomes `match test` with `true ->` and `false ->` arms. An
  arm whose code is one expression stays inline (also a nested `match`, which is
  how `else if` chains come out); an arm that needs bindings moves into a helper
  function `qNbK` (or `qNeK` for the code after a loop). When both branches of an
  `if` fall through and the code after it needs bindings, that code becomes a
  join function `qNjK` called from both arms (no code is duplicated; a rest that
  is a single expression is written into both arms instead).
- **Guarded assignment.** `if test: x = value` with no `else` becomes a binding
  to a match: `vx1 = match test` / `true -> value` / `false -> vx`.
- **Assignments** become immutable bindings. Aver forbids rebinding a name in a
  function, so a tree variable's first binding in a function is `v<name>` and
  later ones are `v<name>1`, `v<name>2`, ... (the emitter refuses trees whose
  names contain digits, so these cannot collide). Helper parameters are the plain
  `v<name>`.
- **Table.** `table = [0] * 257` is `Vector.new(257, 0)` (a literal size gives a
  `Vector<Int>` directly). A read is `Option.withDefault(Vector.get(vtable, i), 0)`
  and a write is `Option.withDefault(Vector.set(vtable, i, v), vtable)`, the
  documented API (both return `Option`). The generated Rust updates the vector in
  place (`set_unchecked` on a moved value), and `aver compile --perf-notes` reports
  no vector copies anywhere in the suite.
- **Strings.** A kernel that indexes `s` binds `bytes = String.toUtf8(vs)` once at
  its top and reads `Option.withDefault(Bytes.get(bytes, i), 0)`; helpers take it
  as `vs: Bytes`. `len(s)` is `Bytes.len(...)` there and `String.byteLength(vs)` in
  kernels that never index `s`. Both are O(1) in the Rust backend (a packed `u8`
  buffer's `len()`, a `str`'s `len()`), so they are inlined at each use (rule 5).
- **Arithmetic.** `//` and `%` are `Int.div` and `Int.mod`. With a nonzero literal
  divisor they are plain `Int`; otherwise they return `Result` and are opened with
  `Result.withDefault(..., 0)`, the form the backend fuses.
- **Short circuit.** `Bool.and`/`Bool.or` are functions and evaluate both
  operands. Applied mechanically: an operand with no indexing, division,
  remainder or call stays in `Bool.and`/`Bool.or`; any other right operand is
  written as `match left` / `true -> right` / `false -> false` (or the `or`
  mirror), bound to `c` before the `match` that tests it. Nested cases (decode)
  become nested matches.
- **Driver.** `main` reads `Args.get()` (argv after the program name), parses k
  and numeric inputs with `Int.fromString` (opened with `Result.withDefault`),
  dispatches with a `match k` on literal patterns and prints each answer with
  `Console.print("{answer}")`, which is `println!` (one write per line). Printing
  and recursing need two statements, so the list walk is `run` plus `emit`.
- **Integers** are Aver's only `Int`: arbitrary precision with an i64 fast path.
  No checks were switched off (there are none to switch off).

## Departures from the shared conventions

1. Helper, loop and join functions (`qNbK`, `qNlK`, `qNeK`, `qNjK`) beside each
   kernel `qN`: the language has no other way to loop or to put several
   statements in a branch. 447 functions in all for the 96 kernels.
2. Each kernel that indexes the string copies it once into `Bytes`
   (`String.toUtf8`), O(n) work that C does not do. A `String` has no byte index
   in Aver (`String.charAt` takes code-point indices and returns a String), so
   this is the documented route.
3. Out-of-range reads give 0 and a zero divisor gives 0 (the `withDefault`
   fallbacks) where C would be undefined. No fixture reaches them.
4. `Int.div`/`Int.mod` are Euclidean, C truncates. They agree on every fixture
   (all pass, including `--extra`).
5. No `? "description"` lines and no `verify` blocks. They are documentation and
   tests, which the shared kernels do not carry. Consequently `aver check
   suite.av` reports 444 `missing-verify` errors and 446 `missing-description`
   warnings, plus 28 `cse-*` warnings for subexpressions the trees themselves
   repeat and one `perf-nested-match` warning. `aver compile` does not run
   that lint and accepts the file; `aver format --check` passes.

## Compiler bugs found

None.

## For a reviewer

- `tools/Aver/aver-rt` is a source copy taken from `src/jasisz_aver/aver-rt` at the
  pinned commit; DIGEST covers only the `aver` binary. The build needs cargo on
  PATH and the aver-rt dependencies in the local cargo registry cache
  (`--offline`).
- The emitter imports `live` and `writes` from `evaluation/matched/functional.py`
  to compute helper parameters.
- The kernels are tiny at study sizes (slowest launch 0.01 s); startup dominates.
  The generated code boxes some loop counters as general `Int` (the
  `--perf-notes` output lists them); that is the backend's own choice for an
  arbitrary-precision `Int`, not something the port can or should change.

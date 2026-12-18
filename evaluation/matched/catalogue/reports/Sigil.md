# Sigil port

## Toolchain

- Source: https://github.com/goodnasubi/sigil, commit `f0157b4a4f424a362ce2e234d7d695539cd9c8fe` (Cargo version 0.0.0, no releases), MIT.
- Binary: `tools/Sigil/sigil` (built with `cargo build --release` during triage), sha256 `0c3dfac7b345a60508ac9ba09bbc206c70c4440077564b3d48ce978ae3998b4a`.
- Module: `evaluation/matched/catalogue/sigil.py` (NAME `Sigil`, KEY `sigil`, VERSION `0.0.0 (f0157b4)`).

## Build and launch

- Build (in the build folder): `sigil build --raw-argv suite.sigil main -o suite`. This is the native route (Cranelift, `opt_level = speed` hard-coded in `src/codegen.rs`; there is no other optimisation switch). The interpreter (`sigil <file>`) and `sigil run` are the script and development routes; native `sigil build` is the documented route for executables. Build takes under 1 s and needs `cc`.
- `--raw-argv` is the documented way to give `main` (no parameters) the raw argument list through `env.args()`.
- Launch: `suite <k> <inputs...>`, RUN_ENV empty.

## Check results

- `check sigil`: 0 failing launches, 15360 answers checked, slowest launch 0.08 s (partition).
- `check sigil --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.11 s (partition).
- `sigil fmt --check suite.sigil` reports `ok`: the emitter's output is exactly the formatter's canonical form.

## Departures from the shared conventions

- Mandatory clauses: every function has `intent "<task name>"`, `requires none`, `ensures none`, `effects none` (the language requires all four; no contracts are declared, so no run-time contract checks are added).
- Scratch table: Sigil has no array type, no index expression and no `*r = v`. The table is a `List<Int>` filled by a loop pushing 257 zeros (temporaries `w`). A read `table[i]` is the expression `match vtable.get(i) { Some(x) => x, None => 0 }` (laid out over four lines by `sigil fmt`). `List.get` returns `Option<&Int>`, and `unwrap_or` is rejected on it by the checker (a reference-returning call may have only one borrowed argument), so the match is the idiom. A write `table[i] = v` is `match vtable.get_mut(i) { Some(r) => { r = v; } None => {} }`, the write-through assignment that the compiler's own tests use (`tests/list_35c.rs`, `tests/copyable_ref_lowering_870.rs`). The out-of-range arms are never taken by the trees.
- String bytes: String has no byte read. The kernel binds `let bytes = vs.as_bytes();` once (an O(n) copy, only in kernels that index `s`) and reads `bytes.get(i).unwrap_or(0)`, as in `examples/06-service`. `String.byte_len()` is O(1) (`core_string.sigil`), so `len(s)` is inlined as `vs.byte_len()`.
- String kernels take `vs: &String` (Sigil borrows are explicit, `&a` at the call site) to avoid a copy.
- Augmented assignments are spelled `x = x op y` (Sigil has no compound assignment). Mutable bindings are `let mut` when the tree stores the name more than once.
- `&&` and `||` are short-circuit in Sigil (`src/lower/expr.rs` branches), so they are kept as is. Sigil rejects mixing `&&` and `||` without parentheses and chained comparisons, so a nested boolean operand is always parenthesized.
- `/` and `%` truncate as in C (checked: `-7 / 2 = -3`, `-7 % 2 = -1`). `Int` is 64-bit and traps on overflow (exit 70), the language default.
- Driver: `run(k, a)` is one `match k { 0 => ..., _ => 0 }`; numeric inputs use `a.parse_int().unwrap_or(0)`. Each answer is printed with `console.log(&...)`. Native executables print main's return value after the program's output, so `main` ends with `process.exit(0)` (effect `process`), as in the triage probe.

## Compiler bugs found

None that affect results. One observation: the checker accepts reading `vtable.get(...)` inside the arm that holds the `&mut` from `vtable.get_mut(...)` (Rust would reject this). Five kernels do so (`insertion`, `select_k`, `max_degree`, `mode`, `collisions`), all with correct answers.

## For a reviewer

- The table read as a four-line `match` expression is verbose and raises the token count; it is the formatter's canonical form of the only accepted read.
- `as_bytes()` copies the input once per call; there is no non-copying byte access in the standard library.
- The version on the board is the commit, since the crate is 0.0.0 and the project has no releases.

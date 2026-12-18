# Astra port

Module: `evaluation/matched/catalogue/astra.py` (slug `astra`, KEY `astra`).

## Toolchain

- Astra 1.0.0, https://github.com/jaimeam/astra at 4be46c109898f46a6da43c449a2f96f9a7f7cf58
- License MIT OR Apache-2.0 (declared in Cargo.toml; no LICENSE file in the repo)
- Tool `tools/Astra/astra`, sha256 a7e8e741ee3e13d94c131fb9b32a53b22b80aa03ea45161de66549db3fe1a044
  (cargo release build with LTO, from the triage)
- Execution: tree-walking interpreter. `astra run` is the only route (`astra package`
  only copies sources and a manifest; there is no compiler or bytecode).

## Build and launch

- Build: `astra check suite.astra` in the build folder (type check; `astra run` refuses
  unchecked programs anyway). It leaves a `.astra-cache/` folder there.
- Launch: `<tools>/Astra/astra run suite.astra <k> <inputs...>`; no RUN_ENV.

## Check results

- `check astra`: 0 failing launches, 15360 answers checked, slowest launch 0.52 s (edit).
- `check astra --extra`: 0 failing launches, 18580 answers checked, slowest launch 1.43 s
  (edit, the extra-input batch).

## Departures from the shared conventions

1. Character codes. Astra Text has no byte or character-code accessor (only `.chars()`,
   `index_of`, `substring`; string escapes are just `\n \r \t \\ \" \0 \$`). The study's
   string inputs use code 9 (tab) and codes 32..122 (checked over `cases.cases` and the
   audit inputs from `correctness.examples`), so the triage's printable-only table
   (32..126) would have read tab wrong. The driver now builds a 128-character table of
   all ASCII codes 0..127 by `json_parse` of a JSON string written with `\u00XX`
   escapes (documented builtin), and maps each input character to its position with
   `index_of` (byte offset = code for an ASCII table). Verified: codes 1..127 round-trip
   exactly (0 cannot travel through argv). A non-ASCII character makes `unwrap` fail
   (runtime error, nonzero exit) instead of producing a wrong code.
2. String kernels take `List[Int]` (`vs: List[Int]`), built once per input by the
   driver, like Raptor's `unpack("C*")`. Text indexing `s[i]` exists but collects the
   whole string into chars on every access (O(n)), and yields a 1-character Text, not a
   code. `vs.len()` is O(1) and stays inline.
3. Scratch table: lists are immutable values, so `[0] * 257` is
   `range(0, 257).map(fn(_i) { 0 })` (no fill/repeat for lists) and `table[i] = x` is the
   functional update `vtable = vtable.set(i, x)`, which the interpreter performs in
   place (documented fast path for `x = x.set(...)`).
4. Layout is exactly `astra fmt` output (verified: fmt leaves the generated file
   unchanged). That means the opening brace of every fn on its own line, `x += y`
   written out as `x = x + y` (the formatter desugars compound assignment), and lambda
   bodies on their own lines.
5. The final `return e` is the block's trailing value `e` (Astra idiom, as in the
   MoonBit port), except when `e` starts with unary minus: after a `while { ... }`
   a line `-1` parses as `(while ...) - 1` (type error), so those four kernels keep
   `return -1`.
6. Declarations: `let` at first assignment in the innermost block holding all uses;
   `let mut` if the variable (or table) is assigned again in that block.
7. Dispatch: `run(k, a, table)` is one `match k` with an arm per task; numeric inputs
   use `to_int(a).unwrap()` (the language's parser). No `_` arm: an unknown k is a
   runtime "no pattern matched" error. Output via `println(Int)`.

## Semantics notes

- Int is i64 with plain Rust `+ - *` in a release build: wraps on overflow.
- `/` and `%` truncate toward zero (C semantics).
- `and`/`or` short-circuit (interpreter checks the left value first), so no rewrite.

## Compiler bugs found

None blocking. Gotcha worth noting: a statement starting with `-` after a block-ending
`}` continues the previous expression as subtraction (see 5).

## For a reviewer

- The ASCII table via `json_parse` is the one non-obvious piece; it is in the driver
  (`ascii`, `codes`), not in the kernels.
- `astra check` creates `.astra-cache/` in the build folder; harmless.

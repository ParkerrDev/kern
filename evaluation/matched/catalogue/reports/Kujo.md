# Kujo port

## Toolchain

- Kujo 1.10.0, prebuilt static release `kujo-v1.10.0-linux-x64.tar.gz` from
  https://github.com/kujolang/kujo (sha256 checked against the release file).
- Revision: tag v1.10.0, commit `5d1eeca402f0dfbd1450452f796417fad0c5aa00`
  (resolved with `gh api repos/kujolang/kujo/commits/v1.10.0`; the triage clone
  is a newer shallow `main`, 85081bf).
- License MIT. TOOL `kujo`, sha256
  `9b5e06325724f0cb1a0c1b7ce6903c42def58712f3ce1926d34aa005ef2cc519`.
- Module: `evaluation/matched/catalogue/kujo.py` (slug `kujo`, KEY `kujo`).

## Build and launch

- Source: one file, `suite.kujo` (also the ARTIFACT).
- Build (in the build folder): `kujo check suite.kujo` (lex, parse, compile to
  bytecode without running) and `kujo format --check suite.kujo` (the emitted
  file must already be in formatter layout). Takes about 0.1 s.
- Launch: `<tools>/Kujo/kujo run suite.kujo <k> <inputs...>`. RUN_ENV is empty.
- Route: the default bytecode VM. `kujo run` documents the VM as the default;
  `--interpreter` (tree walker) and `--jit` (marked "experimental") are opt-in
  flags, so neither is used. Default trusted mode, no capability flags needed.
- Arguments after the script path go to `args()` verbatim, including ones that
  start with `-` (checked with `--help`, `-x`, `--`); since argv[1] is always a
  digit, no `--` separator is needed.

## Check results

- `check kujo`: 0 failing launches, 15360 answers checked, slowest launch
  0.32 s (partition) on the final run (0.80 s, edit, on an earlier identical run).
- `check kujo --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 0.32 s (edit).
- A launch with no inputs takes about 8 ms. Nothing near the 20 s limit.

## How the tree maps to Kujo

- Imperative: `while`, `if` / `else if` / `else`, early `return` map one to one.
  `and`/`or` become `&&`/`||` (short-circuit), `//` becomes `/` and `%` stays
  `%`; both truncate like C (checked: `-7 / 2 = -3`, `-7 % 2 = -1`, and the VM
  uses Rust `checked_div`/`checked_rem`). Augmented assignments map to
  `+= -= *= /=`.
- Integers are Kujo's only integer type, signed 64-bit with checked arithmetic
  (overflow traps). Nothing was switched off.
- Declarations: each variable is declared at its first assignment in the
  innermost block that holds all its uses (`let` if it is assigned once in the
  text, `mut` otherwise); later assignments use `=`. The emitter raises if a
  variable would be read before its declaration (none is). Parameters `vn`/`vs`
  are reassigned directly, which Kujo allows.
- Parentheses: minimal, by Kujo's precedence table (same order as Python for
  the operators used).

## Departures from the shared conventions

1. Scratch table: Kujo has no `[0] * n` or fill builtin, so `table = [0] * 257`
   becomes `mut vtable := zeros(257)`, where `zeros` is one shared helper
   outside the kernels that builds the array with `table = push(table, 0)` in a
   while loop. This is the documented idiom ("reassign the result when building
   arrays iteratively") and the same `vector(n, value)` helper Kujo's own
   langarena benchmarks use. Element writes `vtable[i] = x` are in place on a
   `mut` binding.
2. String bytes: Kujo's `s[i]` indexes Unicode scalar values, not bytes, so the
   driver converts each string input with `utf8_encode(a)` (a bytes value) and
   passes that as `vs`, the way other ports' drivers pass `as_bytes()`. `vs[i]`
   then yields an int 0..255 and `len(vs)` is O(1) (`Vec::len`), so `len(vs)` is
   inlined at each use (no `vlength`). Numeric inputs use `parse_int`.
3. Layout: rule 3 says to follow the formatter, and `kujo format` is a
   regex spacing pass with deliberate rules that differ from the project's own
   hand-written examples: `&&` and `||` lose their spaces (`a != 5||b != 58`)
   and unary minus is spaced as an operator (`return - 1`). The emitter
   reproduces it exactly (a small `tidy` mirror of `normalize_spacing`), and
   the build fails if `kujo format --check` disagrees. Note that 89 of the first
   200 example files in the Kujo repo are not formatter-clean, so the
   formatter's style and the examples' style disagree; I followed the formatter
   as the rule says. A reviewer may prefer the examples' spaced `&&`; it would
   change token counts slightly.
4. Dispatch: the driver picks the kernel once with
   `let kernel := [q0, ..., q95][k]` (functions are values) and checks
   `contains([numeric selectors], k)` once, then loops over the inputs calling
   `kernel(...)`. An `else if` chain of 96 arms would sit near the parser's
   128-level statement nesting cap. `print` adds the newline.

## Compiler bugs found

None affecting the study. (The formatter's `:=  - x` style double space before a
unary minus after another operator is odd but idempotent; the kernels only hit
`return - 1` and `return - vv`.)

## For a reviewer

- `docs/LANGUAGE_SPEC.md` §5.1 to §5.8 (bindings, scope, checked i64) and
  `src/formatter.rs` `normalize_spacing` are the sources for the choices above.
- `zeros` builds each table with 257 `push` calls per kernel call; that cost is
  inside the timed work, as `[0] * 257` is for other languages.
- The probe's `x := v` form creates a mutable binding (spec §5.1); the port uses
  explicit `let`/`mut` like Kujo's benchmarks.

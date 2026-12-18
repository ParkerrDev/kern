# Truss port

## Toolchain

- Truss 1.0.0, https://github.com/finiteloop/truss at `281b9611f459b8e43b5934046649de40edeff162`, Apache-2.0.
- Installed by triage under `tools/Truss/toolchain` (Rust bootstrap, then the self-hosted compiler).
- `TOOL` is `toolchain/share/truss/truss-compiler`, the self-hosted compiler binary
  (sha256 `453dd7c8a12d4eb559f206cdcfdf71e926ec8cc02fddb101ecad7bb4453776fc`).
  `bin/truss` is only a shell launcher that adds `--target` and runs
  `truss-bootstrap prepare-build` before calling that binary, so the digest
  pins the real compiler. The build runs through the launcher, the documented route.
- Module: `evaluation/matched/catalogue/truss.py` (NAME `Truss`, KEY `truss`).

## Build and launch

Files: `package.truss` (requires `Process` bound to `truss/system/process/system`
and `Numbers` bound to `truss/encoding/numbers/inline`, both bundled 1.0.0) and
`suite.truss` (96 kernels, `number`, `print`, `answer`, `main`).

```
truss lock --offline .
truss build --offline --locked . -o suite
```

Launch: `<build>/suite k input...`. Truss has no release or optimisation flag:
an ordinary `truss build` is the production native route (the toolchain
reference says to use ordinary builds for native performance measurements; the
only other mode is `--debug-traps`). Output is a static ELF. The build takes
about 0.2 s.

## Check results

- `check truss`: 0 failing launches, 15360 answers checked, slowest launch 0.01 s.
- `check truss --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.01 s.
- `truss format --check suite.truss package.truss` leaves both files unchanged.

## How the trees map, and departures from the shared conventions

- Integers: every tree value is `Int64`, Truss's 64-bit signed type. Ordinary
  arithmetic traps on overflow (kept; no checks switched off). `//` is `/` and
  `%` is `modulo`. Truss's signed division keeps a nonnegative residue
  (Euclidean-like, not C's truncation); the fixtures never hit a negative
  operand, and both checks pass.
- Strings: the argument's bytes are lent as an exact `&Slice<UInt8>`
  (`&buffer[0..size - 1]`). `len(s)` is the slice's `len` field (O(1)), so it is
  inlined as `Int64(vs.len)` at each use; no `vlength`.
- Indexing: slice and array indices must be `UnsignedWord` and bytes are
  `UInt8`, so `s[i]` is `Int64(vs[UnsignedWord(vi)])` and `table[i]` is
  `vtable[UnsignedWord(vi)]`. Both conversions are checked (trap out of range).
  A literal index is written bare (`vtable[0]`), as literals take the context type.
- Table: `let mutable vtable: [Int64; 257] = [0; 257]`.
- Declarations: `let` at the first assignment, `let mutable` when the name is
  stored more than once (same rule as the Hale port). A literal has no default
  type, so a declaration whose value is constants only gets `: Int64`.
- No compound assignment in Truss: `x += y` becomes `x = x + y`.
- `and`/`or` are native short-circuit operators; no rewriting needed.
  Parentheses follow Truss's precedence table (comparisons bind tighter than
  `==`/`!=`, as in C).
- The tree's final `return e` is written as the body's tail value `e`, the
  idiom of the docs and library (3341 tail values vs 0 trailing returns in the
  bundled sources). Earlier returns stay `return`.
- Layout: `truss format` has no style options and keeps statement line breaks,
  so it accepts several layouts. The emitter follows the library's dominant
  style: a `while` or an `if` without `else` around one simple statement sits
  on one line (`if vd < 0 { vv = 0 }`); everything else is multi-line. The
  formatter turns a tail `-1` into `- 1`, so the emitter writes that.
- Driver: `argv` via the bundled `Process` contract (`argument_count`,
  `copy_argument` into a 131,072-byte buffer, which is Linux's MAX_ARG_STRLEN,
  so no argument can be truncated). Numbers are parsed with the bundled
  `Numbers.parse_decimal` (UInt64, then `Int64(..)`) and printed with
  `Numbers.format_decimal` plus a `-` for negatives, byte by byte with the core
  `write_byte` (Truss's only stdout primitive). Dispatch is an `if`/`else if`
  chain on k inside `answer`, because `match` takes only enum variants.
- The dispatch lives in its own function `answer(k, &buffer[0..size - 1])`
  because binding the slice in `main` (`let input = &buffer[0..n]`) and then
  calling an effectful function is rejected with "undeclared effect or
  conflicting borrow" (borrow rule, not counted as a bug).

## Compiler bugs

None found. Quirk only: `truss format` respaces a tail `-1` (after a block) as
`- 1`; it still parses and evaluates as negation.

## For a reviewer

- `TOOL`/`DIGEST` pin `share/truss/truss-compiler`, not the `bin/truss` launcher script.
- The one-line rule for single-statement blocks is a style choice taken from
  the library counts (about 18k one-line `if .. { return .. }` vs 1.5k
  multi-line); the formatter accepts both.
- `number` maps parse failures to 0 (inputs are always valid digits), as Hale's `or 0`.

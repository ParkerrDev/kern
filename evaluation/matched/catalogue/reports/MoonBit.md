# MoonBit port

Module: `evaluation/matched/catalogue/moonbit.py` (slug `moonbit`, KEY `moonbit`).

## Toolchain

- Prebuilt official Linux x86-64 release in `tools/MoonBit/moon` (MOON_HOME), from
  `https://cli.moonbitlang.com/binaries/latest/moonbit-linux-x86_64.tar.gz`
  (sha256 `bfc70b6806cc3f4bee8a15ef5ead4b74f152982801168cee663de4cc77d2d4ca`), core
  library bundled from `core-latest.tar.gz`.
- moon 0.1.20261207 (454d7df, 2026-12-07), moonc v1.0.0-rc2+ca74ebe6d (2026-12-04),
  core 1.0.0-rc2+ca74ebe6d. No full commit sha is published for the prebuilt
  binaries, so REVISION gives the short build ids and the archive digest.
- TOOL `moon/bin/moon`, DIGEST `82b2248c851c1ed56862c022da0c73a6addd11b1c5738552574ad759baf12164`.
- LICENSE `NOASSERTION`: the core library is Apache-2.0, but the prebuilt moon and
  moonc ship without a license file (CREDITS.md covers only binaryen, tcc, simdutf).

## Build and launch

- Files: `moon.mod` (`name = "metal/suite"`), `moon.pkg` (imports core `env` and
  `string`, `pkgtype(kind: "executable")`) and `main.mbt`, all in the build folder
  root (a root package, because the checker writes flat files only).
- Build: `MOON_HOME=tools/MoonBit/moon PATH=$MOON_HOME/bin:/usr/bin:/bin moon build --target native --release`,
  then `_build/native/release/build/suite.exe` is copied to `suite`. About 1.5 s,
  no warnings, offline. moon calls the host `/usr/bin/cc` with
  `-fwrapv -fno-strict-aliasing -ffp-contract=off -O2` and mimalloc (its own defaults;
  no flags added).
- Launch: `["suite"]`, RUN_ENV empty.
- Route: MoonBit's default target is wasm-gc, which needs the moonrun host; the
  native backend is the documented route to a standalone executable, and
  `--release` is the documented release mode.

## Check results

- `check moonbit`: 0 failing launches, 15360 answers checked, slowest launch 0.00 s (under 5 ms).
- `check moonbit --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.00 s.

## Departures from the shared conventions

- Integers: `Int64` throughout (MoonBit's default `Int` is 32-bit). Its default
  overflow behaviour is two's-complement wrap. `/` truncates and `%` takes the
  dividend's sign, as in C.
- Indexing: arrays and strings are indexed by `Int`, so every non-constant index is
  converted with `.to_int()` (`vs[vi.to_int()]`, `vtable[(vj + 1).to_int()]`);
  constant indices stay literal. Out-of-range indexing aborts (bounds checks are on in release).
- Input bytes: `vs[i]` is a UTF-16 code unit, read with `.to_int64()`; it equals the
  byte for the ASCII inputs. Length is O(1), so `vs.length().to_int64()` is inlined at
  each use (rule 4), never bound as `vlength`.
- Literals: an initializer built only from constants gets the `L` suffix
  (`let mut va = 1L`), because a bare literal would infer 32-bit `Int`; elsewhere the
  expected type makes literals Int64. The table is `let vtable = FixedArray::make(257, 0L)`.
- Layout follows `moon fmt` exactly: the emitter carries a small Wadler-style printer
  that reproduces moon fmt's parenthesization (minimal, plus brackets around `&&`
  inside `||`), line breaking at width 80 (the trailing ` {` of a condition may run
  past it), alignment of broken `while` conditions, and `///|` before every item.
  Verified by running `moon fmt` on the generated `main.mbt`: byte-identical.
- Syntax that the language has natively and moon fmt keeps: augmented assignment as
  `+=` etc., `elif` as `else if`, unary minus as `-x`, `let`/`let mut` chosen by
  whether the tree reassigns the name (the same rule as the Rust port), and the tree's
  final top-level `return e` written as the block's value `e` (the MoonBit idiom; every
  tree ends in a top-level return). Inner returns stay `return`.
- Names: the string parameter is `vs` (shared `v` prefix), numeric `vn`.
- Driver: `fn main raise`, `@env.args()`, k parsed with `@string.parse_int`, numeric
  inputs with `@string.parse_int64` (core library parsing; a bad input raises and
  aborts). One `match k` per input inside `println(...)`; an unknown k prints -1.

## Compiler bugs

None found.

## For a reviewer

- `moon fmt` identity: write `files()` into an empty folder, copy `main.mbt`, run
  `moon fmt`, diff (should be empty).
- The native build depends on the host C compiler `/usr/bin/cc` (gcc here); C
  optimisation is moon's default `-O2`.
- LICENSE is `NOASSERTION` by choice; replace it if the toolchain license is confirmed.

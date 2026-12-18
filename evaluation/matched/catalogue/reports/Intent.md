# Intent port

## Toolchain

- Source: https://github.com/lhaig/intent at 206136483a92e70b6c8235434f9c49c71b07261a
  (no release tag; `intentc --version` prints `dev`; the newest release notes are
  docs/releases/v0.4.0.md). Module VERSION is `dev-2061364`.
- License: Apache-2.0.
- TOOL `intentc` (Go 1.26 build from triage), sha256
  a799e08f6d7ca198b08d08cf114953ffe27c1ef4258afaa1b67e17334c13b256.
- Host Rust: cargo 1.99.0, rustc 1.99.0 (from ~/.cargo/bin on PATH).
- Module: evaluation/matched/catalogue/intent.py (slug `intent`, KEY `intent`).

## Build and launch

The documented production route is `intentc build file.intent`: it generates
Rust, writes a temporary crate (`intent_output`, edition 2021, no dependencies)
and runs `cargo build --release` in it, then copies the binary out. That route
reads the binary from `<tmp crate>/target/release`, so it breaks if
CARGO_TARGET_DIR is set. The module therefore runs the same two steps itself:

1. `intentc build --emit suite.intent` (writes suite.rs; for a single file this
   is the same `rustbe.Generate(mod, Options{})` call that `intentc build`
   compiles; checked byte for byte against a real `intentc build` run).
2. Writes the Cargo.toml that intentc's `buildCargoToml` writes, moves suite.rs to
   src/main.rs, runs `cargo build --release --offline` with
   `CARGO_TARGET_DIR=<build folder>/target`, and moves
   target/release/intent_output to `suite`.

Launch: `<build folder>/suite <k> <inputs...>`. RUN_ENV is empty. Build takes
about 1.5 s.

## Check results

- `check intent`: 0 failing launches, 15360 answers checked, slowest launch 0.02 s (common).
- `check intent --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.02 s (edit).
- `intentc fmt --check suite.intent` passes: the emitter reproduces the formatter's
  output exactly (4-space indent, minimal parentheses from the formatter's own
  precedence table, one blank line between declarations, trailing blank line).

## Departures from the shared conventions

- String reads: Intent strings are codepoint-indexed (ADR 0041). `s[i]` is
  emitted as `vs[i].to_codepoint()`, the documented route. The Rust backend lowers
  it to `s.chars().nth(i)`, which is O(i) per read; INTENT.md says the backends
  precompute a codepoint table, but the Rust backend does not. Kept as the
  language's own cost; the string is not copied into an Array (that would be a
  hand optimisation).
- `len(s)` lowers to `chars().count()` (O(n)), so it is bound once at the top as
  `let vlength: Int = len(vs);` (the C convention).
- Scratch table: Intent has no fill constructor, so `table = [0] * 257` becomes
  `let mutable vtable: Array<Int> = [];` plus `for slot in 0..257 { vtable.push(0); }`
  (`slot` is the emitter's temporary). Lowers to Vec<i64>.
- No compound assignment in Intent: `x += y` is written `x = x + y`.
- Every let needs a type and `mutable` when reassigned: variables stored more
  than once are `let mutable`, others `let`, declared at first store (as the Rust
  and Hale ports do).
- `and`/`or` lower to Rust `&&`/`||`, so short-circuit is native; no rewrites.
- Integers: Int is i64; cargo's release profile has no overflow checks, so
  `+ - *` wrap; `/` and `%` are Rust's truncating ops.
- Driver: there is no string-to-Int builtin, so numeric inputs (and k) are
  parsed with `text[i].to_codepoint() - 48`, as the self-hosted compiler's
  parse_int does. Dispatch is an if/else chain on k (Intent's `match` has no Int
  literal patterns). Output is `print(...)`, which lowers to `println!` (Rust's
  line-buffered stdout). String arguments are passed by value; the backend
  clones the argv String for each call.
- No contracts (requires/ensures) are written in the kernels, since the trees
  carry none.

## Compiler bugs

None found. Documentation mismatch only: INTENT.md and ADR 0041 say string
indexing uses a precomputed per-string codepoint table, but the Rust backend
emits `chars().nth(i)` and `chars().count()` on every use (performance only,
results are correct).

## For a reviewer

- The build runs emit plus cargo instead of `intentc build`, only to keep the
  target directory in the build folder and force offline mode; the Rust source
  and Cargo.toml are identical to the toolchain's own route.
- VERSION is a dev commit label since the repository has no release tag.
- With inputs of at most 256 characters, the O(i) string reads cost little
  (slowest launch 0.02 s).

# Vow port

## Toolchain

- Vow 0.11.0, https://github.com/vow-lang/vow at a9f4a90822bdb2d1cda266eb0ef91037b42e6d25 (MIT).
  Rust stage-0 compiler `tools/Vow/bin/vow` (sha256 f7f6f77eee4814605a61ee585017b96e272a9773bd173f84dfc313572dc9dba9)
  and `tools/Vow/bin/libvow_runtime.a`, built by the triage. Cranelift to native x86-64, linked by the host `cc`.
- ESBMC 8.5.0, the version Vow pins in `.github/actions/install-esbmc/action.yml`. Prebuilt
  `esbmc-linux.zip` from https://github.com/esbmc/esbmc/releases/download/v8.5/, sha256
  d8da304dd0dfce6c9f488379f03a72e768bce8598c22478c980e1704247352f1 (matches the pin), unpacked to
  `tools/Vow/esbmc/release/` (a static 641 MB binary, no sudo, no system install).
- Module: `evaluation/matched/catalogue/vow.py` (slug `vow`).

## ESBMC disclosure

The triage built the probe with `--no-verify` because ESBMC was missing, and `vow build` without it
fails up front with `EsbmcNotFound`. ESBMC turned out to be obtainable as a user-local prebuilt
binary, so the port uses the documented default route instead: `vow build` with verification on and
the default `--mode release`. The build step checks `esbmc --version` and requires the build JSON to
report `"status":"Verified"`.

What a reviewer should know: the verification is vacuous for this suite. Vow's verifier only
model-checks functions that carry `vow { requires / ensures / invariant }` contracts, and the shared
tree has none, so no kernel gets a contract. A logging wrapper around `esbmc` recorded 0 invocations
for the suite build (it did run ESBMC for `examples/divide.vow`, which has contracts). The verified
binary is byte-identical to the `--no-verify --no-cache` build of the same source. So timings are the
same either way; ESBMC only satisfies the up-front tool check of the documented command.

## Build and launch

- Build (in the build folder): `PATH=<tools>/Vow/esbmc/release/bin:$PATH VOW_RUNTIME_PATH=<tools>/Vow/bin/libvow_runtime.a <tools>/Vow/bin/vow build suite.vow -o suite`
  (about 0.1 to 0.3 s for all 96 kernels).
- Launch: `<build>/vow/suite k input...`, RUN_ENV empty. The binary links libc, libm and libgcc_s
  dynamically and the Vow runtime statically (about 6.4 MB).
- Side effect: the compiler keeps its compile-object and verify caches in `~/.cache/vow/` (its own
  user cache). It installs a skill into `.claude/skills/vow/` only when the working directory has a
  `.claude/` folder; the build folder has none.

## Check results

- `check vow`: built in 0.1 s, 0 failing launches, 15360 answers checked, slowest launch 0.01 s (partition).
- `check vow --extra`: built in 0.2 s, 0 failing launches, 18580 answers checked, slowest launch 0.01 s (edit).

## How the kernels map

- Generated from `emit.body(task)` by the `Kernel` class; same statements, loops, early exits and
  operation order. Names keep the `v` prefix (`vn`, `vs`, `vtable`, ...); kernels are `q0`..`q95`.
- Types: every tree variable is `i64` (the default integer). Default `+ - * / %` wrap on overflow
  (Vow's documented default; checked forms `+!` etc. are not used). `/` and `%` truncate toward zero,
  matching C. A zero divisor or `MIN / -1` aborts (none occur).
- `let` vs `let mut`: Vow rejects a `let mut` that is never reassigned (`UnusedMut`), so the emitter
  declares at the first assignment in scope (the C convention) and adds `mut` only when that binding is
  reassigned later in its scope.
- No compound assignment in Vow: `x += y` becomes `x = x + y`.
- No `else if` keyword: nested `if` inside `else` (the documented form).
- String length: `vs.len()` is O(1) (header field), so it is inlined as `vs.len() as i64`.
- Byte read: `vs.byte_at(i as u64)`. `byte_at` takes a `u64` and returns an `i64` (or -1 past the end;
  the tree never reads past the end). Vec indices must also be `u64`, so table accesses are
  `vtable[i as u64]`; integer literals coerce and stay uncast.
- Scratch table: Vow has no array literal or fill constructor, so `table = [0] * 257` becomes
  `let vtable: Vec<i64> = Vec::new();` plus a `while` loop pushing 257 zeros (the idiom of the
  official `examples/vec_fill.vow`). Its counter `w` is the emitter's own temporary.
- Final top-level `return x` is a tail expression (canonical form); other returns are `return x;`.

## Layout and the formatter

Vow has no formatter command. Its canonical printer (`vow_syntax::printer::print_module`, documented
in grammar.md "Canonical Form": 4 spaces, trailing expressions without `;`, sorted effects) is only a
library function. I built a small harness over it (`probe/Vow/printer/`, Cargo project, path
dependency on the clone's `vow-syntax`) and ran the generated `suite.vow` through it. The output is
identical except 13 lines: the printer prints `Vec::new()` and `String::new()` as `Vec::new` and
`String::new`. Both spellings compile, but the spec, help text and every example write the call, so
the port keeps the parentheses (2 tokens on each of those 13 lines). Reproduction:
`probe/Vow/printer/vecnew.vow` and `vecnew.printed.vow`.

## Driver

`main` reads `args()`, parses `k` with `argv[1].parse_i64().unwrap()` (the language's own parser),
moves each later argument out with `let a: String = argv[i];` and calls `run(k, a)`, a flat chain of
`if k == i { return qi(...); }` (integer literal patterns are not supported in `match`). Numeric
tasks parse with `a.parse_i64().unwrap()`. Because the runtime's `print_i64` flushes stdout on every
call, answers are appended to one `String` with `int_to_string` and `push_str("\n")`, then printed once
with `print_str`. Nothing is written to stderr. `main` declares effects `[io, panic, read]`.

## Compiler bugs

None found that affect the study. The printer quirk above (`Vec::new()` printed without the call
parentheses, so `parse -> print` is not the identity on the documented form) is a cosmetic
inconsistency, not a miscompile.

## For a reviewer to double-check

- That vacuous verification (no contracts in the shared tree, 0 ESBMC calls) is acceptable as the
  "documented production route". The binary is identical to the `--no-verify` build either way.
- The `Vec::new()` parentheses kept against the internal printer's output.
- Output buffering in one String (allowed by the porting rules; `print_i64` alone would flush per answer).

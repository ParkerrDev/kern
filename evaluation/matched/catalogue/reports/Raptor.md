# Raptor port

Module: `evaluation/matched/catalogue/raptor.py` (slug `raptor`, KEY `raptor`).

## Toolchain

- Source: https://github.com/xyzzyapps/raptor at `f54eaafb2d6e3a587114304b24e7c56624b16a2e`
  (HEAD, newer than release v1.3). VERSION is recorded as `f54eaaf`, because
  `raptor version` still prints a stale "1.0.0".
- License: Artistic-2.0.
- Tool: `tools/Raptor/raptor` (Go build from triage, go 1.26.11),
  sha256 `e53a51c751ca80c5bdddaf26d19e141a81fa4e8262bded23f32e1ac5ea4010a0`.
- Host C compiler used by `--cc`: gcc 16.2.1 (found on PATH by the tool).

## Route (rule 7)

Raptor documents four backends: `--go` (default Go superinstruction VM, "the
full dynamic language"), `--cc` (transpiles to C11 and builds a standalone
native executable with gcc/clang/zig cc), `--moar` and `--wasm`. The port uses
`--cc`: it is the documented route to a standalone deployable binary
(`raptor -cc -o app.exe compile script.rp`, docs/10_raptor-backends.pod), the
optimised mode the project itself benchmarks against `gcc -O3` (BENCH.md,
"Raptor Native"), and the precedent of the other ports (Faber, MoonBit) is the
ahead-of-time native route when one is documented. No flag is added: the tool
picks the C compiler flags. The suite does not fit the backend's Tier 1 static
numeric subset (string arguments, junction, code refs), so the tool itself
falls back to Tier 2, its full dynamic C11 runtime, built with
`gcc -O2 -std=c11 ... -lm -lpthread -ldl`. That is the tool's automatic choice
for this program, not ours.

## Build and launch

- Build (in the build folder): `<tools>/raptor -cc -o suite compile suite.rp`
  (about 15 s; the tool writes a temporary `raptor_gen_*.c` to $TMPDIR and
  removes it).
- Launch: `suite <k> <inputs...>`. RUN_ENV is empty. The binary links only
  libc and libm.

## Check results

- `check raptor`: built in 15.1 s, 0 failing launches, 15360 answers checked,
  slowest launch 0.04 s (inversions).
- `check raptor --extra`: built in 13.9 s, 0 failing launches, 18580 answers
  checked, slowest launch 0.01 s (partition).
- Cross-check, not part of the module: the same `suite.rp` on the default Go VM
  (`raptor suite.rp k ...`) gives the right answers on all 96 tasks' public
  fixtures, slowest launch 0.05 s (script `work/Raptor/vmcheck.py`).

## Departures from the shared conventions

- Strings: a string kernel takes `@vs`, the byte array `unpack("C*", $s)`
  (the documented byte view; `ord(substr(...))` re-decodes the whole string
  per call). The driver builds it once per input, as the Kujo port does with
  `utf8_encode`. `s[i]` is `@vs[$vi]`, `len(s)` is `@vs.elems()`, which is O(1)
  (`rp_elems_fast` reads the array length) and stays inline.
- `//` in Raptor is defined-or, so integer division is `div` (truncating, as
  is `%`). Raptor has no `div=`, so the ten `x //= y` become
  `$vx = $vx div y`. `+=`, `-=`, `*=` are kept.
- The scratch table is `my @vtable = [0] xx 257;`.
- Declarations: `my` at the first assignment in the innermost block holding
  all uses (same rule as the Kujo emitter).
- Layout: Raptor has no formatter; the emitter follows the official examples
  (4-space indent, no parentheses around conditions, `} elsif`, `} else {`,
  minimal parentheses by the parser's precedence table). The two long driver
  lists wrap at 80 columns.
- `&&`/`||` short-circuit in both backends (checked), so they are kept as is.
- Driver: `@kernels` holds `&q0` .. `&q95`; k comes from `int(shift(@inputs))`,
  numeric tasks are recognised with the junction `$k == any(...)`, numeric
  inputs are parsed with `int($arg)`, answers printed with `say`.

## Compiler bugs found

None affecting the suite.

## For a reviewer

- Integers: the Go VM wraps on int64 overflow. The Tier 2 C runtime adds with
  plain C `int64_t` arithmetic at -O2 without `-fwrapv`, so overflow there is
  undefined behaviour in C terms (it wrapped in a probe). The study's values fit
  in signed 64 bits, so no kernel reaches it.
- Out-of-range array reads return Nil rather than faulting (Perl semantics);
  the trees never read out of range.
- The rule 7 choice (`--cc` over the default `--go` VM) is a judgement: the
  docs call `--go` the default and the full language, and nowhere use the word
  "production". `--cc` was picked as the documented standalone, optimised
  binary route. Both routes pass.
- Tier 1 (`-O3 -march=native`) is not reached because the program uses dynamic
  features; forcing it would need a different program shape, which the rules
  do not allow.

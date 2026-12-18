# Gallowglass: blocked (second attempt, with Reaver built)

Status: blocked. No module was written; `evaluation/matched/catalogue/gallowglass.py`
does not exist. The first triage stopped because there was no GHC toolchain to
build the Reaver PLAN VM. This attempt did build and run Reaver. Three separate
problems still stop the study, and any one of them is enough to block it.

## Toolchain

- Gallowglass at `a6a7f488fe4aa9c5f272d4a8d93f7c282b1ffa69` (MIT), source in
  `src/sigilante_gallowglass`. The compiler is the Python bootstrap
  (`bootstrap/`). It emits Plan Assembler text for Reaver.
- Reaver at the commit `vendor.lock` pins,
  `f72fe24da8716200dc89d81f32b65b340e6a9924` (sol-plunder/reaver, MIT), cloned
  to `tools/Gallowglass/reaver`.
- GHC: the study's existing GHC 9.6.7 (`.research/peers/bin/ghc`, on PATH after
  sourcing `metal-fire/env.sh`). It is an extracted Arch package with shared
  libraries only. Nothing was installed system-wide. No ghcup and no
  cabal-install were needed.
- Hackage dependencies, built with the GHC's own Cabal 3.10.3.0 library
  (`runghc Setup.hs configure/build/install`, no package index), into
  `tools/Gallowglass/pkgdb` and `tools/Gallowglass/hs`: primitive-0.9.1.0,
  vector-stream-0.1.0.1, vector-0.13.2.0 (`lib:vector` only),
  base58-bytestring-0.1.0, cryptohash-sha256-0.11.102.1 (Hackage revision 6
  `.cabal`, which lifts `base < 4.17`), network-3.2.7.0 (latest revision
  `.cabal`). Tarballs and sha256 sums are in `tools/Gallowglass/dl/`.
- `tools/Gallowglass/plan-assembler`, built from `plan-assembler.cabal` with its
  own `-O2`, dynamically linked. sha256
  `b8a4b8b73456aa454c5c166ba1e5b3cc619b2ee314739e48a9fb6bdc58faea14`.
  The whole build took under 2 minutes and about 15 MB of disk.
- Reproduce: `probe/Gallowglass/build-deps.sh`, then
  `probe/Gallowglass/build-reaver.sh`.

## What works

- The run route documented in `tools/run_reaver.py` and `demos/run_repl.sh`:
  compile with the bootstrap to `X.plan`, copy `boot.plan` beside it, then run
  `plan-assembler DIR X Main_main 0`. The repository's own stdin demo
  (`demos/repl_calc.gls`) runs correctly (`1+2` gives 3, `3*4` gives 12).
- stdin: `Reaver.RPLAN.input 1` reads one byte (`256 + byte`, or `1` at end of
  input). `Reaver.RPLAN.output` writes. `INPUT = "stdin"` would work.
  (plan-assembler does pass any extra CLI words to the entry function as a row
  of strNats. Gallowglass has no row indexing (see Tables), so it cannot read
  that row, and argv stays unusable.)
- Arithmetic: Reaver nats are Haskell `Natural` bignums (`Plan.hs`, `N !Natural`;
  `op 66 ["Add"...]` etc. are native). The surface operators `+ - * <` do not use
  them: `codegen.py` maps them to the prelude's `Core.Nat.add/sub/mul/lt`, which
  are unary recursion (`add m k = inc (add m k)`). The language's own idiom for
  real arithmetic is `external mod Reaver.BPLAN { add sub mul div eq ... }`,
  used by `demos/repl_calc.gls` and the self-hosted `compiler/src/Compiler.gls`.
  A port would use that route. `mod` is a reserved word, so the remainder is
  `sub n (mul (div n d) d)`, as `repl_calc.gls` writes it.
- Bytes of an ASCII string: a Text is one little-endian Nat, so byte i is
  `(content >> 8i) mod 256` with BPLAN `rsh`. That works, but each read shifts
  a bignum.
- `//` and `%`: BPLAN `Div`/`Mod` floor on naturals. The fixtures never divide
  a negative operand (checked with `probe/Gallowglass/negscan.py`), so floor
  and truncation would agree.

## Why it is blocked

### 1. No signed integers (default semantics: naturals only)

Gallowglass has only `Nat`. `SPEC.md` describes an `Int`, but `ROADMAP.md`
(M14.6) lists "`Int`/`Rational`/`Fixed` ... Deferred past 1.0", and no `Core.Int`
module exists. Subtraction saturates at 0 (`Core.Nat.sub`, and BPLAN `Sub`:
`if ny >= nx then 0`). Unary minus does not negate. `codegen.py`
`_compile_unary` says "Negation: not defined for Nat; return 0 as placeholder",
and `let aa = λ n → -n` compiles to `(#law "24929" (_0 _1) 0)`.

`probe/Gallowglass/negscan.py` runs every tree on bignums over all fixtures
and the `--extra` inputs. In 22 of the 96 programs a value goes negative:
depth, clock_time, variation, water, maxsum, equilibrium, balanced, palindromes,
jumps, first_pair, find_wild, area, diameter, manhattan, backlog, squared,
delta, choose, walk, convolution, autocorr, threshold. In 8 of these the answer
itself is negative (depth, clock_time, equilibrium, jumps, first_pair,
find_wild, walk, autocorr). Under Gallowglass's own semantics all 22 would print
wrong answers. Building signed arithmetic out of naturals (an offset or a
sign-magnitude pair) would replace the language's integer type, which rule 6
forbids. The X07 exclusion uses the same reasoning.

### 2. Reaver writes to stderr on every launch, and nothing turns it off

`PlanAssembler.hs` `processForm` runs
`unless (expo == N 0) ... hPutStrLn stderr $ force $ showVal out` for every
top-level form it loads, and every `#bind` returns `adt 1 [N name]`. So each
launch writes the names of every binding in `boot.plan` and in the program to
stderr: 1543 bytes for the small probe and 2299 for `repl_calc`. A 96-kernel
suite would write more. plan-assembler has no flag, environment variable or
mode that changes this. The other CLI, `plan-repl`, is an interactive REPL. The
collector requires empty stderr, and hiding it behind a shell redirect would be
a wrapper that is not part of the language.

### 3. No arrays, and the list table is far too slow

Gallowglass's `Reaver.BPLAN` binding resolves only the names in
`bootstrap/bplan_deps.py` `PRELUDE_INTRINSICS` (Add Sub Mul Div Mod Dec Eq Cmp
Lsh Rsh Bex Type IsPin IsLaw IsApp IsNat Hd Sz Unpin Seq Trace). Reaver's row ops
(`Ix`, `Up`, `Rep`) are not on that list. Any other name becomes "the opaque
sentinel (which parses but won't actually run)" (`codegen.py` `_register_ext`).
So the 257-slot table can only be a `Cons` list rebuilt on each write, as the
triage found.

Measured on Reaver (`probe/Gallowglass/run.sh`, busy shared host): a bare loop
iteration with BPLAN ops costs about 2.6 to 3 µs (1,000,000 iterations in
2.7 s). One read and one rewrite of slot 200 cost 1.7 to 2.9 ms (3,000 in
5.1 to 8.6 s, 10,000 in 17.7 s). `probe/Gallowglass/opscan.py` counts table
writes per launch: partition 465,672, edit 221,392, insertion 39,736, coins
17,840 and reach 11,984. At 1.7 ms a write, partition alone needs about 13
minutes and edit about 6. At least these 5 programs would pass the 20 s
limit, even if problems 1 and 2 were fixed. Reaver's README says the same of
itself: the reference implementation "is not going to have the performance or
scalability needed for real applications".

## Reproduction (`probe/Gallowglass/`)

- `build-deps.sh`, `build-reaver.sh`: build plan-assembler as above.
- `glc.py`: the bootstrap compile step from `run_reaver.py` (`python3 -I`).
- `reaver_probe.gls` + `run.sh [n ...]`: reads n on stdin and prints four lines.
  The lines are a BPLAN loop sum, `BPLAN.sub 3 5`, `BPLAN.sub 0 n` and a
  257-slot list table written n times. It also reports the time and the stderr
  byte count. Sample output: `n=10 52ms stdout: 45 0 0 10 stderr: 1543 bytes`
  (the study needs -2 and -10 on lines 2 and 3).
- `negscan.py`: lists the 22 programs whose values go negative.
- `opscan.py`: counts table writes, reads and loop iterations per launch.
- `probe.gls`, `eval_probe.py`: the first triage's pure-harness probe.

## Disk

New disk use is about 15 MB in total. Kept: `tools/Gallowglass/{reaver,dl,pkgdb,hs,plan-assembler}`
(the `hs` libraries are what plan-assembler loads). The Hackage build trees
(`pkgsrc`, 29 MB) were deleted. Scratch is in `work/Gallowglass/` (2.5 MB).
plan-assembler also loads the GHC runtime libraries from the shared
`.research/peers/usr/lib` through its RUNPATH.

## For a reviewer

- Problem 1 alone blocks the study under the porting rules. If the board would
  rather publish a partial result, a Nat-only port would give wrong answers on
  22 programs, plus timeouts on at least 5 and stderr output on all 96.
- Check that no newer Gallowglass commit adds `Int` or array intrinsics to
  `PRELUDE_INTRINSICS`. Adding `Ix`/`Up` there would fix problem 3 only.

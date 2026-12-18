# Millipede port

Module: `evaluation/matched/catalogue/millipede.py` (NAME `Millipede`, KEY `millipede`).

## Toolchain

- Millipede, https://github.com/graydon/millipede, revision
  `cec903fc5eceb6a572533490b9f66956e000d342` (lakefile version 0.1.0, shown as
  `0.1.0+cec903f`), license MIT (README only, no LICENSE file).
- Lean 4.35.0 at `tools/Millipede/lean/lean-4.35.0-linux/bin`; the repo at
  `tools/Millipede/repo` has a finished `lake build` (tools/Millipede/build.log).
- TOOL `lean/lean-4.35.0-linux/bin/lean`, DIGEST
  `bf8d54e4714cc4b03d3f6bb34c83b7202b87e49c8bfcbff6895c085bb90ceb38`; the
  REVISION pins the Millipede repo.
- Host: gcc compiles the repo's C shim `scripts/examples/sys.c` (needed for
  `openAt`, which Millipede.Lib.Args uses to open /proc/self/cmdline).

## Build and launch

In the build folder, `build()` writes `lakefile.toml` (requires the tools repo
by path), `lean-toolchain` and `Link.lean`, then runs:

1. `gcc -O1 -ffreestanding -fno-stack-protector -fno-asynchronous-unwind-tables -fcf-protection=none -c -o sys.o <repo>/scripts/examples/sys.c` (the flags of scripts/test-examples.sh)
2. `lake build` (elaborates Suite.lean, about 200 s)
3. `lake env lean Link.lean`, which runs `mp build Suite.suite "suite" c ["sys.o"] unproved` (about 27 s)

Launch: `LAUNCH = ["./suite"]`, a static x86-64 ELF written by Millipede's own
backend and linker (221 KB). The build does not write into the tools folder
(checked; the first ever proto build completed Lib.Sys/Lib.Io artifacts that the
initial `lake build` had not made, nothing since).

## Check results

- `check millipede`: 0 failing launches, 15360 answers checked, slowest launch 0.00 s (fibonacci); built in 200 s.
- `check millipede --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.01 s (edit); built in 212 s.

## Departures from the shared conventions

- **Loops.** Millipede has no `while`; every loop is a `for` over a range whose
  bound is known before the program runs. Uniform rule: each tree `while c`
  becomes `for _ in 0...<sizeMax do` with `if !(c) then break` as its first
  statement. `sizeMax` = 2^32 - 1 is the language's documented largest size,
  hence the largest count a loop counter can reach. Not derived from fixtures.
  A loop that would run longer than 2^32 - 1 times would stop silently; none in
  the study comes close.
- **Unary minus.** Only negative numerals exist (`-1` is an Int64 literal);
  `-x` on a variable is "not part of Millipede", so it is emitted as `0 - x`
  (one place: `area`).
- **Integers.** `Int64` with the plain operators. Their overflow, divisor and
  index obligations are static proof obligations, not run-time checks; the
  kernels carry no proofs, so the module sets `mp.autoProve false` and links
  with the documented `mp build ... unproved`, which builds an executable no
  theorem covers. The compiled code has no checks either way. I verified that
  the object `mp emit` writes for the whole suite is byte-identical with
  automation on (except q68, see below) and off, so this changes build time
  only, not the code.
- **maxRecDepth 1024** (Lean default 512): without it the elaborator fails
  "maximum recursion depth" on 12 larger kernels (q42, q44, q47, q54, q56,
  q66, q67, q68, q80, q93, q94, q95). 1024 is the smallest power of two that
  works.
- **Strings** are byte slices `&[UInt8]`; `len` is O(1) so `len(s)` is inline
  as `vs.len.toInt64`; `s[i]` is `vs[vi.toUsize].toInt64` (indices are sizes).
  Table: `let mut vtable : Arr Int64 257 := .replicate _ 0`.
- **argv.** Millipede programs are reactors (`init` once, `step` until `exit`)
  and read the command line from /proc/self/cmdline, as Millipede.Lib.Args
  does. Lib.Args holds 4096 bytes, too few for 160 inputs (about 9.1 KB), so
  the driver has its own reader with a 2^17-byte buffer (Linux's
  MAX_ARG_STRLEN) and exits with status 1 if the command line fills it. The
  2 MiB ARG_MAX was tried: `mp build` link time grows faster than linearly in
  the root's size (4 KB 0.8 s, 64 KB 5 s, 128 KB 14 s, 256 KB 74 s; 2 MiB did
  not finish in 4 min) and the entry zeroes the root with unrolled stores.
- **Parsing and printing.** Millipede has no integer parsing or printing, so the
  driver hand-parses digits (`parseInt`) and writes decimals (`putDec`)
  through Lib.Io's buffered `Output`; dispatch is a `match` on k over 96 arms.
- **Variables** are bound at their first assignment (`let`, upgraded to
  `let mut` when set again), every tree variable annotated `: Int64`.
  Layout: 2-space Lean `do` style of the examples; Millipede has no formatter.

## Compiler bugs found

- q68 (`mode`) with the default automation on: Lean's kernel fails "(kernel)
  deep recursion detected"; raising maxRecDepth (to 32768), `--tstack` and
  `ulimit -s` do not help. Reproduction: `probe/Millipede/q68-deep-recursion/`.
  Worked around by `mp.autoProve false` for the whole module (uniform).
- Not a bug of correctness, but a limit: link time superlinear in root size
  (above).

## For a reviewer

- `unproved` + `autoProve false` means no Millipede safety theorem covers the
  binary; a kernel's out-of-range index or overflow is unchecked at run time
  (like the C kernels' UB). All 33,940 checked answers (both runs) match.
- The loop bound rule (`sizeMax`) and the 2^17 command-line buffer are fixed
  constants from documented limits, not from the fixtures.
- The driver is longer than most entries' (reactor root, cmdline reader,
  decimal writer) and is token-counted with the kernels.
- The build needs gcc for the repo's sys.c shim (only `mp_open` is reached).

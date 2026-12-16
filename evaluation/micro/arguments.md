# Pass simple slice arguments in registers

On one x86-64 laptop, a Metal Lang program that compared 65,536 equal 16-byte records took 15.4% and 15.3% less time than [the previous compiler's output](https://github.com/ParkerrDev/metal-lang/commit/00ab5ee9848df2f39ccaa03012e55b1d923cfeec). The two GCC comparisons still took less time. The Metal Lang program shrank by 160 bytes.

Across the three studies, 9 of 96 comparisons with previous Metal Lang were faster, 87 were inconclusive and none met the threshold for slower. The results depend on the workload. They leave independent evaluation and acceptance open.

## What changed in the machine code

The [window programs](window_comparisons.py) compare two byte slices at each position and return a byte for each ordering. The GCC 16.2.1 and Clang 23.1.5 C sources call `memcmp`. Rust 1.99.0 uses slice ordering. The prepared binaries call the same libc routine at 0x13e8, 0x154b and 0x19f4f. GCC keeps the current position in RBX and passes addresses and length in registers.

Prior Metal Lang emits 66 bytes from file offset 0x1c05 through 0x1c46 to prepare seven arguments. It pushes the two bases, both capacities, both offsets and the length. It immediately pops them into RDI, RSI, RDX, RCX, R8, R9 and R10 in reverse stack order. The [new lowering](../../src/task_opt.s) takes 37 bytes at 0x1bb7 for this call. The first few instructions load the left base, its capacity and the position.

```asm
lea rdi,[r15+0x10]
mov esi,0x100000
mov rdx,[rbp-0x50]
```

The checked slice helper still validates both ranges. The [previous comparison change](triple.md) operates inside that helper. This change affects its callers.

The [parser](../../src/task_expr.s) records the start of each argument list, including nested calls. After normal checking and emission, optimized x86-64 tasks can replace a complete list of buffer addresses, nonnegative signed immediates and frame reads. The compiler validates the whole sequence in temporary storage first. It keeps the old code if any operand fails to match, if the replacement would exceed the original argument space, or if loop registers or stream mode interfere. It retains the original stack budget. Calls with effects still run in source order. The optimized path covers byte copy, forward and reverse search, counting, comparison, both word sums, signed decimal parsing, absolute byte differences and UTF-8 validation.

[Tests](../../tests/optimized.py) compare optimized, direct and frame builds, including nested calls, checked errors, negative arguments and frame displacements of -128 and -136. The [Lean model](../../proofs/Optimized.lean) checks the order and stack effect of argument transfers and the equivalence of signed displacements and nonnegative constants. It assumes correct decoding and does not prove the assembly compiler.

## Program and compiler sizes

| File bytes | Prior Slop | Direct arguments | Change |
| --- | ---: | ---: | ---: |
| Prepared window and record program | 13,054 | 12,894 | -160 |
| Prepared four-field program | 13,098 | 12,906 | -192 |
| Whole four-field program | 12,792 | 12,600 | -192 |
| Native compiler with debug information | 328,536 | 328,664 | +128 |
| Cross-compiler with debug information | 340,864 | 341,000 | +136 |

The compiler text totals from GNU `size` grew by 450 and 458 bytes respectively. After `objcopy --strip-all` both native compilers occupied 209,912 bytes and both cross-compilers occupied 222,200. These are the measured compiler builds on the baseline tree. The study does not measure compilation time or peak compiler memory.

## Timings

Counts read **faster / open / slower** for Metal Lang relative to the column heading. An open result can reflect uncertainty or disagreement between schedules or orders.

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Original 32 prepared windows | 1 / 31 / 0 | 9 / 23 / 0 | 12 / 19 / 1 | 14 / 18 / 0 |
| 16 additional alignments | 0 / 16 / 0 | 4 / 12 / 0 | 0 / 16 / 0 | 5 / 11 / 0 |
| Fields, whole program | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| Longer prepared batches | 8 / 8 / 0 | 4 / 2 / 10 | 4 / 2 / 10 | 13 / 2 / 1 |

A development pilot tried four versions on 40 requests, including all 32 original windows. It varied the width of frame offsets and whether to copy a repeated offset from another register. Both versions with short offsets produced 12,894-byte programs. The selected version loads each offset independently and needs no check for repeated slots. The pilot informed that choice. Its timings are excluded from the reported trials, and the original windows were already familiar during development.

The [window study](argument_windows.py) keeps the previous 32 requests. It adds 2,048 windows of 8,192 bytes at stride 256, first difference 244, for each starting offset from 0 to 15. The [field study](four_fields.py) checks three comparisons and one search. Its [additional checks](field_checks.py) cover 128 mixed inputs per executable and mode. Prior Metal Lang and all three external control binaries match the previous study byte for byte.

After the first two studies, the [longer batches](argument_records.py) reused those exact window executables. Six record widths from 8 through 256 bytes use two 1 MiB inputs with a stride of at least 16. One request compares equal records. Another changes one random byte in roughly three quarters of them. Four more requests revisit the 8,192-byte windows near earlier losses. These follow-ups are exploratory. Each batch visits distinct positions in one pass.

A ratio below one favors Metal Lang. Brackets show the simultaneous interval within each schedule. Window parameters are width, stride, first differing byte and count. All listed windows start at offset 13.

| Prepared input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- |
| 256, 256, 159, 1024 | Prior Slop | 0.953 [0.922, 0.984] | 0.940 [0.885, 0.983] |
| 8192, 256, 242, 1024 | Clang | 1.071 [1.015, 1.123] | 1.059 [1.004, 1.105] |
| 8192, 256, 244, 1024 | Prior Slop | 0.959 [0.920, 1.013] | 0.978 [0.940, 1.016] |
| 8192, 256, 244, 3968 | Prior Slop | 0.956 [0.924, 0.990] | 0.956 [0.927, 0.980] |
| 8192, 256, 244, 3968 | GCC | 0.913 [0.870, 0.960] | 0.926 [0.901, 0.948] |
| 8192, 256, 244, 3968 | Clang | 0.926 [0.893, 0.961] | 0.938 [0.912, 0.961] |
| 8192, 256, 244, 3968 | Rust | 0.933 [0.899, 0.973] | 0.956 [0.931, 0.977] |
| 16 bytes, equal | Prior Slop | 0.846 [0.829, 0.863] | 0.847 [0.827, 0.866] |
| 16 bytes, equal | GCC | 1.241 [1.212, 1.270] | 1.276 [1.247, 1.305] |
| 32 bytes, mixed | Rust | 1.408 [1.379, 1.435] | 1.410 [1.388, 1.433] |

In the longer batches both C programs still won on equal 8, 16, 32 and 64-byte records and all six mixed widths. Metal Lang lost to all three external programs on mixed 32-byte records. The 3,968-window results at byte 244 do not settle the shorter requests.

## Measurement limits and replay

Every request starts a fresh process. Whole-program time includes launch, I/O and exit. Prepared time begins after loading the request and includes synchronization and computation. The [harness](measure.py) verifies every reply, including the order of every window. The historical key `Kern` identifies the Metal Lang candidate. The sample archives include warmups.

[Paired analysis](two_fields.py) uses two schedules per study, each with five warmups and 240 measured blocks per input. Each of the 120 possible orders occurs twice after warmup. Geometric mean time ratios use the outer limits of simultaneous 95% bootstrap intervals from resampling individual blocks and groups of six. Both schedules and both launch-order medians must agree. The correction covers inputs, modes and peers within each study and schedule. It does not cover pilot choices, later studies or other machines.

All six captures used logical CPU 10 on one Core i9-14900HX on AC in performance mode. The observer ran off the timed CPU. Every capture flagged CPU pressure and a rising throttle counter. Five flagged I/O pressure and four reported GPU throttling. Other processes ran concurrently, including some correctness checks. There is no attribution of a delay to an individual process or an energy comparison.

[Window results](history/arguments/windows.json) · [Field results](history/arguments/fields.json) · [Longer batches](history/arguments/records.json) · [File sizes and hashes](history/arguments/receipts.json) · [235,200 trials](history/arguments/samples.xz)

[Replay](argument_replay.py) checks the original replies and recomputes intervals and verdicts using Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.argument_replay
```

For fresh timing, use the revision introducing this file on Linux x86-64 with offline build tools, NumPy, a disk-backed build directory, an available logical CPU in `CPU` and a different CPU for the observer. The measured compiler is `00ab5ee` with just the two compiler source changes applied.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/arguments.XXXXXXXX")
mkdir "$d/prior" "$d/new" "$d/tmp"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior new
do
    git archive 00ab5ee | tar -xf - -C "$d/$tree"
done
git diff HEAD^ HEAD -- src/task_opt.s src/task_expr.s | patch -p1 -d "$d/new"
git archive HEAD evaluation/micro | tar -xf - -C "$d/new"
for tree in prior new
do
    make -j1 -C "$d/$tree" slop slop-cross
done
cd "$d/new"
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.argument_replay --export "$out" "$out/export"
```

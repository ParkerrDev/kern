# Direct access to task globals

Metal Lang produced **ten smaller x86-64 executables**, saving 34 to 113 bytes per file. On 128 records it executed 385 fewer instructions in the task and 18 fewer at startup. **All 82 timing comparisons with prior Metal Lang stayed unresolved** in each timing mode. A shorter instruction sequence did not establish a speedup.

## What changed

The [variable record parser](scan_records.py) stores one result per field. GCC 16.2.1 kept the output position in RBX, incremented it at 0x1533 and wrote it back at 0x1537. Clang 23.1.5 kept the position in R15 across iterations and wrote it back after the loop at 0x162d. Both process images call `memchr`. The Rust 1.99.0 image compared individual bytes at 0x1940a and wrote an offset at 0x19430. These addresses refer to the process images in the [measurements](history/scalar_slots/programs.json).

Metal Lang used to compute an address each time it read or wrote a task global. Here is the first read of the output position in the parser loop.

| Compiler | File offset | Bytes | Instructions |
| --- | --- | --- | --- |
| [Prior Slop](https://github.com/ParkerrDev/slop-lang/commit/bb46dab224035278fed2ddfe765bb135b814c643) | 0x28d7 | `49 8d 97 08 00 00 00 48 8b 02` | `lea rdx,[r15+8]` then `mov rax,[rdx]` |
| Slop | 0x28bb | `49 8b 47 08` | `mov rax,[r15+8]` |

The [compiler](../../src/task.s) now folds each scalar address into the load or store in optimized x86-64 tasks. Offsets through 127 use a signed byte. All other offsets fit a signed 32-bit displacement because task storage is limited to 512 MiB. The new instructions take four or seven bytes each. The compiler still evaluates reads and writes in order, including across calls that update the same global. It retains the checked arithmetic and slice bounds. Keeping a value live across multiple iterations would require additional reasoning about writes.

The [Lean model](../../proofs/Optimized.lean) checks the displacement and storage bounds. It assumes correct instruction selection and a valid mapping. [Executable tests](../../tests/optimized.py) cover offsets 8, 120, 128 and 536,870,904, plus a global moved by page alignment. The largest offset is checked in the emitted bytes. The tests also check effects across calls and a failing signed update. Each unoptimized x86-64 and optimized AArch64 control image matched the previous build byte for byte.

## File sizes

Each entry gives the previous and new executable sizes in bytes. String alignment can change the net saving. Prepared builds add synchronization code and a second global at a wider displacement.

| Program | Process | Prepared |
| --- | ---: | ---: |
| Variable count | 12,932 to 12,878 | 13,238 to 13,177 |
| Two fields | 10,748 to 10,678 | 11,054 to 10,977 |
| Three fields | 10,984 to 10,898 | 11,290 to 11,197 |
| Four fields | 11,080 to 10,974 | 11,386 to 11,273 |
| Eight CPU operations | 12,480 to 12,446 | 12,786 to 12,745 |

The compiler grew internally. GNU `size` reported text growth from 261,367 to 261,517 bytes in `metallang` and 299,113 to 299,271 bytes in `metallang-cross`. The files with debug information remained 407,280 and 448,280 bytes. Stripping all symbols gave 267,256 and 308,216 bytes in both versions. These compiler measurements use the baseline above and the scalar access change alone.

## Executed instructions

The [trace runner](scalar_slots.py) used QEMU with CPU model `max` for the 66 record inputs and the eight 4 KiB operation inputs. Every trace kept the same read and write counts. The task executed exactly one fewer instruction per global access. For 128 records there were 257 reads and 128 writes. The process image also checks its own bytes at startup. Its checksum loop takes four instructions per full word and five per trailing byte. The variable parser replaced seven word iterations with two byte iterations, saving 18 instructions.

A pilot exposed a separate effect. Changing the length of the executable path by one character moved the argument string in memory. The scanner ran an extra alignment step costing nine instructions on some inputs. Each trace now uses the same executable name, arguments, environment and memory-backed input and output files. The native timings use equal-length paths within each comparison and reverse the assignment of names in the second schedule.

## Hardware counts

The [hardware runner](slot_counts.py) measured retired user instructions on logical CPU 10 with Linux perf. All four readings for the new build fell below all four baseline readings on **20 compiler comparisons**. The two compilers built the same ten programs, and all 160 outputs matched their expected bytes. The observed savings ranged from 124 to 496 instructions per build, about 0.03% to 0.11% by median. This measures compiler work in user space. It excludes time spent in the kernel.

The remaining 1,640 [readings](history/scalar_slots/instructions.json) cover whole processes, including startup. Each program ran four times per input in alternating forward and reverse order. All four Metal Lang counts fell below all four prior Metal Lang counts on all 82 inputs. The observed ranges were also below Rust on 82 inputs and below GCC and Clang on 81. These are comparisons of observed ranges without a significance test. Startup and linking differ across toolchains. They can dominate small programs.

The exception was **64 KiB hash-map lookup**. Metal Lang retired 667,229 to 667,230 user instructions. GCC retired 369,316 to 369,317 and Clang 287,364 to 287,366. The [C program](kernels.c) uses a separate presence byte per slot. Clang's process image checks that byte at 0x1e53, writes the first query result at 0x1e63 and 0x1e6a and starts the second query at 0x1e6f. The [Metal Lang program](kernels.kn) uses packed slots, two lookups and checked output stores. It assigns the global output length once after the loop. Direct global access saves only two task instructions on that path. The prepared time comparison with Clang stayed unresolved. An [earlier batch study](bulk.md) changed the source to use `get32s`. Its results apply to that separate program.

The runner requires one active user instruction counter with full reported running time. It rejects missing and multiplexed readings and checks all answers. The capture recorded CPU pressure and rising throttle counters, with 18.0% median system CPU activity. Native hardware counts and emulated instruction counts use different counting rules.

## Timings

Each cell counts faster / unresolved / slower comparisons for Metal Lang. A prepared trial times the operation and its synchronization signals. A process trial measures launch through exit. The [comparison table](history/scalar_slots/comparisons.csv) includes every case, the individual estimates and the decisions after checking identical binaries.

| Peer | Launch through exit | Prepared work |
| --- | ---: | ---: |
| Prior Slop | 0 / 82 / 0 | 0 / 82 / 0 |
| GCC | 82 / 0 / 0 | 82 / 0 / 0 |
| Clang | 82 / 0 / 0 | 66 / 16 / 0 |
| Rust | 82 / 0 / 0 | 66 / 16 / 0 |

The [earlier helper losses](scan_restart.md#new-regressions) remain open. With 128 records and a hit at 191, prepared ratios to prior Metal Lang were 1.031 [0.964, 1.113] and 0.995 [0.950, 1.041] for 256-byte fields. At 4,096 bytes they were 1.006 [0.956, 1.058] and 1.015 [0.962, 1.069]. Both directions remain possible. The [buffer limit](scan_loops.md) still excludes the 16 MiB case.

## Method

The [inputs](scalar_slots.py) combine all [52 original cases](scan_restart.md) and [14 additional inputs](scan_loops.md) with two sizes for each public CPU operation. The [generator](generate.py) builds 4 KiB and 64 KiB inputs with seed 761937. The [oracle](oracle.py) supplies expected answers. Each record parser reused the previous Metal Lang, GCC, Clang and Rust binaries byte for byte. Historical keys use `Kern` for Metal Lang.

The [timer](measure.py) checked answers and exits across 401,800 program launches and 200,900 prepared controls. Each of the five input groups used two schedules per set, five warmup blocks and 240 measured blocks per input and mode. All 120 program orders appeared twice in measured blocks. The [analysis](two_fields.py) resamples blocks both singly and in groups of six. It retains the wider simultaneous 95% interval adjusted for every case and peer within each group and schedule. The two schedules and both order-specific medians must agree on direction.

The [controls](slot_results.py) compare three copies of Metal Lang and two copies of prior Metal Lang. A difference between identical Metal Lang images keeps all prepared comparisons open for that input. A prepared result against prior Metal Lang must also agree with both baseline copies. Every identical comparison stayed unresolved.

All 20 timing captures ran at low priority on logical CPU 10 of one Intel Core i9-14900HX, on AC in performance mode. All recorded CPU pressure and rising throttle counters. Three also recorded I/O pressure. Median system CPU activity ranged from 7.7% to 22.8%. Process and GPU readings were partial. Short-lived activity can escape the sampler. There was no wall meter and energy counters were unavailable. These are local development results. Compilation time, memory, energy and independent evaluation remain open.

## Replay

Recompute the intervals from the [raw samples](history/scalar_slots/samples.xz) with Python and NumPy.

```sh
python3 -m evaluation.micro.scalar_slots
python3 -m evaluation.micro.slot_results
python3 -m evaluation.micro.slot_counts
python3 -m unittest evaluation.micro.test_scalar_slots
```

The measured compiler started at bb46dab with only the two scalar access changes in `src/task.s` and `src/task_expr.s`. A [WebAssembly change](https://github.com/ParkerrDev/metal-lang/commit/261e0cfadfacb6bb8228ae92f03a21422e95c271) landed before publication. Both integrated compilers reproduced the ten optimized x86-64 images byte for byte. The compiler sizes and counts above refer to the original pair. GNU AS records the build directory in debug information, so another path can change the compiler hashes and file sizes. Each new run records its own hashes.

To reproduce that pair on Linux x86-64, start at the revision introducing this study. Set `$cpu` to an available logical CPU and assign fresh absolute paths on disk to `$prior`, `$candidate`, `$work` and `$out`. The record checks require the pinned compiler outputs and offline Cargo inputs. Tracing requires QEMU. Hardware counts require Linux perf with permission to read user instruction counters.

```sh
export CARGO_BUILD_JOBS=1 OPENBLAS_NUM_THREADS=1
mkdir "$prior" "$candidate"
git archive bb46dab | tar -xf - -C "$prior"
git archive HEAD | tar -xf - -C "$candidate"
git show bb46dab:src/wasm_batch.s > "$candidate/src/wasm_batch.s"
make -C "$prior" -j1 slop slop-cross
cd "$candidate"
make -j1 slop slop-cross
python3 -m evaluation.micro.scalar_slots --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.scalar_slots --export --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.slot_counts --collect "$cpu" --prior "$prior" --work "$work"
```

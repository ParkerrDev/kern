# Strided map reads on x86-64

The new Metal Lang batch reader improved **six of 43 prepared map inputs** and **two of 43 whole processes** over the previous batch reader. Both executables shrank by 16 bytes. The remaining time comparisons with that reader stayed unresolved.

The Metal Lang batch program finished sooner than the Clang, GCC and Rust builds on every map input in both modes on this laptop. Switching from scalar to batch calls made a much larger difference on repeated keys than the runtime change alone. The two [scalar losses to Clang](map_pairs.md) remain on record.

## What the source and executable show

The [scalar Metal Lang task](kernels.kn) builds the table with `put32s`, issues two `get32` calls per row and constructs the response in the task. Its [previous comparison](map_pairs.md) lost two prepared cases to Clang. The [batch version](bulk.kn) submits the same lookups through one `get32s` call. This is a source change. This study keeps the scalar executable as a separate comparator. The batch version had already beaten Clang on both zero inputs in the [earlier comparison](map_spans.md).

All programs insert every row in order, make both queries per row and return a one-byte hit flag and four-byte value for every query. The [C program](kernels.c) uses a 12-byte slot with a separate presence byte. Clang loads both queries together at 0x1e22, tests presence at 0x1e35, compares the stored key at 0x1e40 and advances and masks the index at 0x1e45 and 0x1e48. The first flag and value stores are at 0x1e63 and 0x1e6a. It shifts out the next query at 0x1e6f. The [Rust version](../../bench/rust/src/bin/micro.rs) allocates optional pairs and bounds the search by table length. The [manifest](history/map_stride/programs.json) identifies the exact process images for these offsets.

Metal Lang keeps eight-byte slots and a tag for key zero. If every key is at home, there is no need to probe neighbors. The old batch reader treated two query keys in every 16-byte row as a one-pair inner loop. It advanced the source by eight bytes at 0xf8c, exhausted the inner counter, added padding and started another row. The [updated reader](../../native/task/runtime.s) recovers the full stride at 0xe83. One loop processes all the pairs. The source step is the same when skipping a clean prefix of misses at 0xede, copying a repeated answer at 0xf12 or constructing a new answer at 0xf84.

The previous reader saved the query in XMM3 at 0xf3b and moved it back to RAX at 0xf31. Now it reads the eight-byte pair directly into RAX at 0xf81 after the result stores. The input and output must be distinct buffers. Equal adjacent queries can reuse the preceding ten bytes. While skipping an initial run of misses the reader still checks every destination pair, since it may contain nonzero data.

The new direct path reads each slot's two halves separately. The first two value loads are at 0xf42 and 0xf65. This trades a register copy and shift for an additional load. The zero tag still distinguishes an empty slot from a stored zero key with a zero value. For a displaced table the search algorithm is unchanged. Its vector pack moved from 0x1065 to 0x1058. Timing differences on displaced tables cannot be attributed to the new direct loop.

The [Lean model](../../proofs/DirectMap.lean) proves bounds and offsets for two-key rows, the result of the tag check with separate slot fields and equal replies for identical query words. [Guarded tests](../../tests/maps.c) check the emitted code with read-only, unaligned and page-ending inputs, short buffers, dirty output and the largest signed stride on a single row. The proofs do not verify the executable.

## Gains and unresolved comparisons

Each cell counts lower / unresolved / higher values for the new batch program against the named program. The last three columns cover whole processes. The [tests](test_map_stride.py) regenerate the counts from the [comparison table](history/map_stride/comparisons.csv).

| Inputs | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Prior | 6 / 37 / 0 | 2 / 41 / 0 | 42 / 1 / 0 | 0 / 43 / 0 | 0 / 43 / 0 |
| Map | Flat | 0 / 43 / 0 | 0 / 43 / 0 | 42 / 1 / 0 | 0 / 43 / 0 | 0 / 43 / 0 |
| Map | Scalar | 43 / 0 / 0 | 41 / 2 / 0 | 42 / 1 / 0 | 0 / 43 / 0 | 0 / 42 / 1 |
| Map | Clang | 43 / 0 / 0 | 43 / 0 / 0 | 34 / 1 / 8 | 0 / 43 / 0 | 43 / 0 / 0 |
| Map | GCC | 43 / 0 / 0 | 43 / 0 / 0 | 36 / 1 / 6 | 0 / 43 / 0 | 43 / 0 / 0 |
| Map | Rust | 43 / 0 / 0 | 43 / 0 / 0 | 41 / 1 / 1 | 14 / 29 / 0 | 43 / 0 / 0 |
| Other | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 13 / 1 |
| Other | Flat | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Scalar | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Rust | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

All time comparisons with Flat stayed open. The two groups each compared the program with its own duplicate in 114 input and mode combinations. All 228 comparisons stayed open. Against Scalar, the only unresolved map timings were whole processes with 4 KiB and 64 KiB inputs.

Each pair below gives the two prepared-time ratios in schedule order, dividing the new batch time by the indicated comparator's time. Brackets give that schedule's simultaneous interval.

| Input | Compared with | First schedule | Second schedule |
| --- | --- | ---: | ---: |
| zero1 | Scalar | 0.518 [0.499, 0.536] | 0.520 [0.503, 0.537] |
| zero1 | Clang | 0.719 [0.699, 0.739] | 0.714 [0.689, 0.740] |
| zero1 | Prior | 1.001 [0.955, 1.044] | 1.010 [0.967, 1.048] |
| zero32 | Scalar | 0.544 [0.530, 0.559] | 0.540 [0.528, 0.553] |
| zero32 | Clang | 0.799 [0.770, 0.826] | 0.805 [0.782, 0.831] |
| zero32 | Prior | 0.994 [0.968, 1.022] | 0.997 [0.969, 1.027] |
| absent | Prior | 0.948 [0.906, 0.990] | 0.949 [0.917, 0.977] |
| vary | Prior | 0.943 [0.919, 0.967] | 0.935 [0.907, 0.967] |
| chain | Prior | 0.971 [0.954, 0.993] | 0.970 [0.951, 0.987] |
| random | Prior | 0.979 [0.960, 0.997] | 0.980 [0.965, 0.998] |

The six prepared gains against Prior were `absent`, `chain`, `one`, `random`, `small` and `vary`. Only `chain` and `random` also improved from launch through exit. Both use displaced tables. A code layout change can affect these timings independently of the direct-path changes. This experiment does not isolate its effect.

## Program size and verification

The batch process image shrank from 12,726 to 12,710 bytes. Flat used 12,722 bytes. The prepared images added 299 bytes to each. The scalar process still uses 12,414 bytes, 296 fewer than the new batch implementation. The unoptimized x86-64 batch images also shrank by 16 bytes. Cross compiler text shrank from 305,253 bytes to 305,238.

After integration with `ab98ddc`, both compilers reproduced the optimized x86-64 batch and scalar programs byte for byte. The scalar images and both AArch64 profiles were unchanged. The [output checks](test_map_stride.py) matched all 57 study inputs plus six boundary requests in each profile for both Metal Lang sources on native x86-64 and emulated AArch64. The boundary requests include zero rows and incomplete records. These 504 checks do not establish AArch64 speed.

## Coverage and measurement

The [collector](map_stride.py) builds three Metal Lang compilers from `ceafe46`. They differ only in the x86-64 task runtime. Prior uses the previous batch reader. Flat changes the loop and how it saves the preceding pair, but keeps the previous single slot load and shift. Metal Lang adds separate key and value reads. Scalar uses the original scalar task with the new compiler. Check is a byte-identical copy of the new batch executable. Both prior batch images, both scalar images and all six C and Rust images match the [preceding manifest](history/map_pairs/programs.json).

Metal Lang uses `--io --no-solver --target x86_64 --opt`. Clang 23.1.5 and GCC 16.2.1 compile the same C17 source at `-O3`. Rust 1.99.0 uses the locked release build. Data representation, allocation, initialization, reuse and code placement differ. Each timed launch checks success, an empty diagnostic stream and every output byte.

The 37 previous map inputs and 14 inputs from seven other operations are unchanged. Six additional map inputs were absent from exploration. All six cycle through 4,096 insertion keys and use pseudorandom values. A separate dictionary calculation checks the expected bytes against the oracle.

| New input | Query pattern |
| --- | --- |
| `repeat` | Same two distinct nonzero keys on every row |
| `vary` | Key zero in alternating positions alongside a changing key |
| `leading` | All misses until the last three pairs, which hit |
| `absent` | Two missing keys that share a home, including key zero |
| `changed` | One key changes every 13 rows and the other changes around multiples of 17 |
| `offset` | Groups of five repeated pairs with one hit and one miss, three initial padding bytes |

Four short exploratory comparisons on 26 inputs informed the changes. None contributes estimates. One variant bypassed a boundary check after wrapping a full table. It passed the timed inputs in a pilot but failed the broader map tests, so it was excluded. A four-slot search showed mixed results on short and long chains. The published runtime keeps the existing eight-slot search.

Prepared time includes synchronization, insertion, queries and reply construction. Process time includes startup and I/O. One group compares Metal Lang with Prior, Scalar, Flat and Check. The second compares Metal Lang with Clang, GCC, Rust and Check. Each group has two seeded schedules, with equal-length executable names and reversed assignments for the second schedule. Each input and mode gets five warmup blocks and 120 measured blocks per schedule, using every order once in the measured blocks. The [archive](history/map_stride/samples.xz) holds 285,000 launches, including 11,400 warmups. The raw runner calls the batch candidate `Kern`.

The [estimator](two_fields.py) takes geometric means of paired time ratios. For each schedule it computes simultaneous 95% intervals over 456 comparisons, resampling single blocks and groups of six and taking the outer endpoints. A direction requires both intervals and both order-specific medians in each schedule to agree. If either group separates the identical copies, every time comparison for that case and mode stays open. The [table](history/map_stride/comparisons.csv) contains 912 rows and 798 distinct comparisons including controls. There is no joint correction across groups, pilots or revisions.

## Instructions and memory

The [counter runner](stride_counts.py) used separate passes for Linux perf and native `wait4`. Each pass covered 1,824 complete program runs and 40 builds. Every command ran four times with alternating order. The user instruction counter had to be active without multiplexing. A direction for instructions or minor faults requires disjoint ranges and overlapping readings for the byte-identical control. These are descriptive counts.

The timing runner's `maxrss_kib` is excluded. For example, every one of the 71,250 launches in seed 31789981 reported 12,095,032 KiB. The [previous control](map_pairs.md) showed that these readings can follow the Python parent. This study uses the same [small native launcher](../observe/meter.c) and checks touches of 0, 1, 4 and 16 MiB before and after the memory pass. A direction for peak resident size requires overlapping duplicate ranges, every reading above the highest zero control and a gap larger than twice the largest absolute difference between control peak and touched size. This is a diagnostic threshold.

The zero control reached 1,556 KiB. The largest discrepancy was 1,688 KiB, so a gap had to exceed 3,376 KiB. Only 14 comparisons with Rust cleared the peak memory rule. On `zero1`, for instance, both Metal Lang readers used 2,640 KiB and Clang used 4,192 to 4,196 KiB. That comparison stays open. No run or build recorded a major fault. The new batch program had more minor faults than Scalar on `64` and more than Prior on `checked_add_loop-4096`.

On `vary` the new reader retired 2,851,417 to 2,851,418 user instructions against 3,310,168 to 3,310,170 for Prior. Short chains remain costly. On `2` Metal Lang retired about 8.27 million instructions, above Clang's 4.73 million, GCC's 5.81 million and Rust's 8.06 million. All 14 non-map controls retired more instructions than Scalar.

Building the process image took 329,435 to 329,436 instructions against 329,463 for Prior. The prepared build took 355,023 to 355,024 against 355,051 to 355,053. All these builds fell below the peak memory control floor. The study did not measure comparative build times.

## Replaying the intervals with less memory

The original schedules use the [full estimator](two_fields.py). For each block size and seed it forms a matrix of 1,094,400 draws by 456 comparisons. One double-precision matrix takes 3,992,371,200 bytes before temporary copies or weights. The [bounded replay](bounded_replay.py) generates the same draws in groups of 4,096, retaining the 60 lowest and 61 highest values in each column, including ties. Any discarded value already has enough neighbors on either side to exclude it from both tails, even after more draws. The largest combined ratio matrix has 4,217 rows and takes 15,383,616 bytes. These sizes cover only the ratio arrays.

Replay must reproduce every point estimate, interval endpoint, order median and verdict from the full calculation exactly. Use `--reference` to run the original estimator with its large allocations.

## Measurement conditions

The four timing captures recorded 751 host samples on an Intel Core i9-14900HX with AC power and the performance profile. Timing ran at low priority on logical CPU 10 with local verification sharing the machine on CPU 6. Across schedules, median CPU use ranged from 13.1% to 19.5% and median RAM use from 38.0% to 39.6%. All four saw CPU pressure, I/O pressure and rising throttle counters. Seed 31789981 also recorded memory pressure peaking at 11.7% of a sampling interval. The schedule stays in the comparison. GPU and process visibility was partial and short-lived processes could escape sampling. Energy counters were unavailable and there was no wall meter. The public archive contains numeric summaries and trace hashes. Other machines, other implementations, energy, independent evaluation and acceptance remain open.

## Reproduction

Use the revision introducing this study on Linux x86-64. Python with NumPy can replay the archive without the original compilers. The native check builds both Metal Lang sources with each optimization profile. It uses QEMU user emulation for AArch64.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.stride_results
python3 -m unittest evaluation.micro.test_map_stride
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_stride
```

To inspect or run the complete batch source independently, generate the task from the pinned scalar task and the small replacement lookup procedure. The executable takes an operation name as its sole argument and reads one binary [request](kernels.kn) on standard input.

```sh
python3 -c 'from evaluation.micro.bulk import source; print(source(), end="")' > build/batch.kn
./metallang-cross build build/batch.kn --io --no-solver --target x86_64 --opt -o build/batch
./metallang-cross audit build/batch
```

For a fresh capture use the recorded toolchains, an offline Cargo cache, 4 KiB pages and permission to count user instructions with perf. Choose new absolute disk paths for `prior`, `work` and `out`, and make at least two logical CPUs available. Set `cpu` to one of them. The last command compares the new builds with the published hashes. GNU as records its working directory, so this comparison omits compiler debug records. It compares the task programs in full. The original measured compiler hashes are preserved.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
mkdir "$prior"
git archive ceafe46 src native Makefile | tar -xf - -C "$prior"
python3 -m evaluation.micro.map_stride "$work" --prior "$prior" --collect "$cpu"
python3 -m evaluation.micro.stride_results --work "$work" --archive "$out" --collect "$cpu"
python3 -m evaluation.micro.stride_results --verify-build "$work"
```

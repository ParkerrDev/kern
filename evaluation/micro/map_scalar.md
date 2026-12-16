# Checked words and scalar map lookups on x86-64

Metal Lang finished faster than its previous version on **24 of 31 prepared map inputs** and **22 of 31 whole processes**. It slowed down on groups of 33 colliding keys in both modes. The remaining comparisons stayed unresolved. Both executables shrank by 72 bytes. All three peers finished later on every map input from launch through exit. Clang still beat Metal Lang on two prepared inputs.

## What the programs do

Each program inserts the same rows in order, looks up two keys per row and writes the complete reply. The [Metal Lang source](kernels.kn) uses batch insertion followed by scalar lookups with a default of -4294967296. The high half distinguishes misses from every possible 32-bit value. The scalar loop writes each hit flag and value and can leave a pair of misses in fresh zeroed storage. The [batch lookup](map_spans.md) is a separate implementation. Its two images stayed byte for byte identical.

The [C program](kernels.c) stores a presence byte alongside a key and a value in a 12-byte slot. In Clang's process image the first query compares a key at 0x1e40, advances at 0x1e45, masks at 0x1e48 and checks presence at 0x1e53. The [Rust program](../../bench/rust/src/bin/micro.rs) allocates a table of optional pairs, fills it with empty slots and bounds the probe by its length. Metal Lang has eight-byte slots and records the location of key zero separately. The [manifest](history/map_scalar/programs.json) pins the source and image hashes for all offsets below.

In the previous Metal Lang process, the key read at 0xd59 used separate checks for signed addition overflow and unsigned bounds. The compiler saved the key on the stack at 0xd7e and restored it at 0xd8c, then checked that a 32-bit load fit in 32 bits. The second collision loop advanced and masked the index at 0xe86 and 0xe88. The reply writer spilled an operand of the bitwise AND and checked the width of a masked value again.

The updated program checks the offset once at 0xd64. The unsigned comparison catches overflow for a frame value plus a nonnegative signed byte. A store still checks overflow before running the value expression. The key goes to RDX at 0xd78 and the literal default to R10 at 0xd7b. A computed default still runs before a wide key is rejected. A complete zero-extending load or recognized low mask can discharge the width check on either native target. On x86-64 the writer reads the right operand directly at 0xe96, shifts a frame value in RCX at 0xeb5 and loads the masked payload straight into EAX at 0xefb.

For key zero the x86-64 reader decrements the tag and tests its sign at 0xde8. A nonzero key without displacement needs one home slot. For a displaced table, the loop walks from home to the end and then from zero up to home. The second lookup increments the index at 0xe5d and compares it with the current end at 0xe5f. A zero low half is vacant unless the tag identifies that slot. The reader loads a value on a match. The [Lean model](../../proofs/DirectMap.lean) checks the tag, probe order, stopping condition and width bounds. [Native tests](../../tests/direct_map.py) and [guarded tables](../../tests/maps.c) check the emitted code. The proofs do not cover machine instructions.

## Gains and losses

Each time column counts faster / unresolved / slower results for the combined change. The final column counts lower / unresolved / higher user instruction totals for whole processes. The first three comparisons use the same Metal Lang task source. Lower changes only the compiler's expression handling. Probe changes only the runtime lookup. Prior uses neither change.

| Compared with | Prepared | Launch through exit | Instructions |
| --- | ---: | ---: | ---: |
| Prior | 24 / 6 / 1 | 22 / 8 / 1 | 31 / 0 / 0 |
| Lower | 7 / 19 / 5 | 5 / 23 / 3 | 30 / 0 / 1 |
| Probe | 28 / 3 / 0 | 27 / 4 / 0 | 31 / 0 / 0 |
| Clang | 28 / 1 / 2 | 31 / 0 / 0 | 4 / 0 / 27 |
| GCC | 30 / 1 / 0 | 31 / 0 / 0 | 5 / 0 / 26 |
| Rust | 31 / 0 / 0 | 31 / 0 / 0 | 16 / 0 / 15 |

The [comparison table](history/map_scalar/comparisons.csv) retains each schedule and interval, including every loss. Ratios below one favor Metal Lang. The selected rows show the spread across the four schedules against Prior. Brackets span the lowest lower bound and highest upper bound, without pooling the measurements.

| Input | Prepared ratios | Range of interval endpoints |
| --- | ---: | ---: |
| One key, all queries and values equal zero (`zero1`) | 0.708 to 0.717 | [0.690, 0.730] |
| 32 keys, all queries and values equal zero (`zero32`) | 0.722 to 0.727 | [0.705, 0.742] |
| 65,536-byte packet body | 0.882 to 0.896 | [0.818, 0.930] |
| Two keys per group | 0.942 to 0.947 | [0.924, 0.958] |
| 33 keys per group | 1.033 to 1.036 | [1.012, 1.057] |
| 64 keys per group | 0.940 to 0.946 | [0.918, 0.966] |

On groups of 33 keys the whole-process ratios against Prior were 1.021 to 1.034. Metal Lang retired 39,674,686 to 39,674,688 user instructions there, down from 44,848,583 to 44,848,585. The time loss survived the reduction in instructions. Keeping the previous runtime with the new lowering was faster than the combination on groups of 31 and 33 and on wraparound in both modes. It was also faster after preparation on mixed and sparse collisions. These comparisons do not separate code placement, branch behavior and memory effects.

On `zero1` and `zero32` every query asks for key zero and every inserted value is zero. Clang still led the prepared comparison by a wide margin. Metal Lang took 1.386 and 1.388 times as long on the first input and 1.485 and 1.473 times as long on the second. Metal Lang retired about 6.83 and 6.70 million instructions respectively against 3.39 million in Clang on each. The prepared result stayed open against Clang on groups of two and against GCC on `zero32`.

The compiler changes also affect code outside map lookups. On 14 other inputs across seven operations, timing against Prior stayed unresolved in both modes. Metal Lang retired fewer user instructions than Prior on all 14 and more than Lower on all 14. Metal Lang finished faster than each of the three peers on those inputs in both modes. These controls cover only two sizes per operation.

## Measurement and limits

The [collector](map_scalar.py) builds the four Metal Lang compilers from `4ededf6` plus the indicated files. The process executable shrank from 12,446 to 12,374 bytes and the prepared image from 12,745 to 12,673. The measured cross compiler's text grew from 300,092 to 300,534 bytes. Metal Lang used `--io --no-solver --target x86_64 --opt`. GCC 16.2.1 and Clang 23.1.5 compiled the same C17 source with `-O3`. Rust 1.99.0 used the locked release build. Both reference C builds, Rust, Prior and the batch images match the [earlier manifest](history/map_spans/programs.json). Allocation, initialization, data representation and code layout differ.

The 25 earlier map inputs are unchanged. Six new 1 MiB bodies group keys in runs of 3, 4, 5, 16, 31 and 33 at each home slot. Each of 65,536 rows makes one hit and one miss in random order, with the same home for a chosen key and its high-bit miss. An independent dictionary result must match the oracle. These six inputs were absent from the exploratory runs. Short pilots informed the implementation and contribute no estimates. One pilot exposed a crash from overwriting the home index before the key comparison. The corrected version reads both words before replacing the index. Every timed launch checks exit status, an empty error stream and every output byte.

Prepared timing includes synchronization, insertion, queries and constructing the reply. Process timing includes startup, input and output as well. The [archive](history/map_scalar/samples.xz) contains 225,000 launches including 9,000 warmups. Each group has two seeded schedules with equal-length names and reversed slot assignments. After five warmup blocks per input and mode, every ordering of the five programs runs once over 120 blocks. The first group pairs Metal Lang with Prior, an identical copy, Lower and Probe. The second pairs Metal Lang with Prior, Clang, GCC and Rust. The raw runner retains its historical label `Kern` for Metal Lang.

The [estimator](two_fields.py) takes the geometric mean of paired time ratios and resamples single blocks and groups of six. It keeps the wider endpoints of simultaneous 95% intervals over 360 comparisons per group and schedule. Both schedules' intervals and both order-specific medians in each must agree on direction. A separated identical copy vetoes a result for that input and mode. All 90 such comparisons stayed open. Both groups must agree for Prior, so the 720 table rows count as 630 distinct comparisons. There is no joint correction across groups or design iterations.

[Linux perf](map_scalar_results.py) recorded 1,440 whole processes and 40 Metal Lang builds. Each set has four nonmultiplexed readings in alternating order. A direction requires disjoint ranges and overlapping ranges for identical controls. These are descriptive counts. Building the process image took 369,302 user instructions against 369,372 to 369,373 for Prior. The prepared build took 394,890 against 394,960 to 394,962. These counts do not establish a compile-time speedup.

After integration with `4cceb52`, both Metal Lang compilers reproduced the timed x86-64 scalar programs and the unchanged batch programs byte for byte. The integrated cross compiler has 300,592 bytes of text. Its build costs were not measured. Compared with Prior, both optimized AArch64 scalar images shrank by 32 bytes. The unoptimized AArch64 images stayed identical and the unoptimized x86-64 images grew by four bytes. In [separate output checks](test_map_scalar.py), the integrated compiler's optimized and unoptimized process programs matched all 45 reference replies on x86-64 and under AArch64 emulation. These checks do not measure AArch64 performance.

The four local timing captures recorded 459 host samples on an Intel Core i9-14900HX with AC power and the performance profile. Runs used low priority on logical CPU 10. Local verification ran on CPU 6 during part of collection. Median CPU utilization by capture ranged from 12.5% to 19.5% and RAM use from 37.8% to 41.2%. Every timing capture saw CPU and I/O pressure and rising throttle counters. GPU and process visibility was partial. Short processes could escape sampling, energy counters were unavailable and there was no wall meter. The archive retains numeric summaries and trace hashes. Independent evaluation, other processors, memory use, energy and other implementations remain open.

## Replay

Use Python with NumPy to recompute intervals, validate counter records and compare the regenerated table.

```sh
export OPENBLAS_NUM_THREADS=1
python3 -m evaluation.micro.map_scalar_results
python3 -m unittest evaluation.micro.test_map_scalar
```

To check the current compiler on both native targets with QEMU user emulation for AArch64, run the following from the repository root.

```sh
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_scalar
```

For a new capture, use the revision introducing this study on Linux x86-64, the recorded toolchains, an offline Cargo cache and permission to count user instructions with perf. Set `prior`, `work` and `out` to new absolute paths on disk and `cpu` to an available logical CPU.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
mkdir "$prior"
git archive 4ededf6 src native Makefile | tar -xf - -C "$prior"
python3 -m evaluation.micro.map_scalar "$work" --prior "$prior" --collect "$cpu"
python3 -m evaluation.micro.map_scalar_results --work "$work" --archive "$out" --collect "$cpu"
```

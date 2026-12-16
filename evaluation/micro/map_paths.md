# Two experiments with batched map operations

The combined x86-64 changes reduced prepared time on **5 of 15 inputs** relative to the unchanged batch implementation. Four also improved from launch through exit. The other comparisons with that implementation stayed unresolved. The combined executable grew by 68 bytes. A long collision chain ran faster with either change alone. Both changes remain experiments.

## Why test another program?

The [scalar program](kernels.kn) issued two checked lookups per record and constructed each reply in the task. On a [64 KiB input](scalar_slots.md#hardware-counts) it executed more instructions than GCC and Clang. The [batch program](bulk.kn) passes all the records to `put32s` and `get32s`. This changes the Metal Lang source. The scalar result stands.

Clang's [C source](kernels.c) checks a separate presence byte and probes on a collision. Its x86-64 image tests presence at 0x1daf on insertion and at 0x1e53 and 0x1e81 for the two queries. The first result goes to the output at 0x1e63 and 0x1e6a. Metal Lang packs each key and value into one eight-byte slot. A separate tag distinguishes a stored zero key with value zero from an empty slot.

The [insertion patch](history/map_paths/rows.patch) handles empty slots and replacements at the initial index until the first collision. At that point the original loop retries the same row, preserving the order of replacements and the successful prefix when the table fills.

The [query patch](history/map_paths/pairs.patch) uses the row stride as the loop step when each padded row has one pair of keys. The program still checks the input and output spans before access. Two independent 32-bit loads replace a 64-bit load, register copy and shift when reading a slot outside a probe chain. This saves one instruction per such lookup but adds a load.

## Timing the changes

Four Metal Lang runtimes compiled the same batch source. In the [data](history/map_paths/programs.json), `Bulk` is the baseline, `Rows` changes insertion, `Pairs` changes queries, and `Kern` combines them. `Same` is a byte-identical copy of the combined executable. The process images were 12,742, 12,802, 12,750 and 12,810 bytes respectively. Each prepared image added 299 bytes.

The table shows all five resolved prepared comparisons with the batch baseline. Each entry gives the geometric mean of the paired time ratios and its interval. Lower values favor the combined runtime.

| Input | First schedule | Second schedule | Launch through exit |
| --- | ---: | ---: | --- |
| Clusters | 0.977 [0.966, 0.988] | 0.971 [0.962, 0.981] | Faster |
| 4,096 hot keys | 0.964 [0.947, 0.987] | 0.961 [0.947, 0.975] | Faster |
| One key | 0.956 [0.944, 0.969] | 0.956 [0.942, 0.971] | Faster |
| 32 keys | 0.951 [0.932, 0.967] | 0.954 [0.940, 0.967] | Faster |
| One zero key and zero values | 0.956 [0.936, 0.981] | 0.948 [0.930, 0.968] | Unresolved |

On the long chain, prepared ratios against insertion alone were 1.014 [1.001, 1.030] and 1.020 [1.010, 1.030]. Against the query change alone they were 1.018 [1.004, 1.036] and 1.017 [1.002, 1.031]. Insertion alone also beat the combination on clustered and unaligned prepared inputs, and from launch through exit on clusters and the long chain. These comparisons show why testing only the complete change against the original would miss regressions.

## Comparisons with other programs

For each peer, the counts give faster / unresolved / slower timings, and lower / unresolved / higher user instruction counts for the combination. GCC and Clang compile the same C source.

| Peer | Launch through exit | Prepared | Instructions |
| --- | ---: | ---: | ---: |
| Unchanged batch Slop | 4 / 11 / 0 | 5 / 10 / 0 | 12 / 1 / 2 |
| Insertion only | 2 / 11 / 2 | 3 / 9 / 3 | 11 / 1 / 3 |
| Query only | 0 / 15 / 0 | 1 / 13 / 1 | 12 / 1 / 2 |
| Scalar Slop | 14 / 1 / 0 | 15 / 0 / 0 | 14 / 1 / 0 |
| GCC | 15 / 0 / 0 | 15 / 0 / 0 | 14 / 1 / 0 |
| Clang | 15 / 0 / 0 | 15 / 0 / 0 | 14 / 1 / 0 |
| Rust | 15 / 0 / 0 | 15 / 0 / 0 | 14 / 1 / 0 |

On the 64 KiB input the combination retired 188,310 to 188,311 instructions. Unchanged batch Metal Lang retired 233,296 to 233,297, Clang 287,364 to 287,392 and scalar Metal Lang 667,229 to 667,230. Prepared ratios against Clang were 0.649 [0.632, 0.665] and 0.648 [0.621, 0.676]. Against unchanged batch Metal Lang they were 0.982 [0.959, 1.013] and 0.969 [0.941, 0.999]. The first interval includes one. The timing advantage over Clang cannot be attributed to these patches alone.

Linux perf counted retired user instructions over the whole process, including startup. Each of nine executables ran four times per input in alternating forward and reverse order. The [counter check](slot_counts.py) requires one active event with full reported running time. The decision compares the observed ranges without a significance test. On the all-hit input the combination retired 2,896,863 to 2,896,864 instructions and its identical copy retired 2,896,862 each time. All count comparisons for that input remain open. On the long chain and the unaligned input, even the lowest combined count exceeded the highest unchanged batch count by 55 and 56 instructions respectively.

## Method

The [runner](map_paths.py) uses the [13 earlier batch inputs](bulk.md) and the 4 KiB and 64 KiB map inputs from the scalar study. Every program inserts all records in order, answers both queries per row in order and emits the full reply. A hit with a zero value remains distinct from a miss. Each timed trial checked the exit, empty error stream and complete oracle answer.

One group compared the four Metal Lang runtimes and the duplicate. A second compared the combined batch program with scalar Metal Lang, Clang, GCC and Rust. The four comparison programs matched the scalar study images byte for byte in both modes. All 147,000 timed launches remain in the [archive](history/map_paths/samples.xz). Each group used two schedules with reversed file assignments and equal-length executable names. Each schedule ran five warmup blocks and 240 measured blocks, with all 120 program orders used twice per input and mode. Prepared timing includes synchronization, insertion, lookup and reply construction. Whole-process timing includes startup, input and output.

The [estimator](two_fields.py) resamples single blocks and groups of six. It keeps the wider simultaneous 95% interval across 120 comparisons per group and schedule. Both intervals and both order-specific medians in each schedule must agree on direction. The [analysis](map_path_results.py) would leave a comparison unresolved if identical programs differed for that input and mode. All 30 duplicate timing comparisons stayed unresolved. The [full table](history/map_paths/comparisons.csv) includes all 240 comparisons, including controls.

All four timing captures and the hardware capture ran at low priority on logical CPU 10 of an Intel Core i9-14900HX, on AC power in performance mode. Median system CPU activity across timing runs ranged from 13.7% to 17.8%. Every capture recorded CPU pressure and rising throttle counters. Short-lived processes could escape observation. Process and GPU readings were partial, energy counters were unavailable and there was no wall meter. These are local development results. Other toolchains, other machines, compilation cost, energy and independent evaluation remain open.

The [map tests](../../tests/maps.py) ran on all four versions on x86-64 and emulated AArch64. The [guard-page checks](../../tests/maps.c) now include one pair per row with zero to three padding bytes. They exercise the transition from skipped misses to the first write, including stale output and hits with zero values. Each test compiler matched its timed counterpart after stripping debug information and symbols.

## Replay

Recompute the estimates from the published samples with Python and NumPy.

```sh
python3 -m evaluation.micro.map_path_results
python3 -m unittest evaluation.micro.test_map_paths
```

To collect fresh data on Linux x86-64, start at the revision introducing the study. Use the scalar study toolchains, an offline Cargo cache, GNU patch and permission to measure user instructions with Linux perf. Choose an available logical CPU and fresh absolute paths on disk for the three directories. The runner checks compiler inputs before applying the patches to private copies.

```sh
export CARGO_BUILD_JOBS=1 OPENBLAS_NUM_THREADS=1
mkdir "$prior"
git archive 6281c31 src native Makefile | tar -xf - -C "$prior"
python3 -m evaluation.micro.map_paths "$work" --prior "$prior" --collect "$cpu"
python3 -m evaluation.micro.map_path_results --work "$work" --archive "$out" --collect "$cpu"
```

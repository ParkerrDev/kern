# Shorter probe loops for x86-64 maps

Metal Lang's batch reader ran faster on **10 of 25 inputs** after preparation and **8 of 25** from launch through exit. The remaining comparisons with the previous reader stayed unresolved. Each executable shrank by 16 bytes. The scalar program stayed byte for byte the same. An earlier writer experiment sped up some batch cases but slowed two scalar cases, so the compiler keeps the previous insertion code.

## What changed in the loop

The [C program](kernels.c) checks a presence byte, compares a key, then advances by one and masks the index on each collision. In Clang's process image the first query compares the key at 0x1e40, advances at 0x1e45, masks at 0x1e48 and tests presence at 0x1e53. Each slot occupies 12 bytes. The [Rust program](../../bench/rust/src/bin/micro.rs) bounds each probe by the table length, uses an optional key and value pair, allocates a table and fills it with empty slots.

Metal Lang's [batch program](bulk.kn) uses eight bytes per slot and a separate tag for key zero. As before, a table with no displaced keys takes a direct path. When a key has been displaced, the [reader](../../native/task/runtime.s) first checks the requested home slot. A mismatch used to require a mask and a choice of endpoint on each scalar step, followed by a count of slots left in the run. The previous eight-slot loop incremented the index at 0x1082 and subtracted eight from that count at 0x1085 before comparing it with eight.

The new loop walks from home to the end of the table, then from zero up to home. It computes the last legal vector start once per span. A signed comparison rules out eight-slot loads when that limit is negative. The loop now adds eight at 0x1071, compares the index with the limit at 0x1074 and branches at 0x1077. It handles the tail one slot at a time. Packing two four-lane masks preserves the order of the first equal or zero key. The scalar path rechecks the tagged slot because key zero can hold any value. All offsets here refer to the process binaries in the [manifest](history/map_spans/programs.json).

The [Lean model](../../proofs/DirectMap.lean) proves the correspondence with a circular probe, the full-cycle bound and the signed limit calculation under the storage bound. It also checks the writer's four-slot reservation. The [native guards](../../tests/maps.c) test the assembled helpers with inaccessible pages, zero and nonzero payloads and every starting slot at power-of-two capacities from 1 through 64. The proofs cover the model. Assembly and instruction selection still rely on testing.

## Comparison with the previous reader

The table includes every resolved prepared result against the previous batch implementation. Ratios are geometric means of paired times, with lower values favoring the new reader. Each schedule has its own simultaneous interval. The number on a grouped input is the number of keys assigned to each starting slot, with a shorter final group when needed.

| Input | First schedule | Second schedule | Launch through exit |
| --- | ---: | ---: | --- |
| Clusters | 0.929 [0.918, 0.943] | 0.932 [0.923, 0.942] | Faster |
| Long chain | 0.982 [0.966, 0.995] | 0.984 [0.973, 0.998] | Unresolved |
| Wraparound | 0.949 [0.930, 0.967] | 0.954 [0.942, 0.970] | Faster |
| 2 | 0.968 [0.954, 0.981] | 0.965 [0.954, 0.974] | Unresolved |
| 7 | 0.963 [0.951, 0.976] | 0.961 [0.950, 0.971] | Faster |
| 8 | 0.964 [0.952, 0.979] | 0.966 [0.956, 0.976] | Faster |
| 9 | 0.936 [0.924, 0.947] | 0.943 [0.932, 0.953] | Faster |
| 15 | 0.934 [0.925, 0.942] | 0.936 [0.923, 0.949] | Faster |
| 17 | 0.943 [0.931, 0.955] | 0.937 [0.919, 0.952] | Faster |
| 64 | 0.958 [0.943, 0.977] | 0.957 [0.944, 0.971] | Faster |

## Why the writer stayed unchanged

Five short exploratory runs on 13 inputs informed the design. They lacked host traces and played no part in the reported estimates. The [first experiment](map_spans.py) measured the changed reader together with a [four-slot insertion change](history/map_spans/writer.patch). That writer zeroed a SIMD register once per batch and reserved each group by subtracting four before entering it. It saved another four bytes. With this combination the batch program improved on 13 prepared inputs and 12 whole-process inputs against the previous batch implementation.

The same writer also moved the scalar program's lookup loop from 0xe78 to 0xe74. Its instructions there were unchanged. This association does not isolate alignment as the cause. The scalar version improved on four prepared inputs and three whole-process inputs, but two regressions occurred in both modes.

| Scalar input | Prepared ratio, first schedule | Prepared ratio, second schedule | Process ratios |
| --- | ---: | ---: | ---: |
| 64 keys per group | 1.055 [1.044, 1.068] | 1.053 [1.041, 1.063] | 1.045, 1.044 |
| Wraparound | 1.081 [1.068, 1.090] | 1.079 [1.068, 1.089] | 1.068, 1.073 |

In the [follow-up](map_reader.py), restoring the writer cost some batch speed. The reader alone lost to the combination on the long chain, random keys and the unaligned input in both modes, plus sparse collisions after preparation. It also lost to the [earlier insertion and query experiment](map_paths.md) on four prepared inputs with repeated keys and one whole-process input. Starting with vector probes instead of a scalar check gave mixed results in the first experiment. It beat the combination on six prepared inputs and lost on six. There was no direct pairing between that variant and the final reader.

## Batch and scalar results

Counts in each time column are faster / unresolved / slower. The last column gives lower / unresolved / higher retired user instructions for full processes. The first three rows compare the reader with other Metal Lang implementations of the same batch source. Clang and GCC compiled the same C program.

| Slop program | Compared with | Prepared | Launch through exit | Instructions |
| --- | --- | ---: | ---: | ---: |
| Batch | Previous batch | 10 / 15 / 0 | 8 / 17 / 0 | 25 / 0 / 0 |
| Batch | Experimental writer included | 0 / 21 / 4 | 0 / 22 / 3 | 13 / 0 / 12 |
| Batch | Earlier insertion and query patches | 9 / 12 / 4 | 6 / 18 / 1 | 13 / 0 / 12 |
| Batch | Clang | 25 / 0 / 0 | 25 / 0 / 0 | 19 / 0 / 6 |
| Batch | GCC | 25 / 0 / 0 | 25 / 0 / 0 | 22 / 0 / 3 |
| Batch | Rust | 25 / 0 / 0 | 25 / 0 / 0 | 24 / 0 / 1 |
| Scalar | Clang | 18 / 3 / 4 | 24 / 1 / 0 | 2 / 0 / 23 |
| Scalar | GCC | 23 / 0 / 2 | 25 / 0 / 0 | 3 / 0 / 22 |
| Scalar | Rust | 24 / 0 / 1 | 25 / 0 / 0 | 8 / 0 / 17 |

The [scalar program](kernels.kn) uses the same batch insertion but issues two individual queries per row. After preparation it lost to Clang on groups of two, the unaligned input and both inputs that store zero values and query only key zero. The latter two also lost to GCC. With 32 keys and zero values the scalar program took 2.039 and 2.040 times Clang's time. Groups of two lost to Rust by about 3%. The new batch executable is 12,726 bytes and the unchanged scalar one is 12,446 bytes in process mode. Prepared timing adds 299 bytes to each.

The [full table](history/map_spans/comparisons.csv) has 1,150 comparisons. `Reader` and `Bulk` are the new and previous batch programs. `Batch` includes the rejected writer, `Vector` starts with vector probes and `Combined` uses the two earlier patches. `Scalar` and `Single` use the scalar source with the previous and experimental writers. The duplicates of Reader, Batch and Single are Check, Copy and Twin. OriginalCopy is a rebuild of Scalar using the new compiler. All 200 identical timing comparisons stayed unresolved.

## Retired instructions

[Linux perf measurements](map_span_results.py) covered 1,400 full processes and 72 Metal Lang builds on one logical CPU. Each group ran four times, reversing order on alternate passes. Only nonmultiplexed user instruction readings count. The [records](history/map_spans/programs.json) include each reading. Ranges must be disjoint and the identical control ranges must overlap to establish a direction. This is a descriptive check with four readings, without a confidence interval.

On clusters, the new batch program retired 13,175,412 to 13,175,413 instructions against 14,150,516 to 14,150,520 previously. On hits the difference was only a few instructions. The new program still retired more instructions than all three peers on groups of two, more than both C builds on sparse and random keys, and more than Clang on the base input, hits and the 32-key mixed case.

For process builds, the reader compiler retired 329,445 to 329,446 instructions against 329,453 to 329,454 for the previous compiler. Prepared builds took 355,033 to 355,034 against 355,041 to 355,042. Scalar build ranges overlapped in both modes. These counts do not establish a compile-time speedup. The measured compilers used the native sources from `f97400b` with the specified runtime variants. After integration with `accecc8`, both Metal Lang compilers reproduced all four timed x86-64 batch and scalar images byte for byte. The compilers themselves differ from the ones used for the counts. In the integrated builds the 406-byte writer was unchanged, the reader shrank from 894 to 878 bytes and each compiler's text shrank by 16 bytes. The AArch64 task images were unchanged with and without optimization.

## What the measurements cover

The [fixtures](map_spans.py) keep all 15 [earlier packets](map_paths.md) and add ten 1 MiB inputs. Each new input shuffles 65,536 distinct keys, generates one hit and one miss per row in random order and checks an independent dictionary result against the oracle. The miss has the top bit set and preserves its chosen key's home slot. The set includes a single collision, random keys, groups of 32 crossing the physical end and groups of 2, 7, 8, 9, 15, 17 and 64 keys. Sizes 7, 9, 15 and 17 were absent from the pilots. The follow-up reused all inputs after inspecting the first experiment.

Every implementation inserts all rows in order, looks up both keys per row and emits the full reply. Each timed launch checks the exit, empty error stream and every output byte. Prepared timing includes synchronization, insertion, queries and reply construction. Process timing also includes startup, input and output. Compilers, layout, allocation, initialization and data representations differ. GCC 16.2.1 and Clang 23.1.5 used the same C17 source at `-O3`. Rust 1.99.0 used the locked release build. Metal Lang used `--io --no-solver --target x86_64 --opt`. The [build code](images.py) inserts the prepared timing calls.

The [archive](history/map_spans/samples.xz) holds all 375,000 launches. Seven groups each used two independently seeded schedules with equal-length executable names and reversed slot assignments. For each input and mode the scheduler ran five warmup blocks and 120 measured blocks per schedule. It used every program ordering once for groups of five, five times for groups of four and twenty times for groups of three. The [estimator](two_fields.py) resamples single blocks and groups of six, retaining the wider endpoints of simultaneous 95% intervals across 100, 150 or 200 comparisons per group and schedule. There is no joint correction across groups or design iterations. Both intervals and both order-specific medians in each schedule must agree on direction. If identical copies separate, all timing comparisons for that program, input and mode stay unresolved.

Timing and counter captures ran at low priority on logical CPU 10 of an Intel Core i9-14900HX on AC power in performance mode. Local verification ran on CPU 6 during part of the study. The 14 timing captures recorded 950 host samples. Median CPU utilization by capture ranged from 9.1% to 18.3% and RAM use from 37.9% to 42.5%. Every capture saw CPU pressure and rising throttle counters. Seven timing captures saw I/O pressure. Access to process and GPU telemetry was partial, short-lived processes could escape sampling, energy counters were unavailable and there was no wall meter. The archive contains numeric host summaries and trace hashes. These local development measurements leave independent evaluation, energy, other machines and other implementations open.

## Replay

Recompute the timing intervals from the raw samples, verify the counter records and rebuild the comparison table with Python and NumPy.

```sh
python3 -m evaluation.micro.map_span_results
python3 -m unittest evaluation.micro.test_map_spans
```

To measure again, check out the revision introducing this study. On Linux x86-64 use the recorded toolchains, an offline Cargo cache, GNU patch and permission to count user instructions with Linux perf. Choose one available logical CPU and four new absolute paths on disk. The historical compiler sources are pinned, and the writer patch applies only in the private experiment directory.

```sh
export CARGO_BUILD_JOBS=1 OPENBLAS_NUM_THREADS=1
mkdir "$exp" "$prior"
git archive f97400b src native Makefile | tar -xf - -C "$prior"
git archive HEAD | tar -xf - -C "$exp"
patch -d "$exp" -p1 -F0 <evaluation/micro/history/map_spans/writer.patch
(cd "$exp" && python3 -m evaluation.micro.map_spans "$work" --prior "$prior" --collect "$cpu")
python3 -m evaluation.micro.map_reader "$work" --prior "$prior" --collect "$cpu"
python3 -m evaluation.micro.map_span_results --work "$work" --archive "$out" --collect "$cpu"
```

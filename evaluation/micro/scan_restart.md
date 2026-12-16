# What changes at byte 128?

Metal Lang's x86-64 search helper took **21.9% less time** on four 32,769-byte fields with a first match at 128. This was one of two [repeatable slowdowns](bounded_search.md#does-input-order-change-the-result) in the last study. The other, two 65,537-byte fields, remains unresolved. Neither change resolved at the program level. All 52 program cases remained open against prior Metal Lang in both timing modes.

The new helper improved 89 of 608 conditions, lost three and left 516 unresolved against prior Metal Lang. All three losses were in runs of 128 calls. The helper still lost 252 comparisons with libc. The cases emphasize boundaries and previous losses. Their proportions do not estimate application speed.

## Why check another group?

The four-field C program built with GCC 16.2.1 calls `memchr` in a loop at file offset 0x1325. Clang 23.1.5 calls it at 0x1532, 0x155d, 0x1580 and 0x15a3. The host resolved `memchr` to glibc's AVX2 implementation at 0x175ec0. It tests vectors individually before combining four 32-byte comparisons per iteration at 0x175fc0. The Rust 1.99.0 program checked bytes at 0x19243, 0x19293, 0x192f4 and 0x19355. These offsets identify the measured process binaries. The [generator](bounded_search.py) produces the fixed-count sources and the [record generator](scan_records.py) builds the variable loop.

Metal Lang must work on an SSE2 machine before it knows whether it can use AVX2. After 128 misses, the old helper chose a scan length, aligned the cursor, combined four 16-byte masks and then inspected the individual masks on a hit. A long field could take a different branch from a short one even when both matches were at 128.

The [new helper](../../native/task/runtime.s) reuses the four ordered mask checks for bytes 128 through 191. It advances the pending counter at the same point as before. On a miss it selects a full scan or the 2 KiB window with conditional moves. In the latter case, 29 aligned groups bring it to the same first unchecked byte as the previous 30. A cached vector choice, a partial probe and the fifth qualifying search retain their own paths. The [ABI](../../native/task/abi.md#forward-byte-search) describes each case.

The [compiler](../../src/task_native.s) adjusts the remaining-length comparison to account for 192 checked bytes. The absolute thresholds stay fixed. Multiplying the validated key by 0x01010101 and shuffling the word saves three bytes. This keeps both versions of the helper at 1,005 bytes. All eight Metal Lang executables retained their sizes. No compile-time, energy or memory gain was measured.

[Lean](../../proofs/ByteScan.lean) checks the broadcast arithmetic, the aligned restart at 192, the bounds on the two possible ends and the window length. The model assumes a valid slice and a correct dispatch state. [Guard tests](../../tests/slices.c) exercise all 256 keys, both ends of protected mappings, all four pending counts below twelve and competing matches. The [test driver](../../tests/slices.py) checks the emitted bytes and execution on native x86-64 and emulated CPU profiles.

## Instruction counts and time

The [program results](history/scan_restart/programs.json) include instruction counts from the process images under QEMU with CPU model `max`. Each row below sums four helper calls. None of these cases changed the number of CPUID or XGETBV instructions. All timing used native execution.

| Width | First hit | Prior instructions | New instructions |
| ---: | ---: | ---: | ---: |
| 32,769 | 128 | 464 | 416 |
| 311 | 151 | 480 | 432 |
| 4,096 | 191 | 524 | 464 |
| 4,096 | 192 | 524 | 588 |
| 8,192 | 2,048 | 2,496 | 2,560 |
| 32,768 | Miss | 35,112 | 35,176 |

The program study includes 36 fixed-count cases and 16 variable loops. The fixed set rechecks all 18 conditions from the previous follow-up. The others test earlier hits, the transition past 191 and long misses. The prior Metal Lang and competitor binaries all matched the corresponding [fixed](history/bounded_search/programs.json) or [loop](history/third_group/programs.json) records. The baseline was [4b3aa82](https://github.com/ParkerrDev/metal-lang/commit/4b3aa826827cf93eb09b6ce02e2da79b6b79cf75). The candidate changed the native search and its length operand. Historical data keys use `Kern` for Metal Lang.

Each cell counts faster / unresolved / slower for Metal Lang.

| Peer | Launch through exit | Prepared work |
| --- | ---: | ---: |
| Prior Slop | 0 / 52 / 0 | 0 / 52 / 0 |
| GCC | 52 / 0 / 0 | 52 / 0 / 0 |
| Clang | 52 / 0 / 0 | 44 / 8 / 0 |
| Rust | 52 / 0 / 0 | 38 / 14 / 0 |

At 32,769 bytes and a first match at 128, prepared time divided by prior Metal Lang time was 0.982 [0.915, 1.037] and 1.007 [0.949, 1.083] for the two four-field schedules. The intervals allow either direction. Prepared time includes start and completion signals around the work.

## Helper outcomes

The [isolated runs](history/scan_restart/helpers.csv) used the code from both measured Metal Lang images, with each helper at its original offset within a page. The [harness](prefix_batches.c) checks every reply. Each sequence starts with a fresh Metal Lang feature byte and repeatedly searches one warm field. Libc reuses its resolved implementation. The measured time includes indirect calls, iteration and checks. A program reads separate fields.

| Input set | Against prior Slop | Against libc | Identical-code differences |
| --- | ---: | ---: | ---: |
| Previous fixed inputs | 8 / 151 / 0 | 0 / 29 / 130 | 10 |
| Additional fixed inputs | 43 / 197 / 0 | 23 / 184 / 33 | 81 |
| Loops | 38 / 168 / 3 | 31 / 89 / 89 | 20 |

Identical code produced a resolved timing difference in 111 cases. Every such comparison stays open against both peers. This limits what can be concluded about small changes. At offsets 128 through 191, 81 of 213 conditions improved, 129 stayed open and three slowed against prior Metal Lang. At the same offsets, 23 lost to libc and the other 190 stayed open.

### Previously slower inputs

The seven rows include all earlier fixed-field losses. The point estimate is the geometric mean of four ratios of Metal Lang time to prior Metal Lang time. The range spans the simultaneous intervals from two code placements and two programs. The two-field result at 65,537 bytes stays open because the identical-code interval was 0.906 to 0.998.

| Fields | Width | First hit | Ratio | Interval range | Result |
| ---: | ---: | ---: | ---: | ---: | --- |
| 2 | 65,537 | 128 | 0.729 | 0.621 to 0.848 | Open |
| 2 | 131,072 | 128 | 0.787 | 0.699 to 0.884 | Faster |
| 3 | 43,691 | 128 | 0.769 | 0.654 to 0.923 | Faster |
| 3 | 131,072 | 128 | 0.773 | 0.680 to 0.874 | Faster |
| 4 | 32,769 | 128 | 0.781 | 0.706 to 0.892 | Faster |
| 4 | 32,769 | 2,048 | 0.996 | 0.985 to 1.006 | Open |
| 4 | 131,072 | 128 | 0.819 | 0.672 to 0.904 | Faster |

### New regressions

All three losses used the variable-loop helper with 128 searches. After four qualifying calls, a hit in the third group keeps the count at twelve. Later calls can repeat this path. The earlier and later loop programs were timed through 16 calls, leaving the effect at 128 calls open at the program level.

| Width | First hit | Ratio to prior Slop | Interval range | Ratio to libc |
| ---: | ---: | ---: | ---: | ---: |
| 256 | 191 | 1.027 | 1.006 to 1.054 | 1.048 |
| 4,096 | 191 | 1.023 | 1.002 to 1.047 | 1.060 |
| 131,072 | 128 | 1.048 | 1.012 to 1.092 | 1.092 |

## Method and replay

The [program study](scan_restart.py) used two schedules per set, with five warmup blocks and 240 timed blocks. Each of the 120 orders of the five programs occurred twice per input and schedule. The [timer](measure.py) checked responses and exits across 254,800 launches including warmups. The [analysis](two_fields.py) resamples both individual blocks and groups of six. It keeps the wider 95% interval across the two methods, adjusted for all case and peer combinations in each set and schedule. Both schedules and both order-specific medians must agree.

The [helper study](restart_helpers.py) used six warmup blocks and 60 timed blocks. Each of the six orders of three implementations occurred ten times per input. The two Metal Lang positions were swapped, then filled with identical candidate code for a control. [Paired intervals](copy_intervals.py) use 112,000 bootstrap draws, adjusted for both peers and every condition within each batch label, image and placement. A direction requires agreement across both placements and both programs, with no resolved difference on the identical control.

All measurements ran at low priority on logical CPU 10 of one Intel Core i9-14900HX on AC in performance mode. All eight program captures and all 24 helper captures recorded rising throttle counts. All program captures and three helper captures flagged CPU pressure. Two helper captures flagged I/O pressure. Median system CPU activity ranged from 4.3% to 8.1% in the program runs and 7.7% to 17.4% in the helper runs. The [helper records](history/scan_restart/helpers.json) include numeric readings, digests and sampling gaps. Process and GPU visibility were partial. Brief activity can escape sampling. These are local development measurements. Independent evaluation remains open.

Replay the [program samples](history/scan_restart/samples.xz) and [helper samples](history/scan_restart/helpers.xz) using Python with NumPy.

```sh
python3 -m evaluation.micro.scan_restart
python3 -m evaluation.micro.restart_helpers
python3 -m unittest evaluation.micro.test_scan_restart
```

For a new run on Linux x86-64, use this revision and an extracted baseline at `$prior`, an available logical CPU, and fresh directories on disk for `$work` and `$out`. Use a single build job, one NumPy thread, the locked offline Cargo inputs and QEMU for instruction traces.

```sh
export CARGO_BUILD_JOBS=1 OPENBLAS_NUM_THREADS=1
make -C "$prior" -j1 slop-cross kern-cross
make -j1 slop-cross kern-cross
python3 -m evaluation.micro.scan_restart --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.restart_helpers --collect "$cpu" --work "$work"
python3 -m evaluation.micro.scan_restart --export --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.restart_helpers --export --work "$work" --archive "$out"
```

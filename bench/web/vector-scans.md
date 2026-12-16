# Counting consecutive SIMD vectors

On Node, Metal Lang counted and stored 1,048,576 fields of 64 bytes in **4.302 and 4.085 ms**. The two batches took 11.8% and 12.2% less time than with ea8590f. AssemblyScript still led at 4.047 and 3.904 ms. On Chromium the same Metal Lang change cost 12.1% and 14.7% at 64 bytes, though Metal Lang beat AssemblyScript in 51 of 52 paired rounds.

Lengths from 0 to 127 took **22.6% and 22.7% less time on Node**. Chromium took 15.2% and 16.7% less time. At 96 bytes Node slowed by 6.2% and 4.7%, while Firefox improved from 7 to 5 ms in both comparisons.

Across the 32 cases from the [previous study](bounds.md), 14 leads and four losses against the fastest peer held in all four schedules with margins above the differences between duplicate builds. We also tested 48, 80 and 112 bytes and the range from 64 to 127 after choosing the change. Those 16 additional cases gave 11 leads, one loss and four uncertain results. Metal Lang led all four engines in the new variable range.

Across **all 48 cases**, Metal Lang had 25 consistent leads, five losses and 18 tied or uncertain results against the fastest peer. AssemblyScript led on Node at 16, 32, 48 and 64 bytes. C or C++ led in WebKit for 384 to 511 bytes. Compared directly with ea8590f, Metal Lang had 17 leads and two losses by the same test. The other 29 comparisons failed at least one of the agreement or margin checks.

## What changed

The [row loop](scan_rows.kn) computes a field length and a key, counts matches and stores one result per row. The width is a runtime argument even for a batch of equally sized fields. The [previous compiler](bounds.md) used the bits for 64, 32 and 16 bytes in the length to choose three groups of loads. A field with 96 bytes took the first two groups. Each group updated a running sum and could move the start address.

The [Wasm emitter](../../src/wasm_stream.s) now keeps the original start address. Inside a loop, a checked SIMD count between 16 and 127 bytes begins with one full vector. The next load needs at least 32 bytes, the next 48 and so on through 112. Before each load, `br_if` can leave the block with the running 32-bit count. The compiler omits loads whose thresholds exceed the declared capacity.

An exact multiple of 16 is finished at that point. For a 53-byte field the first three loads cover bytes 0 through 47. The final load covers 37 through 52. Shifting its comparison mask right by 11 drops the repeated bytes and counts just 48 through 52. In general the shift is `(-length) & 15`. Every load stays inside the slice. The final count is at most 127 and widens to 64 bits once.

The short branches now return their counts directly. A field of length zero returns zero without reading memory. Fields of 2 to 15 bytes retain the [packed comparison](spans.md). Lengths of 128 or more still call the checked helper. The existing [full-width checks](bounds.md) validate the slice and key before any short load. Bounds, key and overflow failures still trap.

[Lean](../../proofs/WasmCount.lean) checks the full-vector conditions, final address, shift and count bound. The [compiler tests](../../tests/wasm_fixed.mjs) check the emitted load count across 19 capacities. They place one matching byte at each position of every field from 16 through 127 bytes, with matches immediately before and after the field. An omitted or repeated lane changes the result. Other cases check invalid lengths, starts and keys, nested expressions and the number of times a start expression runs.

## Inspecting the loops

The Metal Lang program shrank from 1,959 to 1,890 Wasm bytes and the timed driver from 1,551 to 1,482. The optimized Node caller fell from 1,128 to 1,028 instruction bytes. Node still saves the row index on the stack. The old caller tests length bits and repeats the byte broadcast for each full group. The new caller uses successive `cmpq` instructions and shares one `vpbroadcastb` across all the full vectors. Both listings contain 11 vector comparisons across all paths, including the short cases.

[AssemblyScript](scan_rows.ts) uses 32-bit arithmetic and a [loop](count.ts) with one comparison in its Wasm body. Node unrolls four groups of `vmovdqu`, `vpcmpeqb`, `vpmovmskb` and `popcntl`. Each group advances the pointer and reduces the remaining length. [Zig](scan_rows.zig) also uses 32-bit offsets. Its optimized caller contains 13 vector byte comparisons and nine mask extractions. The [C and C++ caller](scan_rows.c) invokes a [separate counter](count_matched.c) with `i8x16.sub` in Clang's assembly and `vpsubb` in Node. [Rust](scan_rows.rs) checks slices and widens byte lanes in its assembly. Node uses `vpmovzxbw`, `vpmovzxwd` and `vpaddd` there.

The main table counts static operations in callers warmed at 64 bytes. The [width diagnostic](vector_code.py) runs a separate Node process for each caller and width, warms it with 16 batches and reads the optimized TurboFan listing. It checks instruction offsets and byte counts, removes absolute branch and call addresses and retains local branch targets. The [listing hashes](history/vectors/compiled/widths.json) describe normalized assembly text. No diagnostic timing enters the comparisons.

For each of Metal Lang, ea8590f and AssemblyScript, the seven widths produced one distinct optimized listing. Metal Lang's four byte broadcasts cover the shared full-vector path and three packed short paths. The earlier caller has seven broadcasts. At 112 bytes Metal Lang took 24.5% and 24.3% less time than ea8590f on Node. Identical listings across warmups leave the difference between 96 and 112 bytes unexplained. The instructions executed depend on the width, and this diagnostic measures neither branch costs nor browser machine code.

## Probe results

All three experiments start from ea8590f. Prior and Copy use its identical driver in different instances. The changes leave argument checks, output, the long counter and error handling in place.

1. [Full vectors](vector_probes.py). Rise visits successive vectors. Jump selects a starting point with `br_table` and visits them in reverse. RiseEnd and JumpEnd always reserve the last 1 to 16 bytes for a final vector. Nested combines conditional counts, and Groups retains the old size bits with a stack sum. In WebKit, Jump and JumpEnd took 9 ms for lengths from 0 to 127 against 5 ms for both controls. On Node, Rise improved that range from 5.616 to 4.584 ms, but took 5.606 ms at 96 bytes against 4.960 ms for Prior.
2. [Pairs and early exits](vector_pairs.py). Pairs checks for two full vectors at a time. PairsEnd also reserves the last vector. Chain starts with one vector before checking for pairs. Exit carries the single-vector sum out of the block when no bytes remain. Single gives 16 bytes a separate path before using RiseEnd. On Node at 96 bytes, Pairs took 4.935 ms and Exit took 5.154 ms. At 32 bytes Exit took 3.411 ms against 3.960 ms for Pairs.
3. [Results and branch order](vector_split.py). Stack returns a count from both sides of the length test. Wide keeps the length comparisons for subsequent vectors at 64 bits. Front puts the full vectors first, Prefix counts in pairs and Round subtracts the remainder from 16. Metal Lang uses Wide. This gave the smallest driver in this group and improved the 0 to 127 range on all four engines. Front was faster at 64 bytes on Node and slower at 16 bytes. The compiler has to reproduce Wide byte for byte.

## Measurement

The [compiled comparison](vector_runs.py) verifies the original programs and timed drivers of ea8590f and all five peers against the [previous manifest](history/bounds/compiled/builds.json). The [new manifest](history/vectors/compiled/builds.json) includes tool versions, source hashes, module identities and Node code sizes. The common adapter retains each row loop, removes unused Metal Lang I/O, relocates its helper call and checks function bodies. Copy runs the new Metal Lang bytes in another instance. C and C++ also produced identical drivers.

The [harness](scan_rows.js) times arithmetic, counting and output stores for 1,048,576 fields. Each batch uses all 16 starting offsets and 256 keys. Lengths in a range occur equally often. The raw name `aligned` denotes width 64 with all starting offsets. The harness fills output with a sentinel before each batch, then checks every count against independent histograms and verifies that the input is unchanged. These are valid requests on a small resident input. Metal Lang checks arithmetic and bounds. Rust uses slices. The other peers use raw memory. Application startup and sustained streaming are outside this comparison.

Each run uses two schedules in fresh processes. The second reverses engine, workload and instance creation order and applies the same seeded shuffle to the reversed list. Every round uses one salt across all programs. Each schedule has three warmups per workload and seven timed rounds for probes or 13 for compiled builds. The second comparison reuses the exact timed binaries. Rebuilding after integrating the native changes in f830409 reproduced the entire build manifest. The host was an Intel Core i9-14900HX running Linux 7.3.6-17-omarchy with Python 3.14.10. Measurements used CPU 26, nice level 18 and idle I/O priority.

Tables show pooled median milliseconds per batch, rounded for display. Lower is faster. **Both orders** compares Metal Lang with the fastest peer in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. **Copy gap** is the larger of the absolute median differences between the two identical pairs. **Within gap** flags a margin no larger than this difference. This check gives no confidence interval. Coarse timers produce ties, and choosing probes and the fastest peer on a single machine can bias the results. Host observations recorded CPU pressure, throttling, I/O pressure and memory pressure. The [raw files](history/vectors) retain every timed sample, the host observation counts, risks and gaps. Acceptance was not run.

## Reproduce

Use the versions recorded in the manifest and the [web toolchain](README.md). Run from the repository root at this report's revision with an on-disk `TMPDIR`. Set `cpu` to an available logical CPU and leave another available for observation.

```sh
make -j1 slop
out="$PWD/build/web-bench/vectors"
mkdir -p "$out/src-ea8590f" "$out/probes"
git archive ea8590f Makefile src native | tar -xf - -C "$out/src-ea8590f"
make -C "$out/src-ea8590f" -j1 slop
cp "$out/src-ea8590f/slop" "$out/ea8590f"
python3 bench/web/vector_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/vector_pairs.py --cpu "$cpu"
python3 bench/web/vector_split.py --cpu "$cpu"
python3 bench/web/vector_runs.py --cpu "$cpu"
python3 bench/web/vector_runs.py --cpu "$cpu" --repeat
python3 bench/web/vector_code.py
python3 bench/web/scan_vector_report.py --input "$out" --rebuilt
```

To check the archive without timing, stop after copying the old compiler. On matching hardware with the same tools run these checks.

```sh
python3 bench/web/vector_runs.py
python3 bench/web/vector_code.py
python3 bench/web/scan_vector_report.py --rebuilt
node bench/web/test_spans.mjs vectors
python3 bench/web/test_vector_runs.py
KERN_WABT=1 node tests/wasm_fixed.mjs
make -j1 wasm-proofs
```

Inspect the compiler assembly, Wasm text, driver disassembly, optimized Node listings and inlining traces under `build/web-bench/vectors/compiled`. The `widths` subdirectory contains the original and normalized listings. The [driver tests](test_spans.mjs) check every match pattern below 16 bytes for keys zero and 255, all starting offsets and selected lengths through the end of the input. The [web check](report.py) compares the generated tables with this page.

<!-- vector scan results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

Each lead or loss must hold in all four schedules. Both pooled margins must exceed the respective copy gaps. Other results include ties, changes of order and small differences.

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| Previous widths | ea8590f | 9 | 2 | 21 |
| Previous widths | Fastest peer | 14 | 4 | 14 |
| Additional widths | ea8590f | 8 | 0 | 8 |
| Additional widths | Fastest peer | 11 | 1 | 4 |
| All | ea8590f | 17 | 2 | 29 |
| All | Fastest peer | 25 | 5 | 18 |

The next table breaks down results by width. The first two columns compare only the two pooled medians with ea8590f. The peer columns also require agreement across schedules and margins larger than the copy gaps.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 16 | 3 | 0 | 0 | 1 | 3 |
| 32 | 2 | 0 | 0 | 1 | 3 |
| 64 | 2 | 1 | 2 | 1 | 1 |
| 96 | 1 | 1 | 2 | 0 | 2 |
| 0 to 127 | 4 | 0 | 3 | 0 | 1 |
| 0 to 15 | 0 | 0 | 3 | 0 | 1 |
| 128 to 255 | 0 | 1 | 2 | 0 | 2 |
| 384 to 511 | 0 | 2 | 2 | 1 | 1 |
| 48 | 3 | 0 | 1 | 1 | 2 |
| 80 | 2 | 0 | 3 | 0 | 1 |
| 112 | 4 | 0 | 3 | 0 | 1 |
| 64 to 127 | 3 | 0 | 4 | 0 | 0 |
| Total | 24 | 5 | 25 | 5 | 18 |

### First comparison

Slop recorded **31/8/9** against the lowest peer median and **29/10/9** against ea8590f, in faster/equal/slower order. The peer result held in both schedules in 40 of 48 cases. In 11 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.657 | 3.196 | 4.683 | 4.705 | 5.960 | 2.626 | 3.914 | 2.668 |
| 16 | Chromium | 2.700 | 2.950 | 5.050 | 5.250 | 5.500 | 2.700 | 4.800 | 2.700 |
| 16 | Firefox | 3.000 | 4.000 | 5.000 | 5.000 | 5.000 | 2.000 | 4.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 3.373 | 3.910 | 5.948 | 5.915 | 9.688 | 2.772 | 4.236 | 3.419 |
| 32 | Chromium | 3.000 | 3.100 | 6.200 | 6.100 | 9.250 | 3.050 | 4.300 | 2.900 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 4.302 | 4.880 | 6.563 | 6.514 | 15.365 | 4.047 | 5.140 | 4.223 |
| 64 | Chromium | 3.700 | 3.300 | 5.500 | 5.550 | 13.500 | 4.800 | 5.000 | 3.700 |
| 64 | Firefox | 4.000 | 5.000 | 5.000 | 5.000 | 15.000 | 4.000 | 6.000 | 4.000 |
| 64 | WebKit | 4.000 | 3.500 | 5.000 | 5.000 | 15.500 | 5.000 | 5.000 | 4.000 |
| 96 | Node | 5.352 | 5.038 | 7.771 | 7.662 | 20.872 | 5.317 | 5.955 | 5.344 |
| 96 | Chromium | 4.500 | 4.500 | 7.600 | 7.700 | 18.900 | 5.550 | 6.000 | 4.550 |
| 96 | Firefox | 5.000 | 7.000 | 7.000 | 7.000 | 21.000 | 5.000 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 6.000 | 6.000 | 22.000 | 6.000 | 6.000 | 5.000 |
| 0 to 127 | Node | 4.293 | 5.548 | 7.531 | 7.497 | 16.010 | 8.648 | 8.703 | 4.294 |
| 0 to 127 | Chromium | 4.200 | 4.950 | 7.500 | 7.500 | 15.350 | 8.850 | 8.650 | 4.200 |
| 0 to 127 | Firefox | 4.000 | 6.000 | 6.000 | 6.000 | 17.000 | 9.500 | 9.000 | 4.000 |
| 0 to 127 | WebKit | 4.000 | 5.000 | 6.500 | 7.000 | 17.000 | 11.000 | 8.000 | 4.000 |
| 0 to 15 | Node | 3.877 | 3.830 | 7.925 | 7.916 | 5.154 | 6.876 | 6.481 | 3.870 |
| 0 to 15 | Chromium | 3.100 | 3.100 | 7.800 | 7.950 | 5.200 | 6.700 | 6.100 | 3.100 |
| 0 to 15 | Firefox | 3.500 | 3.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 8.000 | 8.500 | 5.000 | 8.000 | 6.000 | 4.000 |
| 128 to 255 | Node | 9.427 | 9.413 | 10.578 | 10.537 | 37.164 | 13.715 | 12.824 | 9.401 |
| 128 to 255 | Chromium | 9.350 | 9.300 | 10.500 | 10.500 | 34.700 | 13.900 | 12.950 | 9.300 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 40.000 | 14.000 | 13.000 | 10.500 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 11.000 | 45.000 | 16.000 | 13.000 | 10.000 |
| 384 to 511 | Node | 12.765 | 12.743 | 14.056 | 14.071 | 77.967 | 23.209 | 19.938 | 12.773 |
| 384 to 511 | Chromium | 13.100 | 13.000 | 14.150 | 14.200 | 71.650 | 23.350 | 21.000 | 13.000 |
| 384 to 511 | Firefox | 14.000 | 14.000 | 15.000 | 15.000 | 94.000 | 24.000 | 22.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 18.000 | 15.000 | 15.500 | 99.500 | 25.000 | 23.000 | 17.000 |
| 48 | Node | 3.682 | 4.088 | 5.771 | 5.774 | 12.592 | 3.380 | 4.989 | 3.692 |
| 48 | Chromium | 3.400 | 3.900 | 6.200 | 6.150 | 11.650 | 3.400 | 5.300 | 3.450 |
| 48 | Firefox | 4.000 | 5.000 | 6.000 | 6.000 | 12.000 | 3.000 | 7.000 | 4.500 |
| 48 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 12.000 | 5.000 | 4.000 | 3.000 |
| 80 | Node | 4.657 | 4.658 | 7.744 | 7.749 | 17.608 | 4.679 | 5.946 | 4.660 |
| 80 | Chromium | 4.000 | 4.300 | 7.900 | 7.900 | 16.900 | 5.150 | 6.300 | 4.100 |
| 80 | Firefox | 4.500 | 5.000 | 6.000 | 6.000 | 19.000 | 6.000 | 7.000 | 5.000 |
| 80 | WebKit | 4.000 | 5.000 | 6.000 | 6.000 | 19.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.682 | 6.198 | 8.023 | 8.047 | 22.946 | 5.959 | 6.298 | 4.682 |
| 112 | Chromium | 4.900 | 5.200 | 8.400 | 8.450 | 22.150 | 5.800 | 6.500 | 4.900 |
| 112 | Firefox | 5.000 | 8.000 | 8.000 | 7.000 | 25.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 6.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.972 | 6.386 | 8.267 | 8.334 | 21.845 | 9.961 | 9.744 | 4.981 |
| 64 to 127 | Chromium | 5.000 | 5.650 | 8.200 | 8.100 | 20.800 | 10.050 | 9.550 | 5.000 |
| 64 to 127 | Firefox | 5.000 | 7.000 | 7.000 | 7.000 | 23.000 | 10.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 6.000 | 7.000 | 7.000 | 24.500 | 12.000 | 10.000 | 5.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -16.9% | AssemblyScript | loss | yes | 6/0/20 | 0.022 | no |
| 16 | Chromium | -8.5% | AssemblyScript | tie | no | 13/2/11 | 0.200 | yes |
| 16 | Firefox | -25.0% | AssemblyScript | loss | yes | 1/5/20 | 0.000 | no |
| 16 | WebKit | tie | AssemblyScript, Zig | tie | yes | 7/16/3 | 0.000 | yes |
| 32 | Node | -13.7% | AssemblyScript | loss | yes | 0/0/26 | 0.046 | no |
| 32 | Chromium | -3.2% | AssemblyScript | lead | no | 16/5/5 | 0.100 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 9/12/5 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 4/21/1 | 0.000 | yes |
| 64 | Node | -11.8% | AssemblyScript | loss | yes | 4/0/22 | 0.080 | no |
| 64 | Chromium | +12.1% | AssemblyScript | lead | yes | 25/0/1 | 0.050 | no |
| 64 | Firefox | -20.0% | AssemblyScript | tie | yes | 3/9/14 | 0.000 | yes |
| 64 | WebKit | +14.3% | C, C++, AssemblyScript, Zig | lead | yes | 24/2/0 | 0.000 | no |
| 96 | Node | +6.2% | AssemblyScript | loss | no | 8/0/18 | 0.108 | yes |
| 96 | Chromium | tie | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 96 | Firefox | -28.6% | AssemblyScript | tie | no | 16/9/1 | 0.000 | yes |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 127 | Node | -22.6% | C++ | lead | yes | 26/0/0 | 0.034 | no |
| 0 to 127 | Chromium | -15.2% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Firefox | -33.3% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 127 | WebKit | -20.0% | C | lead | yes | 24/0/2 | 0.500 | no |
| 0 to 15 | Node | +1.2% | Rust | lead | yes | 26/0/0 | 0.009 | no |
| 0 to 15 | Chromium | tie | Rust | lead | yes | 26/0/0 | 0.150 | no |
| 0 to 15 | Firefox | +16.7% | Rust, Zig | lead | yes | 20/5/1 | 0.500 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 25/1/0 | 0.500 | no |
| 128 to 255 | Node | +0.2% | C++ | lead | yes | 26/0/0 | 0.041 | no |
| 128 to 255 | Chromium | +0.5% | C, C++ | lead | yes | 25/0/1 | 0.050 | no |
| 128 to 255 | Firefox | tie | C, C++ | loss | no | 2/11/13 | 0.500 | no |
| 128 to 255 | WebKit | tie | C | tie | no | 7/17/2 | 1.000 | yes |
| 384 to 511 | Node | +0.2% | C | lead | yes | 26/0/0 | 0.015 | no |
| 384 to 511 | Chromium | +0.8% | C | lead | yes | 26/0/0 | 0.100 | no |
| 384 to 511 | Firefox | tie | C, C++ | lead | yes | 13/7/6 | 0.000 | no |
| 384 to 511 | WebKit | -5.6% | C | loss | yes | 1/0/25 | 0.500 | no |
| 48 | Node | -9.9% | AssemblyScript | loss | yes | 0/0/26 | 0.011 | no |
| 48 | Chromium | -12.8% | AssemblyScript | tie | no | 8/2/16 | 0.050 | yes |
| 48 | Firefox | -20.0% | AssemblyScript | loss | no | 0/7/19 | 0.500 | no |
| 48 | WebKit | -25.0% | Zig | lead | yes | 24/2/0 | 0.000 | no |
| 80 | Node | under 0.05% lower | AssemblyScript | lead | yes | 16/0/10 | 0.005 | no |
| 80 | Chromium | -7.0% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 80 | Firefox | -10.0% | C, C++, AssemblyScript | lead | yes | 23/1/2 | 0.500 | no |
| 80 | WebKit | -20.0% | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | -24.5% | AssemblyScript | lead | yes | 26/0/0 | 0.024 | no |
| 112 | Chromium | -5.8% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 112 | Firefox | -37.5% | AssemblyScript | lead | yes | 14/12/0 | 1.000 | yes |
| 112 | WebKit | -16.7% | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Node | -22.1% | C | lead | yes | 25/0/1 | 0.068 | no |
| 64 to 127 | Chromium | -11.5% | C++ | lead | yes | 25/0/1 | 0.100 | no |
| 64 to 127 | Firefox | -28.6% | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 64 to 127 | WebKit | -16.7% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |

### Same binaries in a second run

Slop recorded **33/5/10** against the lowest peer median and **29/12/7** against ea8590f, in faster/equal/slower order. The peer result held in both schedules in 38 of 48 cases. In 12 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.618 | 3.153 | 4.886 | 4.877 | 5.904 | 2.589 | 3.877 | 2.646 |
| 16 | Chromium | 2.700 | 2.900 | 5.100 | 5.150 | 5.500 | 2.800 | 4.550 | 2.750 |
| 16 | Firefox | 3.000 | 5.000 | 5.000 | 5.000 | 6.000 | 2.000 | 5.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 5.000 | 6.000 | 7.000 | 3.000 | 4.000 | 3.000 |
| 32 | Node | 3.299 | 3.876 | 5.635 | 5.564 | 9.628 | 2.717 | 4.242 | 3.340 |
| 32 | Chromium | 3.000 | 3.150 | 6.300 | 6.200 | 9.400 | 3.000 | 4.400 | 3.050 |
| 32 | Firefox | 3.000 | 4.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.500 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 6.000 | 6.000 | 10.000 | 4.000 | 5.000 | 3.000 |
| 64 | Node | 4.085 | 4.653 | 6.276 | 6.213 | 14.281 | 3.904 | 4.994 | 4.018 |
| 64 | Chromium | 3.900 | 3.400 | 5.600 | 5.700 | 13.900 | 5.000 | 5.150 | 3.900 |
| 64 | Firefox | 5.000 | 5.500 | 5.000 | 6.000 | 17.000 | 4.000 | 6.000 | 5.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 16.000 | 5.500 | 5.000 | 4.000 |
| 96 | Node | 5.200 | 4.967 | 7.623 | 7.668 | 20.071 | 5.263 | 5.858 | 5.205 |
| 96 | Chromium | 5.450 | 4.900 | 8.500 | 8.350 | 21.200 | 6.350 | 6.750 | 5.250 |
| 96 | Firefox | 5.000 | 7.000 | 7.000 | 7.000 | 21.000 | 5.000 | 7.500 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 22.500 | 7.000 | 7.000 | 5.000 |
| 0 to 127 | Node | 4.380 | 5.665 | 7.657 | 7.660 | 16.272 | 8.942 | 8.913 | 4.412 |
| 0 to 127 | Chromium | 4.500 | 5.400 | 7.850 | 8.000 | 16.900 | 9.700 | 9.300 | 4.600 |
| 0 to 127 | Firefox | 5.000 | 6.000 | 6.000 | 6.000 | 17.000 | 10.000 | 9.000 | 4.000 |
| 0 to 127 | WebKit | 4.000 | 5.500 | 7.000 | 7.000 | 18.000 | 11.000 | 8.000 | 5.000 |
| 0 to 15 | Node | 3.869 | 4.014 | 8.192 | 8.083 | 5.251 | 7.004 | 6.536 | 3.897 |
| 0 to 15 | Chromium | 3.200 | 3.450 | 8.250 | 8.450 | 5.800 | 7.050 | 7.100 | 3.400 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 8.000 | 8.000 | 5.000 | 8.000 | 5.500 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 9.000 | 8.000 | 5.000 | 8.000 | 6.000 | 4.000 |
| 128 to 255 | Node | 9.862 | 9.758 | 11.043 | 11.034 | 38.851 | 14.265 | 13.310 | 9.755 |
| 128 to 255 | Chromium | 10.500 | 10.650 | 11.550 | 11.650 | 39.600 | 14.900 | 14.750 | 10.100 |
| 128 to 255 | Firefox | 12.000 | 12.000 | 12.000 | 11.500 | 45.500 | 16.000 | 15.000 | 12.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 11.000 | 11.000 | 45.000 | 16.000 | 13.000 | 10.000 |
| 384 to 511 | Node | 13.374 | 13.344 | 14.750 | 14.741 | 81.727 | 24.475 | 20.819 | 13.341 |
| 384 to 511 | Chromium | 13.600 | 13.500 | 14.750 | 14.700 | 73.100 | 24.650 | 21.700 | 13.700 |
| 384 to 511 | Firefox | 16.500 | 17.000 | 17.000 | 17.000 | 108.000 | 27.000 | 26.000 | 16.500 |
| 384 to 511 | WebKit | 19.000 | 19.000 | 17.000 | 17.000 | 109.000 | 28.000 | 25.000 | 18.000 |
| 48 | Node | 3.811 | 4.222 | 5.953 | 5.964 | 13.278 | 3.520 | 5.140 | 3.792 |
| 48 | Chromium | 3.400 | 3.850 | 6.150 | 6.300 | 11.750 | 3.500 | 5.300 | 3.400 |
| 48 | Firefox | 4.500 | 5.000 | 6.000 | 6.000 | 13.000 | 4.000 | 7.000 | 5.000 |
| 48 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 13.000 | 5.500 | 5.000 | 4.000 |
| 80 | Node | 5.068 | 4.957 | 8.317 | 8.197 | 18.669 | 5.004 | 6.388 | 4.999 |
| 80 | Chromium | 4.150 | 4.400 | 8.100 | 8.000 | 17.250 | 5.050 | 6.400 | 4.250 |
| 80 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 20.000 | 6.000 | 7.000 | 5.000 |
| 80 | WebKit | 4.000 | 5.000 | 6.500 | 7.000 | 20.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.989 | 6.589 | 8.612 | 8.562 | 24.639 | 6.350 | 6.814 | 4.963 |
| 112 | Chromium | 5.100 | 5.350 | 8.800 | 8.500 | 23.300 | 6.100 | 6.700 | 5.000 |
| 112 | Firefox | 6.000 | 9.000 | 7.000 | 7.000 | 25.000 | 6.000 | 7.000 | 6.000 |
| 112 | WebKit | 5.500 | 6.000 | 7.000 | 7.000 | 26.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 5.320 | 6.821 | 8.955 | 8.864 | 23.592 | 10.765 | 10.462 | 5.350 |
| 64 to 127 | Chromium | 5.150 | 5.800 | 8.500 | 8.500 | 21.250 | 10.500 | 10.300 | 5.100 |
| 64 to 127 | Firefox | 5.000 | 7.000 | 7.000 | 7.000 | 23.500 | 11.000 | 10.000 | 6.000 |
| 64 to 127 | WebKit | 6.000 | 6.000 | 8.000 | 8.000 | 28.000 | 13.000 | 10.000 | 5.500 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -17.0% | AssemblyScript | loss | yes | 5/0/21 | 0.028 | no |
| 16 | Chromium | -6.9% | AssemblyScript | lead | yes | 18/6/2 | 0.050 | no |
| 16 | Firefox | -40.0% | AssemblyScript | loss | no | 3/7/16 | 0.000 | no |
| 16 | WebKit | tie | AssemblyScript | tie | yes | 4/15/7 | 1.000 | yes |
| 32 | Node | -14.9% | AssemblyScript | loss | yes | 0/0/26 | 0.070 | no |
| 32 | Chromium | -4.8% | AssemblyScript | tie | no | 12/4/10 | 0.100 | yes |
| 32 | Firefox | -25.0% | AssemblyScript | tie | yes | 3/20/3 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | lead | no | 8/15/3 | 0.000 | no |
| 64 | Node | -12.2% | AssemblyScript | loss | yes | 2/0/24 | 0.068 | no |
| 64 | Chromium | +14.7% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 64 | Firefox | -9.1% | AssemblyScript | loss | yes | 5/6/15 | 1.000 | yes |
| 64 | WebKit | tie | C, C++, Zig | lead | yes | 21/4/1 | 0.000 | no |
| 96 | Node | +4.7% | AssemblyScript | lead | no | 9/0/17 | 0.045 | no |
| 96 | Chromium | +11.2% | AssemblyScript | lead | yes | 24/0/2 | 0.200 | no |
| 96 | Firefox | -28.6% | AssemblyScript | tie | no | 12/11/3 | 0.000 | yes |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 23/3/0 | 0.000 | no |
| 0 to 127 | Node | -22.7% | C | lead | yes | 26/0/0 | 0.032 | no |
| 0 to 127 | Chromium | -16.7% | C | lead | yes | 26/0/0 | 0.150 | no |
| 0 to 127 | Firefox | -16.7% | C, C++ | lead | yes | 23/3/0 | 1.000 | yes |
| 0 to 127 | WebKit | -27.3% | C, C++ | lead | yes | 26/0/0 | 1.000 | no |
| 0 to 15 | Node | -3.6% | Rust | lead | yes | 26/0/0 | 0.108 | no |
| 0 to 15 | Chromium | -7.2% | Rust | lead | yes | 26/0/0 | 0.200 | no |
| 0 to 15 | Firefox | tie | Rust | lead | yes | 22/4/0 | 0.000 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 23/2/1 | 1.000 | yes |
| 128 to 255 | Node | +1.1% | C++ | lead | yes | 26/0/0 | 0.107 | no |
| 128 to 255 | Chromium | -1.4% | C | lead | yes | 26/0/0 | 0.400 | no |
| 128 to 255 | Firefox | tie | C++ | loss | no | 6/8/12 | 0.500 | yes |
| 128 to 255 | WebKit | tie | C, C++ | lead | no | 11/12/3 | 0.000 | no |
| 384 to 511 | Node | +0.2% | C++ | lead | yes | 23/0/3 | 0.033 | no |
| 384 to 511 | Chromium | +0.7% | C++ | lead | yes | 22/0/4 | 0.100 | no |
| 384 to 511 | Firefox | -2.9% | C, C++ | lead | no | 13/6/7 | 0.000 | no |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 4/1/21 | 1.000 | no |
| 48 | Node | -9.7% | AssemblyScript | loss | yes | 1/0/25 | 0.019 | no |
| 48 | Chromium | -11.7% | AssemblyScript | lead | yes | 13/3/10 | 0.150 | yes |
| 48 | Firefox | -10.0% | AssemblyScript | loss | no | 0/9/17 | 0.500 | yes |
| 48 | WebKit | tie | Zig | lead | yes | 24/2/0 | 0.000 | no |
| 80 | Node | +2.2% | AssemblyScript | loss | no | 15/0/11 | 0.120 | yes |
| 80 | Chromium | -5.7% | AssemblyScript | lead | yes | 25/0/1 | 0.100 | no |
| 80 | Firefox | tie | AssemblyScript | lead | yes | 20/5/1 | 0.000 | no |
| 80 | WebKit | -20.0% | AssemblyScript, Zig | lead | yes | 26/0/0 | 0.500 | no |
| 112 | Node | -24.3% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 112 | Chromium | -4.7% | AssemblyScript | lead | yes | 24/0/2 | 0.300 | no |
| 112 | Firefox | -33.3% | AssemblyScript | tie | yes | 15/7/4 | 0.000 | yes |
| 112 | WebKit | -8.3% | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 0.500 | no |
| 64 to 127 | Node | -22.0% | C++ | lead | yes | 26/0/0 | 0.091 | no |
| 64 to 127 | Chromium | -11.2% | C, C++ | lead | yes | 25/0/1 | 0.050 | no |
| 64 to 127 | Firefox | -28.6% | C, C++ | lead | yes | 21/5/0 | 1.000 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 25/1/0 | 0.500 | no |

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1890 | 1482 | 1028 | 11 | 11 | 11 |
| Prior | 1959 | 1551 | 1128 | 11 | 11 | 11 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1890 | 1482 | 1028 | 11 | 11 | 11 |

### Separate warmups at every multiple of 16 from 16 to 112 bytes

| Caller | Distinct listings | Instruction bytes | Byte broadcasts | Population counts |
| --- | --- | --- | --- | --- |
| Slop | 1 | 1028 | 4 | 11 |
| Prior | 1 | 1128 | 7 | 11 |
| AssemblyScript | 1 | 760 | 1 | 4 |

## Full vectors

| Bytes | Engine | Prior | Rise | Jump | RiseEnd | JumpEnd | Nested | Groups | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 3.183 | 2.925 | 3.829 | 3.924 | 3.905 | 2.908 | 4.324 | 3.228 |
| 16 | Chromium | 3.000 | 3.000 | 3.300 | 2.900 | 3.100 | 2.800 | 4.200 | 3.000 |
| 16 | Firefox | 4.000 | 3.000 | 4.500 | 3.000 | 4.000 | 4.000 | 4.000 | 4.500 |
| 16 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 3.899 | 3.491 | 4.678 | 3.630 | 3.948 | 3.817 | 5.070 | 3.884 |
| 32 | Chromium | 3.150 | 3.100 | 3.700 | 3.400 | 4.000 | 3.200 | 3.700 | 3.100 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 32 | WebKit | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 3.500 | 4.000 | 3.000 |
| 64 | Node | 5.584 | 4.845 | 6.232 | 4.696 | 5.663 | 5.683 | 5.535 | 5.482 |
| 64 | Chromium | 3.350 | 3.900 | 5.450 | 4.100 | 4.800 | 4.100 | 5.600 | 3.300 |
| 64 | Firefox | 5.000 | 4.000 | 5.000 | 4.500 | 5.000 | 6.000 | 5.000 | 5.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 |
| 96 | Node | 4.960 | 5.606 | 6.963 | 4.923 | 6.207 | 6.332 | 5.343 | 4.961 |
| 96 | Chromium | 4.450 | 4.600 | 6.450 | 4.950 | 6.000 | 5.300 | 5.200 | 4.450 |
| 96 | Firefox | 7.000 | 5.000 | 6.000 | 5.000 | 6.000 | 6.000 | 5.500 | 7.000 |
| 96 | WebKit | 5.000 | 5.000 | 7.000 | 5.000 | 7.000 | 8.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 5.616 | 4.584 | 5.506 | 4.473 | 5.317 | 4.874 | 5.151 | 5.605 |
| 0 to 127 | Chromium | 5.050 | 4.350 | 5.200 | 4.400 | 5.150 | 5.000 | 5.300 | 5.250 |
| 0 to 127 | Firefox | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 |
| 0 to 127 | WebKit | 5.000 | 5.000 | 9.000 | 4.500 | 9.000 | 5.000 | 5.000 | 5.000 |
| 0 to 15 | Node | 3.743 | 3.845 | 3.769 | 3.433 | 3.635 | 3.624 | 3.635 | 3.621 |
| 0 to 15 | Chromium | 3.150 | 3.300 | 3.250 | 3.100 | 3.200 | 3.250 | 3.200 | 3.100 |
| 0 to 15 | Firefox | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 128 to 255 | Node | 9.622 | 9.381 | 9.416 | 9.414 | 9.563 | 9.286 | 9.164 | 9.471 |
| 128 to 255 | Chromium | 9.300 | 9.500 | 9.550 | 9.550 | 9.300 | 9.600 | 9.300 | 9.550 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 11.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.500 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 9.500 | 10.000 | 10.000 | 10.000 |

## Pairs and early exits

| Bytes | Engine | Prior | Rise | Pairs | PairsEnd | Chain | Exit | Single | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 3.138 | 2.868 | 3.396 | 3.365 | 3.962 | 2.618 | 3.364 | 3.219 |
| 16 | Chromium | 2.900 | 2.800 | 3.000 | 3.150 | 3.200 | 2.600 | 2.500 | 2.850 |
| 16 | Firefox | 5.000 | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 |
| 16 | WebKit | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 |
| 32 | Node | 3.905 | 3.466 | 3.960 | 3.874 | 3.661 | 3.411 | 3.699 | 3.891 |
| 32 | Chromium | 3.000 | 3.100 | 3.400 | 3.600 | 3.400 | 2.800 | 3.500 | 3.000 |
| 32 | Firefox | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 64 | Node | 4.748 | 4.340 | 4.479 | 5.222 | 4.276 | 4.119 | 4.282 | 4.673 |
| 64 | Chromium | 3.200 | 3.800 | 4.000 | 4.900 | 4.000 | 3.600 | 4.200 | 3.300 |
| 64 | Firefox | 5.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 5.000 | 5.000 |
| 64 | WebKit | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 |
| 96 | Node | 4.913 | 5.592 | 4.935 | 5.926 | 4.954 | 5.154 | 5.114 | 4.902 |
| 96 | Chromium | 4.400 | 4.400 | 4.900 | 5.000 | 4.700 | 4.400 | 5.000 | 4.400 |
| 96 | Firefox | 6.000 | 5.000 | 5.000 | 5.500 | 5.000 | 5.000 | 5.500 | 6.500 |
| 96 | WebKit | 5.000 | 4.500 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 5.578 | 4.543 | 4.911 | 5.129 | 4.636 | 4.292 | 4.494 | 5.543 |
| 0 to 127 | Chromium | 4.800 | 4.200 | 4.500 | 4.700 | 4.500 | 4.200 | 4.400 | 4.800 |
| 0 to 127 | Firefox | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 |
| 0 to 127 | WebKit | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| 0 to 15 | Node | 3.973 | 3.740 | 3.326 | 3.325 | 3.477 | 3.624 | 3.476 | 3.979 |
| 0 to 15 | Chromium | 3.000 | 3.000 | 3.000 | 3.100 | 3.000 | 3.000 | 3.000 | 3.000 |
| 0 to 15 | Firefox | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 128 to 255 | Node | 9.448 | 9.506 | 9.394 | 9.407 | 9.449 | 9.492 | 9.389 | 9.414 |
| 128 to 255 | Chromium | 9.350 | 9.200 | 9.300 | 9.200 | 9.200 | 9.200 | 9.100 | 9.500 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |

## Result and branch order

| Bytes | Engine | Prior | Exit | Stack | Wide | Front | Prefix | Round | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 3.185 | 2.645 | 2.662 | 2.639 | 3.167 | 3.144 | 3.172 | 3.224 |
| 16 | Chromium | 3.000 | 2.700 | 2.800 | 2.700 | 3.300 | 3.000 | 2.800 | 3.100 |
| 16 | Firefox | 5.000 | 3.000 | 3.000 | 3.500 | 3.500 | 4.000 | 3.000 | 4.000 |
| 16 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 | 3.000 |
| 32 | Node | 3.919 | 3.368 | 3.354 | 3.217 | 3.177 | 3.892 | 3.744 | 3.889 |
| 32 | Chromium | 3.100 | 2.950 | 3.000 | 3.000 | 3.250 | 3.300 | 3.000 | 3.100 |
| 32 | Firefox | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 |
| 32 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 | 3.000 | 3.000 |
| 64 | Node | 4.751 | 4.088 | 4.066 | 4.052 | 3.823 | 4.208 | 4.547 | 4.715 |
| 64 | Chromium | 3.300 | 3.800 | 3.750 | 3.800 | 3.800 | 4.000 | 3.800 | 3.400 |
| 64 | Firefox | 5.000 | 4.000 | 4.000 | 4.000 | 4.500 | 5.000 | 4.000 | 5.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 |
| 96 | Node | 4.907 | 5.185 | 5.176 | 5.186 | 4.826 | 4.691 | 5.447 | 4.924 |
| 96 | Chromium | 4.600 | 4.650 | 4.650 | 4.600 | 4.650 | 4.850 | 4.600 | 4.600 |
| 96 | Firefox | 7.000 | 5.000 | 5.000 | 5.000 | 6.000 | 5.000 | 5.000 | 7.000 |
| 96 | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 5.609 | 4.381 | 4.371 | 4.331 | 4.456 | 5.287 | 4.476 | 5.675 |
| 0 to 127 | Chromium | 5.150 | 4.500 | 4.350 | 4.300 | 4.550 | 4.850 | 4.450 | 5.100 |
| 0 to 127 | Firefox | 6.000 | 5.000 | 5.000 | 5.000 | 4.500 | 5.000 | 5.000 | 6.000 |
| 0 to 127 | WebKit | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 |
| 0 to 15 | Node | 3.623 | 3.874 | 3.874 | 3.866 | 3.990 | 3.415 | 3.559 | 3.713 |
| 0 to 15 | Chromium | 3.200 | 3.150 | 3.200 | 3.200 | 3.100 | 3.200 | 3.200 | 3.200 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 |
| 128 to 255 | Node | 9.764 | 9.805 | 9.755 | 9.712 | 9.469 | 9.773 | 9.753 | 9.603 |
| 128 to 255 | Chromium | 9.700 | 9.750 | 9.650 | 9.950 | 9.750 | 9.750 | 9.700 | 9.950 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/vectors/probes/runs.json) | 26 | 4,697,620,480 | 91 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [pairs](history/vectors/pairs/runs.json) | 26 | 4,697,620,480 | 87 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [split](history/vectors/split/runs.json) | 26 | 4,697,620,480 | 98 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [compiled](history/vectors/compiled/runs.json) | 26 | 12,884,901,888 | 247 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [repeat](history/vectors/repeat/runs.json) | 26 | 12,884,901,888 | 264 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |

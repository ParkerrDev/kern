# Selecting short fields with one length check

Metal Lang counted and stored 1,048,576 fields of 64 bytes in **3.839 and 3.568 ms on Node**. That took 13.2% and 13.8% less time than [d851506](vector-scans.md). AssemblyScript, which led at this width in the previous study, took 4.159 and 4.036 ms. In Chromium the new Metal Lang build took 7.9% and 10.0% less time than d851506.

Across 12 workloads on four engines, Metal Lang recorded **30 leads, three losses and 15 tied or uncertain results** against the fastest of five peers. Each lead or loss held across both orders in both runs and exceeded the differences between identical builds in each run. In Firefox, AssemblyScript won at 16 bytes and C and C++ won from 128 to 255 bytes. In WebKit, C led from 384 to 511 bytes, with C++ matching it on the repeat. Node at 32 bytes illustrates the uncertainty. The first run put Metal Lang ahead of AssemblyScript by about 0.001 ms and the repeat put it behind by 0.050 ms.

Against d851506, the same test found **13 improvements, three regressions and 32 other results**. Chromium took 16.8% and 16.3% longer at 112 bytes, and 2.1% and 3.8% longer from 128 to 255 bytes. Node took 2.1% and 2.0% longer from 384 to 511 bytes. All three regressions occurred outside the seven workloads used to choose the change. The five other workloads were 80 and 112 bytes and the ranges 64 to 127, 128 to 255 and 384 to 511.

In separate tests of small exported modules, limiting a length to 63 bytes in a 256-byte buffer reduced the Wasm file from **1,444 to 506 bytes**. With an unrestricted length and the same buffer, the file grew from 1,441 to 1,466 bytes. These exports check the cost of including the long counter in a module with a single counting site.

## Which fields qualify

The [row loop](scan_rows.kn) computes a runtime length even when the benchmark gives every row the same width. In [d851506](vector-scans.md), Metal Lang first tested for a length of 128 bytes or more and then checked for fewer than 16. Both tests ran before counting any full vectors.

The [Wasm emitter](../../src/wasm_stream.s) now selects lengths from 16 through 127 with one unsigned 64-bit comparison. For a length `n` in that range, `n - 16` is below 112. For lengths below 16, the subtraction wraps to a large unsigned value. A second test separates these tiny fields from the requests that need the checked helper, including negative lengths and values above 32 bits. The start runs once. Metal Lang checks the slice and byte key before loading unless it can prove the check will succeed.

A different case arises when the buffer holds fewer than 128 bytes or the compiler knows the length is always below 128. For example, `let n=bit(width,63);` limits a field to three full vectors plus a possible remainder. The compiler omits the other full vectors and the call to the long counter. A 47-byte buffer with `let n=bit(width,127);` still needs a length check. An attempted read of 48 bytes traps before subtraction from capacity. The start check uses the maximum valid length for that branch. Mutable and deferred bindings retain the full range.

The [Lean model](../../proofs/WasmCount.lean) proves the unsigned range test, mask bound and capacity arithmetic. The [compiler tests](../../tests/wasm_fixed.mjs) inspect the generated calls and loads and check results at the last valid start, invalid requests and fallbacks. For a start masked with 127, the tests inspect both start checks at capacity 141. At 142 the tiny path needs none, and at 254 the vector path also needs none. With a 31-byte length mask, the last start check disappears at capacity 158. The [export checks](placement_check.js) run the small programs directly, using both compilers and a fresh instance for each trap. These programs use zeroed buffers. Their results measure code size and correctness only. The timing workload uses an unrestricted length.

## Why change the length test

The [AssemblyScript loop](scan_rows.ts) keeps a 32-bit row index. Its [counter](count.ts) has one vector comparison and population count in the Wasm loop. In optimized Node code the loop handles four groups and the store address uses `leal rax,[rdx+r8*4]`. The old Metal Lang caller saves its 64-bit index to the stack and reloads it for the store and increment. That prompted a [store experiment](placement_probes.py) on the previous driver.

Early scales the checked index before the count. Hold keeps the unscaled index on the Wasm stack. Late moves the destination check past the read-only count. Wide multiplies in 64 bits before narrowing. Add forms the base address explicitly. Narrow truncates the count to 32 bits and uses a word store. For 16 bytes, Early took 3.252 ms on Node against 2.662 ms for the original. Late took 2 ms against 3 ms in WebKit but 3.193 ms against 2.662 ms on Node. Metal Lang kept the existing store order and address calculation.

The [second experiment](placement_guard.py) changes which path follows each branch. Hot and Full test for lengths below 128 first and differ on the order of tiny fields and full vectors. Tiny handles lengths below 16 first. FullWidth keeps the original order with both comparisons at 64 bits. Lead and Cold use the same subtraction and reverse the two arms. At 64 bytes, Cold took 3.458 ms against 3.977 ms for Prior on Node and 3.400 against 3.700 ms in Chromium. At 96 bytes in Firefox it took 5 ms against 4.5 ms for Prior and 4 ms for its identical copy. Tiny was faster than Cold for fields of 0 to 15 bytes on all four engines. The compiled driver matches Cold byte for byte.

## What Node emitted

The [normalized TurboFan listings](history/placement/compiled/diagnostics.json) retain offsets and local branch targets for Metal Lang, d851506 and AssemblyScript. On the full-vector path Metal Lang now keeps the index in `r12` through the count. The range check uses `leaq rcx,[r14-0x10]`, `cmpq rcx,0x70` and a branch. The store uses a shifted copy of the index and the loop increments `r12` directly. Other paths still use stack slots. The optimized caller shrank from 1,028 to 1,024 instruction bytes. The Wasm program grew from 1,890 to 1,892 bytes. This comparison cannot isolate the cost of register allocation or explain browser timings.

The [C and C++ row loops](scan_rows.c) call a [counter](count_matched.c) with `i8x16.sub` in Clang's assembly and `vpsubb` in Node code. [Rust](scan_rows.rs) checks slices and widens byte counts. [Zig](scan_rows.zig) uses 32-bit offsets. The instruction counts below cover static operations in optimized callers warmed at 64 bytes. A separate callee can do additional work. We captured machine code only in Node.

At 64 bytes the new and old Metal Lang programs never call the long counter. A [separate diagnostic](placement_diagnostics.py) warms each driver for 16 batches at 128 bytes and again in a fresh Node process at 384 bytes. The C loop counts four masks per 64-byte step for a 128-byte field. The Metal Lang helper counts eight masks in one step. Both use four vector accumulators for a 384-byte field.

The [listing hashes](history/placement/compiled/diagnostics.json) remove process addresses from branch and call targets while keeping local labels. Two other addresses varied between runs. The diagnostic replaces the immediate in `movq r10` only when the following `vpmaddubsw` or `vpmaddwd` reads a constant through that register. It preserves literal vector data. Both Metal Lang builds produced the same normalized helper listing at both widths, with 1,952 instruction bytes. C produced one listing of 2,968 bytes. The extra time for long fields on Node occurred even with the same helper instructions. The caller and the path into the helper changed.

## Measurement

The [compiled comparison](placement_runs.py) verifies the original programs and timed drivers of d851506 and all five peers against the [previous manifest](history/vectors/compiled/builds.json). The [new manifest](history/placement/compiled/builds.json) includes tool versions, source hashes, module identities and Node code sizes. The common adapter retains each row loop, removes unused Metal Lang I/O, relocates its helper call and checks function bodies. Copy runs the new Metal Lang bytes in another instance. C and C++ also produced identical drivers.

The [harness](scan_rows.js) times arithmetic, counting and output stores for 1,048,576 fields. Each batch uses all 16 starting offsets and 256 keys. Lengths in a range occur equally often. The raw name `aligned` denotes width 64 with all starting offsets. The harness fills output with a sentinel before each batch, then checks every count against independent histograms and verifies that the input is unchanged. These are valid requests on a small resident input. Metal Lang checks arithmetic and bounds. Rust uses slices. The other peers use raw memory. Application startup and sustained streaming are outside this comparison.

Each run uses two schedules in fresh processes. The second reverses engine, workload and instance creation order and applies the same seeded shuffle to the reversed list. Every round uses one salt across all programs. Each schedule has three warmups per workload and seven timed rounds for probes or 13 for compiled builds. The second comparison reuses the exact timed binaries. A clean build after integrating the native change in 4e96a44 reproduced the manifest and the separate diagnostics byte for byte. The host was an Intel Core i9-14900HX running Linux 7.3.6-17-omarchy with Python 3.14.10. Measurements used CPU 26, nice level 18 and idle I/O priority.

Tables show pooled median milliseconds per batch, rounded for display. Lower is faster. **Both orders** compares Metal Lang with the fastest peer in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. **Copy gap** is the larger of the absolute median differences between the two identical pairs. **Within gap** flags a margin no larger than this difference. This check gives no confidence interval. Coarse timers produce ties, and choosing probes and the fastest peer on a single machine can bias the results. Host observations recorded CPU pressure, throttling, I/O pressure and memory pressure. The [raw samples](history/placement) retain each timing, the number of host observations, risks and gaps. The host monitor skipped its acceptance test.

## Reproduce

Check the six archived JSON files against [their SHA-256 hashes](history/placement/SHA256SUMS) with `(cd bench/web/history/placement && sha256sum -c SHA256SUMS)`. The report checks the same hashes when reading the archive.

Use the versions recorded in the manifest and the [web toolchain](README.md). Run from the repository root at this report's revision with an on-disk `TMPDIR`. Set `cpu` to an available logical CPU and leave another available for observation.

```sh
make -j1 slop
out="$PWD/build/web-bench/placement"
mkdir -p "$out/src-d851506" "$out/probes"
git archive d851506 Makefile src native | tar -xf - -C "$out/src-d851506"
make -C "$out/src-d851506" -j1 slop
cp "$out/src-d851506/slop" "$out/d851506"
python3 bench/web/placement_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/placement_guard.py --cpu "$cpu"
python3 bench/web/placement_runs.py --cpu "$cpu"
python3 bench/web/placement_runs.py --cpu "$cpu" --repeat
python3 bench/web/placement_diagnostics.py
python3 bench/web/placement_report.py --input "$out" --rebuilt
```

To check the archive without timing, stop after copying the old compiler. On matching hardware with the same tools run these checks.

```sh
python3 bench/web/placement_runs.py
python3 bench/web/placement_diagnostics.py
python3 bench/web/placement_report.py --rebuilt
node bench/web/test_spans.mjs placement
python3 bench/web/test_placement_runs.py
KERN_WABT=1 node tests/wasm_fixed.mjs
make -j1 wasm-proofs
```

Inspect the compiler assembly, Wasm text, driver disassembly, optimized Node listings and inlining traces under `build/web-bench/placement/compiled`. The `exports` subdirectory contains the programs, Wasm binaries and disassembly for all 11 capacity and mask combinations. The [driver tests](test_spans.mjs) check every match pattern below 16 bytes for keys zero and 255, all starting offsets and selected lengths through the end of the input. The [web check](report.py) compares the generated tables with this page.

<!-- placement results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

Each lead or loss must hold in all four schedules. Both pooled margins must exceed the respective copy gaps. Other results include ties, changes of order and small differences.

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| Probed widths | d851506 | 11 | 0 | 17 |
| Probed widths | Fastest peer | 18 | 1 | 9 |
| Other widths | d851506 | 2 | 3 | 15 |
| Other widths | Fastest peer | 12 | 2 | 6 |
| All | d851506 | 13 | 3 | 32 |
| All | Fastest peer | 30 | 3 | 15 |

The next table breaks down results by width. The first two columns compare only the two pooled medians with d851506. The peer columns also require agreement across schedules and margins larger than the copy gaps.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 16 | 2 | 0 | 2 | 1 | 1 |
| 32 | 2 | 0 | 1 | 0 | 3 |
| 64 | 2 | 0 | 3 | 0 | 1 |
| 96 | 2 | 0 | 3 | 0 | 1 |
| 0 to 127 | 2 | 0 | 3 | 0 | 1 |
| 0 to 15 | 1 | 0 | 3 | 0 | 1 |
| 128 to 255 | 1 | 1 | 2 | 1 | 1 |
| 384 to 511 | 0 | 2 | 2 | 1 | 1 |
| 48 | 3 | 1 | 3 | 0 | 1 |
| 80 | 3 | 0 | 3 | 0 | 1 |
| 112 | 0 | 1 | 2 | 0 | 2 |
| 64 to 127 | 1 | 0 | 3 | 0 | 1 |
| Total | 19 | 5 | 30 | 3 | 15 |

### First comparison

Slop recorded **39/5/4** against the lowest peer median and **22/18/8** against d851506, in faster/equal/slower order. The peer result held in both schedules in 43 of 48 cases. In 10 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.573 | 2.755 | 5.004 | 5.024 | 6.155 | 2.766 | 4.069 | 2.552 |
| 16 | Chromium | 2.500 | 2.700 | 5.150 | 5.050 | 5.600 | 2.800 | 4.600 | 2.500 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 5.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.762 | 3.324 | 5.955 | 5.900 | 9.673 | 2.763 | 4.250 | 2.770 |
| 32 | Chromium | 2.800 | 2.900 | 6.200 | 6.100 | 9.150 | 2.950 | 4.300 | 2.800 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 3.839 | 4.421 | 6.761 | 6.604 | 15.497 | 4.159 | 5.406 | 3.694 |
| 64 | Chromium | 3.500 | 3.800 | 5.500 | 5.500 | 13.500 | 4.850 | 5.100 | 3.450 |
| 64 | Firefox | 4.000 | 4.500 | 5.000 | 5.000 | 15.000 | 4.000 | 5.500 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 16.000 | 5.000 | 5.000 | 4.000 |
| 96 | Node | 4.348 | 5.325 | 7.877 | 7.883 | 20.849 | 5.461 | 5.943 | 4.340 |
| 96 | Chromium | 4.500 | 4.600 | 7.700 | 7.800 | 19.200 | 5.400 | 6.200 | 4.400 |
| 96 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 21.500 | 5.500 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 6.000 | 6.500 | 22.000 | 7.000 | 6.000 | 5.000 |
| 0 to 127 | Node | 4.202 | 4.382 | 7.657 | 7.683 | 16.361 | 8.889 | 8.830 | 4.193 |
| 0 to 127 | Chromium | 4.100 | 4.200 | 7.600 | 7.500 | 15.600 | 9.000 | 8.800 | 4.150 |
| 0 to 127 | Firefox | 5.000 | 5.000 | 6.000 | 7.000 | 17.000 | 10.000 | 9.000 | 5.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 7.000 | 7.000 | 17.000 | 11.000 | 8.000 | 4.000 |
| 0 to 15 | Node | 3.274 | 3.583 | 8.081 | 8.090 | 5.236 | 7.071 | 6.501 | 3.275 |
| 0 to 15 | Chromium | 3.200 | 3.100 | 8.100 | 8.100 | 5.400 | 6.900 | 6.200 | 3.200 |
| 0 to 15 | Firefox | 3.000 | 3.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 9.000 | 8.000 | 5.000 | 8.000 | 6.000 | 4.000 |
| 128 to 255 | Node | 9.592 | 9.711 | 10.812 | 10.781 | 38.711 | 13.995 | 13.380 | 9.721 |
| 128 to 255 | Chromium | 9.800 | 9.600 | 10.900 | 10.950 | 35.900 | 14.200 | 13.700 | 9.800 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 40.000 | 14.000 | 13.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 11.000 | 11.000 | 46.000 | 16.000 | 13.000 | 10.000 |
| 384 to 511 | Node | 14.071 | 13.777 | 15.197 | 15.238 | 83.642 | 25.147 | 21.674 | 13.962 |
| 384 to 511 | Chromium | 13.300 | 12.900 | 14.150 | 14.100 | 70.050 | 23.400 | 20.900 | 13.200 |
| 384 to 511 | Firefox | 15.500 | 15.000 | 15.000 | 15.000 | 95.500 | 25.000 | 22.500 | 15.000 |
| 384 to 511 | WebKit | 18.000 | 18.000 | 15.000 | 16.000 | 102.000 | 26.000 | 23.000 | 18.000 |
| 48 | Node | 3.180 | 3.671 | 5.847 | 5.845 | 12.629 | 3.432 | 4.997 | 3.173 |
| 48 | Chromium | 3.200 | 3.400 | 6.300 | 6.250 | 11.700 | 3.400 | 5.250 | 3.200 |
| 48 | Firefox | 3.000 | 4.000 | 5.000 | 5.000 | 12.000 | 3.000 | 7.000 | 3.000 |
| 48 | WebKit | 3.500 | 3.000 | 5.000 | 5.000 | 12.000 | 5.000 | 5.000 | 4.000 |
| 80 | Node | 3.900 | 4.683 | 7.818 | 7.815 | 17.798 | 4.813 | 6.029 | 3.918 |
| 80 | Chromium | 3.900 | 4.100 | 8.000 | 7.950 | 17.000 | 5.150 | 6.400 | 4.000 |
| 80 | Firefox | 4.000 | 5.000 | 6.000 | 6.000 | 19.000 | 6.000 | 7.000 | 4.000 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.797 | 4.844 | 8.157 | 8.212 | 23.398 | 6.044 | 6.347 | 4.787 |
| 112 | Chromium | 5.900 | 5.050 | 8.500 | 8.500 | 22.650 | 6.000 | 6.600 | 5.900 |
| 112 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 25.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.925 | 5.059 | 8.444 | 8.453 | 22.041 | 10.186 | 9.857 | 4.927 |
| 64 to 127 | Chromium | 5.100 | 5.200 | 8.500 | 8.400 | 21.300 | 10.500 | 9.900 | 5.100 |
| 64 to 127 | Firefox | 6.000 | 5.000 | 7.000 | 7.000 | 23.000 | 11.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 12.000 | 10.000 | 5.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -6.6% | AssemblyScript | lead | yes | 23/0/3 | 0.021 | no |
| 16 | Chromium | -7.4% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 2/2/22 | 0.000 | no |
| 16 | WebKit | tie | AssemblyScript, Zig | tie | yes | 2/20/4 | 0.000 | yes |
| 32 | Node | -16.9% | AssemblyScript | lead | no | 10/0/16 | 0.055 | yes |
| 32 | Chromium | -3.4% | AssemblyScript | lead | yes | 22/3/1 | 0.100 | no |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 9/13/4 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 6/14/6 | 0.000 | yes |
| 64 | Node | -13.2% | AssemblyScript | lead | yes | 24/0/2 | 0.157 | no |
| 64 | Chromium | -7.9% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 64 | Firefox | -11.1% | AssemblyScript | tie | yes | 6/12/8 | 0.000 | yes |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 23/3/0 | 0.000 | no |
| 96 | Node | -18.3% | AssemblyScript | lead | yes | 26/0/0 | 0.009 | no |
| 96 | Chromium | -2.2% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 96 | Firefox | tie | AssemblyScript | lead | no | 14/10/2 | 0.000 | no |
| 96 | WebKit | tie | C, Zig | lead | yes | 26/0/0 | 0.500 | no |
| 0 to 127 | Node | -4.1% | C | lead | yes | 26/0/0 | 0.026 | no |
| 0 to 127 | Chromium | -2.4% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 127 | Firefox | tie | C | lead | yes | 24/1/1 | 1.000 | yes |
| 0 to 127 | WebKit | tie | C, C++ | lead | yes | 25/0/1 | 0.000 | no |
| 0 to 15 | Node | -8.6% | Rust | lead | yes | 26/0/0 | 0.009 | no |
| 0 to 15 | Chromium | +3.2% | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | lead | yes | 23/2/1 | 1.000 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 26/0/0 | 1.000 | yes |
| 128 to 255 | Node | -1.2% | C++ | lead | yes | 26/0/0 | 0.128 | no |
| 128 to 255 | Chromium | +2.1% | C | lead | yes | 25/0/1 | 0.050 | no |
| 128 to 255 | Firefox | tie | C, C++ | loss | yes | 4/6/16 | 0.000 | no |
| 128 to 255 | WebKit | tie | C, C++ | lead | no | 13/12/1 | 0.000 | no |
| 384 to 511 | Node | +2.1% | C | lead | yes | 25/0/1 | 0.109 | no |
| 384 to 511 | Chromium | +3.1% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 384 to 511 | Firefox | +3.3% | C, C++ | loss | yes | 1/12/13 | 0.500 | yes |
| 384 to 511 | WebKit | tie | C | loss | yes | 1/0/25 | 1.000 | no |
| 48 | Node | -13.4% | AssemblyScript | lead | yes | 26/0/0 | 0.007 | no |
| 48 | Chromium | -5.9% | AssemblyScript | lead | yes | 25/0/1 | 0.050 | no |
| 48 | Firefox | -25.0% | AssemblyScript | tie | yes | 6/16/4 | 0.000 | yes |
| 48 | WebKit | +16.7% | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.500 | no |
| 80 | Node | -16.7% | AssemblyScript | lead | yes | 26/0/0 | 0.018 | no |
| 80 | Chromium | -4.9% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 80 | Firefox | -20.0% | C, C++, AssemblyScript | lead | yes | 25/1/0 | 0.000 | no |
| 80 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | -1.0% | AssemblyScript | lead | yes | 25/0/1 | 0.056 | no |
| 112 | Chromium | +16.8% | AssemblyScript | lead | no | 15/6/5 | 0.000 | no |
| 112 | Firefox | tie | AssemblyScript | lead | no | 14/11/1 | 0.000 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Node | -2.6% | C | lead | yes | 26/0/0 | 0.009 | no |
| 64 to 127 | Chromium | -1.9% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 64 to 127 | Firefox | +20.0% | C, C++ | lead | yes | 25/1/0 | 1.000 | yes |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |

### Same binaries in a second run

Slop recorded **38/6/4** against the lowest peer median and **22/17/9** against d851506, in faster/equal/slower order. The peer result held in both schedules in 43 of 48 cases. In 8 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.585 | 2.744 | 4.976 | 4.928 | 6.208 | 2.722 | 4.073 | 2.606 |
| 16 | Chromium | 2.400 | 2.700 | 5.100 | 5.200 | 5.600 | 2.800 | 4.600 | 2.450 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 5.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.841 | 3.490 | 5.942 | 6.009 | 9.969 | 2.791 | 4.399 | 2.829 |
| 32 | Chromium | 2.900 | 3.100 | 6.400 | 6.300 | 9.700 | 3.100 | 4.550 | 2.800 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 3.568 | 4.139 | 6.487 | 6.319 | 14.658 | 4.036 | 5.163 | 3.566 |
| 64 | Chromium | 3.600 | 4.000 | 5.750 | 5.800 | 14.150 | 5.100 | 5.300 | 3.700 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 4.000 | 6.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 96 | Node | 4.432 | 5.417 | 8.020 | 8.046 | 21.293 | 5.563 | 6.063 | 4.432 |
| 96 | Chromium | 4.700 | 4.800 | 8.200 | 8.200 | 20.200 | 5.650 | 6.450 | 4.700 |
| 96 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 21.000 | 5.500 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 22.000 | 7.000 | 7.000 | 5.000 |
| 0 to 127 | Node | 4.294 | 4.497 | 7.780 | 7.860 | 16.634 | 9.077 | 9.084 | 4.296 |
| 0 to 127 | Chromium | 4.300 | 4.500 | 7.800 | 8.000 | 16.200 | 9.350 | 9.300 | 4.300 |
| 0 to 127 | Firefox | 4.000 | 5.000 | 6.000 | 6.000 | 17.000 | 10.000 | 9.000 | 4.000 |
| 0 to 127 | WebKit | 5.000 | 4.000 | 7.000 | 7.000 | 17.500 | 11.000 | 8.000 | 4.000 |
| 0 to 15 | Node | 3.354 | 3.961 | 8.205 | 8.284 | 5.258 | 7.126 | 6.627 | 3.358 |
| 0 to 15 | Chromium | 3.500 | 3.600 | 8.900 | 8.900 | 5.850 | 7.400 | 6.950 | 3.550 |
| 0 to 15 | Firefox | 4.000 | 3.000 | 7.000 | 7.500 | 5.000 | 7.000 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 9.000 | 9.000 | 5.000 | 8.000 | 6.000 | 4.000 |
| 128 to 255 | Node | 9.748 | 9.807 | 10.972 | 11.076 | 38.967 | 14.196 | 13.324 | 9.757 |
| 128 to 255 | Chromium | 10.900 | 10.500 | 11.600 | 11.700 | 39.850 | 15.750 | 14.650 | 10.900 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 41.000 | 14.500 | 13.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 11.000 | 11.000 | 46.000 | 16.000 | 13.000 | 10.000 |
| 384 to 511 | Node | 13.614 | 13.350 | 14.750 | 14.710 | 81.710 | 24.306 | 20.844 | 13.600 |
| 384 to 511 | Chromium | 14.250 | 14.150 | 15.100 | 15.500 | 76.550 | 25.500 | 22.700 | 14.300 |
| 384 to 511 | Firefox | 15.000 | 15.000 | 15.000 | 15.000 | 96.000 | 24.000 | 22.000 | 15.000 |
| 384 to 511 | WebKit | 18.000 | 18.000 | 16.000 | 16.000 | 101.500 | 26.000 | 23.000 | 18.000 |
| 48 | Node | 3.247 | 3.786 | 5.955 | 5.954 | 12.951 | 3.523 | 5.144 | 3.245 |
| 48 | Chromium | 3.400 | 3.650 | 6.600 | 6.600 | 12.700 | 3.650 | 5.700 | 3.450 |
| 48 | Firefox | 3.000 | 4.000 | 5.000 | 5.000 | 12.000 | 3.000 | 6.500 | 3.000 |
| 48 | WebKit | 3.500 | 3.000 | 6.000 | 5.000 | 13.000 | 5.000 | 5.000 | 4.000 |
| 80 | Node | 4.016 | 4.875 | 8.117 | 8.116 | 18.483 | 4.898 | 6.227 | 4.020 |
| 80 | Chromium | 4.150 | 4.300 | 8.300 | 8.400 | 17.800 | 5.350 | 6.700 | 4.200 |
| 80 | Firefox | 4.000 | 5.000 | 6.000 | 6.000 | 19.500 | 6.000 | 7.000 | 5.000 |
| 80 | WebKit | 5.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.968 | 4.924 | 8.470 | 8.538 | 24.130 | 6.249 | 6.543 | 4.977 |
| 112 | Chromium | 6.050 | 5.200 | 8.700 | 8.700 | 23.100 | 6.100 | 6.700 | 6.000 |
| 112 | Firefox | 5.000 | 6.000 | 7.000 | 7.500 | 25.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 5.063 | 5.187 | 8.668 | 8.803 | 23.059 | 10.503 | 10.210 | 5.059 |
| 64 to 127 | Chromium | 5.300 | 5.300 | 8.800 | 8.650 | 21.850 | 10.900 | 10.200 | 5.200 |
| 64 to 127 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 11.000 | 10.000 | 5.500 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 12.000 | 9.500 | 5.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -5.8% | AssemblyScript | lead | yes | 21/0/5 | 0.048 | no |
| 16 | Chromium | -11.1% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 1/4/21 | 0.000 | no |
| 16 | WebKit | tie | AssemblyScript, Zig | tie | yes | 4/18/4 | 0.000 | yes |
| 32 | Node | -18.6% | AssemblyScript | loss | no | 14/0/12 | 0.067 | yes |
| 32 | Chromium | -6.5% | AssemblyScript | lead | yes | 21/2/3 | 0.100 | no |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 9/13/4 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | no | 2/19/5 | 0.000 | yes |
| 64 | Node | -13.8% | AssemblyScript | lead | yes | 26/0/0 | 0.168 | no |
| 64 | Chromium | -10.0% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 64 | Firefox | tie | AssemblyScript | tie | yes | 4/17/5 | 0.000 | yes |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 21/5/0 | 0.000 | no |
| 96 | Node | -18.2% | AssemblyScript | lead | yes | 26/0/0 | 0.027 | no |
| 96 | Chromium | -2.1% | AssemblyScript | lead | yes | 25/0/1 | 0.000 | no |
| 96 | Firefox | tie | AssemblyScript | lead | no | 15/11/0 | 0.000 | no |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 127 | Node | -4.5% | C | lead | yes | 26/0/0 | 0.080 | no |
| 0 to 127 | Chromium | -4.4% | C | lead | yes | 26/0/0 | 0.200 | no |
| 0 to 127 | Firefox | -20.0% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | WebKit | +25.0% | C, C++ | lead | yes | 25/0/1 | 1.000 | no |
| 0 to 15 | Node | -15.3% | Rust | lead | yes | 26/0/0 | 0.079 | no |
| 0 to 15 | Chromium | -2.8% | Rust | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 15 | Firefox | +33.3% | Rust, Zig | lead | yes | 23/3/0 | 0.500 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 128 to 255 | Node | -0.6% | C | lead | yes | 26/0/0 | 0.104 | no |
| 128 to 255 | Chromium | +3.8% | C | lead | yes | 22/0/4 | 0.100 | no |
| 128 to 255 | Firefox | tie | C, C++ | loss | yes | 3/9/14 | 0.000 | no |
| 128 to 255 | WebKit | tie | C, C++ | lead | no | 11/13/2 | 0.000 | no |
| 384 to 511 | Node | +2.0% | C++ | lead | yes | 23/0/3 | 0.040 | no |
| 384 to 511 | Chromium | +0.7% | C | lead | yes | 24/0/2 | 0.400 | no |
| 384 to 511 | Firefox | tie | C, C++ | tie | yes | 7/8/11 | 0.000 | yes |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 2/0/24 | 0.000 | no |
| 48 | Node | -14.2% | AssemblyScript | lead | yes | 26/0/0 | 0.002 | no |
| 48 | Chromium | -6.8% | AssemblyScript | lead | yes | 25/1/0 | 0.050 | no |
| 48 | Firefox | -25.0% | AssemblyScript | tie | yes | 7/12/7 | 0.000 | yes |
| 48 | WebKit | +16.7% | C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 1.000 | no |
| 80 | Node | -17.6% | AssemblyScript | lead | yes | 26/0/0 | 0.003 | no |
| 80 | Chromium | -3.5% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 80 | Firefox | -20.0% | C, C++, AssemblyScript | lead | yes | 25/1/0 | 1.000 | no |
| 80 | WebKit | +25.0% | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 1.000 | yes |
| 112 | Node | +0.9% | AssemblyScript | lead | yes | 26/0/0 | 0.068 | no |
| 112 | Chromium | +16.3% | AssemblyScript | lead | no | 12/5/9 | 0.050 | no |
| 112 | Firefox | -16.7% | AssemblyScript | lead | yes | 17/6/3 | 0.500 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Node | -2.4% | C | lead | yes | 25/0/1 | 0.135 | no |
| 64 to 127 | Chromium | tie | C++ | lead | yes | 26/0/0 | 0.150 | no |
| 64 to 127 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1892 | 1484 | 1024 | 11 | 11 | 11 |
| Prior | 1890 | 1482 | 1028 | 11 | 11 | 11 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1892 | 1484 | 1024 | 11 | 11 | 11 |

### Separate count helpers after longer warmups

| Build | Warmup bytes | Code bytes | Compares | Masks | Byte subtractions | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 128 | 1952 | 49 | 17 | 32 | 17 |
| Slop | 384 | 1952 | 49 | 17 | 32 | 17 |
| Prior | 128 | 1952 | 49 | 17 | 32 | 17 |
| Prior | 384 | 1952 | 49 | 17 | 32 | 17 |
| C | 128 | 2968 | 55 | 27 | 24 | 27 |
| C | 384 | 2968 | 55 | 27 | 24 | 27 |

## Small exported programs

Each engine passed 10,576 checks on both sets of exports combined. Sizes cover the entire module. Every previous caller used the helper on one branch.

| Capacity | Mask | Prior bytes | Slop bytes | Slop calls helper |
| --- | --- | --- | --- | --- |
| 16 | none | 1279 | 460 | no |
| 63 | none | 1330 | 511 | no |
| 127 | none | 1441 | 621 | no |
| 128 | none | 1441 | 1466 | yes |
| 256 | none | 1441 | 1466 | yes |
| 256 | 15 | 1444 | 382 | no |
| 256 | 31 | 1444 | 456 | no |
| 256 | 63 | 1444 | 506 | no |
| 256 | 127 | 1445 | 615 | no |
| 256 | 255 | 1445 | 1470 | yes |
| 47 | 127 | 1308 | 489 | no |

## Store address and result

| Bytes | Engine | Prior | Early | Hold | Late | Wide | Add | Narrow | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.662 | 3.252 | 2.668 | 3.193 | 3.556 | 2.771 | 2.685 | 2.664 |
| 16 | Chromium | 2.700 | 3.000 | 2.700 | 2.950 | 2.700 | 2.700 | 2.800 | 2.800 |
| 16 | Firefox | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 3.260 | 3.692 | 3.313 | 3.455 | 3.480 | 3.276 | 3.311 | 3.335 |
| 32 | Chromium | 3.000 | 3.300 | 3.000 | 3.400 | 3.100 | 3.100 | 3.000 | 3.150 |
| 32 | Firefox | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 48 | Node | 4.038 | 4.373 | 4.025 | 3.727 | 4.238 | 3.988 | 4.036 | 4.021 |
| 48 | Chromium | 3.400 | 3.800 | 3.450 | 3.700 | 3.500 | 3.550 | 3.650 | 3.500 |
| 48 | Firefox | 4.500 | 4.500 | 5.000 | 4.500 | 4.000 | 5.000 | 4.000 | 5.000 |
| 48 | WebKit | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| 64 | Node | 4.256 | 4.483 | 4.173 | 4.607 | 4.450 | 4.215 | 4.148 | 4.161 |
| 64 | Chromium | 4.300 | 4.500 | 4.050 | 4.250 | 4.000 | 4.400 | 4.200 | 4.050 |
| 64 | Firefox | 4.000 | 5.000 | 4.500 | 5.000 | 4.500 | 4.000 | 4.500 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 96 | Node | 5.183 | 5.543 | 5.202 | 5.012 | 5.278 | 5.173 | 5.226 | 5.199 |
| 96 | Chromium | 4.550 | 4.900 | 4.500 | 5.200 | 4.550 | 4.600 | 4.700 | 4.550 |
| 96 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 5.000 |
| 96 | WebKit | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.500 |
| 0 to 127 | Node | 4.708 | 5.232 | 4.578 | 4.542 | 4.581 | 4.729 | 4.579 | 4.540 |
| 0 to 127 | Chromium | 4.300 | 4.500 | 4.300 | 4.450 | 4.350 | 4.500 | 4.300 | 4.350 |
| 0 to 127 | Firefox | 4.500 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 | 4.500 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| 0 to 15 | Node | 3.870 | 3.490 | 3.573 | 4.258 | 3.315 | 3.937 | 3.795 | 3.582 |
| 0 to 15 | Chromium | 3.500 | 3.650 | 3.250 | 4.450 | 3.200 | 3.300 | 3.350 | 3.250 |
| 0 to 15 | Firefox | 3.500 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |

## Length checks

| Bytes | Engine | Prior | Hot | Full | Tiny | Lead | Cold | FullWidth | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.622 | 3.108 | 2.887 | 3.109 | 2.858 | 2.444 | 2.884 | 2.618 |
| 16 | Chromium | 2.600 | 3.100 | 3.200 | 3.100 | 3.100 | 2.400 | 2.700 | 2.650 |
| 16 | Firefox | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 | 4.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 3.370 | 3.119 | 3.329 | 3.120 | 2.861 | 2.722 | 3.143 | 3.401 |
| 32 | Chromium | 2.900 | 3.100 | 3.400 | 3.150 | 3.100 | 2.700 | 2.900 | 2.900 |
| 32 | Firefox | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 32 | WebKit | 3.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 |
| 48 | Node | 3.622 | 3.273 | 3.443 | 3.293 | 3.105 | 3.122 | 3.396 | 3.616 |
| 48 | Chromium | 3.300 | 3.200 | 3.700 | 3.400 | 3.300 | 3.100 | 3.400 | 3.400 |
| 48 | Firefox | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.500 |
| 48 | WebKit | 3.000 | 4.000 | 5.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.500 |
| 64 | Node | 3.977 | 3.756 | 4.122 | 3.885 | 3.492 | 3.458 | 3.910 | 3.974 |
| 64 | Chromium | 3.700 | 3.800 | 4.200 | 3.900 | 3.750 | 3.400 | 3.650 | 3.700 |
| 64 | Firefox | 4.000 | 4.500 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 96 | Node | 5.158 | 4.454 | 5.000 | 4.426 | 4.328 | 4.222 | 4.931 | 5.159 |
| 96 | Chromium | 4.500 | 4.500 | 4.900 | 4.500 | 4.500 | 4.300 | 4.500 | 4.500 |
| 96 | Firefox | 4.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| 96 | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 4.302 | 4.162 | 4.568 | 4.083 | 4.097 | 4.117 | 4.364 | 4.308 |
| 0 to 127 | Chromium | 4.200 | 4.200 | 4.650 | 4.100 | 4.350 | 4.100 | 4.200 | 4.150 |
| 0 to 127 | Firefox | 4.500 | 5.000 | 4.500 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 |
| 0 to 127 | WebKit | 5.000 | 4.000 | 5.000 | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 |
| 0 to 15 | Node | 3.870 | 3.238 | 3.007 | 2.887 | 3.096 | 3.209 | 3.814 | 3.876 |
| 0 to 15 | Chromium | 3.000 | 3.200 | 3.100 | 2.900 | 3.200 | 3.100 | 3.050 | 3.100 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/placement/probes/runs.json) | 26 | 4,697,620,480 | 94 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [guard](history/placement/guard/runs.json) | 26 | 4,697,620,480 | 93 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/placement/compiled/runs.json) | 26 | 12,884,901,888 | 248 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [repeat](history/placement/repeat/runs.json) | 26 | 12,884,901,888 | 253 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, memory_pressure_over_5pct |

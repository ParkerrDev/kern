# Counting both ends of a short field

Metal Lang now compares fields of two to 15 bytes with one SIMD comparison, even for unaligned fields. In batches covering every length from zero to 15, median time fell by **21.6% to 37.5%** against 86120b7 across four engines and two runs. Chromium took 4.4 and 4.6 ms per 1,048,576 counts. Rust took 5.25 and 5.5 ms. In Node, Rust still had the lower pooled median on both runs. Firefox and WebKit tied Rust on both.

The longer fields motivated this experiment. At 128 to 255 bytes, Metal Lang's Node median fell from 11.403 to 10.573 ms and from 10.750 to 9.995 ms in the repeat. The 384 to 511 byte batch improved in Node and Chromium on both runs. These gains did not extend to every engine. WebKit took 11 ms against 10 ms at 128 to 255 bytes in the first run and tied in the repeat. Chromium's 64-byte batch took 0.1 ms longer in both runs. The Metal Lang driver grew by 12 bytes and its optimized Node caller by 60 instruction bytes.

Across 32 engine and length combinations, Metal Lang led the fastest peer in 12, tied in seven and trailed in 13. Repeating the same binaries gave 16 leads, five ties and 11 losses. Only **11 leads and eight losses** held in all four schedules with differences larger than the duplicate builds in both runs. The remaining 13 cases include ties or uncertain results. The [raw comparisons](history/spans) preserve all four sets of probes as well as both full runs.

## What changed

The [Metal Lang program](scan_rows.kn) reads a start, size and key from the surrounding loop and calls `countbyte`. For a small example take a field with ten bytes. Load the last eight bytes into the low half of a vector and insert the first eight into the high half. One byte comparison and one bit mask produce 16 bits. Shifting right by six removes the overlap. The remaining bits correspond to bytes 8 and 9 followed by bytes 0 through 7. A population count needs no reordering.

The [Wasm emitter](../../src/wasm_stream.s) uses the largest width in 8, 4 and 2 that fits in the field. For width four or two, it clears the unused comparison bits before shifting. This matters for key zero and for the replicated two-byte load. Each load stays inside the requested slice. Lengths zero and one have their own path. The caller checks the full length before narrowing, checks the start against capacity minus length, then checks the key. A size above capacity or at least 128 takes the original checked helper. The compiler now puts that call first and tests lengths below 16 before testing any vector groups. The helper and the actual work it does on long inputs did not change.

For [`store32`](../../src/wasm_task.s), a complete `countbyte` result fits in 32 bits because the stream buffer limit is 512 MiB. An unsigned `load32` already fits by construction. The [expression parser](../../src/task_expr.s) identifies those two cases for Wasm. Parentheses preserve the result. Arithmetic clears that information. This saves a shift and compare sequence for direct stores while retaining the destination check and the order of evaluation. See [the tests](../../tests/wasm_fixed.mjs) for out-of-bounds loads and stores, oversized keys, signed values and arithmetic that overflows the destination. [Lean](../../proofs/WasmCount.lean) checks the index mapping in both directions, the overlap and padding masks, and the arithmetic bounds. Testing still has to connect the model to emitted code.

## The competing implementations

The [previous experiment](scan-rows.md) found a regression for some lengths over 127. In the [C and C++ counter](count_matched.c), the long loop subtracts byte comparison masks into four vectors. The Wasm and Clang assembly contain `i8x16.sub`. Node emits `vpsubb` in that helper. For these builds the V8 inlining trace left the 959-byte function out of the caller. The first set of probes tried expanding the Metal Lang caller to cover longer fields. That cost time at 384 to 511 bytes. We retained the vector accumulators and changed the branches around the call instead.

The [Rust source](../rust/src/lib.rs) compiles to four-byte loads, byte comparisons and widening in the [loop](scan_rows.rs). The Node listing includes `vpmovzxbw`, `vpmovzxwd` and `vpaddd`. In the new Metal Lang caller the three insertion widths correspond to `vpinsrq`, `vpinsrd` and `vpinsrw`. Each is followed by a byte comparison and mask extraction. [AssemblyScript](count.ts) still has a particularly short loop for complete vectors. The diagnostic warms the 64-byte case in separate Node processes. The table counts instructions in the optimized caller only, so a zero count can mean the operation lives in a callee. Metal Lang's 794-byte helper is cold during this diagnostic. There are no browser machine code measurements.

## How to read the comparison

**Metal Lang** and **Copy** are separate instances of the new build. **Prior** is 86120b7. **Base** is b700700, before the variable-length inline path. The [manifest](history/spans/compiled/builds.json) contains the compiler versions, input hashes, original and timed Wasm hashes, and Node code sizes. Both old Metal Lang drivers and all five peer drivers must match the [original builds](history/row-scans/final/builds.json) byte for byte. C and C++ also produce identical code. The compilers produce the count functions and caller loops. The harness removes unused Metal Lang I/O, relocates the helper call and verifies each retained body after assembling the common adapter. Only the probes below use edited Wasm instructions.

The [timed driver](scan_rows.js) invokes one batch of 1,048,576 counts, including address arithmetic and output stores. Each batch cycles over 16 starting offsets and 256 keys on one resident input. Within a range, each length occurs equally often. The raw name `aligned` describes a runtime width of 64. The addresses still vary. Before every batch the driver poisons the output. After timing it verifies every answer against an independent histogram and checks the input. The engines run the same valid requests. Metal Lang keeps checked arithmetic and slice bounds. Rust uses slices. C, C++, Zig and AssemblyScript use raw memory accesses. This workload measures repeated reads near the start of a buffer. It does not measure a file stream, browser startup or a full application.

The measurements used logical CPU 26 on an Intel Core i9-14900HX running Linux 7.3.6-17-omarchy. Each schedule uses a fresh process or browser, three warmup rounds per workload and 13 timed rounds for compiled builds or seven for probes. The second schedule reverses engine, workload and creation order and runs the seeded shuffles on the reversed list. Each build uses the same salt in each round. The repeat uses the measured drivers again in fresh processes. All samples remain in the report. Timings are pooled median milliseconds for each run, lower is faster. The report rounds only for display. Coarse browser clocks can produce ties.

**Metal Lang** in the result column compares the unrounded median with the lowest peer median. **Both orders** means that relationship held separately in each schedule. **Paired** counts faster, equal and slower rounds against the first listed peer with that lowest median. **Copy gap** is the larger absolute difference between the Metal Lang and Copy medians and the C and C++ medians. **Within gap** flags a peer difference no greater than this diagnostic. The diagnostic supplies no confidence interval. Selecting the lowest peer and choosing experiments on one machine can bias rankings. The observer recorded pressure and throttling. Its flags and gaps are in the raw JSON. Acceptance was not run.

## Probes and failures

In the four probe tables **Prior** and **Copy** both run 86120b7. The [probe builder](span_probes.py) replaces a call inside the loop from b700700. It verifies that reconstructing the original short path yields the driver from 86120b7. All probes retain complete range and key checks. Only the check that the output fits 32 bits changes, and only when the direct count is bounded by the 327,600-byte buffer.

1. [Larger groups](span_probes.py) tries one extra group of 128 bytes in Peel. Eights, Fours, Pairs and Front loop over eight, four, two or one full vectors for fields below 512 bytes. Bits emits separate tests for 256 and 128 bytes. For example, the Bits driver grew from 1,634 to 2,156 bytes. In Node at 384 to 511 bytes, Bits took 19.092 ms versus 15.227 and 15.607 ms for the identical controls. Metal Lang retains the original threshold.
2. [Store checks](span_stores.py) compares an unsigned limit, an upper word test and a round trip through i32 in Limit, Shift and Wrap. Fits relies on the bound of the count. Small also puts the tiny field before the vector groups. Reverse puts the long call first.
3. [Field ends](span_edges.py) combines these orders in Long and checks the start and key separately in Split. Eight tries two overlapping eight-byte reads with two comparisons. Both adds a four-byte case. Edge puts the long call first with both overlap cases.
4. [Packed comparisons](span_packed.py) starts from Split. Pair uses one comparison for the two eight-byte loads. Quad adds four-byte loads. All adds two-byte loads. Short and Last try different guard orders. We chose All for compilation. The [compiler comparison](span_runs.py) requires the emitted driver to match that probe exactly.

## Reproduce

Use the [web toolchain](README.md) at the versions listed in the manifest. From the repository root, set `cpu` to an available processor, leave a second processor available for observation and set `TMPDIR` to an on-disk directory. Use a fresh build directory for each independent study. The following Bash commands keep the previous compiler sources separate. The recorded harness used Python 3.14.10, nice level 18 and idle I/O priority.

```sh
make -j1 slop wasm
out="$PWD/build/web-bench/spans"
old="$PWD/build/web-bench/inline-count"
mkdir -p "$out" "$old"
for rev in b700700 86120b7
do
  mkdir -p "$out/src-$rev"
  git archive "$rev" Makefile src native | tar -xf - -C "$out/src-$rev"
  make -C "$out/src-$rev" -j1 slop
done
cp "$out/src-b700700/slop" "$old/b700700"
cp "$out/src-86120b7/slop" "$out/86120b7"
for experiment in probes stores edges packed runs
do
  python3 "bench/web/span_${experiment}.py" --cpu "$cpu"
done
python3 bench/web/span_runs.py --cpu "$cpu" --repeat
mkdir -p "$out/groups"
cp "$out/runs.json" "$out/groups/"
python3 bench/web/span_report.py --input "$out" --rebuilt
```

To verify the archived results without timing, omit the experiment loop, repeat and local copy commands above. After building the old compilers run the following commands.

```sh
python3 bench/web/span_runs.py
python3 bench/web/span_report.py --rebuilt
node bench/web/test_spans.mjs
python3 bench/web/test_span_runs.py
KERN_WABT=1 node tests/wasm_fixed.mjs
make -j1 wasm-proofs
```

The build check compares the regenerated Wasm hashes and optimized Node instruction counts on matching hardware and tool versions. Look under `build/web-bench/spans/compiled` for the compiler assembly, Wasm text, driver disassembly, Node listings and inlining traces. [The driver checks](test_spans.mjs) cover every match pattern below 16 bytes with zero and 255 keys, offsets 0 through 15 and longer lengths through the last valid starting position. [The report](span_report.py) reads the archived samples by default. The [web report](report.py) verifies its generated tables.

<!-- span results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

The first two columns count engines with lower or higher Slop medians than 86120b7 in both runs. The peer columns require the same direction against the fastest peer in all four schedules and a pooled difference larger than the copy gap in each run. Other peer results include ties, changes of order and small differences. This is a descriptive check on this host.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 64 | 2 | 1 | 0 | 2 | 2 |
| 0 to 127 | 3 | 0 | 2 | 1 | 1 |
| 128 to 255 | 3 | 0 | 2 | 1 | 1 |
| 0 to 15 | 4 | 0 | 1 | 0 | 3 |
| 256 to 383 | 2 | 0 | 0 | 2 | 2 |
| 384 to 511 | 2 | 0 | 2 | 1 | 1 |
| 512 to 639 | 2 | 0 | 1 | 1 | 2 |
| 1920 to 2047 | 2 | 0 | 3 | 0 | 1 |
| Total | 20 | 1 | 11 | 8 | 13 |

### First comparison

Slop recorded **12/7/13** against the lowest peer median and **21/8/3** against 86120b7, in faster/equal/slower order. The peer result held in both schedules in 27 of 32 cases. In 8 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | Base | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.598 | 4.773 | 6.435 | 6.424 | 6.464 | 14.819 | 4.045 | 5.171 | 4.594 |
| 64 | Chromium | 4.800 | 4.700 | 6.300 | 5.600 | 5.600 | 13.550 | 4.800 | 5.100 | 4.800 |
| 64 | Firefox | 5.000 | 6.000 | 8.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 5.000 |
| 64 | WebKit | 5.000 | 5.000 | 6.000 | 5.000 | 5.000 | 16.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 7.507 | 8.691 | 9.577 | 8.958 | 8.862 | 18.796 | 10.191 | 9.465 | 7.419 |
| 0 to 127 | Chromium | 6.100 | 6.700 | 8.100 | 7.500 | 7.500 | 15.450 | 8.900 | 8.600 | 6.100 |
| 0 to 127 | Firefox | 8.000 | 8.500 | 10.000 | 7.000 | 7.000 | 18.000 | 10.000 | 9.000 | 8.000 |
| 0 to 127 | WebKit | 7.000 | 7.000 | 8.000 | 7.000 | 7.000 | 18.000 | 11.000 | 9.000 | 6.500 |
| 128 to 255 | Node | 10.573 | 11.403 | 10.829 | 11.445 | 11.350 | 39.454 | 14.777 | 13.663 | 10.637 |
| 128 to 255 | Chromium | 10.250 | 10.600 | 10.300 | 10.700 | 10.800 | 35.200 | 14.000 | 13.350 | 10.200 |
| 128 to 255 | Firefox | 12.000 | 13.000 | 12.000 | 10.000 | 10.000 | 42.000 | 15.000 | 14.000 | 12.000 |
| 128 to 255 | WebKit | 11.000 | 10.000 | 10.500 | 10.000 | 10.000 | 44.000 | 15.000 | 13.000 | 11.000 |
| 0 to 15 | Node | 5.780 | 7.434 | 11.251 | 8.948 | 8.832 | 5.636 | 7.754 | 7.202 | 5.845 |
| 0 to 15 | Chromium | 4.400 | 6.750 | 10.700 | 8.050 | 8.150 | 5.250 | 6.900 | 6.200 | 4.500 |
| 0 to 15 | Firefox | 5.000 | 8.000 | 13.000 | 7.500 | 7.000 | 5.000 | 7.000 | 5.000 | 5.000 |
| 0 to 15 | WebKit | 5.000 | 7.000 | 11.000 | 9.000 | 8.000 | 5.000 | 8.000 | 6.000 | 5.000 |
| 256 to 383 | Node | 13.220 | 13.680 | 13.036 | 12.896 | 12.864 | 60.258 | 19.356 | 17.180 | 12.893 |
| 256 to 383 | Chromium | 12.900 | 13.300 | 12.900 | 12.850 | 12.800 | 53.900 | 19.200 | 18.050 | 13.100 |
| 256 to 383 | Firefox | 15.000 | 15.000 | 14.000 | 13.000 | 13.000 | 66.000 | 20.000 | 18.000 | 14.000 |
| 256 to 383 | WebKit | 16.500 | 16.000 | 16.000 | 13.000 | 13.000 | 76.000 | 21.000 | 19.000 | 16.000 |
| 384 to 511 | Node | 13.770 | 14.756 | 14.324 | 14.544 | 14.740 | 82.035 | 24.187 | 20.781 | 14.043 |
| 384 to 511 | Chromium | 14.150 | 14.750 | 13.700 | 14.700 | 14.550 | 73.200 | 24.500 | 21.750 | 13.900 |
| 384 to 511 | Firefox | 16.000 | 16.000 | 15.000 | 15.000 | 15.000 | 96.000 | 24.000 | 22.000 | 16.000 |
| 384 to 511 | WebKit | 18.000 | 18.000 | 17.000 | 15.000 | 15.000 | 97.000 | 25.000 | 22.000 | 18.000 |
| 512 to 639 | Node | 18.724 | 19.152 | 18.936 | 19.818 | 19.533 | 105.767 | 29.780 | 25.246 | 18.752 |
| 512 to 639 | Chromium | 17.250 | 17.700 | 17.200 | 18.900 | 19.100 | 92.400 | 28.650 | 24.800 | 17.300 |
| 512 to 639 | Firefox | 19.000 | 19.000 | 18.000 | 19.000 | 19.000 | 115.000 | 30.000 | 29.000 | 19.000 |
| 512 to 639 | WebKit | 22.000 | 22.000 | 21.000 | 18.000 | 18.000 | 127.000 | 30.000 | 27.500 | 22.000 |
| 1920 to 2047 | Node | 34.664 | 35.075 | 34.579 | 39.378 | 39.111 | 344.048 | 85.049 | 71.190 | 34.378 |
| 1920 to 2047 | Chromium | 34.450 | 35.300 | 34.550 | 41.600 | 41.000 | 324.150 | 89.900 | 72.650 | 34.150 |
| 1920 to 2047 | Firefox | 40.000 | 41.000 | 40.000 | 43.500 | 43.000 | 378.500 | 87.500 | 82.000 | 40.000 |
| 1920 to 2047 | WebKit | 41.000 | 41.000 | 41.000 | 41.500 | 41.000 | 421.500 | 91.500 | 86.000 | 41.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | -3.7% | AssemblyScript | loss | yes | 1/0/25 | 0.039 | no |
| 64 | Chromium | +2.1% | AssemblyScript | tie | yes | 10/6/10 | 0.000 | yes |
| 64 | Firefox | -16.7% | AssemblyScript | loss | yes | 0/3/23 | 0.000 | no |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | tie | yes | 11/10/5 | 0.000 | yes |
| 0 to 127 | Node | -13.6% | C++ | lead | yes | 26/0/0 | 0.096 | no |
| 0 to 127 | Chromium | -9.0% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Firefox | -5.9% | C, C++ | loss | yes | 1/9/16 | 0.000 | no |
| 0 to 127 | WebKit | tie | C, C++ | tie | no | 11/13/2 | 0.500 | yes |
| 128 to 255 | Node | -7.3% | C++ | lead | yes | 26/0/0 | 0.095 | no |
| 128 to 255 | Chromium | -3.3% | C | lead | yes | 22/1/3 | 0.100 | no |
| 128 to 255 | Firefox | -7.7% | C, C++ | loss | yes | 1/1/24 | 0.000 | no |
| 128 to 255 | WebKit | +10.0% | C, C++ | loss | no | 1/11/14 | 0.000 | no |
| 0 to 15 | Node | -22.3% | Rust | loss | yes | 4/0/22 | 0.115 | no |
| 0 to 15 | Chromium | -34.8% | Rust | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 15 | Firefox | -37.5% | Rust, Zig | tie | yes | 5/11/10 | 0.500 | yes |
| 0 to 15 | WebKit | -28.6% | Rust | tie | yes | 6/17/3 | 1.000 | yes |
| 256 to 383 | Node | -3.4% | C++ | loss | yes | 14/0/12 | 0.327 | no |
| 256 to 383 | Chromium | -3.0% | C++ | loss | yes | 3/1/22 | 0.200 | yes |
| 256 to 383 | Firefox | tie | C, C++ | loss | yes | 1/2/23 | 1.000 | no |
| 256 to 383 | WebKit | +3.1% | C, C++ | loss | yes | 0/0/26 | 0.500 | no |
| 384 to 511 | Node | -6.7% | C | lead | yes | 25/0/1 | 0.273 | no |
| 384 to 511 | Chromium | -4.1% | C++ | lead | yes | 21/1/4 | 0.250 | no |
| 384 to 511 | Firefox | tie | C, C++ | loss | no | 5/9/12 | 0.000 | no |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 0/2/24 | 0.000 | no |
| 512 to 639 | Node | -2.2% | C++ | lead | no | 19/0/7 | 0.285 | no |
| 512 to 639 | Chromium | -2.5% | C | lead | yes | 26/0/0 | 0.200 | no |
| 512 to 639 | Firefox | tie | C, C++ | tie | no | 11/8/7 | 0.000 | yes |
| 512 to 639 | WebKit | tie | C, C++ | loss | yes | 1/2/23 | 0.000 | no |
| 1920 to 2047 | Node | -1.2% | C++ | lead | yes | 25/0/1 | 0.286 | no |
| 1920 to 2047 | Chromium | -2.4% | C++ | lead | yes | 26/0/0 | 0.600 | no |
| 1920 to 2047 | Firefox | -2.4% | C++ | lead | yes | 22/2/2 | 0.500 | no |
| 1920 to 2047 | WebKit | tie | C++ | tie | yes | 12/2/12 | 0.500 | yes |

Median time change against b700700

| Bytes | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- |
| 64 | -28.5% | -23.8% | -37.5% | -16.7% |
| 0 to 127 | -21.6% | -24.7% | -20.0% | -12.5% |
| 128 to 255 | -2.4% | -0.5% | tie | +4.8% |
| 0 to 15 | -48.6% | -58.9% | -61.5% | -54.5% |
| 256 to 383 | +1.4% | under 0.05% higher | +7.1% | +3.1% |
| 384 to 511 | -3.9% | +3.3% | +6.7% | +5.9% |
| 512 to 639 | -1.1% | +0.3% | +5.6% | +4.8% |
| 1920 to 2047 | +0.2% | -0.3% | tie | tie |

### Same binaries in a second run

Slop recorded **16/5/11** against the lowest peer median and **24/6/2** against 86120b7, in faster/equal/slower order. The peer result held in both schedules in 25 of 32 cases. In 6 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | Base | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.416 | 4.604 | 6.204 | 6.194 | 6.237 | 14.288 | 3.904 | 4.945 | 4.397 |
| 64 | Chromium | 4.900 | 4.800 | 6.500 | 5.800 | 5.800 | 13.900 | 5.000 | 5.150 | 4.900 |
| 64 | Firefox | 5.000 | 6.000 | 8.000 | 5.000 | 5.500 | 16.000 | 4.000 | 6.000 | 5.500 |
| 64 | WebKit | 5.000 | 5.000 | 6.000 | 5.000 | 5.000 | 16.000 | 6.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 6.479 | 6.709 | 8.148 | 7.526 | 7.582 | 16.479 | 8.744 | 8.762 | 6.383 |
| 0 to 127 | Chromium | 6.400 | 7.000 | 8.400 | 7.850 | 7.900 | 16.200 | 9.350 | 9.200 | 6.500 |
| 0 to 127 | Firefox | 8.000 | 9.000 | 10.000 | 6.000 | 7.000 | 18.000 | 10.000 | 9.000 | 7.000 |
| 0 to 127 | WebKit | 6.000 | 7.000 | 8.000 | 7.000 | 7.000 | 17.000 | 11.000 | 8.000 | 6.000 |
| 128 to 255 | Node | 9.995 | 10.750 | 10.293 | 10.617 | 10.546 | 37.342 | 14.008 | 13.162 | 9.976 |
| 128 to 255 | Chromium | 10.600 | 11.100 | 10.700 | 11.200 | 11.200 | 37.200 | 14.750 | 13.700 | 10.550 |
| 128 to 255 | Firefox | 12.000 | 12.500 | 12.000 | 11.000 | 11.000 | 42.000 | 15.000 | 14.000 | 12.000 |
| 128 to 255 | WebKit | 11.000 | 11.000 | 11.000 | 10.000 | 10.000 | 44.000 | 15.500 | 13.000 | 11.000 |
| 0 to 15 | Node | 5.331 | 6.803 | 10.219 | 7.984 | 7.962 | 5.193 | 6.909 | 6.502 | 5.312 |
| 0 to 15 | Chromium | 4.600 | 7.100 | 11.100 | 8.400 | 8.400 | 5.500 | 7.250 | 6.500 | 4.700 |
| 0 to 15 | Firefox | 5.000 | 8.000 | 13.000 | 8.000 | 8.000 | 5.000 | 7.000 | 5.000 | 5.000 |
| 0 to 15 | WebKit | 5.000 | 7.000 | 11.000 | 8.000 | 8.000 | 5.000 | 8.000 | 5.500 | 5.000 |
| 256 to 383 | Node | 12.218 | 12.919 | 12.317 | 12.335 | 12.255 | 57.078 | 18.374 | 16.327 | 12.257 |
| 256 to 383 | Chromium | 13.300 | 13.550 | 13.200 | 13.100 | 13.000 | 55.600 | 19.800 | 18.400 | 13.250 |
| 256 to 383 | Firefox | 14.000 | 15.000 | 14.000 | 13.000 | 12.000 | 68.000 | 20.000 | 18.000 | 15.000 |
| 256 to 383 | WebKit | 15.000 | 15.000 | 15.000 | 12.000 | 12.000 | 69.500 | 20.000 | 17.000 | 15.000 |
| 384 to 511 | Node | 13.545 | 14.148 | 13.705 | 14.055 | 14.048 | 77.874 | 23.160 | 19.904 | 13.573 |
| 384 to 511 | Chromium | 14.800 | 15.550 | 14.900 | 15.550 | 15.400 | 76.650 | 25.500 | 22.800 | 14.850 |
| 384 to 511 | Firefox | 15.000 | 17.000 | 16.000 | 15.000 | 15.000 | 98.000 | 25.000 | 23.000 | 16.000 |
| 384 to 511 | WebKit | 17.000 | 17.000 | 17.000 | 15.000 | 15.000 | 97.000 | 25.000 | 22.000 | 17.000 |
| 512 to 639 | Node | 18.754 | 19.180 | 18.671 | 19.313 | 19.493 | 104.722 | 29.568 | 25.103 | 18.645 |
| 512 to 639 | Chromium | 17.950 | 18.350 | 17.950 | 20.100 | 19.800 | 95.700 | 30.150 | 25.900 | 18.150 |
| 512 to 639 | Firefox | 19.000 | 19.000 | 18.000 | 19.000 | 19.000 | 114.000 | 30.000 | 28.000 | 19.000 |
| 512 to 639 | WebKit | 20.500 | 21.000 | 21.000 | 17.000 | 17.000 | 121.000 | 29.000 | 27.000 | 21.000 |
| 1920 to 2047 | Node | 34.796 | 35.675 | 34.736 | 39.863 | 39.916 | 348.047 | 86.371 | 72.004 | 34.699 |
| 1920 to 2047 | Chromium | 35.600 | 36.300 | 35.100 | 42.250 | 42.550 | 331.650 | 92.100 | 76.250 | 36.000 |
| 1920 to 2047 | Firefox | 41.000 | 41.000 | 40.000 | 43.000 | 44.000 | 382.500 | 87.500 | 81.500 | 41.500 |
| 1920 to 2047 | WebKit | 39.000 | 38.500 | 39.000 | 40.000 | 40.000 | 393.000 | 87.000 | 80.000 | 39.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | -4.1% | AssemblyScript | loss | yes | 0/0/26 | 0.043 | no |
| 64 | Chromium | +2.1% | AssemblyScript | lead | no | 15/5/6 | 0.000 | no |
| 64 | Firefox | -16.7% | AssemblyScript | loss | yes | 0/4/22 | 0.500 | no |
| 64 | WebKit | tie | C, C++, Zig | tie | no | 13/13/0 | 0.000 | yes |
| 0 to 127 | Node | -3.4% | C | lead | yes | 26/0/0 | 0.096 | no |
| 0 to 127 | Chromium | -8.6% | C | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 127 | Firefox | -11.1% | C | loss | yes | 2/6/18 | 1.000 | no |
| 0 to 127 | WebKit | -14.3% | C, C++ | lead | no | 13/11/2 | 0.000 | no |
| 128 to 255 | Node | -7.0% | C++ | lead | yes | 26/0/0 | 0.071 | no |
| 128 to 255 | Chromium | -4.5% | C++ | lead | yes | 24/1/1 | 0.050 | no |
| 128 to 255 | Firefox | -4.0% | C, C++ | loss | yes | 1/5/20 | 0.000 | no |
| 128 to 255 | WebKit | tie | C, C++ | loss | no | 1/10/15 | 0.000 | no |
| 0 to 15 | Node | -21.6% | Rust | loss | no | 3/0/23 | 0.022 | no |
| 0 to 15 | Chromium | -35.2% | Rust | lead | yes | 24/0/2 | 0.100 | no |
| 0 to 15 | Firefox | -37.5% | Rust, Zig | tie | yes | 6/11/9 | 0.000 | yes |
| 0 to 15 | WebKit | -28.6% | Rust | tie | yes | 9/17/0 | 0.000 | yes |
| 256 to 383 | Node | -5.4% | C++ | lead | yes | 18/0/8 | 0.080 | yes |
| 256 to 383 | Chromium | -1.8% | C++ | loss | yes | 3/2/21 | 0.100 | no |
| 256 to 383 | Firefox | -6.7% | C++ | loss | yes | 1/3/22 | 1.000 | no |
| 256 to 383 | WebKit | tie | C, C++ | loss | yes | 0/0/26 | 0.000 | no |
| 384 to 511 | Node | -4.3% | C++ | lead | yes | 25/0/1 | 0.029 | no |
| 384 to 511 | Chromium | -4.8% | C++ | lead | yes | 25/0/1 | 0.150 | no |
| 384 to 511 | Firefox | -11.8% | C, C++ | tie | no | 4/14/8 | 1.000 | yes |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 0/0/26 | 0.000 | no |
| 512 to 639 | Node | -2.2% | C | lead | yes | 24/0/2 | 0.180 | no |
| 512 to 639 | Chromium | -2.2% | C++ | lead | yes | 26/0/0 | 0.300 | no |
| 512 to 639 | Firefox | tie | C, C++ | tie | yes | 7/11/8 | 0.000 | yes |
| 512 to 639 | WebKit | -2.4% | C, C++ | loss | yes | 0/0/26 | 0.500 | no |
| 1920 to 2047 | Node | -2.5% | C | lead | yes | 26/0/0 | 0.097 | no |
| 1920 to 2047 | Chromium | -1.9% | C | lead | yes | 26/0/0 | 0.400 | no |
| 1920 to 2047 | Firefox | tie | C | lead | yes | 18/6/2 | 1.000 | no |
| 1920 to 2047 | WebKit | +1.3% | C, C++ | lead | no | 15/8/3 | 0.000 | no |

Median time change against b700700

| Bytes | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- |
| 64 | -28.8% | -24.6% | -37.5% | -16.7% |
| 0 to 127 | -20.5% | -23.8% | -20.0% | -25.0% |
| 128 to 255 | -2.9% | -0.9% | tie | tie |
| 0 to 15 | -47.8% | -58.6% | -61.5% | -54.5% |
| 256 to 383 | -0.8% | +0.8% | tie | tie |
| 384 to 511 | -1.2% | -0.7% | -6.2% | tie |
| 512 to 639 | +0.4% | under 0.05% higher | +5.6% | -2.4% |
| 1920 to 2047 | +0.2% | +1.4% | +2.5% | tie |

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 2054 | 1646 | 1292 | 11 | 11 | 11 |
| Prior | 2042 | 1634 | 1232 | 11 | 11 | 11 |
| Base | 1554 | 1146 | 500 | 0 | 0 | 0 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 2054 | 1646 | 1292 | 11 | 11 | 11 |

## Larger groups

| Bytes | Engine | Prior | Peel | Eights | Fours | Pairs | Front | Bits | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.726 | 5.207 | 5.204 | 5.455 | 5.675 | 6.452 | 5.718 | 4.755 |
| 64 | Chromium | 5.000 | 5.400 | 5.400 | 5.900 | 6.000 | 6.700 | 5.850 | 5.000 |
| 64 | Firefox | 5.500 | 6.000 | 6.000 | 6.000 | 7.000 | 7.000 | 7.000 | 6.000 |
| 64 | WebKit | 5.500 | 5.500 | 6.000 | 6.000 | 6.000 | 8.000 | 5.500 | 5.000 |
| 0 to 127 | Node | 6.745 | 7.251 | 7.071 | 7.047 | 7.164 | 7.779 | 7.770 | 6.817 |
| 0 to 127 | Chromium | 7.150 | 7.600 | 7.550 | 7.400 | 7.700 | 8.150 | 7.600 | 7.100 |
| 0 to 127 | Firefox | 8.500 | 9.000 | 8.000 | 8.000 | 8.000 | 9.000 | 9.000 | 8.000 |
| 0 to 127 | WebKit | 7.000 | 7.000 | 7.500 | 7.000 | 7.000 | 9.000 | 7.500 | 7.000 |
| 128 to 255 | Node | 10.985 | 10.405 | 10.829 | 10.690 | 11.186 | 13.523 | 10.758 | 11.029 |
| 128 to 255 | Chromium | 11.200 | 10.600 | 11.050 | 11.200 | 11.850 | 13.850 | 11.050 | 11.000 |
| 128 to 255 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 13.000 | 15.000 | 12.500 | 12.000 |
| 128 to 255 | WebKit | 11.000 | 12.000 | 12.000 | 12.000 | 12.000 | 15.000 | 12.000 | 11.000 |
| 0 to 15 | Node | 7.091 | 7.517 | 7.203 | 6.962 | 7.242 | 6.416 | 8.506 | 7.036 |
| 0 to 15 | Chromium | 7.200 | 8.400 | 7.600 | 7.300 | 7.050 | 6.750 | 8.000 | 7.150 |
| 0 to 15 | Firefox | 8.000 | 9.000 | 8.000 | 8.000 | 8.000 | 7.000 | 9.000 | 8.000 |
| 0 to 15 | WebKit | 7.000 | 8.000 | 8.000 | 8.000 | 7.500 | 7.000 | 8.000 | 7.000 |
| 256 to 383 | Node | 12.998 | 12.993 | 14.433 | 14.199 | 15.029 | 19.097 | 13.716 | 12.978 |
| 256 to 383 | Chromium | 14.000 | 13.950 | 15.650 | 15.700 | 16.600 | 20.500 | 14.800 | 13.950 |
| 256 to 383 | Firefox | 15.000 | 15.000 | 16.000 | 16.000 | 17.500 | 21.000 | 16.000 | 15.000 |
| 256 to 383 | WebKit | 16.500 | 17.000 | 17.000 | 16.000 | 16.500 | 22.000 | 17.000 | 17.000 |
| 384 to 511 | Node | 15.227 | 15.439 | 20.221 | 19.478 | 20.587 | 27.089 | 19.092 | 15.607 |
| 384 to 511 | Chromium | 15.550 | 15.400 | 19.600 | 19.700 | 21.400 | 27.500 | 18.500 | 15.500 |
| 384 to 511 | Firefox | 16.000 | 16.000 | 20.000 | 20.000 | 22.000 | 27.500 | 20.500 | 16.000 |
| 384 to 511 | WebKit | 19.000 | 18.500 | 21.000 | 20.000 | 20.500 | 28.000 | 21.000 | 19.000 |
| 512 to 639 | Node | 19.179 | 19.004 | 19.104 | 18.940 | 18.879 | 18.786 | 18.981 | 18.991 |
| 512 to 639 | Chromium | 18.700 | 18.250 | 18.400 | 18.350 | 18.000 | 18.250 | 18.300 | 17.800 |
| 512 to 639 | Firefox | 19.000 | 19.000 | 19.500 | 19.000 | 19.000 | 19.000 | 19.000 | 19.000 |
| 512 to 639 | WebKit | 22.000 | 23.000 | 23.500 | 22.500 | 22.500 | 23.000 | 23.000 | 22.000 |

## Store checks

| Bytes | Engine | Prior | Limit | Shift | Wrap | Fits | Small | Reverse | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.713 | 4.568 | 4.502 | 4.577 | 4.319 | 4.870 | 4.502 | 4.629 |
| 64 | Chromium | 4.800 | 4.500 | 4.650 | 4.600 | 4.500 | 4.550 | 5.050 | 4.800 |
| 64 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 5.500 | 5.000 | 6.000 | 6.000 |
| 64 | WebKit | 6.000 | 6.000 | 5.500 | 6.000 | 5.000 | 6.000 | 5.000 | 6.000 |
| 0 to 127 | Node | 6.628 | 6.589 | 6.560 | 6.577 | 6.514 | 6.429 | 6.774 | 6.616 |
| 0 to 127 | Chromium | 7.000 | 6.900 | 6.900 | 7.100 | 6.800 | 6.600 | 6.800 | 7.250 |
| 0 to 127 | Firefox | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 |
| 0 to 127 | WebKit | 8.000 | 8.000 | 9.000 | 8.500 | 8.000 | 8.000 | 8.000 | 8.000 |
| 128 to 255 | Node | 11.221 | 10.930 | 11.327 | 10.926 | 10.948 | 11.089 | 10.647 | 11.235 |
| 128 to 255 | Chromium | 11.200 | 10.850 | 10.750 | 11.050 | 10.950 | 10.750 | 10.550 | 10.950 |
| 128 to 255 | Firefox | 12.500 | 12.500 | 12.500 | 12.000 | 12.000 | 12.000 | 12.000 | 13.000 |
| 128 to 255 | WebKit | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 |
| 0 to 15 | Node | 6.967 | 6.879 | 6.711 | 7.061 | 6.590 | 5.573 | 7.451 | 6.868 |
| 0 to 15 | Chromium | 6.900 | 6.900 | 7.000 | 7.000 | 6.950 | 6.000 | 6.800 | 6.900 |
| 0 to 15 | Firefox | 8.000 | 8.000 | 7.500 | 8.000 | 7.000 | 6.500 | 8.000 | 8.000 |
| 0 to 15 | WebKit | 7.500 | 7.500 | 8.000 | 8.000 | 8.000 | 7.000 | 7.000 | 8.000 |
| 256 to 383 | Node | 13.492 | 13.651 | 12.883 | 12.861 | 13.373 | 13.839 | 12.541 | 13.443 |
| 256 to 383 | Chromium | 13.550 | 13.300 | 13.650 | 12.950 | 13.000 | 12.950 | 13.150 | 13.300 |
| 256 to 383 | Firefox | 16.000 | 15.000 | 15.000 | 15.000 | 15.000 | 14.000 | 15.000 | 15.000 |
| 256 to 383 | WebKit | 17.000 | 19.000 | 17.000 | 18.500 | 19.000 | 18.000 | 18.500 | 17.500 |
| 384 to 511 | Node | 14.672 | 14.369 | 14.512 | 14.319 | 14.296 | 14.520 | 13.989 | 14.693 |
| 384 to 511 | Chromium | 15.850 | 15.650 | 15.500 | 15.550 | 15.250 | 15.600 | 15.200 | 15.700 |
| 384 to 511 | Firefox | 16.000 | 15.500 | 16.000 | 16.000 | 15.500 | 16.000 | 15.500 | 15.500 |
| 384 to 511 | WebKit | 20.000 | 21.000 | 21.000 | 21.000 | 20.500 | 20.000 | 21.000 | 20.000 |
| 512 to 639 | Node | 19.713 | 19.999 | 19.192 | 19.800 | 19.130 | 19.254 | 18.937 | 19.537 |
| 512 to 639 | Chromium | 19.100 | 19.050 | 18.900 | 18.700 | 18.700 | 18.700 | 18.500 | 18.900 |
| 512 to 639 | Firefox | 18.500 | 18.500 | 18.000 | 19.000 | 18.000 | 18.000 | 18.000 | 18.000 |
| 512 to 639 | WebKit | 24.000 | 24.000 | 22.500 | 24.500 | 24.000 | 25.000 | 25.000 | 25.000 |

## Field ends

| Bytes | Engine | Prior | Small | Long | Split | Eight | Both | Edge | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 4.768 | 4.886 | 4.909 | 4.486 | 4.535 | 4.704 | 5.283 | 4.814 |
| 64 | Chromium | 4.900 | 4.650 | 5.400 | 5.100 | 5.100 | 5.300 | 5.250 | 5.200 |
| 64 | Firefox | 6.500 | 6.000 | 6.000 | 6.500 | 6.000 | 6.500 | 6.000 | 7.000 |
| 64 | WebKit | 6.500 | 6.000 | 5.500 | 5.000 | 6.000 | 6.000 | 6.000 | 6.500 |
| 0 to 127 | Node | 6.655 | 6.359 | 6.603 | 6.443 | 6.265 | 6.290 | 6.957 | 6.641 |
| 0 to 127 | Chromium | 7.550 | 7.850 | 7.300 | 7.000 | 7.200 | 7.650 | 7.250 | 7.550 |
| 0 to 127 | Firefox | 10.000 | 9.000 | 8.500 | 8.500 | 9.000 | 8.000 | 9.000 | 10.500 |
| 0 to 127 | WebKit | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 7.000 | 8.000 |
| 128 to 255 | Node | 10.540 | 10.418 | 9.968 | 9.954 | 10.469 | 10.276 | 10.036 | 10.521 |
| 128 to 255 | Chromium | 11.550 | 10.750 | 10.750 | 10.500 | 10.750 | 10.400 | 10.650 | 10.950 |
| 128 to 255 | Firefox | 14.000 | 14.000 | 14.000 | 14.000 | 14.000 | 14.000 | 15.000 | 15.000 |
| 128 to 255 | WebKit | 13.000 | 13.000 | 14.000 | 13.000 | 13.000 | 13.000 | 13.000 | 13.000 |
| 0 to 15 | Node | 6.901 | 5.551 | 6.499 | 6.312 | 5.542 | 6.058 | 5.614 | 6.876 |
| 0 to 15 | Chromium | 7.500 | 5.750 | 5.900 | 5.500 | 5.550 | 5.700 | 5.400 | 6.700 |
| 0 to 15 | Firefox | 9.000 | 7.500 | 8.000 | 7.000 | 6.500 | 7.000 | 6.000 | 9.000 |
| 0 to 15 | WebKit | 8.000 | 7.000 | 6.500 | 6.000 | 6.000 | 6.000 | 5.000 | 8.000 |
| 256 to 383 | Node | 14.953 | 15.050 | 14.448 | 13.743 | 14.364 | 15.083 | 14.281 | 14.181 |
| 256 to 383 | Chromium | 14.150 | 13.550 | 14.250 | 13.300 | 14.250 | 13.600 | 14.350 | 13.700 |
| 256 to 383 | Firefox | 17.000 | 17.000 | 17.000 | 17.500 | 17.000 | 17.500 | 17.000 | 17.000 |
| 256 to 383 | WebKit | 18.000 | 18.000 | 19.500 | 18.500 | 18.000 | 18.000 | 19.000 | 18.000 |
| 384 to 511 | Node | 16.661 | 14.975 | 15.962 | 16.138 | 16.464 | 16.447 | 16.102 | 16.721 |
| 384 to 511 | Chromium | 14.350 | 14.350 | 13.950 | 14.650 | 14.150 | 14.150 | 13.800 | 14.300 |
| 384 to 511 | Firefox | 20.000 | 19.000 | 20.000 | 19.000 | 19.500 | 19.000 | 20.000 | 20.500 |
| 384 to 511 | WebKit | 20.500 | 21.000 | 21.000 | 21.000 | 19.000 | 19.500 | 20.000 | 19.500 |
| 512 to 639 | Node | 18.922 | 19.493 | 18.715 | 17.974 | 19.051 | 19.784 | 18.562 | 18.755 |
| 512 to 639 | Chromium | 20.300 | 19.900 | 18.900 | 18.900 | 19.900 | 19.200 | 20.550 | 20.200 |
| 512 to 639 | Firefox | 21.500 | 22.000 | 22.000 | 21.500 | 22.000 | 22.000 | 21.000 | 22.500 |
| 512 to 639 | WebKit | 26.000 | 26.000 | 27.000 | 27.000 | 26.000 | 26.000 | 26.000 | 27.000 |

## Packed comparisons

| Bytes | Engine | Prior | Split | Pair | Quad | All | Short | Last | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 | Node | 6.330 | 6.015 | 6.124 | 6.014 | 5.894 | 6.448 | 6.488 | 6.288 |
| 64 | Chromium | 6.100 | 6.200 | 6.200 | 6.200 | 6.000 | 6.300 | 6.350 | 6.000 |
| 64 | Firefox | 6.000 | 5.000 | 5.500 | 5.500 | 6.000 | 6.000 | 6.000 | 6.000 |
| 64 | WebKit | 5.500 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 8.213 | 8.054 | 8.125 | 7.894 | 7.518 | 8.052 | 7.868 | 8.176 |
| 0 to 127 | Chromium | 8.000 | 7.650 | 7.300 | 7.400 | 7.350 | 8.050 | 8.050 | 8.600 |
| 0 to 127 | Firefox | 8.000 | 8.000 | 8.000 | 7.000 | 7.000 | 7.000 | 7.000 | 8.000 |
| 0 to 127 | WebKit | 7.000 | 6.000 | 6.500 | 7.000 | 7.000 | 7.000 | 7.000 | 7.500 |
| 128 to 255 | Node | 12.623 | 11.667 | 11.722 | 11.589 | 12.587 | 12.168 | 11.461 | 12.219 |
| 128 to 255 | Chromium | 12.550 | 11.800 | 12.050 | 11.600 | 12.100 | 12.300 | 12.550 | 12.800 |
| 128 to 255 | Firefox | 13.000 | 13.000 | 12.500 | 13.000 | 12.000 | 12.500 | 12.000 | 14.000 |
| 128 to 255 | WebKit | 11.000 | 11.500 | 11.000 | 11.500 | 11.000 | 11.000 | 11.000 | 11.000 |
| 0 to 15 | Node | 9.066 | 8.555 | 7.041 | 6.550 | 7.647 | 6.737 | 6.748 | 8.775 |
| 0 to 15 | Chromium | 7.950 | 6.650 | 5.500 | 5.350 | 5.200 | 5.950 | 5.600 | 7.850 |
| 0 to 15 | Firefox | 8.000 | 7.000 | 5.500 | 5.000 | 5.500 | 5.000 | 5.000 | 8.000 |
| 0 to 15 | WebKit | 7.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 7.000 |
| 384 to 511 | Node | 19.307 | 17.983 | 18.116 | 17.785 | 17.759 | 18.881 | 17.482 | 19.089 |
| 384 to 511 | Chromium | 17.100 | 16.000 | 16.350 | 15.650 | 16.500 | 16.150 | 16.150 | 17.100 |
| 384 to 511 | Firefox | 16.000 | 16.000 | 17.000 | 17.000 | 16.500 | 16.500 | 17.000 | 17.000 |
| 384 to 511 | WebKit | 19.000 | 19.500 | 20.500 | 19.000 | 18.500 | 19.500 | 20.000 | 19.500 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [groups](history/spans/groups/runs.json) | 26 | 4,697,620,480 | 126 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [stores](history/spans/stores/runs.json) | 26 | 4,697,620,480 | 125 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [edges](history/spans/edges/runs.json) | 26 | 4,697,620,480 | 141 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [packed](history/spans/packed/runs.json) | 26 | 3,355,443,200 | 93 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/spans/compiled/runs.json) | 26 | 9,663,676,416 | 356 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [repeat](history/spans/repeat/runs.json) | 26 | 9,663,676,416 | 362 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

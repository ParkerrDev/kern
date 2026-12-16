# Counting bytes in variable length fields

This study measures Metal Lang's checked SIMD `countbyte` against the same operation in the SDK from `5c3fc81` and five peer builds. The two programs in the SDK that use this helper are the stream counter and the chunked line counter. The [manifest](history/fields/manifest.json) identifies both before and after, the extracted functions, the batch drivers and the x86-64 code measurements.

In Node, batching fields of 0 through 127 bytes reduced the median from 7.614 to 7.141 ms. For 128 through 255 bytes it fell from 9.723 to 9.132 ms. On the 64-byte batch, AssemblyScript led in Node, Chromium and Firefox. In WebKit that batch rose from 4 to 5 ms for Metal Lang. The separate resident scans also showed regressions in WebKit at 65,536 and 524,309 bytes, both from 4 to 5 ms. The coarse clock and the reversed orders matter for these small differences.

## What changed

The [compiler](../../tools/wasm_ops.py) still checks the complete slice and the byte key at 64 bits before any load. For 128 to 255 bytes it compares eight vectors, counts matching lanes with a bit mask and population count, and advances 128 bytes. For larger inputs it retains the four accumulators and 8,064-byte limit. It continues that loop while at least 128 bytes remain. This matters after a full chunk, even when the first block is large.

That leaves fewer than 128 bytes. The counter handles 64 once, returns if that finished the slice, then uses two bits of the remaining length to choose 32 and 16. Its last load ends exactly at the slice boundary. A shift removes lanes already counted. Inputs shorter than a vector use the scalar loop. The [Lean model](../../proofs/WasmCount.lean) checks arithmetic and load bounds. The [stream tests](../../tests/wasm_stream.mjs) and [direct tests](test_short_counts.mjs) cover re-entry, alignment, maximum lane counts, out-of-range arguments, byte keys and the end of memory. The model does not establish that the compiler always emits the intended code.

The two SIMD modules each grew by 170 bytes. Using [the same optimized Node measurement](footprint.py), the stream counter went from 4,360 to 3,908 instruction bytes and the chunked counter went from 4,768 to 4,316. The other 21 SDK modules stayed byte identical. Full file processing and the chunked SDK were tested for correctness only in this study. The old [file](files.json), [record](records-normal.json) and [bulk](count-matched.json) timings belong to their original binaries.

## How to read the tables

All timings are median milliseconds per block, lower is faster. We kept every sample after three warmups. For each workload, a fresh process or browser runs each schedule. The second schedule reverses construction and mirrors the positions of the implementations in the seeded draw. Caller types stay in their original slots. Each schedule uses 11 timed rounds for compiler outputs and seven for exploratory variants. Comparisons use unrounded pooled medians. The tables show three decimal places. Browser clocks can report the same millisecond for different work.

The [short-field runner](field_runs.py) reuses the [record caller](records.js) and [Wasm batch loop](records.wat) with a larger reference table. Each block makes 1,048,576 queries over one resident input and writes every answer. JS crosses the module boundary once per query. Wasm makes the calls inside a single batch. All 16 alignments and 256 keys occur. Variable sets include each length equally. The fixed set passes 64 at runtime. The separate [resident scans](count.js) rotate keys and either use a fixed unaligned address or cycle through 16 alignments. The driver checks every result outside timing and checks the input for changes.

[Metal Lang](count.kn) retains full-width slice and key checks. The [C and C++](count_matched.c), [AssemblyScript](count.ts), [Zig](count.zig) and [Rust](../rust/src/lib.rs) functions keep their own source semantics. All use the same external three-i32 count interface and identical valid inputs. The original five peer drivers and the prior Metal Lang driver match [the earlier record study](records-normal.json) byte for byte. The Metal Lang adapter widens arguments and calls its five-i64 checked helper. This is a comparison of these builds and their adapters on one host. It does not measure every language implementation or predict page load, file throughput or end-to-end latency.

**Prior** is 5c3fc81. **Copy** is another instance of the compiled Metal Lang driver in the two comparison tables and another instance of Prior in the exploratory tables. C and C++ compiled to identical drivers. **Copy gap** is the larger absolute median difference between the two pairs. **Within gap** compares the absolute lead or loss to that diagnostic. It is not a confidence interval. **Both orders** means the relationship to the lowest peer median held in each schedule. **Paired** gives faster/equal/slower block counts against the lowest pooled peer, using the first named peer on a tie. Selecting the lowest of five and exploring variants on the same machine can favor the selected builds. Host pressure and throttle counters were observed. The raw files retain flags, sampling limits, all orders and timings. Acceptance was not run.

## Why the variants differ

The [AssemblyScript loop](count.ts) compares one vector per source iteration. In Node the optimized batch contained four byte comparison masks. The V8 inlining trace accepted its 99-byte helper. The optimized Metal Lang and C batch callers still call out. Zero masks in these callers means the comparison happens in the callee. [The diagnostic](records_native.py) keeps this tracing separate from timed processes.

1. [Wrappers and loops](short_counts.py) tried checked front ends above the previous helper. Forward and Backward walk complete vectors, Pair handles multiples of 32, Ladder tests powers of two, Overlap counts a final masked vector and Compact works backwards with a masked first slice. Even the 109-byte Backward wrapper exceeded the inlining budget in that module. Tree uses bits 6, 5 and 4, Exit tests each remaining length and returns after a complete group, and Wide adds bit 7. Jump and Stack use a branch table with a local or a stack result.
2. [Short loop and threshold](short_tail.py) kept the original loop over groups of 64 in Remain. Quick drops that loop, keeps one early exit and tests the bits for 32 and 16. Starting the bulk scan at 128 bytes cost time on the new middle range in Node and Chromium. The probe includes this regression.
3. [Handling the first 128 bytes](short_groups.py) tried eight masks after the bulk loop in Peel, a separate arm for 128 to 255 bytes in Split, and another 64-byte loop in Repeat. Split recovered the middle range while keeping the smaller groups. The compiler reproduces its driver byte for byte. The exploratory and compiled runs are separate.

## Reproduce

Use the [toolchain for the web experiments](README.md) and the versions in the manifest. Use a checkout of b700700 to rebuild the timed counters. The [signed addition change](sums.md) later reduced the size of both SDK counters. Run from the repository root. Select an available CPU for timing and leave another available for observation. Keep other builds off the measurement CPU. Set `TMPDIR` to an on-disk directory with room for the local observer logs.

```sh
make -j1 slop wasm
git show 5c3fc81:docs/downloads/slop-web.zip >build/broadcast-reference.zip
python3 tools/wasm_ops.py --check
python3 tools/web_sdk.py --check
python3 bench/web/short_counts.py --cpu "$cpu"
python3 bench/web/short_tail.py --cpu "$cpu"
python3 bench/web/short_groups.py --cpu "$cpu"
python3 bench/web/fields.py --cpu "$cpu"
python3 bench/web/field_report.py --input build/web-bench --rebuilt
```

Omit the CPU arguments for a rebuild without timing. Run `python3 bench/web/field_report.py --rebuilt` to compare those modules and the native diagnostic to the published ones on the recorded toolchain. The optimized code check is specific to this V8 build and host. `python3 bench/web/test_fields.py` and `python3 bench/web/report.py` check published results without running the browsers. Inspect the generated WAT, inlining traces and assembly under `build/web-bench/records` and the object dumps under `build/web-bench/count`. The complete host logs stay local. To regenerate the probe traces under `build/web-bench/short-counts`, run this separately after timing.

```sh
PYTHONPATH=bench/web python3 - <<'PY'
import records_native as native
import short_counts
native.HERE = short_counts.HERE
_, specs = short_counts.modules()
for name, spec in specs.items():
    print(name, native.inspect(name, spec))
PY
```

<!-- measured fields -->

## Recorded engines

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

## Calls on short fields

Against the lowest peer median, Slop recorded **10 leads, 2 ties and 12 losses**. The ranking held in both orders for 20 of 24 cases. In 5 cases the gap was no larger than the difference between identical builds. Against 5c3fc81, Slop recorded 14 leads, 4 ties and 6 losses.

| Input | Engine | Slop | Prior | C | C++ | AssemblyScript | Rust | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 bytes JS | Node | 12.355 | 13.381 | 12.099 | 12.106 | 12.899 | 23.408 | 13.128 | 12.352 |
| 64 bytes JS | Chromium | 13.450 | 14.300 | 13.650 | 13.600 | 14.100 | 23.500 | 14.200 | 13.450 |
| 64 bytes JS | Firefox | 13.000 | 12.000 | 12.000 | 13.000 | 11.000 | 23.000 | 13.000 | 13.000 |
| 64 bytes JS | WebKit | 21.000 | 19.500 | 20.000 | 21.000 | 24.000 | 28.000 | 23.000 | 20.000 |
| 64 bytes Wasm | Node | 5.420 | 5.420 | 6.189 | 6.191 | 4.686 | 15.652 | 5.939 | 5.416 |
| 64 bytes Wasm | Chromium | 5.400 | 5.400 | 5.350 | 5.400 | 4.800 | 14.450 | 6.000 | 5.400 |
| 64 bytes Wasm | Firefox | 5.000 | 6.000 | 5.000 | 5.000 | 4.000 | 14.000 | 5.000 | 5.000 |
| 64 bytes Wasm | WebKit | 5.000 | 4.000 | 4.000 | 4.500 | 5.000 | 12.000 | 6.000 | 5.000 |
| 0 to 127 bytes JS | Node | 13.996 | 14.623 | 14.108 | 14.126 | 17.542 | 25.090 | 17.256 | 13.988 |
| 0 to 127 bytes JS | Chromium | 15.400 | 15.950 | 15.150 | 15.100 | 18.700 | 24.750 | 18.900 | 15.400 |
| 0 to 127 bytes JS | Firefox | 16.000 | 15.000 | 14.000 | 14.000 | 17.000 | 24.000 | 15.000 | 16.000 |
| 0 to 127 bytes JS | WebKit | 20.000 | 21.500 | 20.500 | 22.000 | 30.000 | 29.000 | 24.000 | 22.000 |
| 0 to 127 bytes Wasm | Node | 7.141 | 7.614 | 7.482 | 7.485 | 8.806 | 17.690 | 10.041 | 7.154 |
| 0 to 127 bytes Wasm | Chromium | 7.100 | 7.600 | 7.300 | 7.300 | 8.900 | 15.600 | 9.550 | 7.200 |
| 0 to 127 bytes Wasm | Firefox | 8.000 | 7.500 | 6.000 | 6.000 | 9.000 | 16.000 | 8.000 | 8.000 |
| 0 to 127 bytes Wasm | WebKit | 7.000 | 7.000 | 6.000 | 6.000 | 11.000 | 14.000 | 9.000 | 7.000 |
| 128 to 255 bytes JS | Node | 15.994 | 16.512 | 16.723 | 16.709 | 21.862 | 47.620 | 20.986 | 16.009 |
| 128 to 255 bytes JS | Chromium | 18.200 | 18.600 | 18.700 | 18.700 | 23.950 | 42.850 | 21.750 | 18.200 |
| 128 to 255 bytes JS | Firefox | 18.000 | 17.000 | 17.000 | 17.000 | 22.000 | 46.000 | 20.000 | 17.000 |
| 128 to 255 bytes JS | WebKit | 25.000 | 25.000 | 25.000 | 26.000 | 36.000 | 50.000 | 30.500 | 24.500 |
| 128 to 255 bytes Wasm | Node | 9.132 | 9.723 | 10.530 | 10.527 | 13.847 | 40.674 | 13.731 | 9.133 |
| 128 to 255 bytes Wasm | Chromium | 9.200 | 9.700 | 10.300 | 10.400 | 14.000 | 34.300 | 13.300 | 9.200 |
| 128 to 255 bytes Wasm | Firefox | 10.000 | 10.000 | 10.000 | 10.000 | 14.000 | 38.000 | 12.000 | 9.000 |
| 128 to 255 bytes Wasm | WebKit | 9.000 | 10.000 | 10.000 | 10.000 | 16.000 | 34.000 | 13.000 | 9.000 |

| Input | Engine | vs prior | Lowest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 bytes JS | Node | -7.7% | C | loss | yes | 1/0/21 | 0.007 | no |
| 64 bytes JS | Chromium | -5.9% | C++ | lead | yes | 13/2/7 | 0.050 | no |
| 64 bytes JS | Firefox | +8.3% | AssemblyScript | loss | yes | 1/1/20 | 1.000 | no |
| 64 bytes JS | WebKit | +7.7% | C | loss | yes | 5/7/10 | 1.000 | yes |
| 64 bytes Wasm | Node | under 0.05% lower | AssemblyScript | loss | yes | 1/0/21 | 0.004 | no |
| 64 bytes Wasm | Chromium | tie | AssemblyScript | loss | yes | 1/0/21 | 0.050 | no |
| 64 bytes Wasm | Firefox | -16.7% | AssemblyScript | loss | yes | 0/3/19 | 0.000 | no |
| 64 bytes Wasm | WebKit | +25.0% | C | loss | yes | 1/9/12 | 0.500 | no |
| 0 to 127 bytes JS | Node | -4.3% | C | lead | yes | 20/0/2 | 0.017 | no |
| 0 to 127 bytes JS | Chromium | -3.4% | C++ | loss | yes | 3/1/18 | 0.050 | no |
| 0 to 127 bytes JS | Firefox | +6.7% | C, C++ | loss | yes | 1/0/21 | 0.000 | no |
| 0 to 127 bytes JS | WebKit | -7.0% | C | lead | no | 5/2/15 | 2.000 | yes |
| 0 to 127 bytes Wasm | Node | -6.2% | C | lead | yes | 22/0/0 | 0.012 | no |
| 0 to 127 bytes Wasm | Chromium | -6.6% | C, C++ | lead | yes | 20/0/2 | 0.100 | no |
| 0 to 127 bytes Wasm | Firefox | +6.7% | C, C++ | loss | yes | 0/2/20 | 0.000 | no |
| 0 to 127 bytes Wasm | WebKit | tie | C, C++ | loss | yes | 2/6/14 | 0.000 | no |
| 128 to 255 bytes JS | Node | -3.1% | C++ | lead | yes | 21/0/1 | 0.015 | no |
| 128 to 255 bytes JS | Chromium | -2.2% | C, C++ | lead | yes | 20/0/2 | 0.000 | no |
| 128 to 255 bytes JS | Firefox | +5.9% | C, C++ | loss | no | 1/11/10 | 1.000 | yes |
| 128 to 255 bytes JS | WebKit | tie | C | tie | no | 9/9/4 | 1.000 | yes |
| 128 to 255 bytes Wasm | Node | -6.1% | C++ | lead | yes | 22/0/0 | 0.002 | no |
| 128 to 255 bytes Wasm | Chromium | -5.2% | C | lead | yes | 22/0/0 | 0.100 | no |
| 128 to 255 bytes Wasm | Firefox | tie | C, C++ | tie | no | 6/11/5 | 1.000 | yes |
| 128 to 255 bytes Wasm | WebKit | -10.0% | C, C++ | lead | yes | 15/7/0 | 0.000 | no |

## Resident scans

| Alignment | Bytes | Calls per block |
| --- | --- | --- |
| fixed | 4,093 | 65,536 |
| fixed | 1,048,576 | 256 |
| rotating | 64 | 524,288 |
| rotating | 1,021 | 131,072 |
| rotating | 65,536 | 4,096 |
| rotating | 524,309 | 512 |

Against the lowest peer median, Slop recorded **15 leads, 6 ties and 3 losses**. The ranking held in both orders for 20 of 24 cases. In 9 cases the gap was no larger than the difference between identical builds. Against 5c3fc81, Slop recorded 9 leads, 9 ties and 6 losses.

| Input | Engine | Slop | Prior | C | C++ | AssemblyScript | Rust | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4,093 bytes fixed | Node | 3.803 | 3.811 | 4.563 | 4.560 | 10.787 | 43.109 | 9.088 | 3.805 |
| 4,093 bytes fixed | Chromium | 3.850 | 3.900 | 4.700 | 4.700 | 11.000 | 38.200 | 9.250 | 3.900 |
| 4,093 bytes fixed | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 11.000 | 36.500 | 10.000 | 4.000 |
| 4,093 bytes fixed | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 12.000 | 38.000 | 10.000 | 5.000 |
| 1,048,576 bytes fixed | Node | 3.888 | 3.925 | 4.542 | 4.538 | 9.915 | 42.037 | 9.631 | 3.834 |
| 1,048,576 bytes fixed | Chromium | 3.950 | 3.950 | 4.750 | 4.700 | 10.000 | 37.200 | 8.300 | 3.900 |
| 1,048,576 bytes fixed | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 10.000 | 36.000 | 9.000 | 4.000 |
| 1,048,576 bytes fixed | WebKit | 5.000 | 4.000 | 5.000 | 5.000 | 10.000 | 37.000 | 9.000 | 4.000 |
| 64 bytes rotating | Node | 5.786 | 6.428 | 5.657 | 5.656 | 6.160 | 11.394 | 6.171 | 5.787 |
| 64 bytes rotating | Chromium | 6.600 | 7.200 | 6.900 | 6.700 | 6.850 | 11.600 | 7.000 | 6.950 |
| 64 bytes rotating | Firefox | 7.000 | 7.000 | 7.000 | 6.000 | 6.000 | 12.000 | 6.500 | 7.000 |
| 64 bytes rotating | WebKit | 8.000 | 7.500 | 7.500 | 8.000 | 10.000 | 13.000 | 8.500 | 7.000 |
| 1,021 bytes rotating | Node | 3.440 | 3.546 | 3.851 | 3.858 | 6.914 | 23.313 | 5.859 | 3.439 |
| 1,021 bytes rotating | Chromium | 3.600 | 3.700 | 4.100 | 4.100 | 7.200 | 19.900 | 6.100 | 3.700 |
| 1,021 bytes rotating | Firefox | 4.000 | 4.000 | 4.000 | 4.000 | 7.000 | 19.000 | 6.000 | 4.000 |
| 1,021 bytes rotating | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 8.000 | 21.000 | 6.000 | 5.000 |
| 65,536 bytes rotating | Node | 4.129 | 4.129 | 4.725 | 4.736 | 10.097 | 42.164 | 9.782 | 4.101 |
| 65,536 bytes rotating | Chromium | 4.100 | 4.100 | 4.800 | 4.800 | 10.100 | 37.200 | 8.500 | 4.200 |
| 65,536 bytes rotating | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 10.000 | 35.000 | 9.000 | 4.000 |
| 65,536 bytes rotating | WebKit | 5.000 | 4.000 | 5.000 | 5.000 | 10.500 | 37.000 | 10.000 | 5.000 |
| 524,309 bytes rotating | Node | 3.940 | 3.940 | 4.565 | 4.556 | 9.899 | 41.996 | 9.599 | 3.943 |
| 524,309 bytes rotating | Chromium | 3.900 | 3.900 | 4.700 | 4.650 | 9.900 | 37.100 | 8.300 | 3.900 |
| 524,309 bytes rotating | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 10.000 | 35.000 | 9.000 | 4.000 |
| 524,309 bytes rotating | WebKit | 5.000 | 4.000 | 5.000 | 5.000 | 10.000 | 37.000 | 9.000 | 5.000 |

| Input | Engine | vs prior | Lowest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4,093 bytes fixed | Node | -0.2% | C++ | lead | yes | 21/0/1 | 0.002 | no |
| 4,093 bytes fixed | Chromium | -1.3% | C, C++ | lead | yes | 20/0/2 | 0.050 | no |
| 4,093 bytes fixed | Firefox | tie | C, C++ | lead | yes | 19/2/1 | 0.000 | no |
| 4,093 bytes fixed | WebKit | tie | C, C++ | tie | yes | 7/15/0 | 0.000 | yes |
| 1,048,576 bytes fixed | Node | -0.9% | C++ | lead | yes | 22/0/0 | 0.054 | no |
| 1,048,576 bytes fixed | Chromium | tie | C++ | lead | yes | 22/0/0 | 0.050 | no |
| 1,048,576 bytes fixed | Firefox | tie | C, C++ | lead | yes | 15/7/0 | 0.000 | no |
| 1,048,576 bytes fixed | WebKit | +25.0% | C, C++ | tie | no | 9/9/4 | 1.000 | yes |
| 64 bytes rotating | Node | -10.0% | C++ | loss | yes | 1/0/21 | 0.002 | no |
| 64 bytes rotating | Chromium | -8.3% | C++ | lead | yes | 19/2/1 | 0.350 | yes |
| 64 bytes rotating | Firefox | tie | C++, AssemblyScript | loss | yes | 4/7/11 | 1.000 | yes |
| 64 bytes rotating | WebKit | +6.7% | C | loss | yes | 5/5/12 | 1.000 | yes |
| 1,021 bytes rotating | Node | -3.0% | C | lead | yes | 22/0/0 | 0.007 | no |
| 1,021 bytes rotating | Chromium | -2.7% | C, C++ | lead | yes | 22/0/0 | 0.100 | no |
| 1,021 bytes rotating | Firefox | tie | C, C++ | tie | yes | 10/10/2 | 0.000 | yes |
| 1,021 bytes rotating | WebKit | tie | C, C++ | tie | no | 6/14/2 | 0.000 | yes |
| 65,536 bytes rotating | Node | under 0.05% lower | C | lead | yes | 22/0/0 | 0.028 | no |
| 65,536 bytes rotating | Chromium | under 0.05% higher | C, C++ | lead | yes | 22/0/0 | 0.100 | no |
| 65,536 bytes rotating | Firefox | tie | C, C++ | lead | yes | 16/5/1 | 0.000 | no |
| 65,536 bytes rotating | WebKit | +25.0% | C, C++ | tie | no | 5/14/3 | 0.000 | yes |
| 524,309 bytes rotating | Node | under 0.05% higher | C++ | lead | yes | 22/0/0 | 0.009 | no |
| 524,309 bytes rotating | Chromium | under 0.05% lower | C++ | lead | yes | 22/0/0 | 0.050 | no |
| 524,309 bytes rotating | Firefox | tie | C, C++ | lead | yes | 15/7/0 | 0.000 | no |
| 524,309 bytes rotating | WebKit | +25.0% | C, C++ | tie | no | 5/12/5 | 0.000 | yes |

## Optimized batch loop in Node

| Build | Driver bytes | Loop bytes | Byte compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- |
| Prior | 800 | 264 | 0 | 0 | 0 |
| C | 1117 | 256 | 0 | 0 | 0 |
| AssemblyScript | 256 | 780 | 4 | 4 | 4 |
| Slop | 970 | 264 | 0 | 0 | 0 |
| C++ | 1117 | 256 | 0 | 0 | 0 |
| Zig | 619 | 256 | 0 | 0 | 0 |
| Rust | 424 | 256 | 0 | 0 | 0 |
| Copy | 970 | 264 | 0 | 0 | 0 |

## Wrappers and loops

| Input | Caller | Engine | Prior | Forward | Backward | Overlap | Compact | Pair | Ladder | Tree | Exit | Wide | Jump | Stack | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 bytes | js | Node | 13.399 | 13.913 | 13.895 | 13.633 | 14.834 | 12.898 | 13.119 | 12.873 | 12.352 | 13.133 | 13.135 | 13.129 | 13.381 |
| 64 bytes | js | Chromium | 14.300 | 14.650 | 14.750 | 14.700 | 15.700 | 13.600 | 14.000 | 14.000 | 13.300 | 15.200 | 14.900 | 14.850 | 14.350 |
| 64 bytes | js | Firefox | 12.000 | 13.000 | 13.000 | 13.000 | 15.000 | 12.000 | 13.000 | 14.500 | 13.000 | 14.000 | 14.000 | 14.000 | 12.000 |
| 64 bytes | js | WebKit | 73.000 | 75.000 | 73.500 | 71.500 | 75.000 | 72.500 | 71.500 | 71.000 | 71.000 | 73.000 | 71.000 | 73.000 | 70.500 |
| 64 bytes | wasm | Node | 5.424 | 6.197 | 6.193 | 6.199 | 7.218 | 5.673 | 5.418 | 5.683 | 5.420 | 7.370 | 6.959 | 6.963 | 5.418 |
| 64 bytes | wasm | Chromium | 5.400 | 6.200 | 6.200 | 6.100 | 7.300 | 5.700 | 5.400 | 5.700 | 5.400 | 7.300 | 7.000 | 6.900 | 5.400 |
| 64 bytes | wasm | Firefox | 6.000 | 5.000 | 5.000 | 6.000 | 9.500 | 6.000 | 6.000 | 6.000 | 5.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 64 bytes | wasm | WebKit | 4.000 | 6.000 | 6.000 | 6.000 | 7.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 5.000 | 6.000 | 4.000 |
| 0 to 127 bytes | js | Node | 14.622 | 15.997 | 15.977 | 14.859 | 16.492 | 16.017 | 15.930 | 14.348 | 14.190 | 14.613 | 14.619 | 14.687 | 14.628 |
| 0 to 127 bytes | js | Chromium | 15.900 | 16.900 | 17.000 | 15.950 | 17.100 | 17.000 | 16.900 | 15.250 | 15.350 | 15.800 | 15.750 | 15.750 | 15.900 |
| 0 to 127 bytes | js | Firefox | 15.000 | 16.000 | 15.000 | 15.000 | 18.000 | 16.000 | 17.000 | 15.000 | 16.000 | 15.500 | 15.000 | 14.000 | 15.000 |
| 0 to 127 bytes | js | WebKit | 78.000 | 78.500 | 80.000 | 77.500 | 78.500 | 80.500 | 78.000 | 77.000 | 77.000 | 79.000 | 77.000 | 77.000 | 78.000 |
| 0 to 127 bytes | wasm | Node | 7.599 | 8.806 | 8.814 | 7.872 | 8.800 | 8.800 | 8.740 | 6.796 | 7.283 | 7.166 | 6.998 | 6.996 | 7.619 |
| 0 to 127 bytes | wasm | Chromium | 7.600 | 8.700 | 8.700 | 7.600 | 8.800 | 8.700 | 8.650 | 6.700 | 7.200 | 7.100 | 6.900 | 6.850 | 7.600 |
| 0 to 127 bytes | wasm | Firefox | 8.000 | 8.000 | 8.000 | 7.000 | 12.000 | 8.000 | 8.000 | 7.000 | 7.500 | 7.000 | 11.000 | 10.000 | 8.000 |
| 0 to 127 bytes | wasm | WebKit | 7.000 | 8.000 | 8.000 | 7.000 | 10.000 | 8.000 | 8.000 | 7.000 | 7.000 | 7.000 | 7.000 | 8.000 | 7.000 |

## Short loop and threshold

| Input | Caller | Engine | Prior | Remain | Quick | Tree | Exit | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 bytes | js | Node | 13.399 | 13.395 | 12.363 | 12.867 | 12.361 | 13.387 |
| 64 bytes | js | Chromium | 14.500 | 14.400 | 13.400 | 14.000 | 13.800 | 14.400 |
| 64 bytes | js | Firefox | 13.500 | 13.500 | 13.000 | 15.000 | 13.000 | 13.000 |
| 64 bytes | js | WebKit | 18.000 | 15.500 | 16.000 | 22.500 | 18.500 | 18.500 |
| 64 bytes | wasm | Node | 5.430 | 5.425 | 5.427 | 5.685 | 5.424 | 5.431 |
| 64 bytes | wasm | Chromium | 5.400 | 5.500 | 5.500 | 5.700 | 5.450 | 5.400 |
| 64 bytes | wasm | Firefox | 6.000 | 6.000 | 5.000 | 7.000 | 5.000 | 6.000 |
| 64 bytes | wasm | WebKit | 4.000 | 4.000 | 4.500 | 5.000 | 4.000 | 4.000 |
| 0 to 127 bytes | js | Node | 14.635 | 14.339 | 13.981 | 14.366 | 14.231 | 14.642 |
| 0 to 127 bytes | js | Chromium | 15.900 | 15.800 | 15.300 | 15.350 | 15.400 | 16.000 |
| 0 to 127 bytes | js | Firefox | 15.000 | 14.500 | 14.000 | 15.000 | 15.000 | 14.000 |
| 0 to 127 bytes | js | WebKit | 19.000 | 19.000 | 18.000 | 18.000 | 19.000 | 19.000 |
| 0 to 127 bytes | wasm | Node | 7.619 | 7.631 | 7.123 | 6.768 | 7.279 | 7.613 |
| 0 to 127 bytes | wasm | Chromium | 7.600 | 7.600 | 7.100 | 6.700 | 7.200 | 7.600 |
| 0 to 127 bytes | wasm | Firefox | 7.500 | 7.000 | 7.000 | 7.000 | 7.000 | 7.500 |
| 0 to 127 bytes | wasm | WebKit | 7.000 | 6.000 | 7.000 | 6.500 | 7.000 | 7.000 |
| 128 to 255 bytes | js | Node | 16.562 | 16.338 | 17.075 | 17.545 | 17.270 | 16.544 |
| 128 to 255 bytes | js | Chromium | 19.800 | 19.900 | 18.600 | 18.850 | 19.450 | 19.900 |
| 128 to 255 bytes | js | Firefox | 17.000 | 18.000 | 18.000 | 18.000 | 18.500 | 18.000 |
| 128 to 255 bytes | js | WebKit | 25.000 | 25.000 | 26.000 | 27.000 | 26.500 | 25.000 |
| 128 to 255 bytes | wasm | Node | 9.756 | 9.790 | 10.578 | 9.957 | 10.702 | 9.710 |
| 128 to 255 bytes | wasm | Chromium | 9.800 | 9.800 | 10.600 | 9.950 | 10.800 | 9.800 |
| 128 to 255 bytes | wasm | Firefox | 10.500 | 10.000 | 10.500 | 10.000 | 11.000 | 10.000 |
| 128 to 255 bytes | wasm | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |

## Handling the first 128 bytes

| Input | Caller | Engine | Prior | Quick | Peel | Split | Repeat | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 64 bytes | js | Node | 13.394 | 12.362 | 12.609 | 12.357 | 12.624 | 13.386 |
| 64 bytes | js | Chromium | 14.350 | 13.400 | 14.500 | 13.400 | 14.600 | 14.300 |
| 64 bytes | js | Firefox | 13.000 | 12.000 | 13.000 | 13.000 | 12.000 | 13.000 |
| 64 bytes | js | WebKit | 18.500 | 17.000 | 22.000 | 16.500 | 16.000 | 17.500 |
| 64 bytes | wasm | Node | 5.424 | 5.421 | 6.864 | 5.426 | 6.906 | 5.429 |
| 64 bytes | wasm | Chromium | 5.400 | 5.500 | 6.900 | 5.400 | 6.900 | 5.400 |
| 64 bytes | wasm | Firefox | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 |
| 64 bytes | wasm | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| 0 to 127 bytes | js | Node | 14.627 | 13.970 | 14.198 | 13.966 | 14.222 | 14.631 |
| 0 to 127 bytes | js | Chromium | 15.950 | 19.800 | 15.700 | 15.200 | 15.650 | 16.000 |
| 0 to 127 bytes | js | Firefox | 15.000 | 15.000 | 15.000 | 15.000 | 15.000 | 14.500 |
| 0 to 127 bytes | js | WebKit | 22.000 | 22.000 | 24.000 | 24.000 | 23.000 | 21.000 |
| 0 to 127 bytes | wasm | Node | 7.601 | 7.160 | 7.764 | 7.142 | 7.654 | 7.600 |
| 0 to 127 bytes | wasm | Chromium | 7.600 | 7.100 | 7.600 | 7.100 | 7.700 | 7.600 |
| 0 to 127 bytes | wasm | Firefox | 8.000 | 7.500 | 7.500 | 8.000 | 7.500 | 7.500 |
| 0 to 127 bytes | wasm | WebKit | 7.000 | 7.000 | 7.000 | 7.000 | 6.000 | 7.000 |
| 128 to 255 bytes | js | Node | 16.500 | 17.077 | 15.986 | 15.995 | 16.397 | 16.505 |
| 128 to 255 bytes | js | Chromium | 18.600 | 19.200 | 18.300 | 18.200 | 18.500 | 20.000 |
| 128 to 255 bytes | js | Firefox | 17.000 | 18.000 | 17.000 | 17.000 | 17.000 | 17.000 |
| 128 to 255 bytes | js | WebKit | 21.000 | 22.000 | 21.000 | 20.000 | 21.000 | 22.000 |
| 128 to 255 bytes | wasm | Node | 9.706 | 10.590 | 9.065 | 9.141 | 9.431 | 9.706 |
| 128 to 255 bytes | wasm | Chromium | 9.700 | 10.700 | 9.100 | 9.200 | 9.500 | 9.800 |
| 128 to 255 bytes | wasm | Firefox | 10.000 | 10.000 | 9.000 | 10.000 | 10.000 | 10.000 |
| 128 to 255 bytes | wasm | WebKit | 10.000 | 10.000 | 10.000 | 9.000 | 9.000 | 10.000 |

## Local conditions and raw samples

| Result | CPU | Checked outputs | Host samples | Observation flags |
| --- | --- | --- | --- | --- |
| [short-counts dynamic](history/short-counts/dynamic.json) | 26 | 2,181,038,080 | 65 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-counts mixed](history/short-counts/mixed.json) | 26 | 2,181,038,080 | 76 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-tail dynamic](history/short-tail/dynamic.json) | 26 | 1,006,632,960 | 39 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-tail mixed](history/short-tail/mixed.json) | 26 | 1,006,632,960 | 37 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-tail middle](history/short-tail/middle.json) | 26 | 1,006,632,960 | 41 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-groups dynamic](history/short-groups/dynamic.json) | 26 | 1,006,632,960 | 33 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-groups mixed](history/short-groups/mixed.json) | 26 | 1,006,632,960 | 38 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [short-groups middle](history/short-groups/middle.json) | 26 | 1,006,632,960 | 40 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [fields dynamic](history/fields/dynamic.json) | 26 | 1,879,048,192 | 53 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [fields mixed](history/fields/mixed.json) | 26 | 1,879,048,192 | 60 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [fields middle](history/fields/middle.json) | 26 | 1,879,048,192 | 72 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [fields fixed](history/fields/fixed.json) | 26 | 59,000,960 | 32 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [fields rotating](history/fields/rotating.json) | 26 | 591,407,232 | 49 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

# Packed 3D and 4D points

The [Metal Lang Web SDK](../../docs/web.md#measure-3d-and-4d-points) now has three- and four-coordinate length functions at two precisions. Across Node, Chromium, Firefox and WebKit, the f32 functions used 33.3% to 50.0% less time than the scalar batch loops from be82bfe. Both f64 functions remained uncertain on every engine. Against the fastest of six peers, the four-coordinate f64 case tied on WebKit at the recorded resolution. The other 15 comparisons were uncertain.

## SIMD support

The [previous compiler](https://github.com/ParkerrDev/metal-lang/tree/be82bfef6882a83842e0c99812cfa24e37a66d08) accepted the [source](../../docs/web/points.kn) as a scalar batch. Requesting SIMD for these exports alone produced E08 because no procedure had one or two arguments. The [compiler](../../src/wasm_float.s) now accepts eligible straight-line floating-point expressions with one to 32 arguments. All arguments and the result share a precision. Private state, internal callers, branches and trapping conversions still prevent this optimization.

For three f32 fields, Metal Lang reads 48 bytes and uses five shuffles. Two intermediate vectors hold `x2 y2 x3 y3` and `y0 z0 y1 z1`. Three more shuffles recover x, y and z in row order. Four fields use a four-by-four transpose with eight shuffles. Other new layouts load individual lanes. Loading every input before writing the compacted vector lets the next group reuse the same buffer. Four arguments advance the input by 64 bytes, the first stride requiring two bytes of signed LEB encoding.

[Lean](../../proofs/WasmChunks.lean) checks the two permutations, gathered offsets and group bounds. The [compiler tests](../../tests/wasm.mjs) exercise every supported positive arity, repeated and reordered operands, unaligned row counts, exact memory ends and invalid extents. A bad extent closes the task before any output is written. The [browser tests](../../tests/wasm_browser.py) also transfer large buffers to workers.

## Layouts and generated code

We compared three [Wasm rewrites](point_build.py) on the same checked Metal Lang loops. Gather starts each column with a zero-extending load followed by lane loads. Transpose starts with disjoint 16-byte loads and uses whole-lane permutations. Windows reads overlapping vectors for f32 triples, combines two rows at a time for f32 quadruples and starts each f64 column with a splat.

We chose after viewing the two exploratory runs. Transpose had the lowest combined time ratio for both f32 functions. Gather had the lowest ratio for four f64 fields and was within 0.4% of the lowest for three. We kept the smaller Gather code for both f64 functions. WebKit favored Transpose on f32 triples while Firefox favored Gather. A fresh pair of runs used the packaged binaries.

The [peers](point_sources.py) use the earlier [two-coordinate templates](vectors.py). C and C++ compile the scalar loops with SIMD enabled and yield identical modules. C SIMD, Zig and AssemblyScript explicitly separate the coordinates with permutations. Rust uses checked slices. On the f32 triple, both the Clang SIMD assembly and the AssemblyScript Wasm contain five shuffles before the packed square root. Node’s [optimized x86-64 listings](history/points/compiled-code.json) include 15 `vshufps` and three `vsqrtps` in Metal Lang, and 20 and four respectively in AssemblyScript. The f64 triple in Metal Lang contains nine `vpinsrq` and three `vsqrtpd`. C SIMD has no `vpinsrq` there. Static counts depend on loop unrolling. We did not inspect browser machine code.

## What the timing includes

Each [sample](points/driver.js) uses 32,771 rows. It copies the source including a 16-byte guard before each raw Wasm call. Reset measures that copy alone. Timings include the copy and exclude compilation, growth, binding and worker traffic. Metal Lang checks the full scratch region in memory 1. The other programs receive valid row counts at offset 131,072 of memory 0, with the slice length also supplied to Rust. Their checks differ. The earlier two-coordinate benchmark uses a different row count and timing protocol.

A JavaScript model rounds each f32 operation and writes canonical NaN bits at both precisions. Inputs include signed zeros, subnormals, infinities, overflow cases and NaNs with payloads. After both warmups and every measured sample the driver compares the result, untouched suffix and guard byte for byte. Some reset-only observations were zero on coarse timers. All arithmetic samples were positive.

Each entry occupies every timing position once per schedule. Two runs each use forward and reverse schedules, reversing creation, engines, cases and timing order. We compare with the fastest peer in each schedule. A lead or loss must exceed the largest absolute median gap between identical controls in that schedule and have the same direction in all four schedules. Controls include separate instances of Metal Lang, Prior, C SIMD and the identical C and C++ modules. Four equal medians are a tie. Other outcomes are uncertain. Observed ranges are descriptive. All runs recorded CPU pressure and increasing throttle counters. These results cover one machine and two small formulas. Arity five through 32 has correctness tests only.

## Reproduce

Use the revision that introduced this study with the [recorded compilers](history/points/compiled-builds.json), the Rust wasm32-unknown-unknown target and [browser prerequisites](README.md). Prior is the original be82bfe scalar module, which also matches the new SDK scalar batch byte for byte. The compiler used for timing includes the incremental session help from bd17bd7. Compiler hashes use GNU Binutils 2.47 and `objcopy --strip-debug`.

| Artifact | SHA-256 |
| --- | --- |
| Prior compiler | `7121a76235693a9f3d77e40f64612ad21dbb7e28ef43ee0c201c1718aa85c9de` |
| Measured compiler | `5197227281af9551787b99b2a8c87245673c8acdcdc5aaf7c90b0fb05b4a17bc` |
| Metal Lang help text | `b8bbbc46d34cdbedad8b3cbba3f8a5c02584f5b4efd855cf19fc972ffdbf6023` |
| Metal Lang Web SDK | `9462ccd5cacdf59e1e31122f3f71898304c8e02a5fba8f16e4b795723d76808c` |

```sh
python3 bench/web/point_report.py
python3 bench/web/test_point_runs.py
root=build/web-bench/points
mkdir -p "$root/src-be82bfe"
git archive be82bfe Makefile src native | tar -x -C "$root/src-be82bfe"
make -j1 -C "$root/src-be82bfe" slop
cp "$root/src-be82bfe/slop" "$root/be82bfe"
make -j1 slop
python3 bench/web/point_build.py layouts
python3 bench/web/point_build.py compiled
python3 bench/web/point_report.py --rebuilt
```

The builders retain generated peer source, compiler assembly where available, original Wasm, text, binary disassembly and Node listings under `$root/layouts` and `$root/compiled`. WABT 1.0.42 omitted the memory index on a zero-extending vector load when printing text. The builder checks memory operands using binary disassembly. Use `.source.wat` for the experimental rewrites. A blind round trip through printed WAT can change which memory a load reads.

The first strict listing comparison also failed because V8 materialized different addresses of two floating-point masks in separate processes. The [replay](point_report.py) normalizes only the observed address form for C, C++, Rust and Zig, retaining the page offset and checking the following `vandps` memory operand. It also uses the [existing branch and call normalization](vector_code.py). The module hashes cover the original binary bytes.

For new observations, select an available CPU and use fresh session directories. The archive includes the individual samples, hashes, schedules, listings and host flags. The local process log stays outside the archive.

```sh
cpu=26
for tag in probe again; do python3 bench/web/point_build.py layouts --cpu "$cpu" --trial "$tag"; done
for tag in first second; do python3 bench/web/point_build.py compiled --cpu "$cpu" --trial "$tag"; done
python3 bench/web/point_report.py --archive --input "$root/replay" --rebuilt
```

<!-- point results -->

## Results

| Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| be82bfe | 8 | 0 | 8 | 0 |
| Fastest peer | 0 | 1 | 15 | 0 |

| Engine | Function | be82bfe | Peers | Time change vs be82bfe | Fastest peer at least once |
| --- | --- | --- | --- | --- | --- |
| Node | xyz32 | lead | uncertain | -38.9% to -38.0% | C SIMD, AssemblyScript |
| Node | xyzw32 | lead | uncertain | -36.8% to -35.7% | C SIMD, AssemblyScript |
| Node | xyz64 | uncertain | uncertain | -2.0% to -0.9% | C SIMD |
| Node | xyzw64 | uncertain | uncertain | -1.3% to -1.0% | C, C++, C SIMD, Rust |
| Chromium | xyz32 | lead | uncertain | -39.9% to -35.0% | C SIMD, Zig, AssemblyScript |
| Chromium | xyzw32 | lead | uncertain | -36.0% to -34.7% | C SIMD, AssemblyScript |
| Chromium | xyz64 | uncertain | uncertain | -1.3% to -0.3% | C SIMD, Rust, Zig, AssemblyScript |
| Chromium | xyzw64 | uncertain | uncertain | -1.8% to +0.3% | C++, C SIMD, Rust |
| Firefox | xyz32 | lead | uncertain | -45.0% to -43.5% | C SIMD, Rust, AssemblyScript |
| Firefox | xyzw32 | lead | uncertain | -40.0% to -33.3% | C SIMD, AssemblyScript |
| Firefox | xyz64 | uncertain | uncertain | -3.1% to +6.2% | C, C++, C SIMD, Rust, Zig, AssemblyScript |
| Firefox | xyzw64 | uncertain | uncertain | -2.8% to +0.0% | C, C++, C SIMD, Rust, Zig, AssemblyScript |
| WebKit | xyz32 | lead | uncertain | -50.0% to -45.5% | C SIMD, Rust, AssemblyScript |
| WebKit | xyzw32 | lead | uncertain | -46.2% to -39.3% | C SIMD, AssemblyScript |
| WebKit | xyz64 | uncertain | uncertain | +0.0% to +2.7% | C SIMD, Rust, Zig, AssemblyScript |
| WebKit | xyzw64 | uncertain | tie | -5.0% to +0.0% | C, C++, C SIMD, Rust, Zig, AssemblyScript |

## Input layouts

Geometric mean of median time divided by the previous compiler’s median. Each engine has four schedules with equal weight. Lower is faster.

| Function | Layout | Combined | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- | --- | --- |
| xyz32 | Gather | 0.6105 | 0.6149 | 0.6388 | 0.5484 | 0.6447 |
| xyz32 | Transpose | 0.5893 | 0.6116 | 0.6271 | 0.6352 | 0.4949 |
| xyz32 | Windows | 0.6234 | 0.6131 | 0.6295 | 0.6826 | 0.5733 |
| xyzw32 | Gather | 0.6512 | 0.6889 | 0.6963 | 0.5962 | 0.6288 |
| xyzw32 | Transpose | 0.5876 | 0.6397 | 0.6378 | 0.5736 | 0.5093 |
| xyzw32 | Windows | 0.6218 | 0.6408 | 0.6434 | 0.5962 | 0.6081 |
| xyz64 | Gather | 1.0029 | 0.9895 | 0.9907 | 1.0318 | 1.0000 |
| xyz64 | Transpose | 0.9997 | 0.9900 | 0.9937 | 1.0153 | 1.0000 |
| xyz64 | Windows | 0.9998 | 0.9918 | 0.9923 | 1.0153 | 1.0000 |
| xyzw64 | Gather | 0.9630 | 0.9892 | 0.9882 | 0.9466 | 0.9294 |
| xyzw64 | Transpose | 0.9768 | 0.9873 | 0.9868 | 0.9763 | 0.9572 |
| xyzw64 | Windows | 0.9798 | 0.9849 | 0.9853 | 1.0218 | 0.9294 |

## Code size

Whole module bytes and optimized instruction bytes per map in Node. Slop modules include scalar entry points.

| Module | Wasm | xyz32 | xyzw32 | xyz64 | xyzw64 |
| --- | --- | --- | --- | --- | --- |
| Gather | 1626 | 884 | 912 | 1056 | 836 |
| Transpose | 1882 | 1028 | 1056 | 1144 | 1048 |
| Windows | 1661 | 1092 | 848 | 1056 | 836 |
| Slop | 1770 | 1028 | 1056 | 1056 | 836 |
| Prior | 834 | 588 | 552 | 576 | 544 |
| C | 2122 | 1000 | 1632 | 968 | 1308 |
| C++ | 2122 | 1000 | 1632 | 968 | 1308 |
| C SIMD | 1930 | 1160 | 1200 | 1308 | 1180 |
| Rust | 2175 | 992 | 1708 | 1012 | 1376 |
| Zig | 2021 | 1276 | 1412 | 1332 | 1380 |
| AssemblyScript | 1517 | 1156 | 1148 | 1144 | 1200 |

## Conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The files include monitoring gaps. No external acceptance test ran.

| Run | Entries | Passes | CPU | Observations | Flags |
| --- | --- | --- | --- | --- | --- |
| [probe](history/points/probe.json) | 8 | 64 | 26 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [again](history/points/again.json) | 8 | 64 | 26 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [first](history/points/first.json) | 12 | 128 | 26 | 81 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/points/second.json) | 12 | 128 | 26 | 74 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, memory_pressure_over_5pct |

## Median milliseconds per sample

Twelve samples per entry and schedule. Each sample includes 128 resets and calls. Reset measures copying alone.

### First run, forward order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 5.590 | 9.013 | 11.045 | 11.414 | 5.704 | 6.366 | 5.922 | 5.604 |
| Node | xyzw32 | 6.621 | 10.307 | 9.557 | 9.523 | 6.580 | 9.643 | 7.617 | 6.591 |
| Node | xyz64 | 16.892 | 17.234 | 20.521 | 20.575 | 16.859 | 17.066 | 16.920 | 17.349 |
| Node | xyzw64 | 18.793 | 19.034 | 18.650 | 18.590 | 18.882 | 18.674 | 18.631 | 18.656 |
| Chromium | xyz32 | 5.750 | 8.850 | 12.750 | 13.150 | 7.200 | 7.850 | 6.950 | 7.100 |
| Chromium | xyzw32 | 6.300 | 9.650 | 9.050 | 9.200 | 6.150 | 8.850 | 7.000 | 6.300 |
| Chromium | xyz64 | 17.000 | 17.150 | 19.800 | 19.600 | 17.250 | 18.200 | 17.150 | 16.850 |
| Chromium | xyzw64 | 18.300 | 18.250 | 18.150 | 17.900 | 17.900 | 17.900 | 18.050 | 18.500 |
| Firefox | xyz32 | 6.500 | 11.500 | 10.000 | 11.000 | 7.500 | 8.000 | 10.000 | 8.000 |
| Firefox | xyzw32 | 7.000 | 10.500 | 10.000 | 9.500 | 7.000 | 10.000 | 8.500 | 7.000 |
| Firefox | xyz64 | 17.000 | 17.500 | 18.000 | 17.000 | 17.500 | 17.000 | 17.000 | 17.000 |
| Firefox | xyzw64 | 18.000 | 18.000 | 17.000 | 18.000 | 18.000 | 18.500 | 18.000 | 18.000 |
| WebKit | xyz32 | 6.000 | 11.000 | 10.000 | 10.000 | 6.000 | 6.000 | 8.000 | 6.000 |
| WebKit | xyzw32 | 8.500 | 14.000 | 12.500 | 12.500 | 9.000 | 12.000 | 11.000 | 9.500 |
| WebKit | xyz64 | 17.000 | 17.000 | 19.000 | 19.000 | 17.000 | 18.000 | 18.000 | 18.000 |
| WebKit | xyzw64 | 19.000 | 19.000 | 19.000 | 19.000 | 19.000 | 19.000 | 19.000 | 19.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 5.590 | 5.532 | 9.258 | 5.640 | 1.508 |
| Node | xyzw32 | 6.621 | 6.601 | 10.128 | 6.548 | 2.148 |
| Node | xyz64 | 16.892 | 17.559 | 17.747 | 16.965 | 3.143 |
| Node | xyzw64 | 18.793 | 18.578 | 18.812 | 18.691 | 4.272 |
| Chromium | xyz32 | 5.750 | 5.850 | 9.100 | 7.000 | 1.650 |
| Chromium | xyzw32 | 6.300 | 6.300 | 9.850 | 6.150 | 2.100 |
| Chromium | xyz64 | 17.000 | 17.150 | 17.400 | 17.150 | 3.150 |
| Chromium | xyzw64 | 18.300 | 17.700 | 18.150 | 18.050 | 4.200 |
| Firefox | xyz32 | 6.500 | 6.500 | 11.000 | 7.000 | 2.000 |
| Firefox | xyzw32 | 7.000 | 7.000 | 10.500 | 6.000 | 2.000 |
| Firefox | xyz64 | 17.000 | 17.000 | 17.000 | 17.000 | 3.000 |
| Firefox | xyzw64 | 18.000 | 18.500 | 18.000 | 18.000 | 4.000 |
| WebKit | xyz32 | 6.000 | 6.000 | 11.000 | 6.500 | 2.000 |
| WebKit | xyzw32 | 8.500 | 9.000 | 15.500 | 9.000 | 2.000 |
| WebKit | xyz64 | 17.000 | 18.000 | 18.000 | 17.000 | 3.000 |
| WebKit | xyzw64 | 19.000 | 19.000 | 19.000 | 18.500 | 4.000 |

### First run, reverse order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 4.932 | 8.066 | 9.870 | 9.869 | 4.906 | 5.511 | 5.182 | 4.939 |
| Node | xyzw32 | 5.765 | 9.121 | 8.322 | 8.497 | 5.709 | 8.481 | 6.453 | 5.602 |
| Node | xyz64 | 15.656 | 15.816 | 18.911 | 18.924 | 15.749 | 15.899 | 15.754 | 15.785 |
| Node | xyzw64 | 18.689 | 18.869 | 18.574 | 18.931 | 18.698 | 17.636 | 18.256 | 18.445 |
| Chromium | xyz32 | 5.350 | 8.900 | 10.650 | 10.600 | 5.350 | 6.000 | 5.500 | 5.300 |
| Chromium | xyzw32 | 6.650 | 10.250 | 9.450 | 9.400 | 6.500 | 9.400 | 7.400 | 6.500 |
| Chromium | xyz64 | 16.750 | 16.800 | 21.550 | 21.650 | 19.550 | 19.500 | 19.350 | 19.350 |
| Chromium | xyzw64 | 17.150 | 17.300 | 17.050 | 16.900 | 17.100 | 17.100 | 17.150 | 17.250 |
| Firefox | xyz32 | 5.000 | 9.000 | 9.000 | 9.000 | 5.000 | 6.000 | 6.500 | 6.000 |
| Firefox | xyzw32 | 7.000 | 10.500 | 9.000 | 10.000 | 6.000 | 9.000 | 8.000 | 6.000 |
| Firefox | xyz64 | 17.000 | 16.000 | 16.000 | 17.000 | 16.000 | 17.000 | 16.500 | 16.000 |
| Firefox | xyzw64 | 18.000 | 18.000 | 18.000 | 18.000 | 18.000 | 17.000 | 18.000 | 18.000 |
| WebKit | xyz32 | 6.000 | 11.500 | 10.000 | 10.000 | 6.000 | 8.500 | 8.000 | 6.000 |
| WebKit | xyzw32 | 8.000 | 14.500 | 12.000 | 12.000 | 9.000 | 12.000 | 10.000 | 9.000 |
| WebKit | xyz64 | 19.000 | 18.500 | 19.500 | 20.000 | 18.000 | 19.000 | 18.000 | 18.000 |
| WebKit | xyzw64 | 19.000 | 20.000 | 19.000 | 19.500 | 19.000 | 19.000 | 19.000 | 19.500 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 4.932 | 4.932 | 8.058 | 4.920 | 1.292 |
| Node | xyzw32 | 5.765 | 5.581 | 8.919 | 5.757 | 1.801 |
| Node | xyz64 | 15.656 | 15.697 | 16.117 | 15.826 | 2.888 |
| Node | xyzw64 | 18.689 | 18.140 | 18.646 | 18.169 | 4.267 |
| Chromium | xyz32 | 5.350 | 5.400 | 8.700 | 5.400 | 1.500 |
| Chromium | xyzw32 | 6.650 | 6.600 | 10.300 | 6.600 | 2.200 |
| Chromium | xyz64 | 16.750 | 16.750 | 16.700 | 19.550 | 3.000 |
| Chromium | xyzw64 | 17.150 | 17.050 | 17.300 | 17.100 | 3.900 |
| Firefox | xyz32 | 5.000 | 5.000 | 9.000 | 5.500 | 2.000 |
| Firefox | xyzw32 | 7.000 | 6.500 | 10.000 | 6.500 | 2.000 |
| Firefox | xyz64 | 17.000 | 16.500 | 16.500 | 16.000 | 3.000 |
| Firefox | xyzw64 | 18.000 | 18.000 | 17.500 | 17.000 | 5.000 |
| WebKit | xyz32 | 6.000 | 6.000 | 11.000 | 6.000 | 2.000 |
| WebKit | xyzw32 | 8.000 | 8.000 | 14.000 | 8.000 | 2.000 |
| WebKit | xyz64 | 19.000 | 19.000 | 18.500 | 18.000 | 3.000 |
| WebKit | xyzw64 | 19.000 | 20.000 | 20.000 | 19.000 | 4.500 |

### Second run, forward order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 4.944 | 8.080 | 9.901 | 9.898 | 4.931 | 5.538 | 5.176 | 4.940 |
| Node | xyzw32 | 5.740 | 8.932 | 8.346 | 8.366 | 5.782 | 8.350 | 6.574 | 5.729 |
| Node | xyz64 | 16.218 | 16.390 | 19.653 | 19.636 | 16.197 | 16.264 | 16.245 | 16.300 |
| Node | xyzw64 | 16.856 | 17.033 | 16.753 | 16.905 | 16.837 | 16.888 | 16.778 | 16.781 |
| Chromium | xyz32 | 5.100 | 8.350 | 11.400 | 11.400 | 6.400 | 7.050 | 6.500 | 6.400 |
| Chromium | xyzw32 | 5.800 | 8.950 | 8.300 | 8.350 | 5.800 | 8.300 | 6.550 | 5.900 |
| Chromium | xyz64 | 15.600 | 15.800 | 17.850 | 17.900 | 15.750 | 15.700 | 15.700 | 15.700 |
| Chromium | xyzw64 | 16.700 | 17.000 | 16.800 | 16.800 | 16.700 | 16.800 | 16.800 | 16.800 |
| Firefox | xyz32 | 5.500 | 10.000 | 9.000 | 8.500 | 5.500 | 6.000 | 6.500 | 6.000 |
| Firefox | xyzw32 | 6.000 | 10.000 | 9.000 | 9.000 | 6.000 | 9.000 | 7.000 | 6.000 |
| Firefox | xyz64 | 16.000 | 16.000 | 16.000 | 16.000 | 15.500 | 16.000 | 16.000 | 16.000 |
| Firefox | xyzw64 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 |
| WebKit | xyz32 | 5.000 | 10.000 | 9.000 | 9.000 | 6.000 | 6.000 | 7.000 | 6.000 |
| WebKit | xyzw32 | 7.000 | 13.000 | 11.000 | 11.000 | 8.000 | 11.000 | 9.000 | 8.000 |
| WebKit | xyz64 | 16.000 | 16.000 | 18.000 | 18.000 | 16.000 | 16.000 | 16.000 | 16.000 |
| WebKit | xyzw64 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 4.944 | 4.946 | 8.084 | 4.922 | 1.294 |
| Node | xyzw32 | 5.740 | 5.714 | 8.943 | 5.800 | 1.917 |
| Node | xyz64 | 16.218 | 16.331 | 16.390 | 16.195 | 2.936 |
| Node | xyzw64 | 16.856 | 16.723 | 16.979 | 16.837 | 3.876 |
| Chromium | xyz32 | 5.100 | 5.100 | 8.200 | 6.400 | 1.400 |
| Chromium | xyzw32 | 5.800 | 5.900 | 9.200 | 5.850 | 1.900 |
| Chromium | xyz64 | 15.600 | 15.700 | 15.750 | 15.700 | 2.850 |
| Chromium | xyzw64 | 16.700 | 16.700 | 16.900 | 16.800 | 3.900 |
| Firefox | xyz32 | 5.500 | 5.500 | 9.000 | 6.000 | 2.000 |
| Firefox | xyzw32 | 6.000 | 6.000 | 10.000 | 6.000 | 2.000 |
| Firefox | xyz64 | 16.000 | 15.500 | 16.000 | 16.000 | 3.000 |
| Firefox | xyzw64 | 17.000 | 17.000 | 17.000 | 17.000 | 4.000 |
| WebKit | xyz32 | 5.000 | 6.000 | 10.000 | 6.000 | 2.000 |
| WebKit | xyzw32 | 7.000 | 7.000 | 13.500 | 8.000 | 2.000 |
| WebKit | xyz64 | 16.000 | 16.000 | 16.000 | 16.000 | 3.000 |
| WebKit | xyzw64 | 17.000 | 17.000 | 17.000 | 17.000 | 4.000 |

### Second run, reverse order

| Engine | Function | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 4.937 | 8.079 | 9.869 | 9.883 | 4.912 | 5.511 | 5.173 | 4.946 |
| Node | xyzw32 | 5.727 | 8.904 | 8.365 | 8.355 | 5.789 | 8.352 | 6.594 | 5.726 |
| Node | xyz64 | 15.645 | 15.790 | 18.898 | 18.863 | 15.645 | 15.667 | 15.667 | 15.666 |
| Node | xyzw64 | 16.756 | 16.964 | 16.816 | 16.772 | 16.725 | 16.843 | 16.794 | 16.743 |
| Chromium | xyz32 | 5.100 | 8.200 | 10.000 | 10.000 | 5.000 | 5.650 | 5.200 | 5.050 |
| Chromium | xyzw32 | 5.700 | 8.900 | 8.200 | 8.200 | 5.700 | 8.200 | 6.450 | 5.700 |
| Chromium | xyz64 | 15.700 | 15.900 | 20.600 | 20.650 | 18.450 | 18.500 | 18.500 | 18.450 |
| Chromium | xyzw64 | 16.800 | 17.000 | 16.800 | 16.800 | 16.700 | 16.800 | 16.800 | 16.750 |
| Firefox | xyz32 | 5.000 | 9.000 | 9.000 | 9.000 | 6.000 | 6.000 | 7.000 | 6.000 |
| Firefox | xyzw32 | 6.500 | 10.000 | 9.000 | 9.000 | 7.000 | 9.000 | 8.000 | 6.500 |
| Firefox | xyz64 | 15.500 | 16.000 | 16.000 | 16.000 | 16.000 | 16.000 | 16.000 | 16.000 |
| Firefox | xyzw64 | 17.500 | 18.000 | 18.500 | 18.000 | 18.000 | 18.000 | 17.500 | 17.500 |
| WebKit | xyz32 | 5.000 | 10.000 | 9.000 | 9.000 | 6.000 | 7.500 | 7.000 | 5.000 |
| WebKit | xyzw32 | 7.000 | 13.000 | 11.000 | 11.000 | 8.000 | 11.000 | 9.000 | 8.000 |
| WebKit | xyz64 | 16.000 | 16.000 | 17.000 | 17.500 | 16.000 | 16.000 | 16.000 | 16.000 |
| WebKit | xyzw64 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 | 17.000 |

| Engine | Function | Slop | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- |
| Node | xyz32 | 4.937 | 4.935 | 8.067 | 4.909 | 1.289 |
| Node | xyzw32 | 5.727 | 5.729 | 8.902 | 5.809 | 1.916 |
| Node | xyz64 | 15.645 | 15.645 | 15.788 | 15.636 | 2.849 |
| Node | xyzw64 | 16.756 | 16.755 | 16.934 | 16.751 | 3.870 |
| Chromium | xyz32 | 5.100 | 5.100 | 8.200 | 5.050 | 1.400 |
| Chromium | xyzw32 | 5.700 | 5.700 | 8.900 | 5.700 | 1.900 |
| Chromium | xyz64 | 15.700 | 15.700 | 15.900 | 18.450 | 2.900 |
| Chromium | xyzw64 | 16.800 | 16.750 | 16.950 | 16.800 | 3.850 |
| Firefox | xyz32 | 5.000 | 5.000 | 9.000 | 5.000 | 2.000 |
| Firefox | xyzw32 | 6.500 | 7.000 | 10.500 | 7.000 | 2.000 |
| Firefox | xyz64 | 15.500 | 16.000 | 16.000 | 16.000 | 3.000 |
| Firefox | xyzw64 | 17.500 | 17.500 | 18.000 | 18.000 | 4.000 |
| WebKit | xyz32 | 5.000 | 6.000 | 10.000 | 6.000 | 1.500 |
| WebKit | xyzw32 | 7.000 | 7.000 | 13.000 | 8.000 | 2.000 |
| WebKit | xyz64 | 16.000 | 16.000 | 16.000 | 16.000 | 3.000 |
| WebKit | xyzw64 | 17.000 | 17.000 | 17.000 | 17.000 | 4.000 |

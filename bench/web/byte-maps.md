# Packed byte maps in Metal Lang

Send one byte per channel and read one byte per result with [`bindMapU8`](../../docs/web.md#filter-packed-bytes). The same six functions in [filters.kn](../../docs/web/filters.kn) can also accept signed 32-bit values. This study starts with bytes. The [earlier channel study](channel-dots.md) includes out-of-range signed inputs, so its timings answer a different question.

Metal Lang SIMD led scalar Metal Lang on 23 of 24 engine and filter pairs. The remaining pair, WebKit on `ascending`, was uncertain. Against the fastest peer Metal Lang led only on Node for `choose`. All four losses came from `ascending`. Five pairs tied at the recorded timer resolution and 14 were uncertain.

## Where the rows go

The losing expression checks whether three adjacent channels are in nondecreasing order. Metal Lang gathers four rows into i32 lanes and compresses four results. The [C SIMD loop](bytes/filters.c) loads three 16-byte vectors and separates the channels with six shuffles. Two `i8x16.le_u` comparisons and bitwise operations produce 16 zeroes or ones. Both loops read the same 48 bytes per 16 rows.

The [Node listings](history/byte-maps/code.json) show nine `vpinsrd` instructions in the Metal Lang map and signed dword comparisons. C SIMD uses byte shuffles, `vpminub` and `vpcmpeqb`. Its larger body still finished sooner in every schedule. On `lower`, Rust and Metal Lang both reached packed byte minima and similar unpacking instructions. The timing data do not separate them reliably. The optimized listings describe one Node build on x86-64. We did not collect browser machine code.

## What was timed

- The [driver](bytes/driver.js) calls raw Wasm exports. Every sample runs 32 passes over 131,075 rows. Every pass copies the input to the module and compacts the result in place. Reset measures just the copy. No time is subtracted. Compilation, allocation, SDK binding, worker transfers and display are outside the measurement.
- Each method gets the same deterministic byte stream with extra edge values. After both warmups and each timed sample the driver checks every output byte, the remaining input and a 16-byte guard against a JavaScript reference. The last three rows exercise scalar tails. The compiler tests also end batches exactly at the memory limit.
- Metal Lang uses both packaged byte libraries. [C and C++](bytes/filters.c) compile the same source at `-O3` with SIMD enabled. The explicit C build adds intrinsics. [Rust](bytes/filters.rs) uses checked slices, [Zig](bytes/filters.zig) uses ReleaseFast and [AssemblyScript](bytes/filters.ts) uses optimized byte loads and stores. Peer calls get valid extents and a 128 KiB offset past their static data. Metal Lang checks capacity from byte zero. Runtime checks differ across implementations.
- The C and C++ binaries differ. Three independent instances of identical binaries provide controls, one copy each for Metal Lang SIMD, Metal Lang scalar and explicit C SIMD. A balanced order gives every entry each timing position once. The opposite order reverses creation, engines, cases and schedule. Two fresh runs give four medians per entry and pair.
- In each schedule a lead or loss must exceed the largest absolute difference between any original and its control. The peer comparison uses the fastest peer median in that schedule. A lead, loss or exact tie must recur in all four schedules. All other outcomes are uncertain. This rule is a local consistency check. It gives no confidence interval. Host pressure, clock granularity and scheduling can obscure small differences.

## Reproduce the comparison

Use [02fe899](https://github.com/ParkerrDev/metal-lang/tree/02fe899), the [recorded toolchain and source hashes](history/byte-maps/builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md). The measured build used GNU Binutils 2.47. The compiler with debug information stripped hashed to `fadf6e1b5a9cf1f8113c5b6091df231e6bac720cc45ce065264941323ae303a1`. The captured Metal Lang help text hashed to `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a`. The [SDK at 02fe899](https://github.com/ParkerrDev/metal-lang/blob/02fe899/docs/downloads/metallang-web.zip) hashed to `689268c158e9b22dc1a9a92770424a7d74cfcbe9be526630f4491ec388ba03eb`. All three use SHA-256.

```sh
python3 bench/web/byte_report.py
python3 bench/web/test_byte_runs.py
make -j1 metallang
python3 bench/web/byte_build.py
python3 bench/web/byte_report.py --rebuilt
```

The build leaves Wasm binaries, WAT, compiler assembly and Node disassembly under `build/web-bench/byte-maps/compiled`. For fresh timings choose an available CPU, leave a second CPU available for observation and use new directory names. Keep the raw host logs local. The archive contains the observations summary and all timed samples.

```sh
cpu=26
root=build/web-bench/byte-maps
python3 bench/web/byte_build.py --cpu "$cpu" --trial run_a
python3 bench/web/byte_build.py --cpu "$cpu" --trial run_b
python3 bench/web/byte_report.py --archive "$root/run_a" "$root/run_b" \
  --input "$root/replay" --rebuilt
```

<!-- byte results -->

## Results across 24 engine and filter pairs

| Slop SIMD against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| Scalar Slop | 23 | 0 | 1 | 0 |
| Fastest peer | 1 | 5 | 14 | 4 |

| Engine | Filter | Against scalar | Against peers | Peers fastest at least once |
| --- | --- | --- | --- | --- |
| Node | clip | lead | uncertain | C, Zig |
| Node | lower | lead | uncertain | Rust |
| Node | middle | lead | uncertain | C SIMD |
| Node | ascending | lead | loss | C SIMD |
| Node | choose | lead | lead | C SIMD |
| Node | intensity | lead | uncertain | C SIMD |
| Chromium | clip | lead | tie | C, C++, C SIMD, Rust, Zig |
| Chromium | lower | lead | uncertain | C SIMD, Rust |
| Chromium | middle | lead | uncertain | C SIMD |
| Chromium | ascending | lead | loss | C SIMD |
| Chromium | choose | lead | uncertain | C SIMD |
| Chromium | intensity | lead | uncertain | C SIMD |
| Firefox | clip | lead | uncertain | C, C++, C SIMD, Rust, Zig |
| Firefox | lower | lead | uncertain | C SIMD, Rust |
| Firefox | middle | lead | tie | C SIMD |
| Firefox | ascending | lead | loss | C SIMD |
| Firefox | choose | lead | tie | C SIMD |
| Firefox | intensity | lead | uncertain | C SIMD |
| WebKit | clip | lead | uncertain | C, C++, C SIMD, Rust, Zig |
| WebKit | lower | lead | uncertain | C SIMD, Rust |
| WebKit | middle | lead | tie | C SIMD |
| WebKit | ascending | uncertain | loss | C SIMD |
| WebKit | choose | lead | tie | C SIMD |
| WebKit | intensity | lead | uncertain | C SIMD |

## Module size and optimized code

The first column of sizes counts uncompressed module bytes. The filter columns give the byte length of Node’s optimized instructions for each map, including checks and tails. Slop also ships checked scalar calls.

| Program | Wasm | clip | lower | middle | ascending | choose | intensity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 2372 | 768 | 968 | 2844 | 1044 | 2772 | 1244 |
| Scalar | 1286 | 408 | 468 | 616 | 676 | 612 | 432 |
| C | 1046 | 544 | 520 | 424 | 748 | 596 | 368 |
| C++ | 1054 | 544 | 520 | 456 | 748 | 596 | 368 |
| C SIMD | 2384 | 896 | 1088 | 2648 | 3084 | 2816 | 2592 |
| Rust | 4091 | 696 | 1044 | 1684 | 1632 | 1560 | 1192 |
| Zig | 1082 | 544 | 524 | 424 | 600 | 520 | 368 |
| AssemblyScript | 528 | 264 | 284 | 436 | 440 | 328 | 392 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each file lists monitoring gaps. No external acceptance test ran.

| Samples | CPU | Host observations | Flags |
| --- | --- | --- | --- |
| [first](history/byte-maps/first.json) | 26 | 46 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [second](history/byte-maps/second.json) | 26 | 45 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds for 32 passes

Each entry is the median of 12 samples, including the input reset. Zero can mean a sample fell below the timer resolution. Reset measures the copy alone.

### First run, forward order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.271 | 3.931 | 0.282 | 0.280 | 0.306 | 0.299 | 0.276 | 2.577 | 0.282 | 3.935 | 0.296 | 0.114 |
| Node | lower | 0.552 | 4.021 | 2.942 | 2.938 | 0.586 | 0.551 | 2.942 | 3.013 | 0.549 | 4.016 | 0.585 | 0.230 |
| Node | middle | 2.180 | 8.377 | 6.471 | 7.421 | 2.208 | 5.018 | 6.396 | 6.689 | 2.160 | 8.424 | 2.192 | 0.402 |
| Node | ascending | 4.834 | 6.227 | 4.707 | 4.705 | 2.466 | 5.816 | 4.779 | 6.689 | 4.882 | 6.238 | 2.415 | 0.428 |
| Node | choose | 2.304 | 5.274 | 3.543 | 3.545 | 2.354 | 5.392 | 3.843 | 4.016 | 2.302 | 5.274 | 2.349 | 0.427 |
| Node | intensity | 2.946 | 12.493 | 4.959 | 5.067 | 3.014 | 6.463 | 4.936 | 5.445 | 2.985 | 12.356 | 2.934 | 0.400 |
| Chromium | clip | 0.300 | 3.850 | 0.350 | 0.300 | 0.350 | 0.300 | 0.300 | 2.600 | 0.250 | 3.800 | 0.300 | 0.100 |
| Chromium | lower | 0.500 | 3.900 | 2.850 | 2.800 | 0.600 | 0.600 | 2.900 | 2.900 | 0.600 | 3.900 | 0.600 | 0.200 |
| Chromium | middle | 2.100 | 8.100 | 6.200 | 7.050 | 2.100 | 4.800 | 6.200 | 6.400 | 2.100 | 8.100 | 2.100 | 0.400 |
| Chromium | ascending | 4.200 | 5.600 | 4.200 | 4.200 | 2.100 | 5.100 | 4.250 | 6.000 | 4.150 | 5.600 | 2.100 | 0.400 |
| Chromium | choose | 2.050 | 4.700 | 3.100 | 3.100 | 2.100 | 4.600 | 3.400 | 3.500 | 2.100 | 4.700 | 2.100 | 0.400 |
| Chromium | intensity | 2.900 | 11.950 | 4.750 | 4.800 | 2.700 | 6.300 | 4.700 | 5.400 | 2.900 | 11.900 | 2.700 | 0.400 |
| Firefox | clip | 1.000 | 12.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | 6.000 | 0.500 | 12.000 | 0.000 | 0.000 |
| Firefox | lower | 0.500 | 6.000 | 4.000 | 3.000 | 1.000 | 0.500 | 3.000 | 3.500 | 0.000 | 6.000 | 1.000 | 0.500 |
| Firefox | middle | 1.000 | 10.000 | 6.500 | 7.000 | 1.000 | 4.500 | 6.000 | 7.000 | 1.000 | 10.000 | 1.000 | 0.000 |
| Firefox | ascending | 4.500 | 10.000 | 4.000 | 4.000 | 1.000 | 5.000 | 5.000 | 6.000 | 4.000 | 10.000 | 1.000 | 0.000 |
| Firefox | choose | 1.000 | 8.000 | 3.000 | 3.000 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 8.000 | 1.000 | 0.000 |
| Firefox | intensity | 2.000 | 15.500 | 5.000 | 6.000 | 2.000 | 5.500 | 5.000 | 6.000 | 2.000 | 16.000 | 2.000 | 0.000 |
| WebKit | clip | 0.000 | 4.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 3.000 | 0.000 | 5.000 | 1.000 | 0.000 |
| WebKit | lower | 1.000 | 5.000 | 3.000 | 3.000 | 0.000 | 1.000 | 3.000 | 3.000 | 1.000 | 5.000 | 1.000 | 0.000 |
| WebKit | middle | 1.000 | 8.000 | 7.000 | 8.000 | 1.000 | 7.000 | 7.000 | 7.000 | 1.000 | 10.000 | 1.000 | 0.000 |
| WebKit | ascending | 4.000 | 7.000 | 5.000 | 4.500 | 1.000 | 7.000 | 5.000 | 6.000 | 5.000 | 8.500 | 1.000 | 0.500 |
| WebKit | choose | 1.000 | 6.000 | 3.000 | 3.000 | 1.000 | 6.000 | 4.000 | 4.000 | 1.000 | 8.000 | 1.000 | 0.000 |
| WebKit | intensity | 3.000 | 12.000 | 5.000 | 5.000 | 2.000 | 8.000 | 5.000 | 6.000 | 3.000 | 14.000 | 2.000 | 0.500 |

### First run, reverse order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.279 | 4.032 | 0.280 | 0.279 | 0.303 | 0.298 | 0.278 | 2.639 | 0.278 | 4.059 | 0.302 | 0.116 |
| Node | lower | 0.574 | 4.141 | 3.079 | 3.057 | 0.612 | 0.568 | 3.052 | 3.113 | 0.575 | 4.181 | 0.601 | 0.235 |
| Node | middle | 2.213 | 8.652 | 6.586 | 7.471 | 2.200 | 5.227 | 6.657 | 6.931 | 2.201 | 8.616 | 2.218 | 0.382 |
| Node | ascending | 4.671 | 6.023 | 4.548 | 4.571 | 2.325 | 5.494 | 4.619 | 6.503 | 4.678 | 6.069 | 2.322 | 0.396 |
| Node | choose | 2.114 | 4.834 | 3.276 | 3.269 | 2.173 | 4.946 | 3.539 | 3.738 | 2.128 | 4.872 | 2.169 | 0.399 |
| Node | intensity | 2.962 | 12.386 | 4.941 | 4.948 | 2.934 | 6.569 | 4.932 | 5.459 | 2.992 | 12.427 | 2.934 | 0.368 |
| Chromium | clip | 0.300 | 3.800 | 0.300 | 0.300 | 0.300 | 0.300 | 0.300 | 2.500 | 0.300 | 3.850 | 0.200 | 0.100 |
| Chromium | lower | 0.600 | 4.050 | 2.950 | 2.900 | 0.600 | 0.600 | 2.900 | 3.050 | 0.600 | 4.000 | 0.600 | 0.300 |
| Chromium | middle | 2.200 | 8.350 | 6.400 | 7.350 | 2.200 | 5.000 | 6.600 | 6.750 | 2.200 | 8.550 | 2.200 | 0.400 |
| Chromium | ascending | 4.300 | 5.900 | 4.400 | 4.400 | 2.200 | 5.150 | 4.300 | 6.100 | 4.300 | 5.750 | 2.200 | 0.400 |
| Chromium | choose | 2.100 | 4.800 | 3.250 | 3.200 | 2.100 | 4.750 | 3.500 | 3.700 | 2.200 | 4.850 | 2.150 | 0.400 |
| Chromium | intensity | 3.050 | 12.600 | 5.200 | 5.150 | 3.000 | 6.850 | 5.200 | 5.850 | 3.100 | 12.450 | 3.000 | 0.400 |
| Firefox | clip | 0.000 | 6.000 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 | 3.500 | 0.000 | 5.000 | 0.000 | 0.000 |
| Firefox | lower | 0.000 | 7.000 | 3.000 | 3.000 | 1.000 | 1.000 | 3.000 | 3.500 | 1.000 | 7.000 | 1.000 | 0.000 |
| Firefox | middle | 1.000 | 10.000 | 7.000 | 8.000 | 1.000 | 5.000 | 7.000 | 7.000 | 1.000 | 10.000 | 1.000 | 0.000 |
| Firefox | ascending | 4.000 | 10.000 | 5.000 | 5.000 | 1.000 | 5.000 | 5.000 | 6.000 | 4.000 | 10.000 | 1.000 | 0.000 |
| Firefox | choose | 1.000 | 8.000 | 4.000 | 4.000 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 7.500 | 1.000 | 1.000 |
| Firefox | intensity | 2.500 | 22.000 | 6.000 | 8.000 | 2.000 | 6.000 | 8.500 | 7.000 | 2.500 | 17.000 | 2.000 | 0.000 |
| WebKit | clip | 1.000 | 5.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 3.000 | 1.000 | 4.000 | 0.000 | 0.000 |
| WebKit | lower | 1.000 | 6.000 | 4.000 | 4.000 | 0.500 | 0.500 | 3.000 | 4.000 | 1.000 | 5.000 | 0.000 | 0.000 |
| WebKit | middle | 1.000 | 10.000 | 9.000 | 10.000 | 1.000 | 7.000 | 7.000 | 7.000 | 1.000 | 8.000 | 1.000 | 1.000 |
| WebKit | ascending | 6.000 | 9.000 | 6.000 | 6.000 | 1.000 | 7.000 | 5.000 | 6.000 | 4.000 | 7.000 | 1.000 | 0.000 |
| WebKit | choose | 1.000 | 7.000 | 5.000 | 5.000 | 1.000 | 6.000 | 3.000 | 4.000 | 1.000 | 5.500 | 1.000 | 0.000 |
| WebKit | intensity | 2.500 | 13.000 | 7.000 | 7.000 | 2.000 | 8.000 | 5.000 | 6.000 | 3.000 | 12.000 | 2.000 | 1.000 |

### Second run, forward order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.285 | 4.101 | 0.283 | 0.286 | 0.306 | 0.304 | 0.288 | 2.708 | 0.285 | 4.136 | 0.307 | 0.120 |
| Node | lower | 0.553 | 4.025 | 2.936 | 2.943 | 0.594 | 0.544 | 2.941 | 3.014 | 0.554 | 4.021 | 0.588 | 0.232 |
| Node | middle | 2.033 | 7.944 | 6.089 | 6.913 | 2.065 | 4.743 | 6.122 | 6.375 | 2.048 | 7.938 | 2.062 | 0.379 |
| Node | ascending | 4.397 | 5.668 | 4.409 | 4.283 | 2.207 | 5.159 | 4.346 | 6.098 | 4.388 | 5.700 | 2.167 | 0.384 |
| Node | choose | 2.143 | 4.875 | 3.272 | 3.287 | 2.182 | 4.945 | 3.551 | 3.742 | 2.129 | 4.887 | 2.177 | 0.390 |
| Node | intensity | 2.967 | 12.294 | 4.942 | 4.944 | 2.946 | 6.526 | 4.939 | 5.538 | 2.970 | 12.269 | 2.947 | 0.395 |
| Chromium | clip | 0.300 | 4.000 | 0.300 | 0.350 | 0.300 | 0.350 | 0.300 | 2.650 | 0.300 | 3.900 | 0.350 | 0.100 |
| Chromium | lower | 0.600 | 4.100 | 3.000 | 3.000 | 0.600 | 0.600 | 3.000 | 3.000 | 0.600 | 4.000 | 0.600 | 0.300 |
| Chromium | middle | 2.100 | 8.050 | 6.200 | 7.000 | 2.100 | 4.800 | 6.300 | 6.600 | 2.100 | 8.100 | 2.100 | 0.400 |
| Chromium | ascending | 4.200 | 5.700 | 4.250 | 4.250 | 2.150 | 5.100 | 4.300 | 6.100 | 4.300 | 5.600 | 2.200 | 0.450 |
| Chromium | choose | 2.100 | 4.800 | 3.200 | 3.200 | 2.100 | 4.700 | 3.500 | 3.600 | 2.100 | 4.750 | 2.100 | 0.400 |
| Chromium | intensity | 2.900 | 11.900 | 4.800 | 4.800 | 2.700 | 6.400 | 4.800 | 5.300 | 2.950 | 12.000 | 2.700 | 0.400 |
| Firefox | clip | 0.000 | 10.500 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 7.500 | 0.000 | 11.000 | 0.000 | 0.000 |
| Firefox | lower | 1.000 | 6.500 | 3.500 | 3.500 | 1.000 | 0.500 | 4.000 | 3.000 | 1.000 | 6.500 | 1.000 | 0.000 |
| Firefox | middle | 1.000 | 10.000 | 6.000 | 7.000 | 1.000 | 5.000 | 6.000 | 6.500 | 1.000 | 10.000 | 1.000 | 0.000 |
| Firefox | ascending | 4.000 | 10.000 | 4.000 | 4.500 | 1.000 | 5.000 | 5.000 | 6.000 | 4.000 | 10.000 | 1.000 | 0.000 |
| Firefox | choose | 1.000 | 7.000 | 4.000 | 3.500 | 1.000 | 5.000 | 4.500 | 4.000 | 1.000 | 7.000 | 1.000 | 0.000 |
| Firefox | intensity | 2.000 | 15.000 | 5.000 | 5.000 | 2.000 | 5.000 | 5.000 | 5.000 | 2.000 | 15.000 | 2.000 | 0.000 |
| WebKit | clip | 0.000 | 4.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 3.000 | 0.500 | 5.000 | 0.500 | 0.000 |
| WebKit | lower | 1.000 | 4.500 | 3.000 | 3.000 | 1.000 | 1.000 | 3.000 | 3.500 | 1.000 | 5.500 | 1.000 | 0.000 |
| WebKit | middle | 1.000 | 8.000 | 7.000 | 7.500 | 1.000 | 7.000 | 7.000 | 7.000 | 1.000 | 10.000 | 2.000 | 0.000 |
| WebKit | ascending | 4.000 | 6.000 | 4.500 | 4.500 | 1.000 | 6.000 | 5.000 | 6.000 | 5.000 | 8.000 | 1.000 | 0.000 |
| WebKit | choose | 1.000 | 6.000 | 3.000 | 3.000 | 1.000 | 6.000 | 4.000 | 4.000 | 1.000 | 7.000 | 1.000 | 0.000 |
| WebKit | intensity | 2.000 | 11.000 | 5.000 | 5.000 | 2.000 | 7.500 | 5.000 | 6.000 | 2.000 | 13.500 | 2.000 | 0.000 |

### Second run, reverse order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.267 | 3.832 | 0.269 | 0.272 | 0.287 | 0.289 | 0.267 | 2.507 | 0.266 | 3.797 | 0.288 | 0.113 |
| Node | lower | 0.530 | 3.894 | 2.868 | 2.843 | 0.577 | 0.517 | 2.841 | 2.886 | 0.528 | 3.910 | 0.581 | 0.218 |
| Node | middle | 2.071 | 8.024 | 6.129 | 7.008 | 2.067 | 4.741 | 6.136 | 6.447 | 2.015 | 7.984 | 2.054 | 0.349 |
| Node | ascending | 4.258 | 5.524 | 4.162 | 4.159 | 2.104 | 5.098 | 4.237 | 5.947 | 4.263 | 5.504 | 2.107 | 0.343 |
| Node | choose | 2.056 | 4.731 | 3.181 | 3.170 | 2.103 | 4.813 | 3.440 | 3.575 | 2.032 | 4.727 | 2.059 | 0.375 |
| Node | intensity | 2.867 | 11.973 | 4.810 | 4.812 | 2.857 | 6.328 | 4.787 | 5.364 | 2.905 | 12.008 | 2.854 | 0.354 |
| Chromium | clip | 0.300 | 3.900 | 0.300 | 0.300 | 0.300 | 0.300 | 0.300 | 2.650 | 0.300 | 4.000 | 0.300 | 0.100 |
| Chromium | lower | 0.500 | 4.000 | 2.900 | 2.900 | 0.600 | 0.600 | 2.900 | 3.000 | 0.600 | 4.000 | 0.600 | 0.250 |
| Chromium | middle | 2.100 | 8.100 | 6.250 | 7.000 | 2.100 | 4.800 | 6.200 | 6.500 | 2.050 | 8.050 | 2.100 | 0.400 |
| Chromium | ascending | 4.100 | 5.600 | 4.200 | 4.300 | 2.200 | 5.000 | 4.300 | 6.000 | 4.200 | 5.600 | 2.100 | 0.400 |
| Chromium | choose | 2.150 | 4.750 | 3.200 | 3.200 | 2.100 | 4.700 | 3.450 | 3.650 | 2.050 | 4.800 | 2.100 | 0.400 |
| Chromium | intensity | 2.950 | 12.250 | 5.050 | 5.100 | 2.950 | 6.750 | 5.050 | 5.600 | 2.950 | 12.100 | 2.900 | 0.400 |
| Firefox | clip | 0.000 | 6.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 3.500 | 0.000 | 6.000 | 0.500 | 0.000 |
| Firefox | lower | 1.000 | 6.000 | 3.000 | 3.000 | 1.000 | 0.500 | 3.000 | 3.500 | 0.000 | 7.000 | 1.000 | 0.500 |
| Firefox | middle | 1.000 | 10.000 | 6.000 | 7.000 | 1.000 | 5.000 | 6.000 | 7.000 | 1.000 | 10.000 | 2.000 | 0.000 |
| Firefox | ascending | 4.000 | 10.000 | 4.000 | 4.500 | 1.000 | 5.000 | 5.000 | 6.000 | 4.000 | 10.000 | 1.000 | 0.500 |
| Firefox | choose | 1.000 | 8.000 | 3.500 | 4.000 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 8.000 | 1.000 | 0.500 |
| Firefox | intensity | 3.000 | 17.000 | 6.000 | 6.000 | 2.000 | 6.000 | 7.500 | 8.500 | 2.500 | 18.000 | 2.000 | 0.000 |
| WebKit | clip | 0.000 | 5.000 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 | 3.000 | 0.000 | 4.000 | 0.000 | 0.000 |
| WebKit | lower | 0.500 | 5.500 | 4.000 | 4.000 | 0.500 | 1.000 | 3.000 | 4.000 | 0.000 | 4.000 | 0.500 | 0.000 |
| WebKit | middle | 1.000 | 9.500 | 8.000 | 9.000 | 1.000 | 6.000 | 6.000 | 7.000 | 1.000 | 8.000 | 1.000 | 0.500 |
| WebKit | ascending | 5.000 | 8.000 | 6.000 | 6.000 | 1.000 | 6.000 | 5.000 | 6.000 | 4.000 | 7.000 | 1.000 | 1.000 |
| WebKit | choose | 1.000 | 8.000 | 5.000 | 5.000 | 1.000 | 7.000 | 4.000 | 4.500 | 1.000 | 6.000 | 1.000 | 0.000 |
| WebKit | intensity | 3.000 | 14.000 | 7.000 | 7.000 | 1.500 | 8.000 | 5.000 | 6.000 | 3.000 | 12.000 | 2.000 | 0.000 |

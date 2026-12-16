# Sixteen byte comparisons at a time

Metal Lang took about half as long on Node and Chromium to check whether each triple was in ascending order. The new loop also led [02fe899](byte-maps.md) in Firefox and WebKit, where coarse timers make the exact gains less certain. The Wasm module grew 34 bytes.

All four earlier losses were on `ascending`. The new comparison with the fastest peer tied on WebKit and remained uncertain on the other three engines. Across all six filters, Metal Lang SIMD led scalar Metal Lang on all 24 engine and filter pairs. Against the fastest peer it led only on Node for `choose`, tied twice and left 21 pairs unresolved. Both runs recorded CPU pressure and throttling. The first also recorded I/O pressure.

## How the compiler handles comparisons

Metal Lang proved that each input was in the range 0 through 255. The earlier compiler still gathered four ordered triples into 32-bit lanes. The [explicit C loop](bytes/filters.c) kept the bytes packed. Metal Lang now uses 16 lanes for comparison graphs when the bounds of every live value permit it. For values above 127, signed byte comparisons would reverse the order relative to smaller values. Metal Lang uses unsigned comparisons and turns the final mask into 1 or 0 only when the program asks for a number.

The [source](../../docs/web/filters.kn) for `ascending` is unchanged. Its Wasm loop reads 48 bytes and writes 16 results. The capacity check runs first. The final incomplete group uses checked scalar calls. Arithmetic outside the byte range can still use the four-lane path when the result fits. Unproved results keep their scalar guard.

The [Node code listings](history/byte-predicates/code.json) show the cost in space. The map grew from 1,044 to 2,980 instruction bytes. The explicit C map takes 3,084. The earlier Metal Lang map has nine `vpinsrd` instructions. Both 16-lane maps use `vpminub` and `vpcmpeqb` with 48 static `vpshufb` instructions each in the optimized function. These are counts in one x86-64 Node build. We did not capture browser machine code.

The [compiler tests](../../tests/wasm.mjs) cover all 65,536 pairs for each comparison operator, conjunction, disjunction, partial groups and narrowing faults. [Lean](../../proofs/WasmChunks.lean) checks order after zero extension and mask normalization. These proofs cover the value identities. Independent tests check emitted modules.

## Reading the timings

We repeated the [byte study](byte-maps.md) with two more entries in every round. Prior runs the SIMD module built from 02fe899. Prior copy runs another instance of that binary. The verifier requires identical peer binaries, identical optimized listings for the five other Metal Lang maps and a changed Wasm body and Node listing for `ascending`. A change in rank on another filter measures variation between runs.

The [driver](bytes/driver.js) times 32 passes over 131,075 rows per sample. Each pass includes the input copy. Reset measures that copy alone. Compilation, allocation, workers and SDK calls are outside the interval. After each warmup and sample, the driver compares the entire result, uncompacted input and a 16-byte guard with a JavaScript model.

Each of 14 entries appears once in each position per schedule. We reversed creation, engine, filter and timing order and ran both directions twice. A lead or loss must repeat in all four schedules and exceed the largest median gap between identical programs in each. The controls cover new and previous Metal Lang SIMD, scalar Metal Lang and explicit C SIMD. For the peer column we use the fastest peer in each schedule. Four equal medians count as a tie at the recorded resolution. Other results are uncertain. The ranges below describe the four comparisons with 02fe899 in the same schedules. They are not confidence intervals.

## Reproduce

Use [0ff9a8c](https://github.com/ParkerrDev/metal-lang/tree/0ff9a8c), the [recorded tools](history/byte-predicates/builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md). GNU Binutils 2.47 produced these SHA-256 values during the timed build.

| Artifact | SHA-256 |
| --- | --- |
| 02fe899 compiler without debug information | `fadf6e1b5a9cf1f8113c5b6091df231e6bac720cc45ce065264941323ae303a1` |
| Measured compiler without debug information | `fd30935ae64cb8953c61aadb0d3696be279ab372ad7738324bfe6758f6c3abc1` |
| Published compiler without debug information, including 52b1895 | `e8f74dba5d350fbfba5a175403eb3aa49c93127a99c622a01d76d07197409ed2` |
| Metal Lang CLI help | `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a` |
| Metal Lang Web SDK | `d590d8e74219e7108f5847699f93e4a17c4ddc783ed7abc5c33d977689682b05` |

```sh
python3 bench/web/predicate_report.py
python3 bench/web/test_predicate_runs.py
root=build/web-bench/byte-predicates
mkdir -p "$root/src-02fe899"
git archive 02fe899 Makefile src native | tar -x -C "$root/src-02fe899"
make -j1 -C "$root/src-02fe899" slop
cp "$root/src-02fe899/slop" "$root/02fe899"
make -j1 slop
python3 bench/web/predicate_build.py
python3 bench/web/predicate_report.py --rebuilt
```

[52b1895](https://github.com/ParkerrDev/metal-lang/commit/52b1895) changed native generation during testing. The combined build reproduced all timed modules and optimized listings. To reconstruct the exact compiler used during measurement, assemble the published Wasm source with the native sources from 02fe899 in a separate directory.

```sh
mkdir -p "$root/measured"
git archive 02fe899 Makefile src native | tar -x -C "$root/measured"
cp src/wasm_simd.s "$root/measured/src/"
make -j1 -C "$root/measured" slop
objcopy --strip-debug "$root/measured/slop" "$root/compiler"
sha256sum "$root/compiler"
```

The build retains binaries, WAT, compiler assembly and Node disassembly in `$root/compiled`. For fresh samples, choose an available CPU, leave another available for observation and use new directory names. The shareable archive includes timing samples, hashes and monitoring summaries. Keep the host logs local.

```sh
cpu=26
python3 bench/web/predicate_build.py --cpu "$cpu" --trial run_a
python3 bench/web/predicate_build.py --cpu "$cpu" --trial run_b
python3 bench/web/predicate_report.py --archive "$root/run_a" "$root/run_b" \
  --input "$root/replay" --rebuilt
```

<!-- predicate results -->

## Ordered triples

| Engine | Against 02fe899 | Time saved across schedules | Against peers |
| --- | --- | --- | --- |
| Node | lead | 49.9% to 52.0% | uncertain |
| Chromium | lead | 48.9% to 51.2% | uncertain |
| Firefox | lead | 50.0% to 75.0% | uncertain |
| WebKit | lead | 60.0% to 83.3% | tie |

## Results across 24 engine and filter pairs

| Slop SIMD against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| Scalar Slop | 24 | 0 | 0 | 0 |
| Fastest peer | 1 | 2 | 21 | 0 |

| Engine | Filter | Against scalar | Against peers | Peers fastest at least once |
| --- | --- | --- | --- | --- |
| Node | clip | lead | uncertain | C, C++, Zig |
| Node | lower | lead | uncertain | Rust |
| Node | middle | lead | uncertain | C SIMD |
| Node | ascending | lead | uncertain | C SIMD |
| Node | choose | lead | lead | C SIMD |
| Node | intensity | lead | uncertain | C SIMD |
| Chromium | clip | lead | uncertain | C, C++, C SIMD, Rust, Zig |
| Chromium | lower | lead | uncertain | Rust |
| Chromium | middle | lead | uncertain | C SIMD |
| Chromium | ascending | lead | uncertain | C SIMD |
| Chromium | choose | lead | uncertain | C SIMD |
| Chromium | intensity | lead | uncertain | C SIMD |
| Firefox | clip | lead | uncertain | C, C++, C SIMD, Rust, Zig |
| Firefox | lower | lead | uncertain | C SIMD, Rust |
| Firefox | middle | lead | tie | C SIMD |
| Firefox | ascending | lead | uncertain | C SIMD |
| Firefox | choose | lead | uncertain | C SIMD |
| Firefox | intensity | lead | uncertain | C SIMD |
| WebKit | clip | lead | uncertain | C, C++, C SIMD, Rust, Zig |
| WebKit | lower | lead | uncertain | C SIMD, Rust |
| WebKit | middle | lead | uncertain | C SIMD |
| WebKit | ascending | lead | tie | C SIMD |
| WebKit | choose | lead | uncertain | C SIMD |
| WebKit | intensity | lead | uncertain | C SIMD |

## Module size and optimized code

The first column of sizes counts uncompressed module bytes. The filter columns give the byte length of Node’s optimized instructions for each map, including checks and tails. Slop also ships checked scalar calls.

| Program | Wasm | clip | lower | middle | ascending | choose | intensity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 2406 | 768 | 968 | 2844 | 2980 | 2772 | 1244 |
| Scalar | 1286 | 408 | 468 | 616 | 676 | 612 | 432 |
| C | 1046 | 544 | 520 | 424 | 748 | 596 | 368 |
| C++ | 1054 | 544 | 520 | 456 | 748 | 596 | 368 |
| C SIMD | 2384 | 896 | 1088 | 2648 | 3084 | 2816 | 2592 |
| Rust | 4091 | 696 | 1044 | 1684 | 1632 | 1560 | 1192 |
| Zig | 1082 | 544 | 524 | 424 | 600 | 520 | 368 |
| AssemblyScript | 528 | 264 | 284 | 436 | 440 | 328 | 392 |
| Prior | 2372 | 768 | 968 | 2844 | 1044 | 2772 | 1244 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each file lists monitoring gaps. No external acceptance test ran.

| Samples | CPU | Host observations | Flags |
| --- | --- | --- | --- |
| [first](history/byte-predicates/first.json) | 26 | 58 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/byte-predicates/second.json) | 26 | 53 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |

## Median milliseconds for 32 passes

Each entry is the median of 14 samples, including the input reset. Zero can mean a sample fell below the timer resolution. Reset measures the copy alone.

### First run, forward order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset | Prior | Prior copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.301 | 4.349 | 0.304 | 0.303 | 0.327 | 0.321 | 0.301 | 2.837 | 0.300 | 4.354 | 0.325 | 0.126 | 0.301 | 0.300 |
| Node | lower | 0.616 | 4.487 | 3.272 | 3.260 | 0.653 | 0.611 | 3.228 | 3.335 | 0.611 | 4.382 | 0.632 | 0.248 | 0.612 | 0.610 |
| Node | middle | 2.326 | 9.013 | 6.944 | 7.874 | 2.346 | 5.455 | 6.943 | 7.228 | 2.318 | 9.066 | 2.359 | 0.431 | 2.318 | 2.318 |
| Node | ascending | 2.375 | 6.142 | 4.586 | 4.564 | 2.325 | 5.662 | 4.726 | 6.631 | 2.275 | 6.062 | 2.358 | 0.425 | 4.738 | 4.783 |
| Node | choose | 2.303 | 5.270 | 3.533 | 3.531 | 2.343 | 5.336 | 3.816 | 4.014 | 2.305 | 5.277 | 2.350 | 0.424 | 2.292 | 2.288 |
| Node | intensity | 3.219 | 13.335 | 5.357 | 5.381 | 3.205 | 7.071 | 5.371 | 6.001 | 3.217 | 13.385 | 3.198 | 0.427 | 3.218 | 3.227 |
| Chromium | clip | 0.300 | 4.400 | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 | 3.000 | 0.300 | 4.400 | 0.400 | 0.150 | 0.300 | 0.300 |
| Chromium | lower | 0.650 | 4.400 | 3.300 | 3.250 | 0.700 | 0.600 | 3.200 | 3.300 | 0.650 | 4.400 | 0.700 | 0.300 | 0.600 | 0.700 |
| Chromium | middle | 2.500 | 9.750 | 7.500 | 8.500 | 2.550 | 5.800 | 7.550 | 7.750 | 2.500 | 9.850 | 2.500 | 0.500 | 2.500 | 2.500 |
| Chromium | ascending | 2.300 | 6.100 | 4.600 | 4.600 | 2.300 | 5.450 | 4.700 | 6.500 | 2.300 | 6.100 | 2.250 | 0.400 | 4.500 | 4.500 |
| Chromium | choose | 2.200 | 5.150 | 3.500 | 3.500 | 2.300 | 5.100 | 3.800 | 3.900 | 2.300 | 5.100 | 2.350 | 0.400 | 2.300 | 2.200 |
| Chromium | intensity | 3.100 | 13.100 | 5.250 | 5.250 | 3.000 | 6.900 | 5.300 | 5.900 | 3.200 | 13.050 | 3.000 | 0.400 | 3.150 | 3.100 |
| Firefox | clip | 0.000 | 9.500 | 0.500 | 0.000 | 0.000 | 0.000 | 1.000 | 4.500 | 0.000 | 13.500 | 0.000 | 0.000 | 0.000 | 1.000 |
| Firefox | lower | 1.000 | 7.000 | 3.500 | 4.000 | 1.000 | 1.000 | 4.000 | 5.000 | 1.000 | 7.000 | 1.000 | 0.000 | 1.000 | 0.500 |
| Firefox | middle | 1.000 | 11.000 | 7.000 | 8.000 | 1.000 | 5.000 | 7.000 | 8.000 | 1.000 | 11.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| Firefox | ascending | 2.000 | 11.000 | 5.000 | 5.000 | 1.000 | 5.000 | 6.000 | 6.000 | 1.000 | 11.000 | 1.000 | 1.000 | 4.000 | 4.000 |
| Firefox | choose | 2.000 | 8.000 | 4.000 | 4.000 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 8.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Firefox | intensity | 2.000 | 16.000 | 6.000 | 5.000 | 2.000 | 6.000 | 5.000 | 6.000 | 2.000 | 16.000 | 2.000 | 0.000 | 3.000 | 3.000 |
| WebKit | clip | 0.000 | 4.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 3.000 | 0.500 | 5.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| WebKit | lower | 0.000 | 5.000 | 3.000 | 3.000 | 1.000 | 1.000 | 3.000 | 4.000 | 1.000 | 6.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | middle | 1.000 | 9.000 | 7.000 | 8.000 | 1.500 | 7.000 | 7.000 | 7.500 | 1.000 | 11.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | ascending | 1.000 | 7.000 | 5.000 | 5.000 | 1.000 | 7.000 | 6.000 | 7.000 | 1.000 | 9.500 | 1.000 | 0.000 | 6.000 | 6.000 |
| WebKit | choose | 1.000 | 7.000 | 4.000 | 4.000 | 1.500 | 8.000 | 4.000 | 5.000 | 1.000 | 9.000 | 2.000 | 0.500 | 1.000 | 1.500 |
| WebKit | intensity | 3.000 | 14.000 | 6.000 | 6.000 | 2.000 | 9.000 | 6.000 | 7.000 | 3.000 | 16.000 | 2.000 | 0.500 | 3.000 | 3.000 |

### First run, reverse order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset | Prior | Prior copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.292 | 4.209 | 0.291 | 0.292 | 0.316 | 0.312 | 0.290 | 2.710 | 0.289 | 4.200 | 0.316 | 0.121 | 0.293 | 0.293 |
| Node | lower | 0.596 | 4.360 | 3.186 | 3.178 | 0.633 | 0.574 | 3.186 | 3.262 | 0.596 | 4.334 | 0.636 | 0.245 | 0.597 | 0.594 |
| Node | middle | 2.481 | 9.787 | 7.424 | 8.518 | 2.523 | 5.767 | 7.509 | 7.873 | 2.492 | 9.821 | 2.509 | 0.422 | 2.452 | 2.477 |
| Node | ascending | 2.507 | 6.667 | 5.057 | 5.054 | 2.580 | 6.259 | 5.027 | 7.060 | 2.500 | 6.697 | 2.576 | 0.414 | 5.225 | 5.204 |
| Node | choose | 2.289 | 5.261 | 3.524 | 3.492 | 2.324 | 5.346 | 3.817 | 3.995 | 2.288 | 5.251 | 2.337 | 0.422 | 2.294 | 2.292 |
| Node | intensity | 3.098 | 12.932 | 5.183 | 5.192 | 3.082 | 6.864 | 5.177 | 5.803 | 3.104 | 12.945 | 3.084 | 0.389 | 3.099 | 3.099 |
| Chromium | clip | 0.300 | 4.300 | 0.300 | 0.300 | 0.300 | 0.300 | 0.300 | 2.800 | 0.300 | 4.350 | 0.300 | 0.100 | 0.300 | 0.300 |
| Chromium | lower | 0.600 | 4.300 | 3.200 | 3.200 | 0.700 | 0.650 | 3.200 | 3.300 | 0.600 | 4.300 | 0.700 | 0.300 | 0.600 | 0.650 |
| Chromium | middle | 2.300 | 9.000 | 6.900 | 7.900 | 2.350 | 5.300 | 6.900 | 7.200 | 2.300 | 9.050 | 2.400 | 0.450 | 2.400 | 2.300 |
| Chromium | ascending | 2.300 | 6.100 | 4.600 | 4.600 | 2.300 | 5.500 | 4.700 | 6.500 | 2.300 | 6.150 | 2.300 | 0.400 | 4.500 | 4.500 |
| Chromium | choose | 2.300 | 5.100 | 3.500 | 3.500 | 2.300 | 5.100 | 3.700 | 3.900 | 2.200 | 5.100 | 2.300 | 0.400 | 2.200 | 2.300 |
| Chromium | intensity | 3.250 | 13.350 | 5.500 | 5.500 | 3.200 | 7.300 | 5.500 | 6.100 | 3.300 | 13.450 | 3.200 | 0.400 | 3.200 | 3.200 |
| Firefox | clip | 0.000 | 6.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 3.500 | 0.000 | 6.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| Firefox | lower | 0.500 | 7.000 | 3.000 | 3.000 | 0.000 | 0.500 | 4.000 | 3.500 | 0.000 | 7.000 | 1.000 | 0.000 | 1.000 | 0.000 |
| Firefox | middle | 1.000 | 11.000 | 7.000 | 8.000 | 1.000 | 5.000 | 7.000 | 7.000 | 1.000 | 10.500 | 1.000 | 0.000 | 1.000 | 1.000 |
| Firefox | ascending | 1.000 | 11.000 | 5.000 | 5.000 | 1.000 | 5.000 | 6.000 | 7.000 | 1.000 | 10.500 | 1.500 | 0.000 | 4.000 | 4.000 |
| Firefox | choose | 1.000 | 8.000 | 4.000 | 3.500 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 8.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| Firefox | intensity | 2.000 | 17.000 | 5.500 | 6.000 | 2.000 | 7.000 | 6.000 | 6.000 | 2.000 | 17.000 | 2.000 | 0.000 | 2.000 | 3.000 |
| WebKit | clip | 1.000 | 5.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 3.000 | 0.000 | 4.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| WebKit | lower | 1.000 | 6.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 4.000 | 0.000 | 5.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | middle | 1.000 | 12.000 | 10.000 | 11.000 | 2.000 | 8.000 | 8.000 | 8.000 | 1.000 | 9.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | ascending | 2.000 | 10.000 | 7.000 | 7.000 | 2.000 | 8.000 | 6.000 | 7.000 | 1.000 | 8.000 | 2.000 | 0.000 | 5.000 | 5.000 |
| WebKit | choose | 2.000 | 9.000 | 6.000 | 6.000 | 1.500 | 8.000 | 4.000 | 5.000 | 1.000 | 7.000 | 2.000 | 0.000 | 1.000 | 2.000 |
| WebKit | intensity | 3.000 | 16.000 | 8.000 | 8.000 | 2.000 | 9.000 | 6.000 | 7.500 | 3.000 | 14.000 | 2.000 | 0.000 | 3.000 | 3.000 |

### Second run, forward order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset | Prior | Prior copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.286 | 4.060 | 0.283 | 0.282 | 0.299 | 0.302 | 0.287 | 2.685 | 0.284 | 4.092 | 0.314 | 0.123 | 0.284 | 0.287 |
| Node | lower | 0.562 | 4.097 | 2.960 | 3.008 | 0.597 | 0.569 | 2.991 | 3.092 | 0.562 | 4.111 | 0.607 | 0.238 | 0.564 | 0.564 |
| Node | middle | 2.207 | 8.619 | 6.633 | 7.570 | 2.230 | 5.177 | 6.625 | 6.874 | 2.206 | 8.590 | 2.233 | 0.414 | 2.222 | 2.225 |
| Node | ascending | 2.230 | 5.982 | 4.472 | 4.505 | 2.319 | 5.484 | 4.544 | 6.385 | 2.250 | 6.012 | 2.315 | 0.405 | 4.587 | 4.585 |
| Node | choose | 2.180 | 5.000 | 3.393 | 3.369 | 2.231 | 5.161 | 3.677 | 3.817 | 2.194 | 5.015 | 2.226 | 0.407 | 2.188 | 2.177 |
| Node | intensity | 3.002 | 12.568 | 5.052 | 5.063 | 3.016 | 6.732 | 5.030 | 5.694 | 3.085 | 12.574 | 3.027 | 0.402 | 3.055 | 3.053 |
| Chromium | clip | 0.350 | 4.550 | 0.400 | 0.400 | 0.400 | 0.400 | 0.400 | 3.000 | 0.300 | 4.500 | 0.400 | 0.150 | 0.300 | 0.300 |
| Chromium | lower | 0.600 | 4.250 | 3.100 | 3.100 | 0.600 | 0.600 | 3.100 | 3.200 | 0.600 | 4.200 | 0.700 | 0.300 | 0.600 | 0.600 |
| Chromium | middle | 2.200 | 8.650 | 6.600 | 7.650 | 2.200 | 5.150 | 6.600 | 6.950 | 2.250 | 8.600 | 2.250 | 0.400 | 2.200 | 2.200 |
| Chromium | ascending | 2.200 | 5.900 | 4.500 | 4.550 | 2.300 | 5.350 | 4.600 | 6.350 | 2.300 | 5.900 | 2.200 | 0.400 | 4.400 | 4.400 |
| Chromium | choose | 2.200 | 5.100 | 3.400 | 3.400 | 2.300 | 4.950 | 3.750 | 3.900 | 2.300 | 5.200 | 2.300 | 0.400 | 2.200 | 2.150 |
| Chromium | intensity | 3.100 | 12.850 | 5.150 | 5.150 | 2.900 | 6.900 | 5.200 | 5.800 | 3.100 | 12.700 | 2.950 | 0.450 | 3.100 | 3.100 |
| Firefox | clip | 1.000 | 13.000 | 0.500 | 0.000 | 0.000 | 0.000 | 0.000 | 8.000 | 0.000 | 12.500 | 0.500 | 0.000 | 1.000 | 0.000 |
| Firefox | lower | 1.000 | 7.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 3.000 | 0.000 | 7.000 | 1.000 | 0.000 | 0.000 | 1.000 |
| Firefox | middle | 1.000 | 10.000 | 7.000 | 7.000 | 1.000 | 5.000 | 7.000 | 7.000 | 1.000 | 10.000 | 1.000 | 1.000 | 2.000 | 1.000 |
| Firefox | ascending | 1.500 | 10.000 | 4.000 | 4.000 | 1.000 | 5.000 | 5.000 | 6.000 | 1.000 | 10.000 | 1.000 | 0.000 | 4.000 | 4.000 |
| Firefox | choose | 1.000 | 8.000 | 4.000 | 4.000 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 7.000 | 1.000 | 0.000 | 2.000 | 1.000 |
| Firefox | intensity | 2.000 | 16.000 | 5.000 | 5.000 | 2.000 | 6.000 | 5.000 | 6.000 | 2.000 | 16.000 | 2.000 | 0.000 | 3.000 | 3.000 |
| WebKit | clip | 0.000 | 4.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 3.000 | 0.500 | 5.000 | 0.500 | 0.000 | 0.000 | 0.000 |
| WebKit | lower | 1.000 | 5.000 | 3.000 | 3.000 | 1.000 | 1.000 | 3.000 | 4.000 | 1.000 | 6.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | middle | 1.000 | 8.000 | 7.000 | 8.000 | 1.000 | 7.000 | 7.000 | 7.000 | 1.000 | 10.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | ascending | 1.000 | 7.000 | 5.000 | 5.000 | 1.000 | 7.000 | 5.000 | 6.000 | 1.000 | 9.000 | 1.000 | 0.000 | 6.000 | 6.000 |
| WebKit | choose | 1.000 | 6.000 | 3.000 | 3.000 | 1.000 | 7.000 | 4.000 | 4.500 | 1.000 | 7.500 | 1.000 | 1.000 | 1.000 | 1.000 |
| WebKit | intensity | 3.000 | 12.000 | 5.000 | 5.000 | 1.500 | 8.000 | 5.500 | 6.000 | 3.000 | 14.000 | 2.000 | 1.000 | 3.000 | 3.000 |

### Second run, reverse order

| Engine | Filter | Slop | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Scalar copy | C copy | Reset | Prior | Prior copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 0.267 | 3.767 | 0.267 | 0.270 | 0.288 | 0.284 | 0.269 | 2.455 | 0.266 | 3.763 | 0.287 | 0.116 | 0.265 | 0.264 |
| Node | lower | 0.547 | 3.887 | 2.839 | 2.826 | 0.577 | 0.529 | 2.842 | 2.899 | 0.543 | 3.881 | 0.586 | 0.235 | 0.545 | 0.546 |
| Node | middle | 2.018 | 7.918 | 6.072 | 6.896 | 2.040 | 4.675 | 6.058 | 6.346 | 2.014 | 7.915 | 2.039 | 0.348 | 2.009 | 2.011 |
| Node | ascending | 2.033 | 5.433 | 4.106 | 4.110 | 2.097 | 5.120 | 4.186 | 5.854 | 2.035 | 5.436 | 2.094 | 0.347 | 4.218 | 4.220 |
| Node | choose | 2.027 | 4.638 | 3.114 | 3.114 | 2.062 | 4.705 | 3.377 | 3.526 | 2.026 | 4.631 | 2.058 | 0.375 | 2.025 | 2.026 |
| Node | intensity | 2.805 | 11.689 | 4.679 | 4.683 | 2.783 | 6.180 | 4.684 | 5.188 | 2.800 | 11.694 | 2.784 | 0.349 | 2.799 | 2.801 |
| Chromium | clip | 0.200 | 3.800 | 0.250 | 0.200 | 0.250 | 0.300 | 0.250 | 2.500 | 0.300 | 3.800 | 0.250 | 0.100 | 0.300 | 0.300 |
| Chromium | lower | 0.550 | 3.800 | 2.900 | 2.800 | 0.600 | 0.500 | 2.800 | 2.900 | 0.500 | 3.800 | 0.600 | 0.200 | 0.600 | 0.500 |
| Chromium | middle | 2.000 | 7.900 | 6.050 | 6.900 | 2.050 | 4.600 | 6.100 | 6.300 | 2.000 | 7.900 | 2.100 | 0.350 | 2.000 | 2.000 |
| Chromium | ascending | 2.000 | 5.500 | 4.100 | 4.100 | 2.100 | 4.900 | 4.200 | 5.850 | 2.050 | 5.400 | 2.100 | 0.400 | 4.100 | 4.050 |
| Chromium | choose | 2.000 | 4.600 | 3.100 | 3.100 | 2.000 | 4.500 | 3.400 | 3.500 | 2.000 | 4.600 | 2.000 | 0.400 | 2.000 | 2.000 |
| Chromium | intensity | 2.900 | 11.700 | 4.900 | 4.900 | 2.800 | 6.400 | 4.800 | 5.400 | 2.850 | 11.700 | 2.800 | 0.400 | 2.800 | 2.850 |
| Firefox | clip | 0.000 | 5.500 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 3.000 | 0.000 | 5.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| Firefox | lower | 1.000 | 6.000 | 3.500 | 3.000 | 1.000 | 0.000 | 3.000 | 3.000 | 0.000 | 6.000 | 0.000 | 0.000 | 1.000 | 1.000 |
| Firefox | middle | 1.000 | 10.000 | 6.000 | 7.000 | 1.000 | 5.000 | 7.000 | 7.000 | 1.000 | 10.000 | 1.000 | 0.500 | 1.000 | 1.000 |
| Firefox | ascending | 1.000 | 10.000 | 5.000 | 5.000 | 1.000 | 5.000 | 5.000 | 6.000 | 1.000 | 10.000 | 1.000 | 0.000 | 4.000 | 4.000 |
| Firefox | choose | 1.000 | 7.000 | 3.500 | 3.000 | 1.000 | 5.000 | 5.000 | 4.000 | 1.000 | 7.000 | 1.000 | 0.500 | 1.000 | 1.000 |
| Firefox | intensity | 2.500 | 16.500 | 6.500 | 6.000 | 2.000 | 6.000 | 6.000 | 6.000 | 2.000 | 16.000 | 2.000 | 0.000 | 2.000 | 2.000 |
| WebKit | clip | 1.000 | 5.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 3.000 | 0.000 | 4.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| WebKit | lower | 0.000 | 6.000 | 4.000 | 4.000 | 1.000 | 1.000 | 3.000 | 4.000 | 1.000 | 5.000 | 1.000 | 1.000 | 0.500 | 0.000 |
| WebKit | middle | 1.000 | 10.000 | 8.000 | 10.000 | 1.000 | 7.000 | 7.000 | 7.000 | 1.000 | 8.000 | 1.000 | 0.500 | 1.000 | 1.000 |
| WebKit | ascending | 1.000 | 9.000 | 6.000 | 6.000 | 1.000 | 7.000 | 5.000 | 6.000 | 1.000 | 7.000 | 1.000 | 0.000 | 4.000 | 4.000 |
| WebKit | choose | 1.000 | 8.000 | 5.000 | 5.000 | 1.000 | 7.000 | 4.000 | 4.000 | 1.000 | 6.000 | 1.000 | 0.000 | 1.000 | 1.000 |
| WebKit | intensity | 3.000 | 14.000 | 7.000 | 7.000 | 2.000 | 8.000 | 5.000 | 6.000 | 3.000 | 12.000 | 1.500 | 0.000 | 3.000 | 3.000 |

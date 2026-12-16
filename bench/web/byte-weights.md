# Sixteen weighted RGB pixels per Wasm group

Metal Lang’s `intensity:u8` used 62.7% to 64.5% less time on Node and Chromium than [098ef52](byte-shuffles.md). It led the original six peers on those engines. Against an expanded field with the same arithmetic available to C, Firefox tied at the recorded resolution and the other engines were uncertain.

Every observed median improved over the prior Metal Lang build, but the controls limit what we can conclude. Two WebKit schedules showed gaps of 15 and 16 ms between identical scalar modules, larger than the corresponding 13 ms improvement. A Firefox control gap reached 3.5 ms against a 2 ms improvement. All six runs recorded CPU pressure and increasing throttle counters. This is one RGB filter on one x86-64 host.

## What the compiler checks

[The SDK example](../../docs/web/filters.kn) computes `(77*r + 150*g + 29*b + 128) / 256` on interleaved byte triples. Its largest numerator is 65,408. The [compiler](../../src/wasm_simd.s) now checks that all three weights and the optional bias are nonnegative and that `255 * (a + b + c) + bias <= 65535`. It also needs a right shift of at most eight places and a proof that the shifted result fits a byte. Other eligible weighted expressions can still use the four-row path. Metal Lang checks the full input region first and uses scalar calls for up to 15 remaining rows.

Four 16-byte loads start at offsets 0, 12, 24 and 32. The first three contribute their first twelve bytes. The final load contributes its last twelve. It ends at byte 47, even for a group ending at the memory limit. Metal Lang reads all four before storing the sixteen answers. Each pair of swizzle masks zero-extends four pairs of channels and four copies of the remaining channel. The two dot products per load use weights `(a,b)` and `(c,0)`. After adding the products, Metal Lang packs eight sums into halfwords, adds the bias once per eight pixels, shifts and packs to bytes.

[Lean](../../proofs/WasmChunks.lean) checks the load and mask positions in `byteDotLoad` and the narrowing and addition bounds in `byteDotBias`. These arithmetic proofs assume the stated input ranges. The [executable checks](../../tests/wasm.mjs) cover the 65,535 boundary, the trap above it, different weights and shifts, full buffers and tails.

## What changed in the generated code

The original [C SIMD source](bytes/filters.c) loads three disjoint vectors, separates RGB with six shuffles, widens the halves and multiplies by each coefficient. Its Clang Wasm assembly ends the weighted loop with a shuffle of the odd bytes. The old Metal Lang loop instead built four results with two lane loads and a four-byte store. Its optimized Node listing contains 16 `vpinsrq` instructions. The new listing has four. The main loop uses `vpshufb`, `vpmaddwd`, `vpackusdw`, `vpaddw`, `vpsrlw` and `vpackuswb`. The explicit C build uses `vpmullw` for the channel products. These are static counts and operations in the [recorded x86-64 listings](history/byte-weights/compiled-code.json). Loop unrolling differs across modules. We did not measure instruction counts at runtime or inspect the three browsers’ native code.

The SDK byte SIMD module grew from 2,526 to 2,653 bytes. Node’s optimized `intensity` grew from 1,244 to 1,292 instruction bytes. Only this map changed in the six-filter Metal Lang listing.

## Searches and controls

The [first search](weight_probes.py) tried eleven Wasm edits. Masks keeps the original group of four and moves two masks outside the loop. Masks all moves the output mask too. Align forms groups of four from three aligned offsets. Overlap uses overlapping loads and rotates the last vector. Stream loads the final twelve bytes with lane operations. The remaining variants separate columns using the [earlier byte layouts](byte-shuffles.md). They test widening, widening multiplication and separate products for even and odd rows.

The [second search](weight_bias.py) repeated Overlap, varied the final load masks (Shift), moved the bias after the first narrowing (Late) and tested taking the high bytes directly (Packed). Shift late combined the two changes and had the lowest geometric mean time ratio. We selected it after examining the timings. The search results are exploratory. A fresh [comparison](weight_build.py) uses the actual Metal Lang compiler and checks its output against the SDK.

Prior is the SIMD module from 098ef52. The six original peers are C, C++, explicit C SIMD, Rust, Zig and AssemblyScript. The expanded group adds four hand-edited versions of the explicit Clang Wasm module. C shifted matches Shift late. C shift adds the bias before packing. C late rotates the last vector. C widen separates the columns and uses halfword multiplication. These edits preserve Clang’s guard, loop control, output address, scalar tail and other five functions.

Each [pass](bytes/driver.js) resets the same 131,075 rows and compacts them in place. Timings include reset and exclude compilation, allocation, transfers and display. After warmups and each timed sample, the harness checks every output byte, the untouched suffix and a 16-byte guard against JavaScript. Peers receive valid lengths. Metal Lang retains its extent checks. The first search used 128 passes per sample and later comparisons used 256.

Each entry occupied every timing position once per schedule. Two independent runs each included forward and reverse orders. In the compiler comparison, independent instances of Metal Lang, scalar Metal Lang, C SIMD, Prior, C shifted and C late act as controls. We compare Metal Lang with the fastest peer in each schedule. A lead or loss must exceed the largest absolute difference between identical controls in that schedule and hold in all four. Four equal medians are a tie at the recorded resolution. All other outcomes are uncertain. Ranges show observed changes across schedules.

## Reproduce

Use the revision that introduced this study and the [recorded compiler versions](history/byte-weights/compiled-builds.json). See the [browser prerequisites](README.md) and install the Rust wasm32-unknown-unknown target. We timed a compiler built on 35c8cbb, then integrated the native changes through 80e2257. The integrated compiler produced byte-identical comparison modules and optimized Node listings. To reproduce the measured compiler, extract `Makefile`, `src` and `native` from 35c8cbb, copy this revision’s `src/wasm_simd.s` into that tree and build with `make -j1 metallang`. Compiler hashes use `objcopy --strip-debug` with GNU Binutils 2.47.

| Artifact | SHA-256 |
| --- | --- |
| Prior compiler (098ef52) | `5626b4874fa58849471c1be4679196e2ebdab5fc36cfc6c141e4e641cce5f081` |
| Measured compiler | `c255d964eb50a7e093e70adce010bb7fd1a4acb8e260d275d94e615449308c59` |
| Integrated compiler | `7121a76235693a9f3d77e40f64612ad21dbb7e28ef43ee0c201c1718aa85c9de` |
| Metal Lang help text | `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a` |
| Metal Lang Web SDK | `e66871024f94e4437d599df4339d2a32476610be3e22ad4c2b07a4a76f97c24b` |

The [domain check](bytes/check-weights.mjs) runs all 16,777,216 byte triples through the exploratory modules, Metal Lang builds, explicit C SIMD and its four rewrites. It also checks small batches, tails and the untouched input suffix.

```sh
python3 bench/web/weight_report.py
python3 bench/web/test_weight_runs.py
root=build/web-bench/byte-weights
mkdir -p "$root/src-098ef52"
git archive 098ef52 Makefile src native | tar -x -C "$root/src-098ef52"
make -j1 -C "$root/src-098ef52" slop
cp "$root/src-098ef52/slop" "$root/098ef52"
make -j1 slop
python3 bench/web/weight_probes.py
python3 bench/web/weight_bias.py
python3 bench/web/weight_build.py
python3 bench/web/weight_report.py --rebuilt
node bench/web/bytes/check-weights.mjs
```

The three builders retain Wasm, WAT, Clang assembly and Node disassembly in `$root/probes`, `$root/bias` and `$root/compiled`. Each [archived listing](history/byte-weights/compiled-code.json) is keyed by its digest in the corresponding builds file. Use a fresh build directory for the following timing commands. Choose a permitted CPU and leave another available for observation. Keep raw host observations local. The archive collects only the comparisons, run conditions, digests and listings.

```sh
cpu=26
for tag in probe again; do python3 bench/web/weight_probes.py --cpu "$cpu" --trial "$tag"; done
for tag in split more; do python3 bench/web/weight_bias.py --cpu "$cpu" --trial "$tag"; done
for tag in first second; do python3 bench/web/weight_build.py --cpu "$cpu" --trial "$tag"; done
python3 bench/web/weight_report.py --archive --input "$root/replay" --rebuilt
```

<!-- weight results -->

## Results for intensity

| Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| 098ef52 | 2 | 0 | 2 | 0 |
| Original peers | 2 | 0 | 2 | 0 |
| Expanded peers | 0 | 1 | 3 | 0 |

| Engine | Filter | 098ef52 | Original | Expanded | Time change vs 098ef52 | Fastest at least once |
| --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | lead | lead | uncertain | -64.2% to -63.7% | C shifted |
| Chromium | intensity | lead | lead | uncertain | -64.5% to -62.7% | C shifted |
| Firefox | intensity | uncertain | uncertain | tie | -14.3% to -13.3% | C SIMD, C shifted, C shift |
| WebKit | intensity | uncertain | uncertain | uncertain | -59.1% to -52.4% | C shifted, C shift, C late |

## Exploratory layouts

Geometric mean of the time ratio to 098ef52 within each schedule. A value below one means less time. The combined column gives equal weight to each of the 16 engine, filter and schedule combinations.

### First search

| Layout | Combined | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- | --- |
| Masks | 0.7695 | 0.5434 | 0.5529 | 1.1653 | 1.0017 |
| Masks all | 0.7375 | 0.5027 | 0.5144 | 1.1653 | 0.9819 |
| Align | 0.5795 | 0.4496 | 0.4638 | 1.0000 | 0.5410 |
| Overlap | 0.5278 | 0.4035 | 0.4213 | 0.9506 | 0.4804 |
| Stream | 0.5482 | 0.4290 | 0.4435 | 0.9672 | 0.4909 |
| Widen | 0.6090 | 0.4796 | 0.4922 | 0.9354 | 0.6230 |
| Multiply | 0.6449 | 0.4984 | 0.5161 | 1.0987 | 0.6123 |
| Even odd | 0.6078 | 0.4763 | 0.4923 | 0.9194 | 0.6331 |
| Or widen | 0.6264 | 0.5063 | 0.5217 | 0.9354 | 0.6230 |
| Or multiply | 0.6551 | 0.5490 | 0.5575 | 1.0508 | 0.5728 |
| Gather widen | 0.6199 | 0.4793 | 0.4867 | 1.1488 | 0.5511 |

### Second search

| Layout | Combined | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- | --- |
| Overlap | 0.5341 | 0.4074 | 0.4181 | 0.9823 | 0.4863 |
| Late | 0.5060 | 0.3838 | 0.3982 | 0.9466 | 0.4530 |
| Shift | 0.5008 | 0.3819 | 0.3972 | 0.9380 | 0.4421 |
| Shift late | 0.4688 | 0.3672 | 0.3773 | 0.8761 | 0.3979 |
| Packed | 0.5293 | 0.4062 | 0.4181 | 0.9731 | 0.4748 |
| Pack late | 0.4993 | 0.3854 | 0.3961 | 0.9205 | 0.4421 |
| Align late | 0.5502 | 0.4198 | 0.4307 | 0.9552 | 0.5305 |

## Module and instruction sizes

The Wasm column gives whole module bytes. The other columns measure optimized instruction bytes per map in Node, including tails and checks. The Slop library includes scalar entry points.

| Build | Wasm | intensity |
| --- | --- | --- |
| Slop | 2653 | 1292 |
| Scalar | 1286 | 432 |
| C | 1046 | 368 |
| C++ | 1054 | 368 |
| C SIMD | 2384 | 2592 |
| Rust | 4091 | 1192 |
| Zig | 1082 | 368 |
| AssemblyScript | 528 | 392 |
| Prior | 2526 | 1244 |
| C shifted | 2316 | 1464 |
| C shift | 2326 | 1336 |
| C late | 2298 | 1176 |
| C widen | 2379 | 1320 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each file includes monitoring gaps. No external acceptance test ran.

| Run | Entries | Passes | CPU | Observations | Flags |
| --- | --- | --- | --- | --- | --- |
| [probe](history/byte-weights/probe.json) | 16 | 128 | 26 | 32 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [again](history/byte-weights/again.json) | 16 | 128 | 26 | 31 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [split](history/byte-weights/split.json) | 12 | 256 | 26 | 29 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [more](history/byte-weights/more.json) | 12 | 256 | 26 | 29 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [first](history/byte-weights/first.json) | 20 | 256 | 26 | 107 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/byte-weights/second.json) | 20 | 256 | 26 | 114 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds in the compiler comparison

Each cell covers 20 samples of 256 passes. A pass includes a reset. Reset alone measures copying the input. All entries ran in the same rounds.

### First run, forward order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.052 | 22.200 | 93.409 | 37.256 | 37.230 | 22.075 | 49.344 | 37.209 | 41.785 |
| Chromium | intensity | 8.400 | 22.500 | 93.750 | 37.550 | 37.500 | 21.050 | 49.800 | 37.500 | 41.700 |
| Firefox | intensity | 12.000 | 14.000 | 120.000 | 40.000 | 40.000 | 13.000 | 42.000 | 40.000 | 42.000 |
| WebKit | intensity | 9.000 | 22.000 | 91.000 | 40.000 | 40.000 | 12.000 | 60.000 | 40.000 | 47.000 |

| Engine | Filter | Slop | C shifted | C shift | C late | C widen | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.052 | 8.086 | 8.494 | 8.521 | 10.659 | 2.571 |
| Chromium | intensity | 8.400 | 8.300 | 8.700 | 8.800 | 10.900 | 2.800 |
| Firefox | intensity | 12.000 | 12.000 | 12.000 | 13.000 | 13.000 | 3.000 |
| WebKit | intensity | 9.000 | 10.000 | 10.000 | 10.000 | 13.000 | 3.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Shifted copy | Late copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.047 | 93.321 | 22.025 | 22.195 | 8.088 | 8.567 |
| Chromium | intensity | 8.400 | 93.700 | 21.000 | 22.500 | 8.300 | 8.800 |
| Firefox | intensity | 12.000 | 119.000 | 12.000 | 13.500 | 12.000 | 12.000 |
| WebKit | intensity | 9.500 | 106.000 | 12.000 | 22.000 | 10.000 | 10.000 |

### First run, reverse order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.055 | 22.166 | 93.194 | 37.200 | 37.217 | 22.021 | 49.234 | 37.187 | 40.833 |
| Chromium | intensity | 8.300 | 22.500 | 93.550 | 37.500 | 37.450 | 21.000 | 49.700 | 37.500 | 41.800 |
| Firefox | intensity | 12.000 | 14.000 | 119.000 | 40.000 | 40.000 | 12.500 | 42.000 | 41.000 | 42.000 |
| WebKit | intensity | 10.000 | 21.000 | 105.000 | 52.000 | 52.000 | 12.000 | 60.000 | 52.000 | 57.000 |

| Engine | Filter | Slop | C shifted | C shift | C late | C widen | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.055 | 8.081 | 8.497 | 8.518 | 10.665 | 2.573 |
| Chromium | intensity | 8.300 | 8.300 | 8.750 | 8.800 | 11.000 | 2.850 |
| Firefox | intensity | 12.000 | 12.000 | 13.000 | 13.000 | 13.000 | 3.000 |
| WebKit | intensity | 10.000 | 9.000 | 9.000 | 10.000 | 13.000 | 3.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Shifted copy | Late copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.053 | 93.180 | 22.023 | 22.172 | 8.085 | 8.523 |
| Chromium | intensity | 8.300 | 93.550 | 21.000 | 22.500 | 8.400 | 8.800 |
| Firefox | intensity | 12.000 | 119.000 | 13.000 | 13.500 | 12.000 | 12.000 |
| WebKit | intensity | 9.500 | 105.000 | 12.000 | 21.000 | 9.000 | 10.000 |

### Second run, forward order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.047 | 22.172 | 93.283 | 37.230 | 37.231 | 22.022 | 49.328 | 37.275 | 41.842 |
| Chromium | intensity | 8.400 | 22.500 | 93.600 | 37.550 | 37.500 | 21.100 | 49.700 | 37.500 | 41.700 |
| Firefox | intensity | 12.000 | 14.000 | 120.000 | 41.000 | 41.000 | 13.000 | 42.500 | 41.000 | 42.500 |
| WebKit | intensity | 9.000 | 22.000 | 98.500 | 41.500 | 42.000 | 13.000 | 62.000 | 41.000 | 49.000 |

| Engine | Filter | Slop | C shifted | C shift | C late | C widen | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.047 | 8.084 | 8.484 | 8.517 | 10.674 | 2.568 |
| Chromium | intensity | 8.400 | 8.300 | 8.750 | 8.800 | 10.900 | 2.800 |
| Firefox | intensity | 12.000 | 12.000 | 13.000 | 12.500 | 13.000 | 3.000 |
| WebKit | intensity | 9.000 | 10.000 | 10.500 | 11.000 | 13.500 | 3.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Shifted copy | Late copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.033 | 93.306 | 22.032 | 22.213 | 8.069 | 8.519 |
| Chromium | intensity | 8.300 | 93.500 | 21.000 | 22.400 | 8.300 | 8.800 |
| Firefox | intensity | 12.000 | 119.000 | 13.000 | 14.000 | 12.000 | 13.000 |
| WebKit | intensity | 10.000 | 114.500 | 13.000 | 22.000 | 10.000 | 11.000 |

### Second run, reverse order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.658 | 24.205 | 101.082 | 40.060 | 39.407 | 23.689 | 55.548 | 40.874 | 45.016 |
| Chromium | intensity | 9.350 | 26.350 | 105.500 | 42.150 | 42.750 | 24.350 | 59.450 | 43.950 | 47.950 |
| Firefox | intensity | 13.000 | 15.000 | 121.500 | 41.000 | 41.000 | 13.000 | 45.000 | 43.500 | 45.500 |
| WebKit | intensity | 10.000 | 23.500 | 113.000 | 58.000 | 57.000 | 13.000 | 65.500 | 57.000 | 61.500 |

| Engine | Filter | Slop | C shifted | C shift | C late | C widen | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 8.658 | 9.064 | 9.887 | 9.390 | 11.835 | 2.786 |
| Chromium | intensity | 9.350 | 9.300 | 9.900 | 10.200 | 12.350 | 3.350 |
| Firefox | intensity | 13.000 | 13.000 | 13.000 | 13.500 | 13.500 | 3.000 |
| WebKit | intensity | 10.000 | 9.500 | 10.000 | 11.000 | 14.000 | 3.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Shifted copy | Late copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | intensity | 9.149 | 101.205 | 23.671 | 24.658 | 8.846 | 9.287 |
| Chromium | intensity | 9.550 | 106.800 | 24.000 | 25.500 | 9.450 | 9.800 |
| Firefox | intensity | 13.000 | 125.000 | 13.000 | 14.500 | 12.500 | 13.000 |
| WebKit | intensity | 10.000 | 110.500 | 13.000 | 23.000 | 9.500 | 11.000 |

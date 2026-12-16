# Three byte columns with one shared shuffle order

Metal Lang now separates 16 interleaved rows with a single repeated byte order and joins the resulting runs. On Node and Chromium, `middle`, `ascending` and `choose` took 58% to 64% less time than [0ff9a8c](byte-predicates.md) across four schedules. The [SDK](../../docs/web.md#filter-packed-bytes) interface is unchanged. Its byte SIMD module grew from 2,406 to 2,526 bytes.

Metal Lang led the original peer group on all six Node and Chromium pairs. When we applied the same layouts to the C SIMD Wasm, only Node on `choose` kept a clear lead. The other 11 expanded comparisons were uncertain.

Firefox and WebKit did not show a consistent advantage over the previous release. In one WebKit schedule `choose` took 12.5% longer, while another measured 20% less time. The timers on both engines rounded many samples to whole milliseconds. Every run flagged CPU pressure and throttling. Some also flagged I/O pressure.

## Separating three columns

A sixteen-row group contains 48 bytes. Metal Lang reads three complete vectors before writing any results. The [previous loop](byte-predicates.md) built each column with two shuffles. The [C SIMD source](bytes/filters.c) uses the same six shuffles. In the optimized Node listings for `ascending`, each function contains 48 `vpshufb` instructions and 48 `vpinsrq` instructions. Many of those insertions build constants within the loop.

The new loop keeps two masks in locals. The first marks the last five bytes of each vector. The second reads byte `(3*i) % 16` at position `i`. All three loads use that same order. Because each 16-byte load starts one field later than the preceding load, the resulting runs already contain consecutive rows of one column.

| Vector | First six bytes | Next five bytes | Last five bytes |
| --- | --- | --- | --- |
| X | A0 through A5 | C0 through C4 | B0 through B4 |
| Y | B5 through B10 | A6 through A10 | C5 through C9 |
| Z | C10 through C15 | B11 through B15 | A11 through A15 |

To recover A, take the first six bytes of X, the middle five of Y and the last five of Z. B starts with the end of X, then takes the beginning of Y and the middle of Z. C uses the remaining three runs in order. Splitting at six lets the engine blend whole 16-bit words. Two contiguous shuffles join runs across vectors.

The [compiler](../../src/wasm_simd.s) emits this layout only for three-field maps that already qualify for 16 byte lanes. The capacity check, scalar tails and result guards stay in place. [Lean](../../proofs/WasmChunks.lean) checks that each selected byte maps to input `3*row+field` and stays within the group. The [execution test](../../tests/wasm.mjs) inserts individual bits in 35 rows and checks all outputs, the remaining input and a long expression with multi-byte local indices.

The new Node listing for `ascending` has 12 `vpshufb`, two `vpinsrq`, eight `vpblendw` and eight `vpalignr` instructions. These are static counts from the complete optimized function. They depend on loop unrolling. We collected x86-64 Node listings only. They do not establish which instructions ran in the browsers.

## Experiments and controls

The [first search](shuffle_probes.py) compared seven layouts with the released Metal Lang library and explicit C SIMD. Blend selects bytes by position modulo three. Or masks the three vectors and combines their disjoint parts. Gather selects each contribution with a swizzle that zeroes other positions. Pre means the masks move outside the loop. The swizzle variants also keep the final order in a local. Gather pre helped Node but lost ground in Firefox.

The [second search](shuffle_segments.py) kept two candidates, added Or swizzle and tested four ways to join contiguous segments. Segments lanes uses two-source byte shuffles for the last five bytes. Segments pre keeps the final-run mask outside the loop. Segments swizzle also keeps the common input order outside the loop. We chose the lowest geometric mean time ratio in this second search after examining the runs. Its margin over Or swizzle was small. The selection is exploratory and the difference may reflect timing variation. The exploratory variants came from disassembled Wasm and ran through raw exports. The compiler comparison below uses packaged Metal Lang binaries and fresh samples.

The [compiler comparison](shuffle_build.py) runs the same six-function libraries on the three affected filters. Prior is the SIMD module from 0ff9a8c. The original peers are C, C++, explicit C SIMD, Rust, Zig and AssemblyScript from the [byte study](byte-maps.md). The expanded set adds four hand-edited versions of Clang’s explicit SIMD module. C segments and C residues use the two leading layouts. C gather and C blend use preloaded masks. These are Wasm edits after compilation. The script preserves the original load addresses, filter operations, store, loop control and scalar tail. It leaves all other functions unchanged.

Each [trial](bytes/driver.js) resets the same 131,075 input rows before every pass and compacts the result in place. After warmups and every sample it checks the output, untouched input suffix and 16 guard bytes against a JavaScript model. Timings include the reset and exclude compilation, allocation, worker transfers and display. Peer calls receive valid lengths. Metal Lang retains its extent checks. The first search used 64 passes per sample. Later runs used 128 to reduce the effect of coarse timers.

Every entry occupied every timing position once per schedule. The second order reversed creation, engines, filters and timing order. We ran both orders twice. Each control is an independent instance of a byte-identical module. The final controls cover Metal Lang, scalar Metal Lang, C SIMD, Prior, C segments and C residues. A lead or loss must exceed the largest absolute gap between control medians in each schedule and have the same direction in all four. Each peer column uses its fastest entry in that schedule. Four equal medians are a tie at the recorded resolution. Other outcomes are uncertain. The reported ranges are observed changes across schedules.

## Reproduce

Use [098ef52](https://github.com/ParkerrDev/metal-lang/tree/098ef52150c5edb3ebaea90f3a92ce05223faeff) for the [archived SDK evidence](history/098ef52/footprint.json) and the [recorded compiler versions](history/byte-shuffles/compiled-builds.json). See the [browser prerequisites](README.md) and install the Rust wasm32-unknown-unknown target. The exact compiler and SDK identifiers below use SHA-256 with GNU Binutils 2.47.

| Artifact | SHA-256 |
| --- | --- |
| Compiler for 0ff9a8c without debug information | `e8f74dba5d350fbfba5a175403eb3aa49c93127a99c622a01d76d07197409ed2` |
| Measured compiler without debug information | `5626b4874fa58849471c1be4679196e2ebdab5fc36cfc6c141e4e641cce5f081` |
| Metal Lang help text | `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a` |
| Metal Lang Web SDK | `45112dec78d7a10beed72919ca4ea57eb402725981fb7397e73f2f2fc18ccfc4` |

```sh
python3 bench/web/shuffle_report.py
python3 bench/web/test_shuffle_runs.py
root=build/web-bench/byte-shuffles
mkdir -p "$root/src-0ff9a8c"
git archive 0ff9a8c Makefile src native | tar -x -C "$root/src-0ff9a8c"
make -j1 -C "$root/src-0ff9a8c" slop
cp "$root/src-0ff9a8c/slop" "$root/0ff9a8c"
make -j1 slop
python3 bench/web/shuffle_probes.py
python3 bench/web/shuffle_segments.py
python3 bench/web/shuffle_build.py
python3 bench/web/shuffle_report.py --rebuilt
```

The three builders retain Wasm, WAT, Clang assembly and Node disassembly in `$root/probes`, `$root/segments` and `$root/compiled`. Each [archived listing](history/byte-shuffles/compiled-code.json) is keyed by its digest in the corresponding builds file. Use a fresh build directory for the following timing commands. Choose a permitted CPU and leave another available for observation. Keep raw host observations local. The archive collects only the comparisons, run conditions, digests and listings.

```sh
cpu=26
for tag in probe again; do python3 bench/web/shuffle_probes.py --cpu "$cpu" --trial "$tag"; done
for tag in split more; do python3 bench/web/shuffle_segments.py --cpu "$cpu" --trial "$tag"; done
for tag in first second; do python3 bench/web/shuffle_build.py --cpu "$cpu" --trial "$tag"; done
python3 bench/web/shuffle_report.py --archive --input "$root/replay" --rebuilt
```

<!-- shuffle results -->

## Results for the three changed maps

| Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| 0ff9a8c | 6 | 0 | 6 | 0 |
| Original peers | 6 | 0 | 6 | 0 |
| Expanded peers | 1 | 0 | 11 | 0 |

| Engine | Filter | 0ff9a8c | Original | Expanded | Time change vs 0ff9a8c | Fastest at least once |
| --- | --- | --- | --- | --- | --- | --- |
| Node | middle | lead | lead | uncertain | -63.1% to -62.9% | C segments |
| Node | ascending | lead | lead | uncertain | -58.4% to -57.7% | C segments |
| Node | choose | lead | lead | lead | -64.3% to -63.8% | C segments |
| Chromium | middle | lead | lead | uncertain | -62.0% to -61.5% | C segments |
| Chromium | ascending | lead | lead | uncertain | -58.5% to -57.6% | C segments |
| Chromium | choose | lead | lead | uncertain | -63.0% to -61.8% | C segments |
| Firefox | middle | uncertain | uncertain | uncertain | -20.0% to +0.0% | C residues |
| Firefox | ascending | uncertain | uncertain | uncertain | -20.0% to +0.0% | C segments, C residues |
| Firefox | choose | uncertain | uncertain | uncertain | -20.0% to +0.0% | C segments, C residues |
| WebKit | middle | uncertain | uncertain | uncertain | -20.0% to +0.0% | C segments, C residues, C gather, C blend |
| WebKit | ascending | uncertain | uncertain | uncertain | -20.0% to +0.0% | C segments, C residues, C gather, C blend |
| WebKit | choose | uncertain | uncertain | uncertain | -20.0% to +12.5% | C segments, C residues, C gather, C blend |

## Exploratory layouts

Geometric mean of the time ratio to 0ff9a8c within each schedule. A value below one means less time. The combined column gives equal weight to each of the 48 engine, filter and schedule combinations.

### First search

| Layout | Combined | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- | --- |
| Blend | 0.9126 | 0.8150 | 0.5623 | 1.7388 | 0.8706 |
| Blend pre | 0.8401 | 0.5331 | 0.5887 | 1.7301 | 0.9174 |
| Blend swizzle | 0.7979 | 0.4879 | 0.4995 | 1.7790 | 0.9347 |
| Or | 0.7887 | 0.9905 | 0.5415 | 0.9483 | 0.7606 |
| Or pre | 0.6239 | 0.4957 | 0.5043 | 0.7971 | 0.7606 |
| Gather | 0.8127 | 0.8013 | 0.5364 | 1.3344 | 0.7606 |
| Gather pre | 0.6890 | 0.4617 | 0.4673 | 1.3733 | 0.7606 |

### Second search

| Layout | Combined | Node | Chromium | Firefox | WebKit |
| --- | --- | --- | --- | --- | --- |
| Or pre | 0.6345 | 0.4966 | 0.5035 | 0.8123 | 0.7981 |
| Gather pre | 0.7019 | 0.4615 | 0.4675 | 1.3939 | 0.8071 |
| Or swizzle | 0.5951 | 0.4390 | 0.4479 | 0.7905 | 0.8071 |
| Segments | 0.6724 | 0.5077 | 0.4861 | 0.9080 | 0.9122 |
| Segments pre | 0.6540 | 0.4712 | 0.4773 | 0.8918 | 0.9122 |
| Segments swizzle | 0.5895 | 0.3844 | 0.3923 | 0.8789 | 0.9112 |
| Segments lanes | 0.8027 | 0.6776 | 0.6824 | 0.9228 | 0.9730 |

## Module and instruction sizes

The Wasm column gives whole module bytes. The other columns measure optimized instruction bytes per map in Node, including tails and checks. The Slop library includes scalar entry points.

| Build | Wasm | middle | ascending | choose |
| --- | --- | --- | --- | --- |
| Slop | 2526 | 1264 | 1464 | 1256 |
| Scalar | 1286 | 616 | 676 | 612 |
| C | 1046 | 424 | 748 | 596 |
| C++ | 1054 | 456 | 748 | 596 |
| C SIMD | 2384 | 2648 | 3084 | 2816 |
| Rust | 4091 | 1684 | 1632 | 1560 |
| Zig | 1082 | 424 | 600 | 520 |
| AssemblyScript | 528 | 436 | 440 | 328 |
| Prior | 2406 | 2844 | 2980 | 2772 |
| C segments | 2564 | 1196 | 1632 | 1300 |
| C residues | 2660 | 1440 | 1876 | 1544 |
| C gather | 2804 | 1488 | 1988 | 1656 |
| C blend | 2528 | 1424 | 1860 | 1528 |

## Run conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each file includes monitoring gaps. No external acceptance test ran.

| Run | Entries | Passes | CPU | Observations | Flags |
| --- | --- | --- | --- | --- | --- |
| [probe](history/byte-shuffles/probe.json) | 12 | 64 | 26 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [again](history/byte-shuffles/again.json) | 12 | 64 | 26 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [split](history/byte-shuffles/split.json) | 12 | 128 | 26 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [more](history/byte-shuffles/more.json) | 12 | 128 | 26 | 34 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [first](history/byte-shuffles/first.json) | 20 | 128 | 26 | 131 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [second](history/byte-shuffles/second.json) | 20 | 128 | 26 | 130 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |

## Median milliseconds in the compiler comparison

Each cell covers 20 samples of 128 passes. A pass includes a reset. Reset alone measures copying the input. All entries ran in the same rounds.

### First run, forward order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.945 | 7.955 | 31.600 | 24.236 | 27.479 | 8.088 | 18.802 | 24.175 | 25.288 |
| Node | ascending | 3.432 | 8.196 | 21.799 | 16.505 | 16.531 | 8.417 | 20.741 | 16.876 | 23.786 |
| Node | choose | 2.915 | 8.155 | 18.905 | 12.599 | 12.524 | 8.267 | 19.044 | 13.546 | 14.246 |
| Chromium | middle | 3.400 | 8.950 | 34.850 | 26.700 | 30.400 | 9.000 | 20.550 | 26.750 | 27.950 |
| Chromium | ascending | 3.450 | 8.200 | 21.850 | 16.500 | 16.450 | 8.300 | 20.050 | 16.850 | 23.800 |
| Chromium | choose | 3.000 | 8.100 | 18.450 | 12.400 | 12.400 | 8.200 | 18.100 | 13.400 | 14.000 |
| Firefox | middle | 4.000 | 5.000 | 39.000 | 26.000 | 28.000 | 5.000 | 18.000 | 26.000 | 27.000 |
| Firefox | ascending | 4.500 | 4.500 | 39.000 | 17.000 | 17.000 | 5.000 | 19.000 | 20.000 | 23.500 |
| Firefox | choose | 4.000 | 5.000 | 27.500 | 13.000 | 13.000 | 5.000 | 18.000 | 18.000 | 15.000 |
| WebKit | middle | 4.000 | 5.000 | 30.000 | 25.000 | 29.000 | 4.500 | 25.000 | 25.000 | 27.000 |
| WebKit | ascending | 4.000 | 4.000 | 26.000 | 18.000 | 18.000 | 5.000 | 25.000 | 19.000 | 23.000 |
| WebKit | choose | 4.000 | 5.000 | 22.000 | 13.000 | 12.000 | 5.000 | 25.000 | 14.000 | 16.000 |

| Engine | Filter | Slop | C segments | C residues | C gather | C blend | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.945 | 2.967 | 3.430 | 3.658 | 3.779 | 1.297 |
| Node | ascending | 3.432 | 3.629 | 4.008 | 3.846 | 4.450 | 1.428 |
| Node | choose | 2.915 | 2.963 | 3.394 | 3.738 | 3.800 | 1.321 |
| Chromium | middle | 3.400 | 3.500 | 3.900 | 4.150 | 4.300 | 1.600 |
| Chromium | ascending | 3.450 | 3.450 | 3.950 | 3.800 | 4.500 | 1.500 |
| Chromium | choose | 3.000 | 3.100 | 3.400 | 3.800 | 3.800 | 1.500 |
| Firefox | middle | 4.000 | 5.000 | 4.000 | 7.000 | 9.000 | 1.000 |
| Firefox | ascending | 4.500 | 4.000 | 4.000 | 6.000 | 8.500 | 1.000 |
| Firefox | choose | 4.000 | 4.000 | 4.000 | 6.000 | 8.000 | 1.000 |
| WebKit | middle | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 1.000 |
| WebKit | ascending | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 1.000 |
| WebKit | choose | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 2.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Segments copy | Residues copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.951 | 31.559 | 8.027 | 7.970 | 2.978 | 3.428 |
| Node | ascending | 3.428 | 21.794 | 8.410 | 8.226 | 3.622 | 4.020 |
| Node | choose | 2.930 | 18.927 | 8.248 | 8.139 | 2.997 | 3.391 |
| Chromium | middle | 3.400 | 34.900 | 8.900 | 8.900 | 3.400 | 3.900 |
| Chromium | ascending | 3.450 | 22.000 | 8.450 | 8.200 | 3.400 | 3.900 |
| Chromium | choose | 3.000 | 18.500 | 8.200 | 8.000 | 3.100 | 3.400 |
| Firefox | middle | 4.000 | 39.000 | 5.000 | 4.500 | 5.000 | 4.000 |
| Firefox | ascending | 4.500 | 39.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| Firefox | choose | 4.000 | 27.000 | 5.000 | 5.000 | 4.000 | 4.000 |
| WebKit | middle | 4.000 | 37.000 | 5.000 | 4.000 | 4.500 | 4.000 |
| WebKit | ascending | 4.000 | 33.000 | 5.000 | 4.000 | 4.500 | 4.000 |
| WebKit | choose | 4.000 | 29.000 | 5.000 | 4.000 | 4.000 | 4.000 |

### First run, reverse order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.946 | 7.944 | 31.559 | 24.132 | 27.441 | 8.035 | 18.564 | 24.124 | 25.257 |
| Node | ascending | 3.486 | 8.233 | 22.019 | 16.638 | 16.566 | 22.050 | 20.521 | 16.919 | 23.741 |
| Node | choose | 2.850 | 7.907 | 18.354 | 12.282 | 12.281 | 8.092 | 18.879 | 13.344 | 13.934 |
| Chromium | middle | 3.100 | 8.050 | 31.700 | 24.250 | 27.600 | 8.200 | 18.700 | 24.300 | 25.400 |
| Chromium | ascending | 3.400 | 8.200 | 21.800 | 16.500 | 16.500 | 8.300 | 19.700 | 16.800 | 23.500 |
| Chromium | choose | 3.300 | 8.650 | 19.600 | 13.250 | 13.150 | 8.650 | 19.500 | 14.150 | 14.850 |
| Firefox | middle | 4.000 | 5.000 | 42.500 | 28.000 | 31.000 | 5.000 | 19.500 | 27.000 | 29.000 |
| Firefox | ascending | 5.000 | 5.000 | 42.500 | 19.000 | 19.000 | 5.000 | 20.000 | 21.500 | 25.000 |
| Firefox | choose | 5.000 | 5.000 | 30.500 | 14.000 | 14.000 | 5.000 | 19.000 | 19.500 | 16.000 |
| WebKit | middle | 5.000 | 5.000 | 40.000 | 34.000 | 39.000 | 5.000 | 25.500 | 34.500 | 36.500 |
| WebKit | ascending | 4.000 | 5.000 | 33.000 | 22.000 | 22.000 | 5.000 | 25.000 | 24.000 | 30.000 |
| WebKit | choose | 4.000 | 4.000 | 29.000 | 19.000 | 19.000 | 5.000 | 26.000 | 20.000 | 26.000 |

| Engine | Filter | Slop | C segments | C residues | C gather | C blend | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.946 | 2.962 | 3.411 | 3.644 | 3.778 | 1.292 |
| Node | ascending | 3.486 | 3.571 | 4.013 | 3.820 | 4.422 | 1.428 |
| Node | choose | 2.850 | 2.918 | 3.318 | 3.648 | 3.709 | 1.293 |
| Chromium | middle | 3.100 | 3.100 | 3.500 | 3.800 | 3.900 | 1.400 |
| Chromium | ascending | 3.400 | 3.450 | 3.900 | 3.800 | 4.300 | 1.500 |
| Chromium | choose | 3.300 | 3.200 | 3.650 | 4.000 | 4.100 | 1.500 |
| Firefox | middle | 4.000 | 5.000 | 4.000 | 7.000 | 9.000 | 1.500 |
| Firefox | ascending | 5.000 | 5.000 | 4.000 | 7.000 | 9.000 | 2.000 |
| Firefox | choose | 5.000 | 5.000 | 4.000 | 7.000 | 8.000 | 2.000 |
| WebKit | middle | 5.000 | 5.000 | 4.000 | 4.000 | 4.500 | 2.000 |
| WebKit | ascending | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 1.500 |
| WebKit | choose | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 1.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Segments copy | Residues copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.946 | 31.520 | 8.027 | 7.935 | 2.958 | 3.417 |
| Node | ascending | 3.478 | 21.985 | 21.871 | 8.230 | 3.594 | 4.086 |
| Node | choose | 2.843 | 18.360 | 8.098 | 7.903 | 2.917 | 3.314 |
| Chromium | middle | 3.100 | 31.700 | 8.200 | 8.000 | 3.100 | 3.500 |
| Chromium | ascending | 3.400 | 21.900 | 8.200 | 8.200 | 3.500 | 3.900 |
| Chromium | choose | 3.250 | 19.700 | 8.600 | 8.650 | 3.250 | 3.700 |
| Firefox | middle | 5.000 | 43.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| Firefox | ascending | 5.000 | 41.500 | 5.000 | 5.000 | 5.000 | 4.000 |
| Firefox | choose | 5.000 | 29.500 | 5.000 | 5.000 | 4.500 | 4.000 |
| WebKit | middle | 5.000 | 40.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| WebKit | ascending | 4.000 | 39.000 | 5.000 | 4.500 | 4.000 | 4.000 |
| WebKit | choose | 4.000 | 29.000 | 5.000 | 4.000 | 4.000 | 4.000 |

### Second run, forward order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.954 | 7.952 | 31.743 | 24.158 | 27.474 | 8.049 | 18.798 | 24.165 | 25.285 |
| Node | ascending | 3.406 | 8.169 | 21.780 | 16.501 | 16.455 | 8.408 | 20.361 | 16.742 | 23.444 |
| Node | choose | 2.863 | 7.912 | 18.368 | 12.271 | 12.270 | 8.089 | 18.815 | 13.324 | 13.938 |
| Chromium | middle | 3.100 | 8.100 | 31.800 | 24.400 | 27.600 | 8.200 | 18.700 | 24.300 | 25.400 |
| Chromium | ascending | 3.400 | 8.200 | 21.800 | 16.400 | 16.500 | 8.300 | 19.700 | 16.800 | 23.500 |
| Chromium | choose | 3.000 | 8.000 | 18.500 | 12.500 | 12.400 | 8.200 | 18.900 | 13.500 | 14.100 |
| Firefox | middle | 4.000 | 5.000 | 39.000 | 25.500 | 28.000 | 5.000 | 18.000 | 26.000 | 27.000 |
| Firefox | ascending | 4.000 | 5.000 | 39.000 | 17.000 | 17.000 | 5.000 | 19.000 | 20.000 | 23.500 |
| Firefox | choose | 4.000 | 4.000 | 27.000 | 13.000 | 14.000 | 5.000 | 18.000 | 18.000 | 15.000 |
| WebKit | middle | 4.000 | 5.000 | 30.000 | 25.000 | 30.000 | 5.000 | 25.000 | 25.000 | 27.000 |
| WebKit | ascending | 4.000 | 5.000 | 26.000 | 18.000 | 18.000 | 5.000 | 25.000 | 19.000 | 23.000 |
| WebKit | choose | 4.500 | 4.000 | 22.000 | 13.000 | 13.000 | 5.000 | 25.000 | 14.000 | 16.000 |

| Engine | Filter | Slop | C segments | C residues | C gather | C blend | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.954 | 2.961 | 3.423 | 3.643 | 3.778 | 1.295 |
| Node | ascending | 3.406 | 3.551 | 3.987 | 3.790 | 4.392 | 1.417 |
| Node | choose | 2.863 | 2.926 | 3.324 | 3.645 | 3.709 | 1.303 |
| Chromium | middle | 3.100 | 3.100 | 3.600 | 3.800 | 3.900 | 1.400 |
| Chromium | ascending | 3.400 | 3.400 | 3.900 | 3.800 | 4.300 | 1.400 |
| Chromium | choose | 3.000 | 3.100 | 3.450 | 3.800 | 3.800 | 1.500 |
| Firefox | middle | 4.000 | 4.500 | 3.500 | 6.000 | 8.000 | 1.000 |
| Firefox | ascending | 4.000 | 4.500 | 4.000 | 6.000 | 8.000 | 2.000 |
| Firefox | choose | 4.000 | 4.000 | 4.000 | 6.000 | 7.000 | 1.000 |
| WebKit | middle | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 2.000 |
| WebKit | ascending | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 1.000 |
| WebKit | choose | 4.500 | 5.000 | 4.000 | 4.000 | 5.000 | 2.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Segments copy | Residues copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 2.954 | 31.610 | 8.045 | 7.949 | 2.968 | 3.415 |
| Node | ascending | 3.402 | 21.797 | 8.387 | 8.162 | 3.552 | 3.991 |
| Node | choose | 2.858 | 18.376 | 8.090 | 7.911 | 2.924 | 3.327 |
| Chromium | middle | 3.200 | 31.750 | 8.200 | 8.100 | 3.100 | 3.550 |
| Chromium | ascending | 3.400 | 21.800 | 8.200 | 8.100 | 3.400 | 3.900 |
| Chromium | choose | 3.000 | 18.500 | 8.200 | 8.100 | 3.000 | 3.400 |
| Firefox | middle | 4.000 | 39.000 | 5.000 | 5.000 | 4.000 | 4.000 |
| Firefox | ascending | 5.000 | 39.000 | 5.000 | 4.000 | 4.000 | 4.000 |
| Firefox | choose | 4.000 | 27.000 | 4.500 | 5.000 | 4.000 | 4.000 |
| WebKit | middle | 4.500 | 37.500 | 4.000 | 4.000 | 5.000 | 4.000 |
| WebKit | ascending | 4.000 | 33.000 | 5.000 | 4.500 | 5.000 | 4.500 |
| WebKit | choose | 4.000 | 29.000 | 5.000 | 5.000 | 4.000 | 4.000 |

### Second run, reverse order

| Engine | Filter | Slop | Prior | Scalar | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 3.394 | 9.208 | 35.785 | 27.376 | 30.232 | 9.510 | 20.961 | 26.720 | 28.255 |
| Node | ascending | 3.401 | 8.167 | 21.778 | 16.472 | 16.465 | 21.701 | 20.470 | 16.730 | 23.446 |
| Node | choose | 2.851 | 7.899 | 18.338 | 12.267 | 12.256 | 8.078 | 18.765 | 13.304 | 13.928 |
| Chromium | middle | 3.100 | 8.100 | 31.750 | 24.200 | 27.550 | 8.200 | 18.700 | 24.200 | 25.400 |
| Chromium | ascending | 3.500 | 8.250 | 22.150 | 16.850 | 16.900 | 8.400 | 19.850 | 17.050 | 23.750 |
| Chromium | choose | 3.100 | 8.300 | 19.200 | 12.800 | 12.950 | 8.500 | 18.900 | 13.900 | 14.600 |
| Firefox | middle | 5.000 | 5.000 | 40.000 | 26.000 | 29.000 | 5.000 | 18.500 | 26.000 | 28.000 |
| Firefox | ascending | 5.000 | 5.000 | 45.000 | 20.000 | 19.500 | 5.000 | 21.000 | 23.000 | 26.500 |
| Firefox | choose | 5.000 | 5.000 | 31.000 | 15.000 | 15.000 | 5.000 | 20.000 | 20.000 | 16.500 |
| WebKit | middle | 5.000 | 5.000 | 38.500 | 32.000 | 37.500 | 5.000 | 25.500 | 32.500 | 34.000 |
| WebKit | ascending | 4.500 | 5.000 | 33.000 | 22.000 | 22.000 | 5.000 | 25.000 | 24.000 | 30.000 |
| WebKit | choose | 4.000 | 5.000 | 29.000 | 19.000 | 19.000 | 5.000 | 26.000 | 20.000 | 26.000 |

| Engine | Filter | Slop | C segments | C residues | C gather | C blend | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 3.394 | 3.408 | 3.927 | 4.247 | 4.425 | 1.540 |
| Node | ascending | 3.401 | 3.569 | 3.987 | 3.785 | 4.346 | 1.419 |
| Node | choose | 2.851 | 2.918 | 3.314 | 3.642 | 3.700 | 1.298 |
| Chromium | middle | 3.100 | 3.100 | 3.550 | 3.750 | 3.900 | 1.400 |
| Chromium | ascending | 3.500 | 3.400 | 4.000 | 3.800 | 4.300 | 1.500 |
| Chromium | choose | 3.100 | 3.200 | 3.600 | 3.900 | 4.000 | 1.500 |
| Firefox | middle | 5.000 | 4.500 | 4.000 | 6.000 | 8.000 | 2.000 |
| Firefox | ascending | 5.000 | 5.000 | 4.000 | 7.000 | 9.500 | 2.000 |
| Firefox | choose | 5.000 | 4.500 | 4.000 | 6.500 | 8.000 | 2.000 |
| WebKit | middle | 5.000 | 4.500 | 4.000 | 4.000 | 4.000 | 2.000 |
| WebKit | ascending | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 1.000 |
| WebKit | choose | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 1.000 |

| Engine | Filter | Copy | Scalar copy | C copy | Prior copy | Segments copy | Residues copy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | middle | 3.331 | 35.836 | 9.275 | 9.064 | 3.433 | 3.966 |
| Node | ascending | 3.407 | 21.770 | 21.695 | 8.152 | 3.556 | 3.986 |
| Node | choose | 2.847 | 18.336 | 8.059 | 7.912 | 2.919 | 3.321 |
| Chromium | middle | 3.100 | 31.750 | 8.200 | 8.100 | 3.100 | 3.600 |
| Chromium | ascending | 3.400 | 22.150 | 8.350 | 8.200 | 3.500 | 3.900 |
| Chromium | choose | 3.200 | 19.200 | 8.450 | 8.350 | 3.200 | 3.600 |
| Firefox | middle | 4.000 | 40.000 | 4.500 | 4.500 | 4.000 | 4.000 |
| Firefox | ascending | 5.000 | 45.000 | 6.000 | 5.000 | 5.000 | 4.000 |
| Firefox | choose | 4.500 | 31.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| WebKit | middle | 5.000 | 38.000 | 5.000 | 5.000 | 5.000 | 4.000 |
| WebKit | ascending | 4.000 | 33.000 | 5.000 | 5.000 | 4.000 | 4.000 |
| WebKit | choose | 4.000 | 29.000 | 5.000 | 4.500 | 4.000 | 4.000 |

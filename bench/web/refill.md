# Reusing packed input

For five f32 fields in Chromium, most of the [previously observed gap](wide.md#chromium-len5f32-diagnostics) came from copying the input. In four new schedules the copy took 3.40 to 4.05 ms for Metal Lang and 35.10 to 35.75 ms for AssemblyScript. The remaining intervals overlapped at 6.95 to 7.75 ms and 7.05 to 7.70 ms respectively. The earlier lead describes a copy plus a call. It does not establish a faster arithmetic loop.

The [new compiler option](../../docs/web.md#reuse-input-rows) lets the caller fill a batch once and run it repeatedly. With unchanged input, `--batch --preserve-input` took 30.8% to 33.7% less time than refilling Metal Lang's entire input on Node, 30.4% to 36.5% less on Chromium and 31.8% to 42.3% less on Firefox. WebKit was uncertain. Against the fastest peer with the same separate output layout, all four results were uncertain. No lead, loss or tie passed the rule below.

## Where the time went

The [copy diagnostic](refill_runs.py) uses the exact modules from [e208d36](https://github.com/ParkerrDev/metal-lang/tree/e208d36edd99950a1138f1d13a046b0d8bbb89df). Each sample has 768 passes over 8,195 rows. We added clock reads after each copy and call on Node and Chromium. We sum copy intervals within each sample. The remainder includes calling Wasm, loop overhead and clock reads. Coarse timers can move time between phases. We avoided interpreting individual passes or subtracting a single copy control from every module. In Chromium that control used Metal Lang memory and understated the copy cost for every peer. Node had similar copy times across all seven implementations.

A second diagnostic copies just the 32,780 bytes overwritten by the output. All modules still receive the original rows at every call. This reduced the Chromium gap, though Metal Lang still led for this copy pattern. Node and Firefox were uncertain. WebKit tied at the recorded resolution. We have not established why the same typed array operation costs more on some Chromium buffers.

## Separate output in Metal Lang

The [compiler](../../src/wasm.s) exports `map-out` or `map-out.NAME` for a separate batch. New names prevent an old loader from silently reading the input as results. An unsigned comparison checks the count against the number of available elements divided by one plus the arity. The first result follows the last input field. In this example that adds 32,780 bytes of scratch space to the 163,900 input bytes. An application that needs every byte of the compact layout can keep using `--batch` alone.

The [range proof](../../proofs/WasmChunks.lean) covers zero-argument functions, disjoint input and output groups and address limits. [Tests](../../tests/wasm.mjs) cover both precisions through 32 fields, packed bytes, integers, unrolled stateful procedures, growth, failed extents and a trap after partial output. A repeated call reads the same input if nothing else has touched it. Stateful calls can produce different results. The SDK includes two [point examples](../../docs/web/points.kn) with separate output and retains every previous Wasm binary.

## Comparison with peers

The [builder](preserve_build.py) generates all eight [wide functions](wide_sources.py) for each language with the same toolchain and expressions as before. It moves the results after the input. Rust checks the extended slice, uses checked multiplication and splits the mutable slice into two regions. C, C++, Zig and AssemblyScript receive valid counts at byte 131,072. Metal Lang uses its separate public memory from byte zero and checks the entire extent. All use one contiguous allocation for input and output. Node checks all eight functions. Only `len5f32` has repeated-call timings.

For this function Clang's explicit SIMD assembly and the AssemblyScript Wasm both end the vector calculation with a packed square root and a vector store. The C, C++ and Rust Wasm no longer have vector stores. In the [optimized x86-64 Node listings](history/refill/code.json.gz) those three still have packed multiplies within a row. Metal Lang and AssemblyScript each have five `vmulps`, four `vaddps` and one `vsqrtps`. Metal Lang has three `vpinsrd` and AssemblyScript has none. This is a static inspection of forced TurboFan code. Browser machine code and the actual execution tiers during timing remain unverified.

Each entry starts with the original input, including signed zeros, infinities, subnormals and NaNs with payloads. Separate entries write after the input and require no refill between calls. Full copies the complete input plus the original 16-byte guard each pass. Prefix restores the overwritten part only. Both use the original Metal Lang module. We check all input, output and guard bytes against the JavaScript reference after two warmups and each sample. Timings include the raw calls and any refills. They exclude setup, growth, compilation, worker transfers and consuming the results. These numbers do not predict the cost of supplying new rows each time.

Each run uses a forward and a reverse schedule with balanced positions. The reverse schedule also reverses instance creation and engine order. For the main comparison, each entry has 14 samples per schedule. A lead or loss requires the same direction in all four schedules and a larger gap than the widest median difference between identical controls in each schedule. Each schedule selects its own fastest peer. Four equal medians count as a tie. Everything else is uncertain. Controls include Metal Lang, Full, Prefix, AssemblyScript and C SIMD copies and the identical C and C++ modules. The prefix diagnostic keeps the [original controls](wide.md). All 512 rounds are retained, including 96 with phase timing, 192 with prefix refill and 224 in the separate output comparison.

These measurements come from one machine under load. The observer shared the target CPU during the two separate output runs, both had sampling gaps and one recorded memory pressure. The ranges describe these observations. They do not bound performance elsewhere.

## Reproduce

Use the revision introducing this report with the [recorded tools](history/refill/builds.json), Rust's wasm32-unknown-unknown target and the [browser prerequisites](README.md). The normal report only needs Python and the checked-in [manifest](history/refill/SHA256SUMS). The rebuild also checks generated sources, Wasm hashes, all optimized listings and all eight functions against the original output hashes. It uses the [existing listing normalization](point_report.py) for branches and calls. Only Zig uses the process-local mask addresses in these separate maps.

| Artifact | SHA-256 |
| --- | --- |
| Compiler after GNU Binutils 2.47 `objcopy --strip-debug` | `b6bd1b606661e24c8e743d32d1473bf60abac98cce3a1db4865d3af84470c64e` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/refill_report.py
python3 bench/web/test_refill_runs.py
root=build/web-bench/wide
mkdir -p "$root/src-748a3dd"
git archive 748a3dd Makefile src native | tar -x -C "$root/src-748a3dd"
make -j1 -C "$root/src-748a3dd" slop
cp "$root/src-748a3dd/slop" "$root/748a3dd"
make -j1 slop
python3 bench/web/wide_build.py compiled
python3 bench/web/preserve_build.py
python3 bench/web/refill_report.py --rebuilt
```

To collect new timings, select an available CPU and fresh session directories. Allow a second CPU for the observer. The raw JSON includes the samples, module identities, engine versions, order and monitoring flags. Build products stay in `build/web-bench/refill/compiled`.

```sh
cpu=26
for trial in split parts prefix restore; do
  python3 bench/web/refill_runs.py --cpu "$cpu" --trial "$trial"
done
for trial in separate repeat; do
  python3 bench/web/preserve_build.py --cpu "$cpu" --trial "$trial"
done
python3 bench/web/refill_report.py --archive --input build/web-bench/refill/new --rebuilt
```

<!-- refill results -->

## Separate output

| Engine | Full | Prefix | Peers | Time vs Full | Time vs Prefix | Fastest peer at least once |
| --- | --- | --- | --- | --- | --- | --- |
| Node | lead | lead | uncertain | -33.7% to -30.8% | -13.9% to -9.2% | AssemblyScript |
| Chromium | lead | uncertain | uncertain | -36.5% to -30.4% | -11.9% to -3.9% | AssemblyScript |
| Firefox | lead | uncertain | uncertain | -42.3% to -31.8% | -12.5% to -6.2% | C SIMD, AssemblyScript |
| WebKit | uncertain | uncertain | uncertain | -28.1% to -23.3% | -8.3% to +0.0% | C SIMD, AssemblyScript |

## Time spent restoring input

Ranges of schedule medians in milliseconds. The last column subtracts the measured copy intervals within each sample before computing the median. Reset runs an empty callback.

| Engine | Build | Total | Copy | Remainder |
| --- | --- | --- | --- | --- |
| Node | Slop | 10.319 to 10.763 | 3.302 to 3.468 | 7.017 to 7.318 |
| Node | C | 14.456 to 14.791 | 3.320 to 3.414 | 11.129 to 11.337 |
| Node | C++ | 14.447 to 14.704 | 3.302 to 3.402 | 11.140 to 11.232 |
| Node | C SIMD | 10.825 to 10.992 | 3.309 to 3.345 | 7.514 to 7.630 |
| Node | Rust | 14.475 to 14.639 | 3.308 to 3.331 | 11.158 to 11.321 |
| Node | Zig | 11.848 to 12.208 | 3.298 to 3.447 | 8.551 to 8.736 |
| Node | AssemblyScript | 10.365 to 10.911 | 3.295 to 3.462 | 7.074 to 7.428 |
| Node | Reset | 3.280 to 3.452 | 3.227 to 3.362 | 0.053 to 0.059 |
| Chromium | Slop | 11.000 to 11.100 | 3.400 to 4.050 | 6.950 to 7.750 |
| Chromium | C | 46.200 to 46.850 | 34.750 to 35.300 | 11.250 to 11.700 |
| Chromium | C++ | 46.200 to 46.950 | 34.750 to 36.150 | 11.250 to 11.900 |
| Chromium | C SIMD | 42.550 to 43.150 | 34.600 to 35.150 | 7.700 to 8.400 |
| Chromium | Rust | 46.200 to 46.900 | 34.950 to 35.700 | 11.200 to 11.950 |
| Chromium | Zig | 43.700 to 44.300 | 34.750 to 35.550 | 8.500 to 9.000 |
| Chromium | AssemblyScript | 42.100 to 42.800 | 35.100 to 35.750 | 7.050 to 7.700 |
| Chromium | Reset | 3.900 to 4.050 | 3.750 to 3.900 | 0.100 to 0.150 |

## Restoring the output prefix in every compact module

Ranges of schedule medians in milliseconds, using the original modules.

| Engine | Slop vs fastest peer | Slop | AssemblyScript | C SIMD | Reset |
| --- | --- | --- | --- | --- | --- |
| Node | uncertain | 7.613 to 8.224 | 7.658 to 8.328 | 8.110 to 8.833 | 0.642 to 0.726 |
| Chromium | lead | 9.150 to 10.100 | 14.200 to 16.650 | 14.600 to 17.000 | 0.700 to 0.850 |
| Firefox | uncertain | 7.500 to 8.500 | 9.000 to 10.000 | 9.500 to 11.000 | 1.000 to 1.000 |
| WebKit | tie | 11.000 to 11.000 | 11.000 to 12.000 | 11.000 to 14.000 | 0.500 to 1.000 |

## Generated code

Wasm includes eight functions and their batch entries. The last two columns cover len5f32 only.

| Build | Wasm bytes | Vector stores in Wasm | Node optimized bytes |
| --- | --- | --- | --- |
| Slop | 10268 | 1 | 888 |
| C | 2491 | 0 | 552 |
| C++ | 2491 | 0 | 552 |
| C SIMD | 10073 | 1 | 948 |
| Rust | 3141 | 0 | 768 |
| Zig | 10517 | 1 | 1068 |
| AssemblyScript | 8808 | 1 | 964 |
| Full | 10175 | 1 | 888 |

## Conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The JSON records monitoring gaps. No external acceptance test ran.

| Run | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [split](history/refill/split.json) | 26 | 17 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [parts](history/refill/parts.json) | 26 | 17 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [prefix](history/refill/prefix.json) | 26 | 26 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [restore](history/refill/restore.json) | 26 | 25 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [separate](history/refill/separate.json) | 26 | 33 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct, observer_shares_target_cpu, sampling_gap |
| [repeat](history/refill/repeat.json) | 26 | 30 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, observer_shares_target_cpu, sampling_gap |

## Separate output medians in milliseconds

| Run | Order | Engine | Slop | C | C++ | C SIMD | Rust | Zig | AssemblyScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| separate | forward | Node | 8.409 | 13.205 | 13.683 | 9.338 | 15.903 | 10.517 | 8.641 |
| separate | forward | Chromium | 9.000 | 13.550 | 13.500 | 9.000 | 15.550 | 10.600 | 8.600 |
| separate | forward | Firefox | 8.000 | 13.000 | 14.000 | 10.500 | 18.500 | 11.000 | 9.000 |
| separate | forward | WebKit | 11.000 | 12.000 | 12.000 | 11.000 | 15.000 | 13.000 | 11.000 |
| separate | reverse | WebKit | 11.500 | 16.000 | 16.000 | 15.000 | 20.000 | 14.000 | 12.000 |
| separate | reverse | Firefox | 7.500 | 13.500 | 14.000 | 9.500 | 17.000 | 11.500 | 9.500 |
| separate | reverse | Chromium | 7.750 | 12.750 | 12.650 | 8.600 | 14.300 | 9.750 | 8.100 |
| separate | reverse | Node | 8.059 | 12.436 | 12.516 | 8.954 | 15.614 | 10.386 | 8.293 |
| repeat | forward | Node | 7.453 | 11.517 | 11.330 | 7.709 | 13.290 | 8.989 | 7.148 |
| repeat | forward | Chromium | 7.450 | 11.150 | 11.100 | 7.400 | 12.800 | 8.600 | 7.100 |
| repeat | forward | Firefox | 7.500 | 13.000 | 13.500 | 9.500 | 17.500 | 10.000 | 8.500 |
| repeat | forward | WebKit | 11.500 | 13.000 | 13.000 | 11.000 | 15.000 | 13.000 | 11.000 |
| repeat | reverse | WebKit | 13.000 | 17.000 | 17.000 | 15.500 | 21.000 | 15.000 | 13.000 |
| repeat | reverse | Firefox | 7.000 | 13.000 | 12.000 | 9.000 | 15.500 | 10.000 | 9.000 |
| repeat | reverse | Chromium | 7.200 | 11.150 | 11.150 | 7.500 | 12.700 | 8.600 | 7.100 |
| repeat | reverse | Node | 7.025 | 11.095 | 11.093 | 7.507 | 12.672 | 8.560 | 7.056 |

| Run | Order | Engine | Full | Prefix | Copy | AS copy | C copy | Full copy | Prefix copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| separate | forward | Node | 12.692 | 9.374 | 8.089 | 8.431 | 9.320 | 12.899 | 9.567 |
| separate | forward | Chromium | 12.950 | 9.500 | 8.800 | 8.800 | 9.100 | 12.800 | 9.500 |
| separate | forward | Firefox | 12.000 | 9.000 | 8.000 | 9.500 | 10.000 | 12.000 | 8.500 |
| separate | forward | WebKit | 15.000 | 12.000 | 11.000 | 12.000 | 14.000 | 15.000 | 12.000 |
| separate | reverse | WebKit | 15.000 | 12.000 | 11.000 | 11.000 | 11.000 | 15.500 | 12.000 |
| separate | reverse | Firefox | 13.000 | 8.000 | 8.000 | 9.500 | 10.000 | 12.000 | 9.000 |
| separate | reverse | Chromium | 12.200 | 8.800 | 8.050 | 8.000 | 8.450 | 11.950 | 9.250 |
| separate | reverse | Node | 11.640 | 9.365 | 8.631 | 8.304 | 9.051 | 12.525 | 9.515 |
| repeat | forward | Node | 10.925 | 8.624 | 7.340 | 7.629 | 8.241 | 11.078 | 8.252 |
| repeat | forward | Chromium | 10.700 | 7.750 | 7.150 | 7.100 | 7.500 | 10.700 | 7.800 |
| repeat | forward | Firefox | 11.000 | 8.000 | 8.000 | 9.000 | 10.000 | 11.500 | 8.000 |
| repeat | forward | WebKit | 16.000 | 12.000 | 11.500 | 12.000 | 15.000 | 16.000 | 12.000 |
| repeat | reverse | WebKit | 17.000 | 13.000 | 12.500 | 12.000 | 12.000 | 17.000 | 13.000 |
| repeat | reverse | Firefox | 11.000 | 8.000 | 7.000 | 9.000 | 9.000 | 11.500 | 8.000 |
| repeat | reverse | Chromium | 10.800 | 7.800 | 7.100 | 7.100 | 7.500 | 10.800 | 8.000 |
| repeat | reverse | Node | 10.451 | 7.739 | 7.018 | 7.057 | 7.508 | 10.417 | 7.762 |

## Prefix refill medians in milliseconds

| Run | Order | Engine | Slop | Prior | C | C++ | C SIMD | Rust | Zig |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prefix | forward | Node | 8.224 | 9.163 | 12.611 | 12.657 | 8.833 | 12.420 | 9.728 |
| prefix | forward | Chromium | 9.550 | 10.500 | 19.250 | 19.250 | 15.400 | 19.100 | 16.500 |
| prefix | forward | Firefox | 8.000 | 8.000 | 14.000 | 13.000 | 10.000 | 13.500 | 11.000 |
| prefix | forward | WebKit | 11.000 | 13.000 | 16.000 | 16.000 | 11.000 | 16.000 | 13.500 |
| prefix | reverse | WebKit | 11.000 | 13.000 | 16.000 | 16.000 | 14.000 | 16.000 | 14.000 |
| prefix | reverse | Firefox | 8.500 | 8.500 | 13.500 | 13.000 | 11.000 | 14.000 | 11.000 |
| prefix | reverse | Chromium | 10.100 | 11.100 | 19.750 | 19.600 | 17.000 | 19.550 | 16.700 |
| prefix | reverse | Node | 7.685 | 8.473 | 11.807 | 11.793 | 8.186 | 11.798 | 9.222 |
| restore | forward | Node | 7.781 | 8.507 | 11.861 | 11.817 | 8.216 | 11.913 | 9.238 |
| restore | forward | Chromium | 9.150 | 10.000 | 18.300 | 18.250 | 14.600 | 18.200 | 15.800 |
| restore | forward | Firefox | 7.500 | 8.500 | 13.000 | 13.000 | 9.500 | 13.500 | 11.000 |
| restore | forward | WebKit | 11.000 | 13.000 | 16.000 | 16.000 | 11.000 | 16.000 | 13.000 |
| restore | reverse | WebKit | 11.000 | 13.000 | 16.000 | 16.000 | 14.000 | 16.000 | 13.000 |
| restore | reverse | Firefox | 8.000 | 9.000 | 14.000 | 14.500 | 10.500 | 15.000 | 11.500 |
| restore | reverse | Chromium | 9.150 | 9.900 | 18.250 | 18.200 | 14.600 | 18.200 | 15.750 |
| restore | reverse | Node | 7.613 | 8.406 | 11.732 | 11.731 | 8.110 | 11.720 | 9.140 |

| Run | Order | Engine | AssemblyScript | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| prefix | forward | Node | 8.328 | 8.113 | 9.174 | 8.852 | 0.726 |
| prefix | forward | Chromium | 15.150 | 9.800 | 10.450 | 15.350 | 0.700 |
| prefix | forward | Firefox | 9.000 | 8.000 | 9.000 | 9.500 | 1.000 |
| prefix | forward | WebKit | 12.000 | 11.000 | 13.000 | 14.000 | 1.000 |
| prefix | reverse | WebKit | 11.000 | 11.000 | 13.000 | 11.000 | 1.000 |
| prefix | reverse | Firefox | 9.500 | 8.000 | 8.500 | 9.500 | 1.000 |
| prefix | reverse | Chromium | 16.650 | 10.100 | 11.200 | 16.650 | 0.850 |
| prefix | reverse | Node | 7.734 | 7.683 | 8.486 | 8.186 | 0.681 |
| restore | forward | Node | 7.774 | 7.694 | 8.498 | 8.209 | 0.687 |
| restore | forward | Chromium | 14.300 | 9.100 | 9.900 | 14.700 | 0.700 |
| restore | forward | Firefox | 9.500 | 8.000 | 8.000 | 10.000 | 1.000 |
| restore | forward | WebKit | 12.000 | 11.000 | 13.000 | 13.500 | 1.000 |
| restore | reverse | WebKit | 11.000 | 11.000 | 13.000 | 11.000 | 0.500 |
| restore | reverse | Firefox | 10.000 | 9.000 | 9.000 | 11.000 | 1.000 |
| restore | reverse | Chromium | 14.200 | 9.100 | 9.900 | 14.650 | 0.700 |
| restore | reverse | Node | 7.658 | 7.604 | 8.407 | 8.129 | 0.642 |

## Full refill with copy timing medians in milliseconds

| Run | Order | Engine | Slop | Prior | C | C++ | C SIMD | Rust | Zig |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| split | forward | Node | 10.319 | 11.111 | 14.456 | 14.447 | 10.825 | 14.475 | 11.848 |
| split | forward | Chromium | 11.000 | 11.850 | 46.200 | 46.200 | 42.550 | 46.200 | 43.700 |
| split | reverse | Chromium | 11.100 | 12.000 | 46.850 | 46.950 | 43.100 | 46.900 | 44.300 |
| split | reverse | Node | 10.340 | 11.143 | 14.547 | 14.704 | 10.992 | 14.559 | 11.993 |
| parts | forward | Node | 10.763 | 11.493 | 14.791 | 14.693 | 10.837 | 14.639 | 12.208 |
| parts | forward | Chromium | 11.000 | 11.900 | 46.600 | 46.500 | 42.600 | 46.250 | 43.850 |
| parts | reverse | Chromium | 11.050 | 12.000 | 46.200 | 46.700 | 43.150 | 46.850 | 44.100 |
| parts | reverse | Node | 10.361 | 11.229 | 14.504 | 14.500 | 10.847 | 14.494 | 11.894 |

| Run | Order | Engine | AssemblyScript | Copy | Prior copy | C copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- |
| split | forward | Node | 10.365 | 10.320 | 11.117 | 10.811 | 3.280 |
| split | forward | Chromium | 42.100 | 11.000 | 11.800 | 42.600 | 3.900 |
| split | reverse | Chromium | 42.800 | 11.100 | 12.000 | 43.250 | 4.050 |
| split | reverse | Node | 10.422 | 10.410 | 11.204 | 10.887 | 3.328 |
| parts | forward | Node | 10.911 | 10.583 | 11.369 | 11.064 | 3.452 |
| parts | forward | Chromium | 42.400 | 11.100 | 11.850 | 42.900 | 3.900 |
| parts | reverse | Chromium | 42.650 | 11.000 | 11.900 | 43.600 | 4.000 |
| parts | reverse | Node | 10.405 | 10.347 | 11.140 | 10.850 | 3.305 |

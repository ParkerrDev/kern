# Checking four readings together

[Metal Lang’s rolling sum](../../docs/web/rolling.kn) keeps the last 64 valid readings. Rejected values return `-1` and leave the window alone. With `--opt`, Node spent 13.8% to 14.7% less time on the i32 boundary fixture than it did with [58a6239](https://github.com/ParkerrDev/metal-lang/tree/58a62399aef452bd7ef9f5804db0351715f84a56). The i64 reduction was 17.1% to 18.5%. These ranges cover four schedule medians per width on one machine.

Metal Lang led the fastest of five peers in 11 of 24 cases. The other 13 were uncertain. On WebKit with scattered rejections, Metal Lang took 7 ms and the fastest peer took 6 ms in all four schedules at both widths. The identical C and C++ binaries differed by up to 2 ms, enough to obscure that gap. On Firefox one i64 control sample registered zero. The comparisons below keep that sample and mark the case uncertain.

## What the compiler does

The [previous loop](README.md#four-rows-per-loop) checks the input range separately for each row. The [new loop](../../src/wasm_batch.s) first reads four words from the checked input region and takes their bitwise OR. If the OR is at most 65,535, each reading satisfies the same bound. The four updates still run in order. Each load and store uses an offset from one cursor.

The optimization also works for other unsigned upper bounds. A failed check says little about individual readings. For example, 512 and 511 both fit a limit of 1,000 even though their OR is 1,023. Metal Lang runs the full checked loop for that group. Three consecutive failed group checks switch the rest of that call to the original loop. The next call starts fresh. The final one to three rows always keep their guards.

The [Lean model](../../proofs/WasmChunks.lean) checks the unsigned bound for i64 and signed extensions of i32, plus the addresses and stopping points. [Execution tests](../../tests/wasm.mjs) cover strict and inclusive guards, unrelated conditions, exact-page buffers, separate output and traps in every position. The extra paths cost 328 Wasm bytes for i32 and 315 for i64. The downloadable SDK still uses the smaller default loop.

## What failed

The [first probes](rolling_probes.py) edit only the grouped loop in the previous Wasm. Offsets advances the cursor once per group. Guard adds the OR test with four checked steps on failure. Cold replaces those steps with a small loop. Both checks helped on the clustered errors in Node, but scattered errors made both slower. For example, the first i32 forward medians on scattered errors were 5.363 ms for Prior, 6.196 ms for Guard and 6.793 ms for Cold.

The [next probes](rolling_blocks.py) keep individual checks until the next 16- or 32-row boundary or the end of the complete groups. Scalar advances one reading at a time and Group advances four. All four still lost to Prior on scattered i32 readings in both Node schedules. The compiler instead counts consecutive failed groups. Three is the first count that a single run of four consecutive rejections cannot reach. These exploratory runs informed the implementation. Only the two final runs contribute to the scores.

## What was timed

The [builder](rolling_runs.py) uses the same [source loops](carry.py) as the earlier comparison. C, C++, Rust, Zig and AssemblyScript, both Default builds and both Prior builds match their [historical binaries](unroll-forward.json) byte for byte. The inputs are signed 32- or 64-bit words. Metal Lang keeps its internal 64-bit arithmetic. The i32 peers can safely use narrower state because even a full window sums to at most 4,194,240.

In the C and Zig assembly the loop tests each reading and writes the cursor and total to memory on acceptance. Rust also checks the cursor against the window length. In [Node’s optimized code](history/rolling/code.json.gz), the Metal Lang i64 loop uses three OR instructions and one comparison against 65,535 before the four updates. The checked path uses a conditional move to choose its stopping point. The rebuild keeps the compiler assembly, decoded Wasm, binary disassembly and full V8 output in each width directory.

The [timer](rolling.js) measures one prepared, in-place call on 2,097,155 readings, including a three-row tail. Initialization, copying and verification are outside the timer. Every warmup and sample checks all result words, the following 16 bytes and the 64 most recent readings. The valid input uses random low halfwords. The edges fixture repeats signed extremes, -1, 65,536, zero and 65,535 every 97 rows and rejects 86,484 readings. The scattered fixture rejects 524,688 readings selected by the high two random bits.

Each schedule warms each instance twice. Every program appears once in each timed position. Reversing the schedule also reverses engine, fixture and creation order. The second run switches the order of the widths. For each schedule, compare Metal Lang with Prior, Default and the fastest peer separately. Mark a nonzero gap uncertain when it is no larger than the largest gap between duplicates of Metal Lang, Prior or C. A lead, tie or loss must agree in all four schedules. A zero sample makes the whole case uncertain. This rule describes repeatability on this host under load. It gives no confidence interval or guarantee on other machines, input distributions, copy costs or worker calls.

The archive includes the initial single-order Node [i32](history/rolling/i32-pilot.json) and [i64](history/rolling/i64-pilot.json) checks with 1,048,579 readings. These have no host observations and are unscored. The 1,572 retained rounds comprise 36 pilot rounds, 576 exploratory rounds and 960 scored rounds.

## Reproduce

Use the revision introducing this report with the [recorded compiler versions](history/rolling/builds.json), Rust’s wasm32-unknown-unknown target and the [browser prerequisites](README.md). The replay uses Python and the [archived checksums](history/rolling/SHA256SUMS). Rebuilding additionally checks the generated Wasm and normalized assembly listings.

| Artifact | SHA-256 |
| --- | --- |
| Metal Lang compiler after GNU Binutils 2.47 `objcopy --strip-debug` | `35250ad766099a6c538c25803df267f35b950e99aaf2ee721e725202945c9142` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/rolling_report.py
python3 bench/web/test_rolling_runs.py
root=build/web-bench/rolling
mkdir -p "$root/src-58a6239"
git archive 58a6239 Makefile src native | tar -x -C "$root/src-58a6239"
make -j1 -C "$root/src-58a6239" slop
cp "$root/src-58a6239/slop" "$root/58a6239"
make -j1 slop
python3 bench/web/rolling_runs.py
python3 bench/web/rolling_blocks.py
python3 bench/web/rolling_report.py --rebuilt
```

For fresh timings, choose an available CPU and leave a second one for the observer. Start with fresh trial directories. The [pilot](rolling_pilot.py) runs on the other CPU. The JSON files include the samples, controls, orders, engine versions and observer flags for each monitored run.

```sh
cpu=26
taskset -c 27 python3 bench/web/rolling_pilot.py
python3 bench/web/rolling_runs.py --trial probe --cpu "$cpu"
python3 bench/web/rolling_blocks.py --cpu "$cpu"
python3 bench/web/rolling_runs.py --trial first --cpu "$cpu"
python3 bench/web/rolling_runs.py --trial second --cpu "$cpu"
python3 bench/web/rolling_report.py --archive --input build/web-bench/rolling/new --rebuilt
```

<!-- rolling tables -->

## Results across 24 cases

| Grouped Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| 58a6239 grouped | 7 | 3 | 14 | 0 |
| Default | 7 | 0 | 17 | 0 |
| Fastest peer | 11 | 0 | 13 | 0 |

| Width | Engine | Input | Prior | Default | Peers | Fastest at least once | Zero samples |
| --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | lead | lead | lead | Zig | 0 |
| i32 | Node | edges | lead | lead | lead | Zig | 0 |
| i32 | Node | scattered | lead | lead | lead | Zig | 0 |
| i32 | Chromium | valid | lead | lead | lead | C, Zig | 0 |
| i32 | Chromium | edges | lead | lead | lead | Zig | 0 |
| i32 | Chromium | scattered | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i32 | Firefox | valid | tie | uncertain | lead | C, C++, Zig | 0 |
| i32 | Firefox | edges | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i32 | Firefox | scattered | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i32 | WebKit | valid | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i32 | WebKit | edges | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i32 | WebKit | scattered | uncertain | uncertain | uncertain | C, C++ | 0 |
| i64 | Node | valid | lead | lead | lead | C, Zig | 0 |
| i64 | Node | edges | lead | lead | lead | Zig | 0 |
| i64 | Node | scattered | uncertain | uncertain | uncertain | C, C++ | 0 |
| i64 | Chromium | valid | uncertain | uncertain | lead | C, Zig | 0 |
| i64 | Chromium | edges | uncertain | uncertain | lead | Zig | 0 |
| i64 | Chromium | scattered | uncertain | uncertain | lead | C++, Zig | 0 |
| i64 | Firefox | valid | uncertain | uncertain | uncertain | AssemblyScript, C, C++, Zig | 1 |
| i64 | Firefox | edges | tie | uncertain | uncertain | C, C++, Zig | 0 |
| i64 | Firefox | scattered | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i64 | WebKit | valid | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i64 | WebKit | edges | uncertain | uncertain | uncertain | C, C++, Zig | 0 |
| i64 | WebKit | scattered | tie | uncertain | uncertain | C, C++, Zig | 0 |

## Module and instruction bytes

Each module includes the state methods. The instruction columns measure only the batch function in Node’s TurboFan. Called functions have their own code.

| Program | i32 Wasm | i32 instructions | i64 Wasm | i64 instructions |
| --- | --- | --- | --- | --- |
| Prior | 1144 | 1064 | 1057 | 1056 |
| Offsets | 1123 | 1064 | 1036 | 1056 |
| Guard | 1415 | 1256 | 1315 | 1248 |
| Cold | 1202 | 1448 | 1114 | 1388 |
| Slop | 1472 | 1456 | 1372 | 1384 |
| Default | 778 | 672 | 707 | 664 |
| C | 458 | 516 | 462 | 516 |
| C++ | 458 | 516 | 462 | 516 |
| Rust | 637 | 312 | 656 | 320 |
| Zig | 470 | 500 | 474 | 504 |
| AssemblyScript | 348 | 616 | 351 | 624 |
| Scalar16 | 1201 | 1400 | 1114 | 1456 |
| Scalar32 | 1202 | 1400 | 1114 | 1456 |
| Group16 | 1453 | 1400 | 1354 | 1392 |
| Group32 | 1454 | 1400 | 1354 | 1392 |

## Recorded conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. Each file includes the sampling gaps. No external acceptance test ran.

| Raw samples | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [i32 probe](history/rolling/i32-probe.json) | 26 | 25 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 blocks](history/rolling/i32-blocks.json) | 26 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 first](history/rolling/i32-first.json) | 26 | 42 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 second](history/rolling/i32-second.json) | 26 | 43 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 probe](history/rolling/i64-probe.json) | 26 | 40 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 blocks](history/rolling/i64-blocks.json) | 26 | 43 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 first](history/rolling/i64-first.json) | 26 | 62 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 second](history/rolling/i64-second.json) | 26 | 62 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds per prepared call

Each cell summarizes six samples for the exploratory loops and ten for the peer comparisons. B marks a separate instance of the same binary.

### Probe run, forward order

| Width | Engine | Input | Prior | Offsets | Guard | Cold | Prior B | Offsets B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.956 | 1.804 | 1.659 | 1.668 | 1.924 | 1.821 |
| i32 | Node | edges | 2.093 | 1.985 | 1.655 | 1.771 | 2.110 | 1.970 |
| i32 | Node | scattered | 5.363 | 5.121 | 6.196 | 6.793 | 5.394 | 5.140 |
| i32 | Chromium | valid | 1.900 | 2.100 | 1.800 | 1.800 | 1.900 | 2.100 |
| i32 | Chromium | edges | 2.100 | 2.250 | 1.700 | 1.850 | 2.150 | 2.300 |
| i32 | Chromium | scattered | 5.550 | 5.750 | 6.700 | 7.100 | 6.500 | 5.550 |
| i32 | Firefox | valid | 4.000 | 4.000 | 2.500 | 3.000 | 4.500 | 3.000 |
| i32 | Firefox | edges | 2.500 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 5.000 | 5.000 | 7.000 | 7.000 | 5.000 | 5.000 |
| i32 | WebKit | valid | 3.000 | 2.000 | 3.000 | 2.500 | 4.000 | 4.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 |
| i32 | WebKit | scattered | 7.000 | 7.000 | 8.000 | 9.000 | 8.000 | 7.500 |
| i64 | Node | valid | 2.097 | 2.069 | 1.749 | 1.693 | 2.087 | 2.087 |
| i64 | Node | edges | 2.229 | 2.266 | 1.748 | 1.744 | 2.215 | 2.257 |
| i64 | Node | scattered | 5.421 | 5.375 | 6.305 | 6.875 | 5.451 | 5.373 |
| i64 | Chromium | valid | 1.950 | 2.000 | 1.850 | 1.800 | 2.000 | 2.000 |
| i64 | Chromium | edges | 2.100 | 2.200 | 1.800 | 1.900 | 2.100 | 2.150 |
| i64 | Chromium | scattered | 5.550 | 5.400 | 6.600 | 6.900 | 5.600 | 5.450 |
| i64 | Firefox | valid | 2.000 | 3.500 | 3.000 | 3.000 | 2.500 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 5.000 | 5.000 | 6.500 | 7.500 | 6.000 | 5.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 2.500 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 7.000 | 7.000 | 8.000 | 9.000 | 7.000 | 7.000 |

### Probe run, reverse order

| Width | Engine | Input | Prior | Offsets | Guard | Cold | Prior B | Offsets B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.963 | 1.812 | 1.684 | 1.703 | 1.954 | 1.831 |
| i32 | Node | edges | 2.115 | 1.979 | 1.643 | 1.782 | 2.110 | 1.959 |
| i32 | Node | scattered | 5.368 | 5.081 | 6.161 | 6.853 | 5.413 | 5.134 |
| i32 | Chromium | valid | 1.900 | 2.050 | 1.800 | 1.750 | 1.900 | 2.100 |
| i32 | Chromium | edges | 2.100 | 2.200 | 1.700 | 1.800 | 2.000 | 2.300 |
| i32 | Chromium | scattered | 5.400 | 5.550 | 6.450 | 6.900 | 5.500 | 5.500 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 10.000 | 7.500 | 13.500 | 14.500 | 11.000 | 10.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 2.500 |
| i32 | WebKit | edges | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.500 |
| i32 | WebKit | scattered | 7.000 | 7.000 | 7.000 | 8.500 | 7.000 | 7.000 |
| i64 | Node | valid | 2.128 | 2.099 | 1.727 | 1.730 | 2.130 | 2.124 |
| i64 | Node | edges | 2.349 | 2.329 | 1.821 | 1.941 | 2.337 | 2.337 |
| i64 | Node | scattered | 5.727 | 5.499 | 6.540 | 7.149 | 5.678 | 5.545 |
| i64 | Chromium | valid | 2.000 | 2.100 | 1.900 | 1.800 | 1.950 | 2.000 |
| i64 | Chromium | edges | 2.200 | 2.250 | 1.900 | 2.000 | 2.200 | 2.200 |
| i64 | Chromium | scattered | 5.850 | 5.750 | 6.800 | 7.400 | 5.900 | 5.700 |
| i64 | Firefox | valid | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 9.000 | 6.500 | 6.500 | 7.000 | 6.000 | 8.500 |
| i64 | WebKit | valid | 4.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | edges | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | scattered | 7.500 | 7.000 | 8.000 | 9.000 | 7.000 | 6.500 |

### Blocks run, forward order

| Width | Engine | Input | Prior | Scalar16 | Scalar32 | Group16 | Group32 | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.931 | 1.669 | 1.670 | 1.646 | 1.663 | 1.910 |
| i32 | Node | edges | 2.167 | 1.876 | 1.940 | 1.829 | 1.943 | 2.156 |
| i32 | Node | scattered | 5.465 | 7.278 | 6.284 | 6.474 | 6.129 | 5.558 |
| i32 | Chromium | valid | 2.100 | 2.000 | 2.000 | 2.000 | 1.950 | 2.150 |
| i32 | Chromium | edges | 2.400 | 2.000 | 2.100 | 2.100 | 2.100 | 2.300 |
| i32 | Chromium | scattered | 5.800 | 7.450 | 6.800 | 6.700 | 6.300 | 5.750 |
| i32 | Firefox | valid | 3.500 | 3.500 | 3.500 | 2.500 | 4.000 | 3.500 |
| i32 | Firefox | edges | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 6.000 | 8.000 | 7.500 | 7.000 | 6.500 | 6.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 |
| i32 | WebKit | edges | 3.000 | 3.500 | 4.000 | 4.000 | 5.000 | 4.000 |
| i32 | WebKit | scattered | 7.000 | 9.000 | 8.500 | 8.000 | 9.000 | 7.500 |
| i64 | Node | valid | 2.089 | 1.732 | 1.688 | 1.711 | 1.713 | 2.098 |
| i64 | Node | edges | 2.286 | 1.878 | 1.900 | 1.868 | 1.952 | 2.315 |
| i64 | Node | scattered | 5.713 | 7.032 | 6.680 | 7.059 | 6.362 | 5.764 |
| i64 | Chromium | valid | 2.200 | 2.150 | 2.100 | 2.100 | 2.050 | 2.250 |
| i64 | Chromium | edges | 2.350 | 2.100 | 2.200 | 2.050 | 2.050 | 2.350 |
| i64 | Chromium | scattered | 6.000 | 7.500 | 6.750 | 6.950 | 6.350 | 5.950 |
| i64 | Firefox | valid | 3.500 | 3.000 | 3.000 | 3.000 | 2.000 | 4.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 |
| i64 | Firefox | scattered | 6.000 | 8.000 | 7.500 | 7.500 | 7.000 | 6.000 |
| i64 | WebKit | valid | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | edges | 3.500 | 3.000 | 4.000 | 4.000 | 4.500 | 4.000 |
| i64 | WebKit | scattered | 7.000 | 9.000 | 8.000 | 9.000 | 9.000 | 7.000 |

### Blocks run, reverse order

| Width | Engine | Input | Prior | Scalar16 | Scalar32 | Group16 | Group32 | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.974 | 1.680 | 1.678 | 1.698 | 1.709 | 1.954 |
| i32 | Node | edges | 2.140 | 1.820 | 1.971 | 1.838 | 1.877 | 2.110 |
| i32 | Node | scattered | 5.496 | 6.768 | 6.102 | 6.422 | 5.863 | 5.464 |
| i32 | Chromium | valid | 1.900 | 1.900 | 1.800 | 1.700 | 1.800 | 1.900 |
| i32 | Chromium | edges | 2.100 | 1.850 | 1.900 | 1.900 | 1.900 | 2.100 |
| i32 | Chromium | scattered | 5.600 | 6.900 | 6.450 | 6.400 | 5.950 | 5.550 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 11.500 | 15.500 | 12.000 | 12.500 | 14.000 | 10.500 |
| i32 | WebKit | valid | 4.000 | 4.500 | 3.000 | 3.500 | 3.000 | 3.000 |
| i32 | WebKit | edges | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 |
| i32 | WebKit | scattered | 8.000 | 10.000 | 8.500 | 8.000 | 8.000 | 7.000 |
| i64 | Node | valid | 2.552 | 2.074 | 2.122 | 2.144 | 2.119 | 2.608 |
| i64 | Node | edges | 2.414 | 1.953 | 2.037 | 1.902 | 1.947 | 2.444 |
| i64 | Node | scattered | 6.217 | 7.599 | 6.989 | 7.118 | 6.744 | 6.012 |
| i64 | Chromium | valid | 2.300 | 2.600 | 2.200 | 2.150 | 2.100 | 2.300 |
| i64 | Chromium | edges | 2.300 | 2.450 | 2.100 | 2.000 | 2.000 | 2.300 |
| i64 | Chromium | scattered | 5.950 | 7.300 | 6.700 | 6.900 | 6.300 | 5.950 |
| i64 | Firefox | valid | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 6.500 | 8.500 | 8.000 | 8.000 | 7.000 | 6.500 |
| i64 | WebKit | valid | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | edges | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 8.500 | 10.500 | 10.000 | 10.000 | 9.000 | 8.000 |

### First run, forward order

| Width | Engine | Input | Slop | Prior | Default | C | C++ | Rust | Zig | AssemblyScript | Slop B | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.767 | 1.914 | 1.974 | 2.239 | 2.203 | 5.512 | 2.167 | 2.996 | 1.776 | 1.911 |
| i32 | Node | edges | 1.794 | 2.083 | 2.131 | 2.404 | 2.434 | 5.533 | 2.269 | 2.997 | 1.795 | 2.076 |
| i32 | Node | scattered | 5.198 | 5.316 | 5.339 | 5.844 | 5.849 | 8.166 | 5.721 | 6.518 | 5.181 | 5.329 |
| i32 | Chromium | valid | 1.800 | 1.900 | 2.000 | 2.250 | 2.200 | 5.500 | 2.150 | 3.200 | 1.750 | 2.000 |
| i32 | Chromium | edges | 1.800 | 2.100 | 2.200 | 2.500 | 2.450 | 5.600 | 2.300 | 3.350 | 1.800 | 2.100 |
| i32 | Chromium | scattered | 5.400 | 5.400 | 5.300 | 5.800 | 5.800 | 8.400 | 5.700 | 6.800 | 5.400 | 5.400 |
| i32 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 6.500 | 3.000 | 3.500 | 2.000 | 2.000 |
| i32 | Firefox | edges | 1.500 | 2.000 | 3.000 | 3.000 | 4.000 | 6.000 | 3.000 | 4.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 6.000 | 5.500 | 6.000 | 6.000 | 6.000 | 9.000 | 6.000 | 7.000 | 6.000 | 5.500 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 3.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 3.500 | 4.000 |
| i32 | WebKit | scattered | 7.000 | 7.000 | 7.500 | 6.000 | 6.000 | 11.000 | 7.500 | 8.500 | 7.000 | 7.500 |
| i64 | Node | valid | 1.848 | 2.106 | 2.032 | 2.387 | 2.359 | 4.925 | 2.336 | 3.062 | 1.836 | 2.117 |
| i64 | Node | edges | 1.869 | 2.294 | 2.218 | 2.525 | 2.545 | 5.033 | 2.388 | 3.086 | 1.881 | 2.283 |
| i64 | Node | scattered | 5.383 | 5.640 | 5.720 | 5.661 | 5.705 | 7.872 | 5.722 | 6.856 | 5.432 | 5.650 |
| i64 | Chromium | valid | 1.900 | 2.100 | 2.100 | 2.600 | 2.650 | 5.200 | 2.550 | 3.400 | 2.400 | 2.050 |
| i64 | Chromium | edges | 1.900 | 2.300 | 2.300 | 2.500 | 2.550 | 5.000 | 2.400 | 3.400 | 2.300 | 2.100 |
| i64 | Chromium | scattered | 5.200 | 5.600 | 5.600 | 5.700 | 5.700 | 7.900 | 5.650 | 7.100 | 5.300 | 5.600 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 7.000 | 3.000 | 4.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 6.000 | 5.500 | 6.000 | 6.000 | 6.000 | 9.000 | 6.500 | 7.000 | 6.000 | 5.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.500 | 5.000 | 5.000 | 4.000 | 3.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 3.500 |
| i64 | WebKit | scattered | 7.000 | 7.000 | 7.000 | 6.000 | 6.000 | 11.000 | 8.000 | 9.000 | 7.000 | 7.000 |

### First run, reverse order

| Width | Engine | Input | Slop | Prior | Default | C | C++ | Rust | Zig | AssemblyScript | Slop B | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.764 | 1.913 | 1.965 | 2.265 | 2.351 | 5.557 | 2.171 | 2.992 | 1.777 | 1.914 |
| i32 | Node | edges | 1.791 | 2.085 | 2.163 | 2.434 | 2.434 | 5.612 | 2.295 | 3.024 | 1.792 | 2.112 |
| i32 | Node | scattered | 5.185 | 5.350 | 5.349 | 5.845 | 5.828 | 8.187 | 5.733 | 6.528 | 5.210 | 5.351 |
| i32 | Chromium | valid | 1.800 | 2.000 | 2.100 | 2.200 | 2.300 | 5.550 | 2.200 | 3.200 | 1.800 | 1.900 |
| i32 | Chromium | edges | 1.800 | 2.100 | 2.150 | 2.400 | 2.400 | 5.500 | 2.300 | 3.300 | 1.800 | 2.100 |
| i32 | Chromium | scattered | 5.400 | 5.500 | 5.400 | 5.800 | 5.800 | 8.350 | 5.750 | 6.800 | 5.350 | 5.500 |
| i32 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 1.500 | 2.000 | 3.000 | 3.000 | 3.500 | 6.000 | 3.500 | 4.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 5.000 | 6.000 | 6.500 | 7.000 | 6.000 | 9.000 | 6.000 | 7.000 | 6.000 | 5.000 |
| i32 | WebKit | valid | 4.000 | 3.500 | 5.000 | 5.000 | 3.000 | 4.500 | 3.000 | 5.000 | 3.000 | 3.000 |
| i32 | WebKit | edges | 4.000 | 4.000 | 5.000 | 5.000 | 3.000 | 5.000 | 3.500 | 5.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 7.000 | 7.000 | 8.000 | 8.000 | 6.000 | 8.000 | 7.000 | 8.000 | 7.000 | 7.000 |
| i64 | Node | valid | 1.836 | 2.083 | 2.030 | 2.338 | 2.348 | 4.912 | 2.326 | 3.054 | 1.824 | 2.080 |
| i64 | Node | edges | 1.833 | 2.237 | 2.250 | 2.512 | 2.482 | 4.944 | 2.376 | 3.053 | 1.831 | 2.256 |
| i64 | Node | scattered | 5.348 | 5.543 | 5.596 | 5.658 | 5.626 | 7.872 | 5.767 | 6.858 | 5.321 | 5.573 |
| i64 | Chromium | valid | 1.800 | 1.900 | 2.000 | 2.300 | 2.400 | 4.900 | 2.300 | 3.300 | 1.800 | 2.000 |
| i64 | Chromium | edges | 1.900 | 2.100 | 2.250 | 2.500 | 2.500 | 4.950 | 2.400 | 3.300 | 1.900 | 2.150 |
| i64 | Chromium | scattered | 5.450 | 5.600 | 5.600 | 5.750 | 5.750 | 7.950 | 5.700 | 7.050 | 5.300 | 5.650 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 3.000 | 7.000 | 3.000 | 5.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 5.000 | 5.000 | 6.000 | 6.000 | 6.500 | 9.000 | 6.000 | 7.000 | 6.000 | 5.500 |
| i64 | WebKit | valid | 3.500 | 3.000 | 5.000 | 5.000 | 3.000 | 5.000 | 3.000 | 5.000 | 3.000 | 3.000 |
| i64 | WebKit | edges | 3.500 | 4.000 | 5.000 | 5.000 | 3.000 | 5.000 | 3.000 | 5.000 | 3.000 | 3.000 |
| i64 | WebKit | scattered | 7.000 | 7.000 | 8.000 | 8.000 | 6.000 | 8.000 | 6.000 | 8.000 | 7.000 | 7.000 |

### Second run, forward order

| Width | Engine | Input | Slop | Prior | Default | C | C++ | Rust | Zig | AssemblyScript | Slop B | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.771 | 1.913 | 1.968 | 2.321 | 2.296 | 5.508 | 2.169 | 3.012 | 1.754 | 1.901 |
| i32 | Node | edges | 1.789 | 2.090 | 2.161 | 2.418 | 2.411 | 5.604 | 2.317 | 3.041 | 1.811 | 2.095 |
| i32 | Node | scattered | 5.256 | 5.349 | 5.371 | 5.911 | 5.825 | 8.089 | 5.756 | 6.526 | 5.210 | 5.374 |
| i32 | Chromium | valid | 1.800 | 1.900 | 2.000 | 2.300 | 2.400 | 5.500 | 2.200 | 3.200 | 1.800 | 1.900 |
| i32 | Chromium | edges | 1.800 | 2.100 | 2.200 | 2.400 | 2.400 | 5.650 | 2.300 | 3.300 | 1.800 | 2.100 |
| i32 | Chromium | scattered | 5.400 | 5.500 | 5.400 | 5.800 | 5.800 | 8.400 | 5.800 | 6.800 | 5.400 | 5.500 |
| i32 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 6.000 | 4.000 | 3.500 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 6.000 | 5.500 | 6.500 | 6.000 | 6.000 | 8.000 | 6.000 | 7.500 | 6.000 | 5.000 |
| i32 | WebKit | valid | 2.500 | 3.000 | 3.500 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 3.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 7.000 | 6.500 | 7.000 | 6.000 | 6.000 | 11.000 | 8.000 | 8.500 | 7.000 | 7.000 |
| i64 | Node | valid | 1.804 | 2.085 | 2.008 | 2.327 | 2.341 | 4.870 | 2.341 | 3.056 | 1.825 | 2.078 |
| i64 | Node | edges | 1.866 | 2.256 | 2.212 | 2.493 | 2.526 | 5.004 | 2.370 | 3.094 | 1.880 | 2.258 |
| i64 | Node | scattered | 5.376 | 5.550 | 5.678 | 5.719 | 5.620 | 7.857 | 5.753 | 6.884 | 5.326 | 5.589 |
| i64 | Chromium | valid | 1.900 | 1.950 | 2.000 | 2.450 | 2.400 | 4.900 | 2.350 | 3.300 | 2.300 | 2.000 |
| i64 | Chromium | edges | 1.800 | 2.100 | 2.200 | 2.500 | 2.500 | 4.900 | 2.350 | 3.300 | 2.200 | 2.100 |
| i64 | Chromium | scattered | 5.300 | 5.600 | 5.550 | 5.700 | 5.700 | 8.000 | 5.700 | 7.150 | 5.300 | 5.700 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 7.000 | 3.000 | 3.500 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.000 | 3.500 | 6.000 | 3.000 | 5.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 9.000 | 7.000 | 7.000 | 6.000 | 6.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 3.500 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 7.000 | 7.000 | 7.000 | 6.000 | 6.000 | 11.000 | 8.000 | 8.500 | 7.000 | 7.000 |

### Second run, reverse order

| Width | Engine | Input | Slop | Prior | Default | C | C++ | Rust | Zig | AssemblyScript | Slop B | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.780 | 1.930 | 2.012 | 2.274 | 2.230 | 5.263 | 2.199 | 3.036 | 1.784 | 1.937 |
| i32 | Node | edges | 1.797 | 2.107 | 2.154 | 2.427 | 2.406 | 5.532 | 2.295 | 3.050 | 1.796 | 2.092 |
| i32 | Node | scattered | 5.266 | 5.405 | 5.369 | 5.816 | 5.851 | 7.932 | 5.806 | 6.611 | 5.219 | 5.419 |
| i32 | Chromium | valid | 1.800 | 1.950 | 2.000 | 2.250 | 2.300 | 5.500 | 2.200 | 3.300 | 1.800 | 1.900 |
| i32 | Chromium | edges | 1.800 | 2.150 | 2.100 | 2.400 | 2.400 | 5.600 | 2.300 | 3.300 | 1.800 | 2.100 |
| i32 | Chromium | scattered | 5.500 | 6.350 | 5.400 | 5.900 | 5.900 | 8.400 | 5.800 | 7.000 | 5.450 | 5.550 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 1.500 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 3.000 | 6.000 | 3.500 | 4.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 6.000 | 5.500 | 6.000 | 6.500 | 7.000 | 9.000 | 6.000 | 7.500 | 6.000 | 5.500 |
| i32 | WebKit | valid | 4.000 | 3.000 | 5.000 | 5.000 | 3.500 | 4.500 | 3.000 | 5.000 | 3.000 | 3.000 |
| i32 | WebKit | edges | 4.000 | 3.000 | 5.000 | 5.000 | 3.500 | 5.000 | 3.000 | 5.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 7.000 | 7.000 | 8.000 | 8.000 | 6.000 | 8.000 | 7.000 | 8.000 | 7.000 | 6.000 |
| i64 | Node | valid | 1.805 | 2.085 | 2.053 | 2.357 | 2.351 | 4.981 | 2.322 | 3.034 | 1.802 | 2.093 |
| i64 | Node | edges | 1.884 | 2.274 | 2.244 | 2.545 | 2.572 | 5.215 | 2.413 | 3.081 | 1.886 | 2.301 |
| i64 | Node | scattered | 5.533 | 5.584 | 5.573 | 5.707 | 5.628 | 7.931 | 5.742 | 6.822 | 5.387 | 5.547 |
| i64 | Chromium | valid | 1.900 | 1.900 | 2.100 | 2.400 | 2.450 | 5.000 | 2.350 | 3.300 | 1.850 | 2.000 |
| i64 | Chromium | edges | 1.900 | 2.150 | 2.200 | 2.600 | 2.550 | 5.000 | 2.500 | 3.300 | 1.850 | 2.200 |
| i64 | Chromium | scattered | 5.400 | 5.800 | 5.600 | 5.850 | 5.800 | 8.100 | 5.850 | 7.200 | 5.450 | 5.800 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 4.000 | 7.000 | 3.500 | 4.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 9.500 | 7.000 | 7.000 | 5.000 | 6.000 |
| i64 | WebKit | valid | 4.000 | 4.000 | 5.000 | 5.000 | 3.000 | 5.000 | 3.000 | 5.000 | 3.000 | 3.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 5.000 | 5.000 | 3.500 | 5.000 | 4.000 | 5.000 | 3.000 | 3.000 |
| i64 | WebKit | scattered | 7.000 | 7.000 | 8.000 | 8.000 | 6.000 | 8.000 | 6.000 | 8.000 | 7.000 | 6.500 |

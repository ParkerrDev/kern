# Batched map queries

The [candidate](bulk.kn) replaces only the lookup procedure in the [scalar CPU task](kernels.kn). Both implementations use the same compiler and `put32s`. The candidate calls [get32s](../../docs/tasks.md#bounded-maps) to fill the reply. The original can skip stores for two misses because it owns a fresh zero-filled buffer. A general batch call must also clear previously used memory. This experiment changes the Kern program and the runtime. Existing published fixtures and scores stay unchanged.

## Reproduce

Run on x86-64 Linux with the CPU comparison toolchains. Choose an available logical CPU, a new directory and an order seed for each run. Preserve the directory for replay. The host trace includes private process names and stays local.

```sh
make kern cross
python3 -B tests/maps.py
python3 -m unittest evaluation.micro.test_bulk
python3 -m evaluation.micro.bulk --out build/map-1 --cpu 8 --seed 472183
python3 -m evaluation.micro.bulk --replay build/map-1
```

[The runner](bulk.py) checks the scalar source digest, substitutes one procedure and builds five programs for each boundary. The CPU suite preflight runs before timing. Each timed process receives one packet, inserts every key and value in order, answers two queries per record in order and emits the complete result. A miss is five zero bytes. A hit has a nonzero tag even when the value is zero. Every trial must exit normally with empty stderr and the exact oracle reply. A mismatch aborts the run.

The 13 inputs cover the public BS-MICRO-0024 base case, [five established patterns](map_workloads.py), two zero-only query streams and five additional distributions. The zero-only streams insert one or 32 distinct keys with zero values. The others vary keys, stored values, misses, collisions and alignment. Each request has 65,536 records except the unaligned input, which has a three-byte prefix and 65,535 records. All inputs are public development data.

Each of 63 measured blocks follows three warmup blocks per run. Block order randomizes the 26 workload and boundary combinations and the five programs within each combination. Whole-process wall time includes launch, input, lookup, output and exit. Prepared wall time starts after input preparation and includes map insertion, lookup, result construction and synchronization with the parent. It excludes process launch and final output transfer. The two boundaries use separate executables.

For each comparison, take the geometric mean of paired time ratios and form a two-sided 95% percentile bootstrap interval with 10,000 draws. Bonferroni correction covers all 104 comparisons within one run, including scalar Kern. A clear lead requires the upper endpoint below one in each run. An interval crossing one stays open. Serial interference can violate the independence assumption. The intervals do not cover all runs jointly.

## Local observations on December 14, 2026

One shared Intel Core i9-14900HX, CPU 8, AC power, performance profile. The other programs use the public CPU suite sources with Clang 23.1.5, GCC 16.2.1 and Rust 1.99.0. These are three builds across two external languages. The two C builds share a source. All ten program images and all input and reply hashes matched across four runs. After the first two runs, the runner added source checks and the compiler gained unrelated language features. Each pair was replayed in its own source snapshot.

| Order seed | Host samples | Median CPU busy | Median RAM used | Trials over 10 ms | Clear external leads |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 20261214 | 27 | 23.1% | 27.0% | 0 | 78/78 |
| 1291843 | 27 | 16.8% | 26.7% | 0 | 78/78 |
| 472183 | 37 | 11.1% | 26.6% | 63 | 67/78 |
| 982413 | 27 | 7.5% | 26.3% | 52 | 76/78 |

Each run kept all 8,580 observations, including 390 warmups excluded from the ratios by design. The median favored bulk Kern in all 78 external comparisons in all four runs. The simultaneous intervals support 33 of 39 whole-process leads and 34 of 39 prepared leads across all four runs. Eleven comparisons remain inconclusive. The two later runs had much wider intervals. CPU pressure and rising throttle counters occurred throughout. The second run also saw I/O pressure and the last two saw GPU throttling. Observation misses some processes and GPU activity. Wall power and component energy were unavailable.

The table gives paired prepared-time ratios against Clang, with simultaneous intervals. Lower values favor bulk Kern.

| Request | Run 1 | Run 2 | Run 3 | Run 4 |
| --- | ---: | ---: | ---: | ---: |
| base | 0.640 [0.623, 0.658] | 0.652 [0.626, 0.677] | 0.515 [0.357, 0.732] | 0.594 [0.471, 0.711] |
| hits | 0.633 [0.599, 0.659] | 0.632 [0.610, 0.651] | 0.536 [0.356, 0.792] | 0.533 [0.434, 0.626] |
| misses | 0.610 [0.579, 0.637] | 0.599 [0.581, 0.617] | 0.486 [0.328, 0.711] | 0.576 [0.487, 0.668] |
| mixed | 0.383 [0.372, 0.393] | 0.377 [0.367, 0.388] | 0.392 [0.281, 0.554] | 0.357 [0.306, 0.420] |
| updates | 0.365 [0.357, 0.374] | 0.365 [0.354, 0.377] | 0.351 [0.246, 0.514] | 0.361 [0.308, 0.435] |
| clusters | 0.719 [0.701, 0.736] | 0.722 [0.708, 0.741] | 0.695 [0.590, 0.834] | 0.733 [0.664, 0.820] |
| zero1 | 0.724 [0.698, 0.755] | 0.708 [0.689, 0.734] | 0.732 [0.436, 1.242] | 0.636 [0.440, 0.901] |
| zero32 | 0.808 [0.792, 0.824] | 0.815 [0.791, 0.839] | 0.706 [0.377, 1.351] | 0.898 [0.675, 1.303] |
| one | 0.676 [0.664, 0.688] | 0.666 [0.644, 0.684] | 0.612 [0.382, 1.005] | 0.619 [0.466, 0.833] |
| small | 0.590 [0.579, 0.604] | 0.581 [0.570, 0.595] | 0.409 [0.282, 0.626] | 0.539 [0.433, 0.641] |
| hot | 0.215 [0.210, 0.223] | 0.211 [0.207, 0.215] | 0.171 [0.128, 0.249] | 0.204 [0.173, 0.247] |
| chain | 0.901 [0.888, 0.917] | 0.897 [0.880, 0.915] | 0.845 [0.695, 1.019] | 0.873 [0.800, 0.954] |
| unaligned | 0.966 [0.946, 0.983] | 0.966 [0.948, 0.984] | 0.913 [0.758, 1.093] | 0.950 [0.846, 1.053] |

Against scalar Kern, all-miss prepared times were higher in the first two runs. The ratios were 1.095 [1.063, 1.134] and 1.077 [1.045, 1.110]. Both later intervals overlapped one. The bulk whole-process executable was 10,020 bytes, 124 bytes larger than the scalar one. Additional cases, other languages, tuned competitors, different machines, power and agent costs remain open. Native ARM performance was unmeasured. This experiment has no acceptance score.

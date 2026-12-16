# Batch searches across the zero tag

Against the batch program at `163ec2d`, prepared time fell by 12% to 13% on two-key clusters and about 35% on third-retry. Nine prepared comparisons and seven whole-process comparisons resolved faster. None resolved slower. The remaining comparisons leave room for regressions. Instruction counts rose on 68 of 78 map inputs and all 14 unrelated controls.

## Why the search changed

The [previous study](map_wrap.md) found that advancing through key zero helped wrapped clusters but slowed case `2`. The [C loop](kernels.c) tests presence separately and masks each increment. Metal Lang uses eight-byte slots and stores the index of zero in the header. The previous [batch reader](../../native/task/runtime.s) branched around that index and could keep trying a third slot for the rest of the batch. In case `2`, each cluster has two keys. Random misses kept the third probe active even in clusters far from the tag.

The new reader caches the wrapped successor of zero in R9D and selects it with conditional moves at both initial probes. Two occupied mismatches usually return control to the general scan. The exception requires at least eight slots and a tag at masked distance zero, one or two from home. Then the two mismatches and the tag fill the first three positions. The next two positions are distinct and untagged.

For distances zero and one the reader checks one more slot. At distance two it stops on a vacancy, or checks the slot beyond the next pair to decide whether to retry from home. A populated slot there suggests a longer cluster. A vacancy there says nothing about membership. The reader still compares the requested key with the two slots in order and retries an unresolved query. [Guarded tests](../../tests/maps.c) exercise all eight tag distances, the fifth key and missing keys. The [prefix proof](../../proofs/DirectMap.lean) assumes the probe route. It does not certify these instructions.

## Results

Cells show lower / unresolved / higher readings for the new batch program. Earlier is the previous Metal Lang batch image. The [comparison table](history/map_distance/comparisons.csv) includes all controls and intervals.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Batch | Earlier | 9 / 69 / 0 | 7 / 71 / 0 | 9 / 1 / 68 | 0 / 78 / 0 | 1 / 77 / 0 |
| Map | Batch | Clang | 70 / 6 / 2 | 78 / 0 / 0 | 56 / 1 / 21 | 0 / 78 / 0 | 78 / 0 / 0 |
| Map | Batch | GCC | 77 / 1 / 0 | 78 / 0 / 0 | 65 / 1 / 12 | 0 / 78 / 0 | 78 / 0 / 0 |
| Map | Batch | Rust | 78 / 0 / 0 | 78 / 0 / 0 | 74 / 1 / 3 | 38 / 40 / 0 | 78 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Against Clang, prepared work lost on distance-3 and gap-occupied. Distance-2, four-miss, third-empty, third-hit, wrap-far and wrap-tag remained open. Distance-3 was the only open case against GCC. All 78 process comparisons favored Metal Lang against each of the three peers on this host. No separate timing claim applies to the byte-identical scalar programs.

The batch process image grew from 13,142 to 13,246 bytes and the prepared image from 13,441 to 13,545. Cross compiler text grew by 105 bytes. Both layout and control flow changed. Peak memory differences against Earlier remained unresolved. Below are prepared time ratios and intervals, with values below one favoring the candidate.

| Caller | Input | Compared with | First schedule | Second schedule |
| --- | --- | --- | ---: | ---: |
| Batch | 2 | Earlier | 0.876 [0.855, 0.895] | 0.872 [0.853, 0.892] |
| Batch | 2 | Clang | 0.812 [0.796, 0.829] | 0.803 [0.784, 0.822] |
| Batch | third-hit | Earlier | 0.885 [0.843, 0.949] | 0.862 [0.840, 0.886] |
| Batch | third-hit | Clang | 0.998 [0.952, 1.055] | 0.979 [0.950, 1.006] |
| Batch | third-empty | Earlier | 0.780 [0.760, 0.799] | 0.781 [0.760, 0.817] |
| Batch | third-empty | Clang | 0.989 [0.938, 1.020] | 0.982 [0.954, 1.023] |
| Batch | third-retry | Earlier | 0.647 [0.622, 0.678] | 0.644 [0.621, 0.667] |
| Batch | third-retry | Clang | 0.904 [0.875, 0.954] | 0.897 [0.877, 0.925] |
| Batch | third-last | Earlier | 0.869 [0.848, 0.900] | 0.848 [0.823, 0.876] |
| Batch | third-last | Clang | 0.960 [0.940, 0.982] | 0.949 [0.925, 0.977] |
| Batch | distance-0 | Earlier | 1.009 [0.951, 1.064] | 0.991 [0.949, 1.016] |
| Batch | distance-0 | Clang | 0.394 [0.374, 0.412] | 0.387 [0.378, 0.397] |
| Batch | distance-1 | Earlier | 0.997 [0.948, 1.019] | 0.996 [0.969, 1.023] |
| Batch | distance-1 | Clang | 0.752 [0.736, 0.773] | 0.747 [0.726, 0.766] |
| Batch | distance-2 | Earlier | 1.007 [0.986, 1.039] | 1.002 [0.982, 1.033] |
| Batch | distance-2 | Clang | 0.986 [0.965, 1.015] | 0.982 [0.964, 1.000] |
| Batch | distance-3 | Earlier | 0.995 [0.962, 1.016] | 0.997 [0.978, 1.018] |
| Batch | distance-3 | Clang | 1.117 [1.087, 1.141] | 1.125 [1.104, 1.147] |
| Batch | wrap-tag | Earlier | 1.005 [0.979, 1.033] | 1.008 [0.973, 1.062] |
| Batch | wrap-tag | Clang | 0.965 [0.930, 0.995] | 0.981 [0.948, 1.038] |
| Batch | wrap-far | Earlier | 0.997 [0.974, 1.017] | 0.997 [0.975, 1.021] |
| Batch | wrap-far | Clang | 0.972 [0.944, 1.003] | 0.959 [0.936, 0.983] |
| Batch | edge-five | Earlier | 0.994 [0.962, 1.023] | 1.010 [0.986, 1.038] |
| Batch | edge-five | Clang | 0.756 [0.739, 0.774] | 0.753 [0.730, 0.773] |

## Rejected change

An [earlier implementation](history/map_distance/rejected/runtime.patch) tried four eligible slots at all three nearby tag positions. The [first comparison](history/map_distance/rejected/comparisons.csv) used 74 maps and the same 14 controls. It improved third-retry by about 40% but took 2.42 to 2.50 times as long on distance-0 and 1.27 to 1.28 times as long on distance-1. Distance-2 also regressed in whole-process time. That version was rejected. Its measurements remain separate from the revised run. A pilot with a stale miss value failed the reply check and was discarded.

## Method

The [collector](map_distance.py) retains all 70 prior map inputs. Four more place a live zero at distances zero through three from a five-key cluster's home and delay the fifth hit or miss until the final rows. Four-live and four-miss mix searches across four keys with the fourth present or absent. Gap-occupied puts an unrelated key beyond the vacancy. Long-run extends the cluster to 17 nonzero keys. A dictionary and the operation oracle must agree. Separate native checks compare 98 replies per caller, profile and architecture, including six boundary inputs.

The collector rebuilds both compilers from `163ec2d`, substituting only the candidate runtime. It checks prior, scalar, peer and duplicate hashes. It times only batch calls. One group compares Metal Lang, an identical copy, Earlier and Clang. The other compares Metal Lang, its copy, GCC and Rust. Both groups use two fresh seeded schedules with reversed executable assignment. Each input and mode has five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, lookup and reply construction. Process time adds launch, I/O and exit. Raw samples retain the historical candidate label Kern.

All 156,032 launches including 14,720 warmups passed output checks. A separate audit checked all orders and 2,208 paired geometric means. The [estimator](bounded_replay.py) takes the wider endpoints from individual blocks and groups of six consecutive blocks, with 1,324,800 draws per scheme for simultaneous 95% intervals across 552 comparisons per schedule. Both schedules and all order medians must agree. All 368 duplicate comparisons stayed unresolved. There is no correction across groups, pilots or revisions.

Each counter pass covers 3,312 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,752 KiB zero control and clear twice the 1,752 KiB calibration error between ranges. There were no major faults.

There were 514 host observations on CPU 10 on AC power with the performance profile. Median CPU utilization ranged from 15.4% to 18.9% and RAM use from 43.3% to 45.4%. All schedules and both counter passes recorded CPU pressure, increasing throttle counters and GPU throttling. Both Earlier schedules and both counter passes also recorded I/O pressure. All samples are retained. GPU and process visibility were partial, short processes can escape sampling and energy counters were missing or restricted. No wall power meter was available. Independent replication and acceptance scoring remain open.

## Reproduction

Use this study's revision with Python, NumPy, the recorded build tools, cached Cargo dependencies and AArch64 user emulation. Set `prior`, `work`, `reject`, `fresh` and `out` to separate unused absolute paths on disk. For new samples set `cpu` to an available logical CPU with another free for sampling. Counters need 4 KiB pages and permission to count user instructions.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_distance replay
python3 -m unittest evaluation.micro.test_map_distance
mkdir "$prior" "$reject"
git archive 163ec2d src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_distance build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_distance verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_map_distance
python3 tests/maps.py
python3 -m evaluation.micro.map_distance collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_distance export --work "$fresh" --archive "$out" --cpu "$cpu"
```

Replay the rejected implementation in a disposable export. Its archive includes the original collector, source difference, [programs](history/map_distance/rejected/programs.json) and [samples](history/map_distance/rejected/samples.xz).

```sh
git archive HEAD | tar -C "$reject" -xf -
cd "$reject"
r=evaluation/micro/history/map_distance/rejected
cp "$r/collector.py.txt" evaluation/micro/map_distance.py
cp "$prior/native/task/runtime.s" native/task/runtime.s
git apply --unidiff-zero "$r/runtime.patch"
python3 -m evaluation.micro.map_distance replay --archive "$r"
```

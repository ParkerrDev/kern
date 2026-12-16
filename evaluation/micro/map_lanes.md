# Reuse the comparison mask after wrapping

The x86-64 batch reader took 14% to 15% less prepared time on long-run than the previous build at `30b20ce`. It improved on eight of 82 map inputs during prepared work and seven over the whole process. Neither mode showed a resolved slowdown. The cost includes 32 extra executable bytes and higher instruction counts on 72 map inputs.

## Which work disappears

In [Clang's C implementation](kernels.c), presence is a separate field. Clang checks that field at 0x1e35 in the process image, then increments and masks the index at 0x1e45 and 0x1e48. [Metal Lang](../../native/task/runtime.s) packs keys and values into eight bytes per slot and stores the location of key zero separately. Its vector scan flags a lane if the key matches or its low word is zero. The latter may mean a vacancy or the tagged key.

An eight-slot group can select physical slot zero only at the start of a wrapped prefix. The original search started above zero, so the query cannot be key zero. When that first lane holds the zero tag, the previous build reread the slot and compared another group starting one slot later. The new build takes the existing mask from XMM0, clears its two low bits at file offset 0x132b and scans the remainder at 0x1330. A candidate in the other seven lanes must be untagged. An empty remaining mask resumes at slot eight, including when eight is the exclusive end.

The [Lean model](../../proofs/DirectMap.lean) proves that clearing the bit pair is equivalent to shifting right and back, and that scanning the resulting paired mask finds the next lane or returns eight. These proofs assume the lane encoding. [Guarded tests](../../tests/maps.c) exercise wrapped groups at home indices 8 through 31 with both zero and maximum payloads, including full-cycle misses. They test the executable separately from the model.

## Results

Cells count lower / unresolved / higher readings. Earlier is the batch executable at `30b20ce`. Other comprises 14 controls outside map lookup. The [full table](history/map_lanes/comparisons.csv) retains both schedules and all duplicate comparisons.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Batch | Earlier | 8 / 74 / 0 | 7 / 75 / 0 | 9 / 1 / 72 | 0 / 82 / 0 | 0 / 82 / 0 |
| Map | Batch | Clang | 74 / 7 / 1 | 82 / 0 / 0 | 61 / 1 / 20 | 0 / 82 / 0 | 80 / 2 / 0 |
| Map | Batch | GCC | 82 / 0 / 0 | 82 / 0 / 0 | 70 / 1 / 11 | 0 / 82 / 0 | 80 / 2 / 0 |
| Map | Batch | Rust | 82 / 0 / 0 | 82 / 0 / 0 | 80 / 1 / 1 | 43 / 39 / 0 | 80 / 2 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Prepared gains against Earlier covered distance-1, distance-2, gap-occupied, long-run and all four new inputs. Only gap-occupied remained unresolved over the whole process among these eight. Clang retained a prepared lead on distance-3. Four-miss, gap-occupied, third-empty, third-hit, third-last, wrap-far and wrap-tag stayed unresolved against Clang. The [previous comparison](map_distance.md) had found a loss on gap-occupied. Neither an open result nor a single favorable interval establishes parity.

The process executable grew from 13,246 to 13,278 bytes and the prepared executable from 13,545 to 13,577. Cross compiler text grew by 34 bytes. The scalar images remained identical. These counts include layout changes. The table below gives ratios of prepared times. Values below one favor the new batch reader.

| Caller | Input | Compared with | First schedule | Second schedule |
| --- | --- | --- | ---: | ---: |
| Batch | distance-1 | Earlier | 0.877 [0.860, 0.898] | 0.870 [0.849, 0.892] |
| Batch | distance-1 | Clang | 0.660 [0.649, 0.671] | 0.663 [0.649, 0.677] |
| Batch | distance-2 | Earlier | 0.939 [0.921, 0.958] | 0.939 [0.924, 0.958] |
| Batch | distance-2 | Clang | 0.928 [0.910, 0.950] | 0.913 [0.896, 0.930] |
| Batch | distance-3 | Earlier | 0.973 [0.921, 0.998] | 0.983 [0.964, 1.005] |
| Batch | distance-3 | Clang | 1.089 [1.054, 1.113] | 1.110 [1.079, 1.157] |
| Batch | gap-occupied | Earlier | 0.934 [0.918, 0.950] | 0.935 [0.919, 0.952] |
| Batch | gap-occupied | Clang | 0.982 [0.960, 1.005] | 0.990 [0.969, 1.027] |
| Batch | lane-seven | Earlier | 0.827 [0.788, 0.863] | 0.826 [0.809, 0.848] |
| Batch | lane-seven | Clang | 0.583 [0.565, 0.603] | 0.582 [0.567, 0.598] |
| Batch | lane-eight | Earlier | 0.881 [0.864, 0.900] | 0.892 [0.871, 0.916] |
| Batch | lane-eight | Clang | 0.603 [0.588, 0.624] | 0.603 [0.587, 0.618] |
| Batch | lane-nine | Earlier | 0.891 [0.868, 0.921] | 0.887 [0.863, 0.910] |
| Batch | lane-nine | Clang | 0.644 [0.632, 0.662] | 0.641 [0.627, 0.655] |
| Batch | lane-mix | Earlier | 0.842 [0.822, 0.866] | 0.848 [0.829, 0.868] |
| Batch | lane-mix | Clang | 0.591 [0.578, 0.605] | 0.595 [0.582, 0.609] |
| Batch | edge-five | Earlier | 0.989 [0.950, 1.021] | 0.984 [0.945, 1.013] |
| Batch | edge-five | Clang | 0.761 [0.746, 0.778] | 0.745 [0.724, 0.765] |
| Batch | long-run | Earlier | 0.848 [0.826, 0.862] | 0.857 [0.841, 0.878] |
| Batch | long-run | Clang | 0.688 [0.670, 0.703] | 0.696 [0.681, 0.711] |

## Method

The [collector](map_lanes.py) retains 78 map inputs and adds four cases that insert a zero at slot zero and start a cluster at the last slot. A missing first query enters the general search. Lane-mix cycles hits across home and the next seven eligible slots. Lane-seven and lane-eight stop on vacancies at slots seven and eight. Lane-nine finds a key in the second group. Each case also includes randomized lookups. A dictionary and the operation oracle must agree. Separate native checks cover 102 replies per caller, architecture and profile. Exploratory timings, including slower scalar and vector alternatives, are excluded.

The collector rebuilds both compilers from `30b20ce`, substituting only the candidate runtime. It checks prior, scalar, peer and duplicate hashes. It times only batch calls. One group compares Metal Lang, an identical copy, Earlier and Clang. The other compares Metal Lang, its copy, GCC and Rust. Both groups use two fresh seeded schedules with reversed executable assignment. Each input and mode has five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, lookup and reply construction. Process time adds launch, I/O and exit. Raw samples retain the historical candidate label Kern.

All 162,816 launches including 15,360 warmups passed output checks. A separate audit checked all orders and 2,304 paired geometric means. The [estimator](bounded_replay.py) takes the wider endpoints from individual blocks and groups of six consecutive blocks, with 1,382,400 draws per scheme for simultaneous 95% intervals across 576 comparisons per schedule. Both schedules and all order medians must agree. All 384 duplicate comparisons stayed unresolved. There is no correction across groups, pilots or revisions.

Each counter pass covers 3,456 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,624 KiB zero control and clear twice the 1,688 KiB calibration error between ranges. There were no major faults.

There were 510 host observations on CPU 10 on AC power with the performance profile. Median CPU utilization ranged from 9.9% to 14.1% and RAM use from 43.2% to 46.4%. All schedules and both counter passes recorded CPU pressure, increasing throttle counters and GPU throttling. All four schedules and both counter passes also recorded I/O pressure. One peer collection was interrupted by signal 15 before a complete schedule was written. The two finished baseline schedules were retained and only the peer group restarted with its original seeds. All samples from complete schedules are included. System memory pressure rose during subsequent analysis. GPU and process visibility were partial, short processes can escape sampling and energy counters were missing or restricted. No wall power meter was available. Independent replication and acceptance scoring remain open.

## Reproduction

Use this study's revision with Python, NumPy, the recorded build tools, cached Cargo dependencies and AArch64 user emulation. Set `prior`, `work`, `fresh` and `out` to separate unused absolute paths on disk. For new samples set `cpu` to an available logical CPU with another free for sampling. Counters need 4 KiB pages and permission to count user instructions.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_lanes replay
python3 -m unittest evaluation.micro.test_map_lanes
mkdir "$prior"
git archive 30b20ce src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_lanes build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_lanes verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_map_lanes
python3 tests/maps.py
python3 -m evaluation.micro.map_lanes collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_lanes export --work "$fresh" --archive "$out" --cpu "$cpu"
```

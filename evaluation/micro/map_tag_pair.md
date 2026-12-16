# Keep probing around a displaced zero key

On distance-3 the x86-64 batch reader took about 16% less prepared time than Metal Lang at `106b32e` and 7% less than Clang. The [previous study](map_lanes.md) found a loss against Clang there. Across 86 map inputs the new build improved four times against the prior reader in each timing mode. The other 82 comparisons were unresolved. Instruction counts increased on three inputs.

## Why the prior search restarted

In the prepared [Clang build](kernels.c), the lookup tests presence at 0x1ee5 and compares the key at 0x1ef0. A mismatch advances the slot index. In the [Metal Lang reader](../../native/task/runtime.s), the low half of each eight-byte slot holds the key. A zero there means a vacancy unless the header marks that slot as the live zero key. The previous batch reader made two unsuccessful probes, then jumped from 0x12a6 to 0x111b to begin again at home if the tag was more than two slots away. That also moved the rest of the batch into the general search.

For tables with at least eight slots, a tag at distance two or three leaves exactly one other slot at those offsets. The new reader checks it first. A vacancy ends the search. Otherwise it loads offset four and selects the first slot on a match or the second on a mismatch with a conditional move at 0x12c6. If the selected key is occupied and different, the general search retries from home. A later tag still takes the general path. The implementation removes the old load of offset five that checked occupancy beyond the pair.

The [model proof](../../proofs/DirectMap.lean) shows which two offsets remain and that both stay distinct from the tag and each other after wrapping. It assumes the stated distance from home. [Guarded tests](../../tests/maps.c) move the zero key through all eight positions in a small table. They check both distances, vacancies, full tables and values of zero and 0xffffffff. The executable and the model are checked separately.

## Results

Cells count lower / unresolved / higher readings. Earlier is the batch executable at `106b32e`. Other comprises 14 controls outside map lookup. The [full table](history/map_tag_pair/comparisons.csv) retains both schedules and all duplicate comparisons.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Batch | Earlier | 4 / 82 / 0 | 4 / 82 / 0 | 37 / 46 / 3 | 0 / 86 / 0 | 0 / 86 / 0 |
| Map | Batch | Clang | 79 / 7 / 0 | 86 / 0 / 0 | 64 / 0 / 22 | 0 / 86 / 0 | 86 / 0 / 0 |
| Map | Batch | GCC | 86 / 0 / 0 | 86 / 0 / 0 | 77 / 0 / 9 | 0 / 86 / 0 | 86 / 0 / 0 |
| Map | Batch | Rust | 86 / 0 / 0 | 86 / 0 / 0 | 84 / 0 / 2 | 46 / 40 / 0 | 86 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Distance-3, pair-inside, pair-vacant and pair-wrap improved in both modes against Earlier. Compared with Clang, the distance-3 result is close to the decision boundary in one schedule. Prepared times for four-miss, pair-vacant, pair-wrap, third-empty, third-hit, wrap-far and wrap-tag were unresolved. In particular, pair-vacant took 6.5% to 7.8% longer by point estimate than Clang and only one interval excluded one. The two schedules do not establish a tie. Inputs 33, long-run and pair-retry executed more instructions than Earlier.

The process image shrank from 13,278 to 13,270 bytes and the prepared image from 13,577 to 13,569. Cross compiler text shrank by nine bytes. The scalar images stayed identical. The ratios below compare prepared times. Values below one favor the new batch reader.

| Caller | Input | Compared with | First schedule | Second schedule |
| --- | --- | --- | ---: | ---: |
| Batch | distance-1 | Earlier | 0.990 [0.971, 1.009] | 1.001 [0.970, 1.040] |
| Batch | distance-1 | Clang | 0.650 [0.640, 0.662] | 0.651 [0.629, 0.684] |
| Batch | distance-2 | Earlier | 0.977 [0.956, 0.994] | 0.971 [0.943, 1.001] |
| Batch | distance-2 | Clang | 0.894 [0.869, 0.916] | 0.904 [0.877, 0.938] |
| Batch | distance-3 | Earlier | 0.839 [0.803, 0.858] | 0.841 [0.821, 0.863] |
| Batch | distance-3 | Clang | 0.934 [0.909, 0.999] | 0.932 [0.909, 0.955] |
| Batch | gap-occupied | Earlier | 0.971 [0.950, 0.990] | 0.986 [0.958, 1.019] |
| Batch | gap-occupied | Clang | 0.959 [0.933, 0.980] | 0.959 [0.908, 0.999] |
| Batch | pair-inside | Earlier | 0.732 [0.718, 0.746] | 0.729 [0.707, 0.753] |
| Batch | pair-inside | Clang | 0.849 [0.832, 0.865] | 0.848 [0.825, 0.877] |
| Batch | pair-wrap | Earlier | 0.795 [0.775, 0.813] | 0.798 [0.780, 0.814] |
| Batch | pair-wrap | Clang | 0.997 [0.980, 1.014] | 1.006 [0.983, 1.029] |
| Batch | pair-vacant | Earlier | 0.752 [0.732, 0.772] | 0.731 [0.705, 0.755] |
| Batch | pair-vacant | Clang | 1.078 [0.991, 1.123] | 1.065 [1.012, 1.135] |
| Batch | pair-retry | Earlier | 1.004 [0.970, 1.057] | 1.001 [0.938, 1.038] |
| Batch | pair-retry | Clang | 0.684 [0.666, 0.716] | 0.682 [0.660, 0.699] |
| Batch | four-miss | Earlier | 0.980 [0.958, 1.003] | 0.977 [0.954, 0.999] |
| Batch | four-miss | Clang | 0.990 [0.967, 1.013] | 0.983 [0.960, 1.011] |
| Batch | third-empty | Earlier | 0.988 [0.949, 1.026] | 1.000 [0.963, 1.040] |
| Batch | third-empty | Clang | 0.977 [0.929, 1.049] | 0.986 [0.957, 1.021] |
| Batch | third-retry | Earlier | 0.981 [0.966, 0.998] | 0.975 [0.934, 1.010] |
| Batch | third-retry | Clang | 0.861 [0.843, 0.880] | 0.880 [0.844, 0.911] |
| Batch | long-run | Earlier | 0.998 [0.981, 1.020] | 0.999 [0.973, 1.030] |
| Batch | long-run | Clang | 0.673 [0.599, 0.696] | 0.686 [0.646, 0.713] |

## Method

The [collector](map_tag_pair.py) retains the [previous 82 map inputs](map_lanes.md) and adds four. Pair-inside and pair-wrap displace the zero key to slots three and two. The latter starts at the last slot. Pair-vacant leaves a hole before the tag with an unrelated key beyond it. Pair-retry includes a long collision chain and missing queries that force the general search. A dictionary and the operation oracle must agree. Separate native checks cover 106 replies per caller, architecture and profile.

Exploratory runs guided the branch order and are excluded from the results. In one 24-block screen, a smaller variant that branched on the selected key took about 16% more prepared time on four-miss and gap-occupied than the previous reader. The selected version uses conditional moves to validate the selected key. Reusing these cases during tuning limits generalization.

The collector rebuilds both compilers from `106b32e`, substituting only the candidate runtime. It checks prior, scalar, peer and duplicate hashes. It times only batch calls. One group compares Metal Lang, an identical copy, Earlier and Clang. The other compares Metal Lang, its copy, GCC and Rust. Both groups use two fresh seeded schedules with reversed executable assignment. Each input and mode has five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, lookup and reply construction. Process time adds launch, I/O and exit. Raw samples retain the historical candidate label Kern.

All 169,600 launches including 16,000 warmups passed output checks. A separate audit checked all orders and 2,400 paired geometric means. The [estimator](bounded_replay.py) takes the wider endpoints from individual blocks and groups of six consecutive blocks, with 1,440,000 draws per scheme for simultaneous 95% intervals across 600 comparisons per schedule. Both schedules and all order medians must agree. All 400 duplicate comparisons stayed unresolved. There is no correction across groups, pilots or revisions.

Each counter pass covers 3,600 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,752 KiB zero control and clear twice the 1,752 KiB calibration error between ranges. There were no major faults.

The four timing schedules contributed 522 host observations on CPU 10 on AC power with the performance profile. Median CPU utilization ranged from 9.1% to 13.9% and RAM use from 32.3% to 33.9%. Both counter passes and all four schedules recorded CPU and I/O pressure, increasing throttle counters and GPU throttling. Process and GPU visibility were partial. Short processes may escape sampling. Energy counters were missing or restricted and no wall power meter was available. Independent replication and acceptance scoring remain open.


## Reproduction

Use this study's revision with Python, NumPy, the recorded build tools, cached Cargo dependencies and AArch64 user emulation. Set `prior`, `work`, `fresh` and `out` to separate unused absolute paths on disk. For new samples set `cpu` to an available logical CPU with another free for sampling. Counters need 4 KiB pages and permission to count user instructions.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_tag_pair replay
python3 -m unittest evaluation.micro.test_map_tag_pair
mkdir "$prior"
git archive 106b32e src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_tag_pair build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_tag_pair verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_map_tag_pair
python3 tests/maps.py
python3 -m evaluation.micro.map_tag_pair collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_tag_pair export --work "$fresh" --archive "$out" --cpu "$cpu"
```

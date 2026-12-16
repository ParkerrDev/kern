# Reuse a repeated column in map queries

On pair-vacant, the x86-64 batch reader took 17% to 19% less prepared time than the previous build at `9325f1b` and 10% to 15% less than Clang. On the same input, instructions fell from about 5.55 million to 3.58 million. Across 90 map inputs, prepared time improved on nine and whole-process time on three relative to the previous build. The remaining timings were unresolved. The larger executable increased instruction counts on 79 map inputs.

## Two lookups per row

The [C baseline](kernels.c) reads two keys together, then probes for each. In the prepared Clang image the key comparison at 0x1ef0 leads to another slot on mismatch. The [previous Metal Lang reader](map_tag_pair.md) also probed every key when collisions displaced entries. Repeating even a short search for the same key in every row can dominate the work.

The new [x86-64 reader](../../native/task/runtime.s) checks for two keys per row, at least two rows, a displaced map and a live zero key. It compares the first two rows' second keys at 0x13f2. If they match, it computes both replies to the first row using the normal short search. No input can overlap the destination. All rows query the same immutable map.

While both keys still match, the comparison at 0x1360 permits copying ten bytes. After the first key changes, the comparison at 0x1392 checks just the second key. On a match the store at 0x1397 copies the last eight bytes. Looking up the first key then replaces bytes zero through four, overwriting all three overlapping bytes. A new second key ends reuse before that row. A switch to general probing during a partial row retries both keys. During the initial row it retries just the pending keys.

The [Lean model](../../proofs/DirectMap.lean) proves the byte overlap identity, the bounds on input and output and the stride calculation. The proof assumes valid encoded replies. Separate [guarded tests](../../tests/maps.c) vary the length of the repeated prefix, the row that changes the second key, and the row that forces the general search. They cover one to nine rows, strides from eight through nineteen, a missing key and zero and maximum payloads.

## Results

Cells count lower / unresolved / higher readings. Earlier is the batch executable at `9325f1b`. Other comprises 14 controls outside map lookup. The [full table](history/map_column/comparisons.csv) retains both schedules and all duplicate comparisons.

| Inputs | Metal Lang caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Batch | Earlier | 9 / 81 / 0 | 3 / 87 / 0 | 10 / 1 / 79 | 0 / 90 / 0 | 0 / 89 / 1 |
| Map | Batch | Clang | 86 / 4 / 0 | 88 / 2 / 0 | 72 / 0 / 18 | 0 / 90 / 0 | 90 / 0 / 0 |
| Map | Batch | GCC | 90 / 0 / 0 | 90 / 0 / 0 | 81 / 0 / 9 | 0 / 90 / 0 | 90 / 0 / 0 |
| Map | Batch | Rust | 90 / 0 / 0 | 90 / 0 / 0 | 88 / 0 / 2 | 51 / 39 / 0 | 90 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Prepared gains against Earlier covered pair-vacant, repeat-hole, repeat-switch, tag-break, tag-displaced and all four third-slot inputs. Only pair-vacant, third-empty and third-last also improved over the whole process. Neither repeat-change nor repeat-fallback had a resolved difference against Earlier. Increases in measured instructions spanned 53 to 101 per process across 79 map inputs and all 14 other controls. On four-live the new program recorded 701 minor faults against 699 to 700 for Earlier.

Clang comparisons stayed unresolved on four-miss, gap-occupied, pair-wrap and wrap-tag during prepared work, and on distance-2 and gap-occupied over the whole process. Both latter comparisons had favored the previous version against Clang in the [tagged pair study](map_tag_pair.md). The current paired comparison with Earlier found no resolved slowdown on those inputs. An unresolved outcome leaves the difference unknown.

The process executable grew from 13,270 to 13,486 bytes and the prepared executable from 13,569 to 13,785. Cross compiler text grew by 215 bytes. The scalar images stayed identical. The ratios below compare prepared times. Values below one favor the new batch reader.

| Caller | Input | Compared with | First schedule | Second schedule |
| --- | --- | --- | ---: | ---: |
| Batch | repeat-hole | Earlier | 0.726 [0.690, 0.760] | 0.710 [0.663, 0.752] |
| Batch | repeat-hole | Clang | 0.468 [0.447, 0.491] | 0.459 [0.440, 0.483] |
| Batch | repeat-switch | Earlier | 0.862 [0.837, 0.889] | 0.859 [0.835, 0.887] |
| Batch | repeat-switch | Clang | 0.586 [0.570, 0.601] | 0.577 [0.562, 0.594] |
| Batch | repeat-change | Earlier | 1.013 [0.989, 1.050] | 1.001 [0.981, 1.022] |
| Batch | repeat-change | Clang | 0.906 [0.880, 0.941] | 0.898 [0.873, 0.922] |
| Batch | repeat-fallback | Earlier | 0.968 [0.923, 1.002] | 0.994 [0.972, 1.015] |
| Batch | repeat-fallback | Clang | 0.668 [0.653, 0.686] | 0.672 [0.658, 0.687] |
| Batch | pair-vacant | Earlier | 0.828 [0.805, 0.873] | 0.808 [0.791, 0.824] |
| Batch | pair-vacant | Clang | 0.896 [0.867, 0.931] | 0.851 [0.708, 0.898] |
| Batch | third-hit | Earlier | 0.777 [0.758, 0.797] | 0.779 [0.758, 0.803] |
| Batch | third-hit | Clang | 0.762 [0.736, 0.785] | 0.757 [0.738, 0.784] |
| Batch | third-empty | Earlier | 0.837 [0.817, 0.861] | 0.831 [0.814, 0.849] |
| Batch | third-empty | Clang | 0.813 [0.788, 0.840] | 0.812 [0.789, 0.831] |
| Batch | third-retry | Earlier | 0.796 [0.775, 0.825] | 0.778 [0.751, 0.824] |
| Batch | third-retry | Clang | 0.688 [0.666, 0.721] | 0.674 [0.638, 0.720] |
| Batch | third-last | Earlier | 0.788 [0.771, 0.807] | 0.789 [0.763, 0.827] |
| Batch | third-last | Clang | 0.743 [0.726, 0.762] | 0.745 [0.721, 0.775] |
| Batch | tag-break | Earlier | 0.902 [0.861, 0.938] | 0.876 [0.836, 0.910] |
| Batch | tag-break | Clang | 0.747 [0.719, 0.781] | 0.681 [0.469, 0.748] |
| Batch | tag-displaced | Earlier | 0.777 [0.744, 0.813] | 0.749 [0.706, 0.785] |
| Batch | tag-displaced | Clang | 0.630 [0.600, 0.662] | 0.630 [0.607, 0.654] |
| Batch | wrap-tag | Earlier | 1.001 [0.981, 1.026] | 1.012 [0.973, 1.092] |
| Batch | wrap-tag | Clang | 0.988 [0.965, 1.015] | 0.998 [0.971, 1.070] |
| Batch | pair-wrap | Earlier | 1.010 [0.988, 1.032] | 0.972 [0.784, 1.025] |
| Batch | pair-wrap | Clang | 1.009 [0.991, 1.026] | 1.001 [0.987, 1.016] |
| Batch | four-miss | Earlier | 1.003 [0.987, 1.019] | 1.012 [0.988, 1.061] |
| Batch | four-miss | Clang | 0.993 [0.957, 1.018] | 0.996 [0.958, 1.026] |
| Batch | distance-3 | Earlier | 1.025 [1.008, 1.043] | 1.003 [0.910, 1.036] |
| Batch | distance-3 | Clang | 0.947 [0.931, 0.963] | 0.950 [0.932, 0.969] |

## Method

The [collector](map_column.py) retains 86 map inputs and adds four. Repeat-hole keeps both keys fixed and the second key absent. Repeat-switch changes the first column after 16,384 rows and randomizes the second after 49,152. Repeat-change breaks the pattern immediately after the first two rows. Repeat-fallback introduces a long first-column search halfway through a run of repeated zero keys in the second column. A dictionary and the operation oracle must agree. Separate native checks cover 110 replies per caller, architecture and profile.

Exploratory runs informed the selection and are excluded from the table. Always fetching two slots increased prepared time on tag-first by about 20% in a 24-block pilot. Another version slowed tag-displaced when both keys repeated. A prototype also changed an unrelated direct lookup and failed the zero1 reply check. The direct path was restored before measurement. Prior exposure to these inputs limits generalization.

The collector rebuilds both compilers from `9325f1b`, substituting only the candidate runtime. It checks prior, scalar, peer and duplicate hashes. It times only batch calls. One group compares Metal Lang, an identical copy, Earlier and Clang. The other compares Metal Lang, its copy, GCC and Rust. Both groups use two fresh seeded schedules with reversed executable assignment. Each input and mode has five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, lookup and reply construction. Process time adds launch, I/O and exit. Raw samples retain the historical candidate label Kern.

All 176,384 launches including 16,640 warmups passed output checks. A separate audit checked all orders and 2,496 paired geometric means. The [estimator](bounded_replay.py) takes the wider endpoints from individual blocks and groups of six consecutive blocks, with 1,497,600 draws per scheme for simultaneous 95% intervals across 624 comparisons per schedule. Both schedules and all order medians must agree. All 416 duplicate comparisons stayed unresolved. There is no correction across groups, pilots or revisions.

Each counter pass covers 3,744 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,624 KiB zero control and clear twice the 1,736 KiB calibration error between ranges. There were no major faults.

The four schedules contributed 632 host observations on CPU 10 on AC power with the performance profile. Median CPU utilization ranged from 13.4% to 29.1% and RAM use from 36.6% to 39.2%. All schedules and both counter passes recorded CPU and I/O pressure, increasing throttle counters and GPU throttling. Process and GPU visibility were partial. Short processes may escape sampling. Energy counters were missing or restricted and no wall power meter was available. Independent replication and acceptance scoring remain open.

The repository changed its public name during this work. The original source revision and historical compiler names in the archive remain pinned. Both callers in both modes reproduced the measured bytes after integration. The [rebuild helper](map_column_build.py) transfers just the map reader into the prior runtime because a separate decimal change landed during measurement. The collector checks the resulting source digest before compilation.


## Reproduction

Use this study's revision with Python, NumPy, the recorded build tools, cached Cargo dependencies and AArch64 user emulation. Set `prior`, `work`, `fresh` and `out` to separate unused absolute paths on disk. For new samples set `cpu` to an available logical CPU with another free for sampling. Counters need 4 KiB pages and permission to count user instructions.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_column replay
python3 -m unittest evaluation.micro.test_map_column
mkdir "$prior"
git archive 9325f1b src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_column_build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_column verify --work "$work"
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_column
python3 tests/maps.py
python3 -m evaluation.micro.map_column_build --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_column export --work "$fresh" --archive "$out" --cpu "$cpu"
```

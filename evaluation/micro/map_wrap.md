# Map probes across the zero tag

On the two wraparound cases that previously lost to both C builds, the new x86-64 batch program took about 21% less prepared time on wrap-tag and 27% less on wrap-far than its predecessor. It beat GCC on both and Clang on wrap-far. Wrap-tag remained unresolved against Clang. Case `2` regressed against the previous batch program. Clang won all four new prepared cases.

## The two paths

The [C implementation](kernels.c) stores presence separately from the key in a 12-byte slot. In the Clang process image the lookup checks presence at 0x1e35, increments the index at 0x1e45 and masks it at 0x1e48. Metal Lang stores a key and value in eight bytes. A separate index identifies the slot holding key zero, even if its value is also zero. Treating that slot as vacant can hide later keys.

Both Metal Lang callers use [bulk writes](../../native/task/runtime.s). When the predicted slot one past home is the zero tag, the new x86-64 writer tries its successor. In the batch process image the tag check at 0xce0 precedes a masked increment. Only an exact nonzero key match at 0xce8 allows replacement. A miss returns to the normal search from home, preserving insertion order and the prefix committed before a full-table error.

For batch queries on displaced maps with a live tag, two occupied mismatches used to send the rest of the batch to the general search. The branch at 0x1109 now tries a third slot at 0x1290. It skips the zero tag, wraps the index at capacity and tests for a match or vacancy. Another occupied mismatch retries the current query from home. The [scalar caller](kernels.kn) keeps its existing reader. The [proofs](../../proofs/DirectMap.lean) cover matching replacements and prefixes of occupied mismatches on the probe route. [Guarded tests](../../tests/maps.c) check actual code and buffer boundaries.

## Results

Cells count lower / unresolved / higher readings for Metal Lang. Prior and Earlier refer to the scalar and batch callers at `2246b50`. Other covers 14 inputs outside the map operation. The [full table](history/map_wrap/comparisons.csv) retains both schedules, controls and counter ranges.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 2 / 67 / 1 | 2 / 68 / 0 | 2 / 0 / 68 | 0 / 70 / 0 | 0 / 70 / 0 |
| Map | Slop | Clang | 48 / 3 / 19 | 65 / 5 / 0 | 21 / 0 / 49 | 0 / 70 / 0 | 70 / 0 / 0 |
| Map | Slop | GCC | 61 / 4 / 5 | 68 / 2 / 0 | 24 / 0 / 46 | 0 / 70 / 0 | 70 / 0 / 0 |
| Map | Slop | Rust | 70 / 0 / 0 | 70 / 0 / 0 | 53 / 0 / 17 | 31 / 39 / 0 | 70 / 0 / 0 |
| Map | Batch | Earlier | 6 / 63 / 1 | 5 / 64 / 1 | 7 / 0 / 63 | 0 / 70 / 0 | 0 / 69 / 1 |
| Map | Batch | Clang | 64 / 2 / 4 | 69 / 1 / 0 | 58 / 0 / 12 | 0 / 70 / 0 | 68 / 2 / 0 |
| Map | Batch | GCC | 68 / 1 / 1 | 70 / 0 / 0 | 63 / 0 / 7 | 0 / 70 / 0 | 68 / 2 / 0 |
| Map | Batch | Rust | 70 / 0 / 0 | 70 / 0 / 0 | 69 / 0 / 1 | 31 / 39 / 0 | 68 / 2 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 13 / 1 |
| Other | Slop | Clang | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 13 / 1 |
| Other | Batch | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 10 / 4 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Compared with the previous batch program, prepared time fell on third-hit, third-empty, third-last, wrap-tag, wrap-far and zero-deep. Five of those gains also resolved for whole processes. Zero-deep remained open there. Case `2` took 15% to 16% longer during prepared work and 9% to 10% longer for whole processes. Against Clang, zero-update and wrap-tag remained open in prepared work. Against GCC, third-empty remained open and third-retry lost. Edge-five and edge-nine remained open against the preceding Metal Lang build.

Scalar prepared time fell about 14% on both wrap cases and rose about 4% on zero-deep. Only the gains resolved for whole processes. Clang still won 19 prepared scalar cases, including both wraps. Neither caller showed a clear time change on unrelated inputs against the previous build.

The table gives ratios of prepared batch time and simultaneous intervals within each schedule. Values below one favor the new program.

| Batch input | Against | First schedule | Second schedule |
| --- | --- | ---: | ---: |
| wrap-tag | Earlier | 0.789 [0.770, 0.810] | 0.784 [0.761, 0.807] |
| wrap-tag | Clang | 0.988 [0.969, 1.011] | 0.973 [0.950, 0.995] |
| wrap-tag | GCC | 0.869 [0.839, 0.911] | 0.863 [0.834, 0.893] |
| wrap-far | Earlier | 0.732 [0.715, 0.748] | 0.723 [0.708, 0.738] |
| wrap-far | Clang | 0.970 [0.940, 0.996] | 0.951 [0.912, 0.982] |
| wrap-far | GCC | 0.845 [0.812, 0.871] | 0.855 [0.825, 0.891] |
| third-hit | Earlier | 0.762 [0.745, 0.779] | 0.768 [0.756, 0.781] |
| third-hit | Clang | 1.149 [1.116, 1.179] | 1.154 [1.130, 1.177] |
| third-hit | GCC | 0.935 [0.908, 0.964] | 0.925 [0.899, 0.960] |
| third-empty | Earlier | 0.783 [0.767, 0.801] | 0.781 [0.763, 0.799] |
| third-empty | Clang | 1.270 [1.239, 1.300] | 1.266 [1.232, 1.298] |
| third-empty | GCC | 1.002 [0.972, 1.035] | 1.006 [0.958, 1.039] |
| third-retry | Earlier | 1.014 [0.977, 1.039] | 1.026 [0.991, 1.055] |
| third-retry | Clang | 1.377 [1.316, 1.429] | 1.377 [1.340, 1.420] |
| third-retry | GCC | 1.145 [1.113, 1.171] | 1.155 [1.127, 1.200] |
| third-last | Earlier | 0.766 [0.748, 0.789] | 0.763 [0.745, 0.778] |
| third-last | Clang | 1.121 [1.070, 1.175] | 1.116 [1.092, 1.138] |
| third-last | GCC | 0.922 [0.897, 0.946] | 0.905 [0.881, 0.928] |
| edge-five | Earlier | 0.970 [0.938, 1.006] | 0.986 [0.955, 1.047] |
| edge-five | Clang | 0.760 [0.742, 0.783] | 0.764 [0.735, 0.802] |
| edge-five | GCC | 0.565 [0.545, 0.581] | 0.560 [0.542, 0.581] |
| edge-nine | Earlier | 0.991 [0.967, 1.016] | 0.993 [0.970, 1.018] |
| edge-nine | Clang | 0.768 [0.742, 0.790] | 0.768 [0.742, 0.788] |
| edge-nine | GCC | 0.647 [0.626, 0.677] | 0.647 [0.623, 0.672] |

## Costs

The scalar process image grew from 12,814 to 12,834 bytes and the prepared image from 13,113 to 13,133. Batch images grew from 13,082 to 13,142 and from 13,381 to 13,441 respectively. Cross compiler text grew by 60 bytes. Branch placement and layout changed alongside the instruction sequences.

On wrap-far, minimum user instructions fell from 8,381,665 to 4,670,948 for batch lookup. Clang used 5,005,991. On third-hit, the new batch program used 5,090,507 against 10,988,297 previously and 5,747,368 for Clang. Despite its lower count it took about 15% longer than Clang. On third-retry the minimum rose from 10,947,564 to 10,960,694, well above Clang at 6,611,176.

The scalar program used more instructions on 68 map inputs and the batch program on 63. Both counts rose on all 14 unrelated inputs. The batch program incurred more minor faults on map case `62` and integer_parse-4096. The scalar program incurred more on byte_copy-4096. No peak RSS difference resolved against either predecessor.

## Method

The [collector](map_wrap.py) rebuilds both compilers from `2246b50`, changing only the native task runtime for the candidate. It checks the previous Metal Lang images and all peer images against the [tag study](history/map_tag/programs.json). Metal Lang uses `--io --no-solver --target x86_64 --opt`, Clang and GCC compile C17 at `-O3`, and Rust uses the locked release profile. Representations and allocation strategies differ.

Seven exploratory rounds are excluded. Trying home directly after a zero replacement hurt tag-break. Inlining the third probe hurt edge-five. The selected version keeps that probe outside the general search loop. The earlier edge-five and edge-nine regressions against `b4e052a` remain separate from this comparison.

Four new cases join 66 earlier maps and 14 controls. Each starts at the penultimate slot, occupies the last slot and puts zero at slot zero. The third eligible slot holds the requested key in third-hit and is vacant in third-empty. A separate collision keeps displacement active in third-empty. Third-retry asks for the fourth key in the first pair, while third-last delays that request until the final pair. A dictionary and the [operation oracle](oracle.py) must agree on every reply.

Prepared time includes synchronization, insertion, lookup and reply construction. Process time also includes launch, I/O and exit. Every launch must return all expected bytes with empty diagnostics and success. The [logs](history/map_wrap/samples.xz) contain 284,928 launches including 26,880 warmups. For each caller one group runs the candidate, its identical copy, its baseline and Clang. The other runs the candidate, its copy, GCC and Rust. Each group has two seeded schedules with reversed assignment to equal-length executable names. Each input and mode gets five warmups and all 24 orders twice per schedule. Raw logs retain the earlier candidate label `Kern`.

The [replay](writer_results.py) computes geometric means of paired ratios. The [estimator](bounded_replay.py) uses the wider endpoints from resampling individual blocks and consecutive groups of six. Each scheme uses 1,209,600 draws for simultaneous 95% intervals across 504 comparisons within each schedule. Both schedules and all order-specific medians must agree on direction. Separation between identical copies in either group leaves all timings for that caller, input and mode unresolved. No correction spans groups, pilots or revisions.

Separate [counter passes](stride_counts.py) each cover 3,024 executions and 48 builds, with four readings in alternating order. User instructions require a nonmultiplexed counter. Instructions and minor faults require disjoint ranges and overlapping duplicate readings. Only the [native launcher](../observe/meter.c) supplies peak RSS comparisons.

The memory launcher recorded no major faults. Peak RSS requires overlapping duplicate readings, every reading above the zero control maximum of 1,624 KiB and a gap exceeding twice the maximum calibration error of 1,736 KiB. This diagnostic threshold limits resolution. All 672 identical-copy timing comparisons stayed unresolved. A separate pass checked all output digests, order counts and 4,032 geometric means.

The eight schedules recorded 925 observations on logical CPU 10 on AC power with the performance profile. Median system CPU utilization ranged from 10.6% to 14.8% and median RAM use from 40.1% to 43.7%. All schedules recorded CPU and I/O pressure, increasing throttle counters and GPU throttling. The first also recorded memory pressure and a sampling gap. Both counter passes recorded I/O pressure and throttling. The instruction pass recorded a sampling gap. All launches are included. An interruption during analysis required rebuilding the report from the saved samples and counters. GPU and process visibility were partial, short processes can escape sampling, energy counters were missing or restricted and there was no wall power meter. These local results leave independent replication, energy comparisons and acceptance scoring open.

## Reproduction

Use the revision introducing this study, Python and NumPy. Rebuilding requires the recorded tools and offline Cargo dependencies. Set `study`, `prior`, `work`, `fresh` and `out` to unused absolute paths on disk. The native comparisons need AArch64 user emulation.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_wrap replay
python3 -m unittest evaluation.micro.test_map_wrap
mkdir "$prior" "$study"
git archive HEAD | tar -C "$study" -xf -
git archive 2246b50 src native Makefile | tar -C "$prior" -xf -
(cd "$study" && python3 -m evaluation.micro.map_wrap build --work "$work" --prior "$prior")
python3 -m evaluation.micro.map_wrap verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_map_wrap
python3 tests/maps.py
```

For new measurements choose a logical CPU `cpu` and leave another available for sampling. The counter passes require 4 KiB pages and permission to count user instructions. Compiler verification strips debug records containing build paths. Task images must match in full.

```sh
(cd "$study" && python3 -m evaluation.micro.map_wrap collect --work "$fresh" --prior "$prior" --cpu "$cpu")
python3 -m evaluation.micro.map_wrap export --work "$fresh" --archive "$out" --cpu "$cpu"
```

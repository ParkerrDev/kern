# Starting the four-slot map scan after two probes

The x86-64 scalar map program shrank by 84 bytes. Against `dc733f4`, prepared time fell on 20 of 94 map inputs, rose on four and remained unresolved on 70. Whole-process time fell on ten and was unresolved on 84. **Clang still won 29 prepared comparisons.** These results concern scalar lookups. The batch program stayed byte-identical.

## What changed

In [Clang's C source](kernels.c), the search checks a separate presence byte, compares the key and masks the incremented slot index. The process image does this at file offsets 0x1e35, 0x1e40 and 0x1e48. Clang has a short scalar path across the table boundary. Metal packs the key and value into eight bytes and records the index of key zero separately. The [previous reader](map_quads.md) checked up to three slots individually before scanning a group of four.

The [new reader](../../native/task/runtime.s) checks two. After the first increment the index cannot exceed the exclusive end. At 0xe8d an exhausted span goes straight to the wrap check. At 0xea1 the reader subtracts four from the end to find the last valid vector start. The shuffle at 0xec3 extracts four keys. The mask at 0xed7 flags equal or zero keys. The bit scan at 0xef8 picks the earliest candidate, which still needs the zero-tag check. Short spans keep their scalar bounds checks.

When no insertion has moved a key away from home, the old inline path loaded R9D at 0xe65 and selected it at 0xe71. The new comparison at 0xe65 leaves the index available for the payload load into EAX at 0xe69. That load preserves flags and clears the upper 32 bits. On a miss, CMOVNE at 0xe6d restores the full 64-bit default from R10. The called helper still supports an immediate error result.

The [Lean model](../../proofs/DirectMap.lean) covers the first increment, four-slot bound and candidate retry in `pairBound`, `scalarGroup` and `retryCandidate`. It assumes the probe order and instruction semantics. [Guarded tests](../../tests/maps.c) cover every home index for power-of-two capacities through 64, wrapped searches, tagged zeros and full misses. New last-slot checks alternate zero and maximum payloads with signed 64-bit defaults, including both extrema.

## Results

Cells count lower / unresolved / higher readings. Prior is the scalar program at `dc733f4`. Other includes 14 inputs outside map lookup. The [full table](history/map_probe/comparisons.csv) records both schedules, intervals and controls.

| Inputs | Caller | Compared with | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Metal | Prior | 20 / 70 / 4 | 10 / 84 / 0 | 60 / 1 / 33 | 0 / 94 / 0 | 0 / 94 / 0 |
| Map | Metal | Clang | 58 / 7 / 29 | 88 / 6 / 0 | 24 / 0 / 70 | 0 / 94 / 0 | 93 / 1 / 0 |
| Map | Metal | GCC | 77 / 4 / 13 | 92 / 2 / 0 | 27 / 0 / 67 | 0 / 94 / 0 | 93 / 1 / 0 |
| Map | Metal | Rust | 94 / 0 / 0 | 94 / 0 / 0 | 69 / 0 / 25 | 55 / 39 / 0 | 93 / 1 / 0 |
| Other | Metal | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Metal | Clang | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Metal | GCC | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Metal | Rust | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Distance-0 improved by about 22% in prepared time and 13% to 15% over the whole process. The four prepared regressions were edge-four, edge-five, long-run and tail-seven. The first two start four or five slots from the end. After two probes there is too little room for a vector group, so the new code returns to scalar checks there. Layout and branch behavior can also affect these results. The experiment measures the combined change and cannot isolate its causes.

The new tail inputs span two, three, six and seven slots before wrap. Two and six improved in prepared time, three remained unresolved and seven slowed down. Only two improved over the whole process. Clang remained unresolved over the whole process on four-live, four-miss, gap-occupied, pair-vacant, pair-wrap and third-empty. GCC remained unresolved on four-miss and gap-occupied. Instruction counts rose against Prior on 33 map inputs. Neither memory metric separated against Prior.

The prepared program went from 13,133 to 13,049 bytes and the process program from 12,834 to 12,750. Both cross compilers were 466,512 bytes. Ratios below divide Metal time by the comparison time. The table includes every prepared regression against Prior.

| Input | Compared with | First prepared ratio | Second prepared ratio |
| --- | --- | ---: | ---: |
| distance-0 | Prior | 0.782 [0.767, 0.797] | 0.779 [0.757, 0.806] |
| distance-0 | Clang | 0.702 [0.689, 0.715] | 0.692 [0.675, 0.710] |
| distance-1 | Prior | 0.825 [0.808, 0.840] | 0.829 [0.808, 0.852] |
| distance-1 | Clang | 0.910 [0.873, 0.932] | 0.917 [0.884, 0.950] |
| repeat-change | Prior | 0.807 [0.793, 0.823] | 0.809 [0.778, 0.831] |
| repeat-change | Clang | 0.838 [0.823, 0.855] | 0.830 [0.811, 0.849] |
| random | Prior | 0.947 [0.923, 0.978] | 0.955 [0.929, 0.994] |
| random | Clang | 0.799 [0.772, 0.833] | 0.802 [0.780, 0.835] |
| edge-four | Prior | 1.058 [1.015, 1.158] | 1.039 [1.013, 1.076] |
| edge-four | Clang | 1.201 [1.159, 1.297] | 1.182 [1.141, 1.216] |
| edge-five | Prior | 1.062 [1.030, 1.091] | 1.048 [1.021, 1.074] |
| edge-five | Clang | 1.172 [1.138, 1.245] | 1.162 [1.135, 1.193] |
| long-run | Prior | 1.032 [1.009, 1.056] | 1.047 [1.011, 1.094] |
| long-run | Clang | 0.898 [0.877, 0.921] | 0.913 [0.889, 0.953] |
| tail-two | Prior | 0.915 [0.899, 0.929] | 0.920 [0.900, 0.940] |
| tail-two | Clang | 1.033 [1.015, 1.050] | 1.041 [1.015, 1.082] |
| tail-three | Prior | 0.966 [0.945, 0.991] | 0.969 [0.946, 1.003] |
| tail-three | Clang | 1.147 [1.123, 1.179] | 1.132 [1.101, 1.161] |
| tail-six | Prior | 0.956 [0.934, 0.978] | 0.965 [0.936, 0.988] |
| tail-six | Clang | 1.110 [1.081, 1.129] | 1.112 [1.087, 1.144] |
| tail-seven | Prior | 1.029 [1.004, 1.059] | 1.025 [1.004, 1.052] |
| tail-seven | Clang | 1.002 [0.972, 1.037] | 1.015 [0.995, 1.042] |

## Method

The [collector](map_probe.py) retains 90 map inputs and adds four after candidate selection. Each new input cycles through seven nonzero keys sharing a home slot and inserts zero in every eighth row. Both a dictionary and the operation oracle check the response. The [native replay](test_map_probe.py) includes six additional cases for 114 checks per caller, architecture and profile.

Exploration on the original 90 map inputs tested direct loads, skipping a tagged slot, longer scalar prefixes, one or two scalar probes, four or eight vector lanes and different wrap branches. A one-probe, eight-lane version cut prepared time on distance-0 but raised it about 44% on edge-eight in a 24-block pilot. Pilots informed the selection and are excluded from confirmation. The original 90 inputs are familiar and the four new inputs are variants of the same workload.

Both compilers use sources from `dc733f4` with only the scalar probe macro substituted by the [rebuild helper](map_probe_build.py). This excludes a later decimal-parser change from the measured compiler. The [manifest](history/map_probe/programs.json) records sources, images, tools and host conditions. The collector times only the scalar program. One group compares Metal, an identical copy, Prior and Clang. The other compares Metal, its copy, GCC and Rust. Both groups use two fresh seeded schedules with reversed executable assignment. Each input and mode has five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, lookup and reply construction. Process time adds launch, I/O and exit. [Raw samples](history/map_probe/samples.xz) retain the candidate label Kern. The comparison table retains Slop.

All 183,168 launches including 17,280 warmups passed output checks. A separate audit checked all orders and 2,592 paired geometric means. The [estimator](bounded_replay.py) takes the wider endpoints from individual blocks and groups of six consecutive blocks, with 1,555,200 draws per scheme for simultaneous 95% intervals across 648 comparisons per schedule. Both schedules and all order medians must agree. All 432 duplicate comparisons stayed unresolved. There is no correction across groups, pilots or revisions.

Each counter pass covers 3,888 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,752 KiB zero control and clear twice the 1,752 KiB calibration error between ranges. There were no major faults.

The four timing schedules contributed 603 host observations on CPU 10 on AC power with the performance profile. Median CPU use ranged from 10.4% to 24.1% and RAM use from 36.2% to 37.2%. All schedules and both counter passes recorded CPU and I/O pressure, increasing throttle counters and GPU throttling. Process and GPU coverage were partial. Short processes may escape sampling. Energy counters were missing or restricted and no wall power meter was available. Independent replication and acceptance scoring remain open.

## Reproduction

Use this study's revision with Python, NumPy, the recorded build tools, cached Cargo dependencies and AArch64 user emulation. Set `prior`, `work`, `fresh` and `out` to separate unused absolute paths on disk. For new samples set `cpu` to an available logical CPU with another free for sampling. Counters need 4 KiB pages and permission to count user instructions.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_probe replay
python3 -m unittest evaluation.micro.test_map_probe
mkdir "$prior"
git archive dc733f4 src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_probe_build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_probe verify --work "$work"
make -j1 metal-cross
python3 -m evaluation.micro.test_map_probe
python3 tests/maps.py
python3 -m evaluation.micro.map_probe_build --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_probe export --work "$fresh" --archive "$out" --cpu "$cpu"
```

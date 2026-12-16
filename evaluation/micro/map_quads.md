# Four-slot scans for scalar map queries on x86-64

The new scalar lookup was faster on **all four previous regressions** against both older builds, in both timing modes. In a separate rerun, prepared time on chains of 63 to 65 keys dropped by 34% to 35% against `8f92d68` and by 27% to 28% against `54d1de9`. Random keys took about 8% and 7% less prepared time respectively.

Across 62 map inputs, prepared time improved on 30, remained unresolved on 29 and regressed on three against `8f92d68`. Metal Lang finished ahead of Clang, GCC and Rust on every whole-process map input. Clang still won 14 prepared comparisons and GCC won four. The programs grew, and Metal Lang used more instructions than Clang on 42 map inputs. These are local results.

## Why the previous build slowed down

The [previous study](map_near.md) found that adding a 12-byte replacement check to the writer coincided with slower scalar queries on chains of 63, 64 and 65 keys and on random keys. A layout experiment tested three alternatives against that build. Removing the check restored the older image. Jumping over the check while preserving its space kept the first two lookup loops at file offsets 0xe58 and 0xf0b. Removing the bytes moved them to 0xe4c and 0xeff. A fourth image kept the check and moved the following code by 20 bytes.

The skipped check alone did little for chains of 63 and 65. Removing its bytes helped, while adding space after the writer hurt. Those exploratory observations suggest sensitivity to code placement. They cannot identify a specific hardware cause. The published change keeps the replacement check and reduces the work of searching a long chain.

The [C program](kernels.c) checks each occupied slot and key in order. In the Clang process image the comparisons at 0x1e35 and 0x1e40 precede the increment and mask at 0x1e45 and 0x1e48. Clang uses a separate presence byte in each 12-byte slot. Metal Lang stores a pair of 32-bit fields in eight bytes, which lets two unaligned SSE2 loads cover four consecutive slots. It keeps the position of key zero in the header.

The [scalar caller](kernels.kn) inserts the same rows and looks up both keys in each row. For displaced nonzero keys the old loop checked two individual slots per iteration. In the new process image, the first lookup checks up to three slots individually at 0xe63, 0xe7d and 0xe97. If four complete slots remain, the vector loop at 0xebf compares their keys against both the query and zero. The mask at 0xedf has one bit per candidate. A zero mask advances by four. Otherwise the bit scan at 0xf08 picks the first candidate for a scalar check. A tagged zero can require more probes. Neither vector load crosses the physical end or the original position after wrap.

## Direct check of previous regressions

The [focused rerun](quad_history.py) uses a separate pair of schedules for all four prior scalar regressions. Each run includes the candidate, an identical copy, Prior from `8f92d68` and Earlier from `54d1de9`. The latter two programs must match the corresponding images in the previous study. The table reports candidate time divided by baseline time. Brackets give the simultaneous interval within each schedule. A ratio below one favors the candidate.

| Input | Mode | Baseline | First schedule | Second schedule | Verdict |
| --- | --- | --- | ---: | ---: | --- |
| 63 | prepared | Prior | 0.663 [0.657, 0.673] | 0.662 [0.657, 0.667] | faster |
| 63 | prepared | Earlier | 0.731 [0.723, 0.740] | 0.730 [0.723, 0.736] | faster |
| 63 | process | Prior | 0.698 [0.693, 0.704] | 0.702 [0.696, 0.709] | faster |
| 63 | process | Earlier | 0.761 [0.754, 0.767] | 0.762 [0.755, 0.771] | faster |
| 64 | prepared | Prior | 0.660 [0.655, 0.664] | 0.662 [0.656, 0.668] | faster |
| 64 | prepared | Earlier | 0.726 [0.720, 0.732] | 0.724 [0.715, 0.730] | faster |
| 64 | process | Prior | 0.698 [0.691, 0.705] | 0.696 [0.690, 0.702] | faster |
| 64 | process | Earlier | 0.758 [0.752, 0.766] | 0.757 [0.752, 0.762] | faster |
| 65 | prepared | Prior | 0.653 [0.648, 0.658] | 0.651 [0.643, 0.657] | faster |
| 65 | prepared | Earlier | 0.719 [0.714, 0.724] | 0.718 [0.712, 0.723] | faster |
| 65 | process | Prior | 0.693 [0.688, 0.698] | 0.697 [0.692, 0.702] | faster |
| 65 | process | Earlier | 0.750 [0.745, 0.756] | 0.756 [0.750, 0.762] | faster |
| random | prepared | Prior | 0.918 [0.911, 0.925] | 0.917 [0.910, 0.925] | faster |
| random | prepared | Earlier | 0.928 [0.921, 0.937] | 0.929 [0.922, 0.936] | faster |
| random | process | Prior | 0.938 [0.930, 0.946] | 0.937 [0.928, 0.947] | faster |
| random | process | Earlier | 0.947 [0.938, 0.957] | 0.951 [0.944, 0.958] | faster |

## Full comparison

Each cell counts lower / unresolved / higher readings for Metal Lang. Other covers 14 inputs across seven unrelated operations. The [complete table](history/map_quads/comparisons.csv) includes every interval, duplicate comparison, instruction range and memory verdict.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 30 / 29 / 3 | 30 / 30 / 2 | 35 / 1 / 26 | 0 / 62 / 0 | 1 / 61 / 0 |
| Map | Slop | Clang | 47 / 1 / 14 | 62 / 0 / 0 | 19 / 1 / 42 | 0 / 62 / 0 | 62 / 0 / 0 |
| Map | Slop | GCC | 55 / 3 / 4 | 62 / 0 / 0 | 22 / 1 / 39 | 0 / 62 / 0 | 62 / 0 / 0 |
| Map | Slop | Rust | 62 / 0 / 0 | 62 / 0 / 0 | 41 / 1 / 20 | 22 / 40 / 0 | 62 / 0 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Slop | Clang | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Prepared time increased by about 3% on 3, by 5% on edge-four and by 6% on edge-five. Whole-process time rose by about 2% on 3 and 4. In the two edge cases only one or two slots remain before wrap after the initial three probes. The four-slot loop cannot skip work there. All eight held-out chain lengths improved in both modes. No timing differences against Prior resolved on unrelated inputs.

Clang won prepared comparisons on changed, both short edges, late-even, late-odd, repeat, tag-break, tag-displaced, tag-first, tag-last, tag-mix, vary, zero1 and zero32. Input 2 remained open. GCC won changed, tag-break, tag-displaced and tag-mix. Its repeat, tag-last and zero1 comparisons stayed open. Rust lost all 62 prepared map comparisons. The direct zero-key path does not enter the vector loop.

## Costs and checks

The process image grew from 12,578 to 12,850 bytes and the prepared image from 12,877 to 13,149 bytes. Cross compiler text grew by 272 bytes. Both optimized batch task images were unchanged. Each inlined default lookup now contains a larger loop. Even unrelated inputs in the scalar executable pay for the additional bytes in the startup checksum.

Input 64 fell from 69.33 million to 39.99 million user instructions. Clang used 69.75 million. On random keys Metal Lang fell from 11.88 million to 11.77 million, while Clang used 5.48 million. Edge-four increased from 13.19 million to 13.37 million. The minimum count increased by exactly 102 on each unrelated input. The startup loop processes eight bytes in three instructions, consistent with 34 additional iterations. Building the scalar process took 368,377 to 368,378 instructions, up by 102. This does not establish a compile time change.

The [Lean model](../../proofs/DirectMap.lean) checks the signed vector bound, index advance, bit order and retry position. The [guard harness](../../tests/maps.py) compares helper bytes with both emitted profiles. It tests the called path and the optimized inline path at inaccessible page boundaries, including negative and wide fallback values, full tables, wrap and stored pairs of zeros. The proofs cover the model. The assembly remains trusted.

## Measurement

The [collector](map_quads.py) builds both compilers from `8f92d68`, replacing only the candidate runtime. It checks the prior and all six C and Rust images against the [previous manifest](history/map_near/programs.json). Metal Lang uses `--io --no-solver --target x86_64 --opt`, Clang and GCC compile C17 at `-O3`, and Rust uses the locked release profile. The signed division changes in `dd20a26` landed during measurement. The integrated compiler emitted the same two scalar programs. Compiler counts refer to the isolated build.

Five exploratory rounds covered 30 inputs each, including the layout experiment and 12 search variants. None of their times enter the estimates. The main comparison keeps all 68 previous inputs and adds eight held-out chain lengths of 10, 11, 12, 14, 18, 19, 62 and 66. The [generator](map_spans.py) shuffles 65,536 keys, constructs queries and checks its dictionary answer against the oracle. Prepared time includes synchronization, insertion, lookup and reply construction. Whole-process time includes launch, I/O and exit. Every invocation must return the expected bytes, no diagnostics and success.

Each main schedule pairs the candidate and an identical copy with either Prior and Clang or GCC and Rust. Two independently seeded schedules per group reverse the assignment of equal-length executable names. For every input and mode each schedule uses five warmups followed by all 24 orders twice. The [main samples](history/map_quads/samples.xz) contain 128,896 launches including 12,160 warmups. The [focused samples](history/map_quads/regression.xz) contain 4,928 launches, using five warmups and all orders three times per input and mode. The stored candidate label is `Kern`.

The [estimator](bounded_replay.py) uses geometric means of paired ratios. It combines the wider endpoints from resampling single blocks and groups of six. Each schedule has simultaneous 95% intervals across 456 comparisons with 1,094,400 draws per resampling scheme, or 24 comparisons with 57,600 draws for the focused rerun. Both schedules and all order-specific medians must agree on direction. A separation of identical copies in either main group leaves that input and mode unresolved against all peers. The focused rerun has its own duplicate control. No correction spans distinct groups, pilots or revisions.

Separate [counter passes](stride_counts.py) measured user instructions and native memory use. Each pass covers 1,824 complete executions and 24 builds, four readings per command in alternating order. Perf counts must run without multiplexing. Instructions and minor faults require disjoint ranges and overlapping duplicate readings.

The [native memory launcher](../observe/meter.c) recorded no major faults. A peak RSS direction requires overlapping duplicates, every reading above the zero control maximum of 1,752 KiB and a gap exceeding twice the largest calibration error of 1,752 KiB. This threshold is diagnostic. All 304 main timing controls and eight focused controls remained unresolved. An independent pass over the main logs verified every output digest, the exact order counts and all 1,824 paired geometric means.

The four main schedules recorded 371 host observations and the two focused schedules recorded 24. All ran on logical CPU 10 with AC power and the performance profile. Verification overlapped on CPU 6. Median system CPU utilization across the main schedules ranged from 8.2% to 14.5% and median RAM use from 33.8% to 36.4%. All six schedules and both counter passes recorded CPU pressure and increasing throttle counters. One main schedule and both counter passes also recorded I/O pressure. No schedule was discarded. GPU and process visibility were partial, short jobs can escape sampling, energy counters were missing or restricted and there was no wall power meter. Independent replication, energy comparisons and acceptance scoring remain open.

## Reproduction

Use the revision introducing this study with Python and NumPy. Native checks also require AArch64 user emulation.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_quads replay
python3 -m evaluation.micro.quad_history
python3 -m unittest evaluation.micro.test_map_quads
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_quads
```

For Linux x86-64 use the [recorded tools](history/map_quads/programs.json) and offline Cargo dependencies. Set `prior`, `earlier`, `work`, `fresh` and `out` to unused absolute paths on disk. Compiler verification removes debug records with build paths. Task images must match in full.

```sh
mkdir "$prior" "$earlier"
git archive 8f92d68 src native Makefile | tar -C "$prior" -xf -
git archive 54d1de9 src native Makefile | tar -C "$earlier" -xf -
make -C "$earlier" -j1 slop-cross
python3 -m evaluation.micro.map_quads build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_quads verify --work "$work"
```

For fresh timings choose one logical CPU `cpu` with another available for host sampling. Counters require 4 KiB pages and permission to count user instructions.

```sh
python3 -m evaluation.micro.map_quads collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_quads export --work "$fresh" --archive "$out" --cpu "$cpu"
python3 -m evaluation.micro.quad_history --work "$fresh" --archive "$out" --previous "$earlier/metallang-cross" --cpu "$cpu"
```

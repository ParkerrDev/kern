# Rejected experiment, keeping the map key in RAX

**Keep the [published reader](map_resolve.md).** The [experimental patch](history/map_register/experiment.patch) removed a register copy from the x86-64 scalar lookup. It cut the scalar binary by eight bytes and reduced retired instructions on 97 of 98 map inputs. Prepared execution took longer on two inputs and improved on none. The production compiler and runtime retain their original register assignment.

## Where time increased

Ratios divide candidate time by time on `84d7862` (Prior). Both schedules resolved the same two prepared regressions. Intervals are simultaneous within each schedule.

| Input | Prepared ratio, first schedule | Prepared ratio, second schedule | Candidate instructions | Prior instructions |
| --- | ---: | ---: | ---: | ---: |
| tag-mix | 1.0287 [1.0026, 1.0544] | 1.0316 [1.0033, 1.0610] | 7,835,257 to 7,835,262 | 7,966,352 to 7,966,355 |
| tail-two | 1.0573 [1.0140, 1.0995] | 1.0494 [1.0161, 1.0781] | 13,998,969 to 13,998,971 | 14,130,062 to 14,130,063 |

The instruction ranges come from separate whole-process passes. All whole-process timing comparisons against Prior were unresolved. A change in instruction placement or branch behavior could affect time. The counters do not establish why time increased.

## Source and machine code

The [C implementation](kernels.c) checks a presence byte and then the key, incrementing and masking the index on a collision. Clang's process image does this at 0x1e35, 0x1e40 and 0x1e48. The [Metal caller](kernels.kn) makes two scalar queries per row with the literal fallback `-4294967296`. Both take a 32-bit key from the input. The production image copies RAX into RDX at 0xe34 and 0xf55, then loads the fallback into R10.

The experiment leaves the key in EAX and addresses slots with RDX. The first inline comparison moves from 0xf06 to 0xf03. At 0xf07 the payload replaces the key in EAX. CMOVNE at 0xf0b restores the full fallback on a miss. Both vector loads must use the new index. An early pilot left the old index inside a shared macro and failed the timing protocol. Its data were discarded. The corrected binaries passed the output checks.

For a computed fallback, the experiment saves the outer key before evaluation and restores it into RAX. If the compiler lacks a 32-bit bound, the guard compares RAX with its zero-extended low word before probing. Tests exercise nested keys, effectful fallbacks, signed and unsigned boundaries, protected pages and invalid keys. The timed kernel only exercises the literal path. The numbers describe the combined compiler and runtime change.

The prepared image shrank from 13,081 to 13,073 bytes and the process image from 12,782 to 12,774. The two measured cross compilers were 467,000 bytes each. Batch images were identical. Instruction counts changed even for unrelated inputs, so subtracting totals cannot isolate a single instruction's cost.

## Full comparison

Metal in this table denotes the rejected candidate. Counts are lower / unresolved / higher. The last three columns cover whole processes. [All rows](history/map_register/comparisons.csv) include the timing intervals and duplicate verdicts.

| Inputs | Caller | Compared with | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Metal | Prior | 0 / 96 / 2 | 0 / 98 / 0 | 97 / 1 / 0 | 0 / 98 / 0 | 0 / 98 / 0 |
| Map | Metal | Clang | 63 / 8 / 27 | 92 / 6 / 0 | 23 / 1 / 74 | 0 / 98 / 0 | 98 / 0 / 0 |
| Map | Metal | GCC | 83 / 5 / 10 | 96 / 2 / 0 | 28 / 1 / 69 | 0 / 98 / 0 | 98 / 0 / 0 |
| Map | Metal | Rust | 98 / 0 / 0 | 98 / 0 / 0 | 70 / 1 / 27 | 54 / 44 / 0 | 98 / 0 / 0 |
| Other | Metal | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Metal | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Metal | GCC | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Metal | Rust | 10 / 4 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

For zero-deep the candidate retired 9,012,291 instructions in each run. Its identical copy retired 9,012,289 to 9,012,290. The duplicate ranges did not overlap, so the result stays open even though Prior retired 9,143,384. Neither peak RSS nor minor faults separated from Prior.

## Method and limitations

The [collector](map_register.py) uses the same 98 map inputs, 14 unrelated controls, task sources, peer images and expected replies as the prior study. The [manifest](history/map_register/programs.json) pins both compilers and all task images. Only `src/task_native.s` and `native/task/runtime.s` differ between compiler builds. The [samples](history/map_register/samples.xz) keep the historical Kern label and the CSV uses Slop. Earlier pilots tried direct selection of the zero tag, shorter branch layouts and alternate register assignments. They informed selection and are excluded from the table. No input is a fresh holdout.

One group compares the candidate, an identical copy, Prior and Clang. The other compares the candidate, its copy, GCC and Rust. Each group runs two independently seeded schedules with reversed executable assignments. Each mode and input has five warmups and all 24 orders twice per schedule. Prepared time covers synchronization, insertion, queries and reply construction. Process time adds startup, I/O and exit. All 189,952 launches including 17,920 warmups passed output checks. A separate audit checked the orders and all 2,688 paired geometric means.

The [estimator](bounded_replay.py) takes the wider endpoints from resampling individual blocks and groups of six consecutive blocks. Each scheme uses 1,612,800 draws for simultaneous 95% intervals over 672 comparisons per schedule. Both schedules and both order medians must agree. All 448 duplicate comparisons stayed open. There is no adjustment across groups, studies or pilots.

Each separate counter pass covers 4,032 executions and 48 builds. Instructions and minor faults require disjoint ranges with overlapping duplicates. RSS readings must exceed the 1,748 KiB zero control and the gap must exceed twice the 1,748 KiB calibration error. No major faults were recorded.

CPU 10 ran the four schedules on AC power in performance mode. Across 605 host observations, schedule medians ranged from 8.0% to 15.1% CPU use and 38.7% to 39.8% RAM use. All schedules and both counter passes flagged CPU and I/O pressure, increasing CPU throttle counters and GPU throttling. Process and GPU coverage was partial. Short processes may escape sampling, energy counters were restricted or missing and there was no wall meter. Independent replication and acceptance scoring remain open.

## Reproduction

Use this report's revision with Python, NumPy, the recorded toolchains, cached Cargo dependencies and AArch64 user emulation. Set `prior`, `experiment`, `work`, `fresh` and `out` to distinct unused absolute paths on disk. Apply the patch only inside the disposable export. The extra tests adapt the guard harness to the experimental inline register convention.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1 PYTHONPATH=.
python3 -m evaluation.micro.map_register replay
python3 -m unittest evaluation.micro.test_map_register
mkdir "$prior" "$experiment"
git archive 84d7862 src native Makefile | tar -C "$prior" -xf -
git archive HEAD | tar -C "$experiment" -xf -
git archive 84d7862 src native Makefile tests | tar -C "$experiment" -xf -
cd "$experiment"
git apply evaluation/micro/history/map_register/experiment.patch
make -j1 metal-cross
python3 tests/direct_map.py
python3 tests/maps.py
python3 -m evaluation.micro.test_map_register
python3 -m evaluation.micro.map_register build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_register verify --work "$work"
```

For fresh timings choose an available `cpu` with a separate CPU for sampling. Counters require 4 KiB pages and user instruction counting permission. Continue inside the experimental export.

```sh
python3 -m evaluation.micro.map_register collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_register export --work "$fresh" --archive "$out" --cpu "$cpu"
```

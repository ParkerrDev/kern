# Resolving the first scalar map candidate

Against the [previous reader](map_probe.md) at `3ad8a62`, Metal reduced prepared time on 28 of 98 x86-64 map inputs and whole-process time on 13. No timing regression cleared the decision threshold. The scalar program grew 32 bytes and retired more instructions on 40 map inputs. Clang still won 26 prepared comparisons and GCC won nine.

## How the lookup changed

In [Clang's C source](kernels.c), each 12-byte slot has a separate presence byte. The process binary tests presence at 0x1e35, compares the key at 0x1e40 and masks the incremented index at 0x1e48. Metal packs a key and payload into eight bytes. A header records the slot of key zero plus one, so a zero key word alone cannot tell the reader whether a slot is vacant.

For nonzero queries the old Metal process binary extracted a mask at 0xed7 and selected the first matching or zero key at 0xef8. At 0xefd it jumped back to the scalar search at 0xe79. That repeated the hit and vacancy branches even though the mask had narrowed the possibilities.

The [new reader](../../native/task/runtime.s) extracts the mask at 0xece and scans it at 0xef3. At 0xefc it checks the selected slot against the header. Only a stored key zero requires another probe. Otherwise the selected slot holds the requested key or is vacant. The path for maps without displaced keys joins here from 0xe63. The comparison at 0xf06 survives the payload load into EAX at 0xf0a. On a miss, CMOVNE at 0xf0e restores the full 64-bit default. Zero queries retain their separate path.

The [Lean theorem](../../proofs/DirectMap.lean) `scalarCandidate` proves the selection rule for a valid map and a reached, untagged candidate with a matching or zero key. Machine instructions and memory access remain outside the model. [Guard-page tests](../../tests/maps.c) exercise contiguous and wrapped groups, hits and misses, extreme payloads and a signed minimum fallback.

## Results

Each cell counts lower / unresolved / higher. Unresolved includes insufficient precision. Prior means `3ad8a62`. The last three columns cover whole-process execution. The [full table](history/map_resolve/comparisons.csv) includes ratios, interval endpoints and duplicate checks.

| Inputs | Caller | Compared with | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Metal | Prior | 28 / 70 / 0 | 13 / 85 / 0 | 57 / 1 / 40 | 0 / 98 / 0 | 0 / 98 / 0 |
| Map | Metal | Clang | 64 / 8 / 26 | 93 / 5 / 0 | 24 / 1 / 73 | 0 / 98 / 0 | 98 / 0 / 0 |
| Map | Metal | GCC | 83 / 6 / 9 | 93 / 5 / 0 | 27 / 1 / 70 | 0 / 98 / 0 | 98 / 0 / 0 |
| Map | Metal | Rust | 98 / 0 / 0 | 98 / 0 / 0 | 70 / 1 / 27 | 54 / 44 / 0 | 98 / 0 / 0 |
| Other | Metal | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Metal | Clang | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Metal | GCC | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Metal | Rust | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

The new scatter inputs place 1,024 clusters 128 slots apart. With two through five keys per cluster the first vacancy visits each of the four vector lanes. Prepared time fell by 15% to 16% on scatter-three, about 29% on scatter-four and 30% to 31% on scatter-five. Scatter-two stayed unresolved. Only scatter-four and scatter-five improved over the whole process among these four. Clang's advantages include changed, where Metal took 37% to 40% longer in prepared mode.

The prepared image grew from 13,049 to 13,081 bytes and the process image from 12,750 to 12,782. Both measured cross compilers were 466,584 bytes. Batch images stayed identical. All 14 unrelated controls retired more instructions against Prior even though their timings stayed unresolved. Neither memory metric separated against Prior.

## Revisiting all four prior regressions

The broad comparison resolved edge-four and edge-five in Metal's favor against Prior. The [focused rerun](resolve_history.py) also resolved long-run. Tail-seven stayed open. Earlier means `dc733f4`, the baseline before the previous probe change. **None of the four separated from Earlier**, so full recovery remains unproven. All focused whole-process comparisons stayed open.

These are prepared ratios of Metal time to comparison time with simultaneous intervals, rounded after scoring.

| Input | Compared with | Schedule one | Schedule two | Verdict |
| --- | --- | ---: | ---: | --- |
| edge-four | Prior | 0.970 [0.950, 0.989] | 0.968 [0.946, 0.990] | faster |
| edge-four | Earlier | 0.996 [0.978, 1.016] | 1.008 [0.988, 1.030] | open |
| edge-five | Prior | 0.956 [0.936, 0.975] | 0.945 [0.925, 0.964] | faster |
| edge-five | Earlier | 1.007 [0.989, 1.028] | 0.994 [0.973, 1.012] | open |
| long-run | Prior | 0.978 [0.965, 0.991] | 0.980 [0.965, 0.996] | faster |
| long-run | Earlier | 1.020 [1.007, 1.032] | 1.010 [0.981, 1.032] | open |
| tail-seven | Prior | 0.993 [0.973, 1.010] | 0.984 [0.962, 1.004] | open |
| tail-seven | Earlier | 1.012 [0.980, 1.032] | 1.013 [0.993, 1.032] | open |

## Method and limits

Exploratory runs compared short scalar loops, earlier vector entry, masking near the physical end and sharing the final selection. One discarded variant failed a hit check because a local branch targeted the wrong label. Some pilots overlapped other measurements or a power profile change. All pilots are excluded. The [collector](map_resolve.py) retains 94 familiar map inputs and adds the four scatter variants after selection. A dictionary and the operation oracle independently construct their replies. [Native checks](test_map_resolve.py) include six extra cases for 118 per caller, architecture and profile.

The measured compilers use `3ad8a62` with only the candidate runtime substituted. The [manifest](history/map_resolve/programs.json) pins sources, programs and host records. The [samples](history/map_resolve/samples.xz) retain Kern and the CSV retains Slop as historical labels. Prepared time includes synchronization, insertion, lookup and reply construction. Process time adds launch, I/O and exit.

One group compares Metal, its identical copy, Prior and Clang. The second compares Metal, its copy, GCC and Rust. Each uses two seeds and reverses executable assignment. Each input and mode has five warmups and all 24 orders twice per schedule. An interrupted fourth schedule was discarded and restarted with the same seed and assignment. The three complete schedules were retained. All 189,952 launches including 17,920 warmups passed reply checks. A separate audit checked orders and 2,688 paired geometric means.

The [bootstrap](bounded_replay.py) uses the wider endpoints from individual blocks and groups of six consecutive blocks, with 1,612,800 draws per scheme for simultaneous 95% intervals across 672 comparisons per schedule. Both schedules and order medians must agree. All 448 duplicate comparisons stayed open. The [focused samples](history/map_resolve/regression.xz) use two 72-block schedules with 4,928 launches including 320 warmups, 24 comparisons per schedule and 57,600 draws per scheme. All focused duplicate checks stayed open. There is no correction across studies, groups or pilots.

Each counter pass covers 4,032 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,624 KiB zero control with a gap greater than twice the 1,732 KiB calibration error. There were no major faults.

The four broad schedules on CPU 10 logged 619 host observations on AC power in performance mode. Median CPU use ranged from 9.5% to 14.9% and RAM use from 34.0% to 35.0%. All timing schedules and counter passes recorded I/O pressure, increasing CPU throttle counters and GPU throttling. All except the instruction pass also flagged CPU pressure. GPU and process coverage were partial, short processes can escape sampling and energy counters were missing or restricted. No wall meter was available. These measurements cannot isolate branch effects from layout or system load. Independent replication and acceptance scoring remain open.

## Reproduction

Use this study's revision with NumPy, cached Cargo dependencies, the recorded tools and AArch64 user emulation. Choose separate unused absolute paths on disk for `prior`, `earlier`, `work`, `fresh` and `out`. For fresh measurements set `cpu` to a free logical CPU with another available for sampling. Counters require 4 KiB pages and permission to count user instructions.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1 PYTHONPATH=.
python3 -m evaluation.micro.map_resolve replay
python3 -m evaluation.micro.resolve_history
python3 -m unittest evaluation.micro.test_map_resolve
mkdir "$prior" "$earlier"
git archive 3ad8a62 src native Makefile | tar -C "$prior" -xf -
git archive dc733f4 src native Makefile | tar -C "$earlier" -xf -
make -j1 -C "$earlier" slop-cross
python3 -m evaluation.micro.map_resolve build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_resolve verify --work "$work"
make -j1 metal-cross
python3 -m evaluation.micro.test_map_resolve
python3 tests/maps.py
python3 -m evaluation.micro.map_resolve collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_resolve export --work "$fresh" --archive "$out" --cpu "$cpu"
python3 -m evaluation.micro.resolve_history --work "$fresh" --previous "$earlier/slop-cross" --archive "$out" --cpu "$cpu"
```

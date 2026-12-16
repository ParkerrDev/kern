# Small batch maps in two vector registers

On this x86-64 host, Metal's batch reader took less time than the tested Clang, GCC and Rust programs on **102 of 102 map inputs** in both prepared and whole-process comparisons. The four unresolved prepared comparisons against Clang in the [earlier batch study](map_column.md) all resolved in Metal's favor. The scalar reader is unchanged and [still has losses](map_resolve.md).

Against `b5afa2c`, the batch reader improved on 28 inputs in both timing modes. The other 74 remained unresolved. No timing regression cleared the threshold. The program grew 324 bytes and retired more instructions on 73 map inputs. This is a local development study of specific implementations. Independent replication and acceptance scoring remain open.

## What changed

The [C loop](kernels.c) masks the home index, checks a presence byte and compares the key, then increments and wraps on collisions. Clang's process image tests presence at 0x1e35 and compares the key at 0x1e40. At 0x1e48 it masks the next index. A short chain with unpredictable hit positions can revisit these branches on every query.

The [Metal task](bulk.kn) inserts the same rows in order, then passes both query columns to `get32s`. It emits a one-byte presence flag and a four-byte value for every key, including misses. Since the map is immutable during the call, the [reader](../../native/task/runtime.s) can pay once to copy a small set of entries. It attempts this only for displaced maps with up to eight live entries and at least sixteen input rows. No allocation or precomputation happens outside the measured request.

For a capacity of sixteen or less the scan starts at zero. Otherwise it starts seven slots before the zero key's tagged position, or seven before the first query's home if zero is absent. It visits at most sixteen distinct slots, wrapping at capacity. A nonzero key or the tagged zero counts as live. Gaps are allowed. Only a copy that reaches the full live count can answer queries. An incomplete copy returns to the ordinary reader with input and output untouched.

In the measured process image the count check at 0x140f precedes a 72-byte temporary stack reservation at 0x141d. Two SSE2 comparisons test the key against the copied keys. Packing their results gives two mask bits per lane at 0x1519. The reader masks out inactive lanes before writing presence, so zero padding cannot match a missing zero key. Bit 16 is always set before the scan at 0x1528. The load at 0x152b selects the first matching payload or the reserved zero word at offset 64. For an initial run of identical two-key rows, the first ten reply bytes can be copied until either key changes.

[Lean proofs](../../proofs/DirectMap.lean) cover distinct in-range slots, completeness from the header count and payload offsets given a correct lane selection. They assume the map invariant and do not verify the instructions. [Protected-page tests](../../tests/maps.c) cover capacities from two to 64, up to nine live keys, 15 to 17 rows, widths one to four, unaligned strides, changing prefixes, missing zero, zero and maximum values, and a distant entry that forces fallback.

## Results

Each cell counts lower / unresolved / higher readings. Earlier denotes the batch image at `b5afa2c`. The final three columns cover whole processes. Other comprises fourteen non-map controls. The [full table](history/map_compact/comparisons.csv) records both interval endpoints, execution modes and duplicate decisions.

| Inputs | Caller | Compared with | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Batch | Earlier | 28 / 74 / 0 | 28 / 74 / 0 | 27 / 2 / 73 | 0 / 102 / 0 | 0 / 102 / 0 |
| Map | Batch | Clang | 102 / 0 / 0 | 102 / 0 / 0 | 87 / 2 / 13 | 0 / 102 / 0 | 102 / 0 / 0 |
| Map | Batch | GCC | 102 / 0 / 0 | 102 / 0 / 0 | 90 / 2 / 10 | 0 / 102 / 0 | 102 / 0 / 0 |
| Map | Batch | Rust | 102 / 0 / 0 | 102 / 0 / 0 | 98 / 2 / 2 | 58 / 44 / 0 | 102 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 1 / 13 / 0 |
| Other | Batch | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 10 / 4 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

The ratios below divide Metal batch time by comparison time. Each pair gives the two schedules in seed order. The rows cover all four previously unresolved Clang inputs, the largest prepared improvement against Earlier, the four new inputs and the repeated-pair control.

| Input | Compared with | Prepared ratios | Process ratios |
| --- | --- | ---: | ---: |
| four-miss | Earlier | 0.375 / 0.374 (faster) | 0.589 / 0.595 (faster) |
| four-miss | Clang | 0.383 / 0.378 (faster) | 0.503 / 0.508 (faster) |
| gap-occupied | Earlier | 0.351 / 0.355 (faster) | 0.595 / 0.577 (faster) |
| gap-occupied | Clang | 0.345 / 0.344 (faster) | 0.496 / 0.483 (faster) |
| pair-wrap | Earlier | 0.380 / 0.374 (faster) | 0.611 / 0.605 (faster) |
| pair-wrap | Clang | 0.380 / 0.375 (faster) | 0.523 / 0.527 (faster) |
| wrap-tag | Earlier | 0.397 / 0.389 (faster) | 0.689 / 0.657 (faster) |
| wrap-tag | Clang | 0.386 / 0.378 (faster) | 0.540 / 0.525 (faster) |
| tail-seven | Earlier | 0.224 / 0.226 (faster) | 0.476 / 0.483 (faster) |
| tail-seven | Clang | 0.215 / 0.217 (faster) | 0.397 / 0.399 (faster) |
| compact-eight | Earlier | 0.414 / 0.430 (faster) | 0.720 / 0.706 (faster) |
| compact-eight | Clang | 0.170 / 0.175 (faster) | 0.366 / 0.359 (faster) |
| compact-nine | Earlier | 1.022 / 1.000 (open) | 0.999 / 1.012 (open) |
| compact-nine | Clang | 0.440 / 0.442 (faster) | 0.528 / 0.523 (faster) |
| compact-far | Earlier | 0.997 / 1.005 (open) | 0.998 / 0.993 (open) |
| compact-far | Clang | 0.514 / 0.523 (faster) | 0.578 / 0.567 (faster) |
| compact-change | Earlier | 0.362 / 0.381 (faster) | 0.701 / 0.702 (faster) |
| compact-change | Clang | 0.209 / 0.219 (faster) | 0.443 / 0.428 (faster) |
| repeat-hole | Earlier | 1.007 / 0.988 (open) | 0.996 / 0.999 (open) |
| repeat-hole | Clang | 0.432 / 0.437 (faster) | 0.596 / 0.603 (faster) |

On tail-seven prepared time fell about 77.5% and process time about 52% against Earlier. Compact-eight and compact-change improved in both modes. Compact-nine exceeds the entry limit. Compact-far has eight keys with one outside the window. Their timing comparisons against Earlier stayed open, as did repeat-hole, where the previous implementation already reused equal replies.

The prepared program grew from 13,785 to 14,109 bytes and the process program from 13,486 to 13,810. The measured cross compiler grew from 467,248 to 467,344 bytes. The scalar programs stayed byte-identical. Building the prepared batch image took 306,517 to 306,518 retired user instructions against 306,464 to 306,465. Elapsed compile time was not measured.

On compact-change the process retired 2,378,239 to 2,378,240 instructions against 7,789,226. On hits it retired 2,959,457 to 2,959,459 against 2,959,366 to 2,959,368. All fourteen non-map controls also retired more instructions, so the differences include effects outside lookup. The batch reader still lost instruction comparisons to each external compiler. No map RSS or minor fault change resolved against Earlier.

## Method and limitations

The [collector](map_compact.py) uses compiler sources at `b5afa2c` with only the candidate runtime substituted. The [manifest](history/map_compact/programs.json) pins the sources, programs and host observations. The prior batch image, unchanged scalar images and all peer images must match the [previous archive](history/map_resolve/programs.json). Both modes cover 98 existing map inputs and four new ones added after selection. Compact-eight uses a wrapped cluster without zero. Compact-nine adds a ninth key. Compact-far moves one key to a distant home. Compact-change includes a tagged zero and changes a repeated prefix after 32,769 rows. A dictionary and the operation oracle independently check each new reply.

Exploration compared conditional selection between neighboring slots, four or eight copied keys, unrolled pairs and a repeated-prefix path. One prototype slowed repeated pairs. Another used an invalid starting index on small untagged tables and an overly broad edit also changed the UTF-8 scanner. Both errors were corrected before collection. No pilot is included. The new cases are related variants, so they do not establish generality across applications.

One group compares Metal batch, an identical copy, Earlier and Clang. The second compares Metal batch, its copy, GCC and Rust. The [raw archive](history/map_compact/samples.xz) retains the harness label Kern for the timed caller. Each group uses two seeded schedules with reversed executable assignment. Each input and mode gets five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, queries and reply construction. Whole-process time includes startup, I/O and exit. All 196,736 launches including 18,560 warmups passed reply checks. A separate audit checked every order and 2,784 paired geometric means.

The [bootstrap](bounded_replay.py) uses the wider endpoints from individual blocks and groups of six consecutive blocks. Each scheme uses 1,670,400 draws for simultaneous 95% intervals over 696 comparisons per schedule. Both schedules and both order medians must agree. All 464 duplicate timing checks stayed open. There is no adjustment across groups, pilots or revisions.

Each separate counter pass covers 4,176 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,748 KiB zero control with a gap greater than twice the 1,748 KiB calibration error. No major faults were recorded.

The four timing schedules on CPU 10 logged 544 host observations on AC power in performance mode. Median CPU use ranged from 6.5% to 14.0% and RAM use from 40.5% to 42.0%. All timing and counter passes flagged CPU pressure, increasing CPU throttle counters and GPU throttling. The instruction pass also flagged I/O pressure. GPU and process coverage was partial. Short processes can escape sampling, energy counters were restricted or missing and there was no wall power meter.

## Reproduction

Use this study's revision with NumPy, the recorded compilers, cached Cargo dependencies and AArch64 user emulation. Choose distinct unused absolute paths on disk for `prior`, `work`, `fresh` and `out`. For new samples choose a free logical `cpu` with another available for observation. Counters require 4 KiB pages and user instruction counting permission.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1 PYTHONPATH=.
python3 -m evaluation.micro.map_compact replay
python3 -m unittest evaluation.micro.test_map_compact
mkdir "$prior"
git archive b5afa2c src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_compact build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_compact verify --work "$work"
make -j1 metal-cross
python3 -m evaluation.micro.test_map_compact
python3 tests/maps.py
python3 -m evaluation.micro.map_compact collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_compact export --work "$fresh" --archive "$out" --cpu "$cpu"
```

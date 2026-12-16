# Widening batch probes from four slots to eight

On this x86-64 host Metal's batch map reader was faster than the tested Clang, GCC and Rust implementations on **106 of 106 map inputs** in both timing modes. Against the previous reader, four existing scatter inputs and four new cases improved in both modes. The remaining 98 timing comparisons per mode stayed open. The largest reduction in prepared time on an existing case was about 30% on scatter-two.

The change also cut retired instructions below Clang on scatter-two, scatter-three and scatter-five. On scatter-four Metal still retired about 7.46 million against 7.01 million for Clang. The program grew by 276 bytes. Scalar [losses](map_resolve.md), independent replication and acceptance scoring remain open.

## What changed

The [C source](kernels.c) tests presence and key equality at each step of a linear probe. In the Clang process image the presence test is at 0x1e35, the key comparison at 0x1e40 and the wrap mask at 0x1e48. That loop is economical for short runs. The [previous Metal reader](map_compact.md) still spent instructions on a separate first slot, wrap bookkeeping and tagged zero handling when no key was zero.

The [batch task](bulk.kn) fills the table before querying both columns. On displaced tables without a zero key, after any small copy attempt falls through, the [x86-64 reader](../../native/task/runtime.s) now starts a four-slot SSE2 comparison at home. The first lane containing the requested key or zero ends the search. Empty slots have a zero payload. An unsigned comparison against one supplies the presence byte even for a zero query or a live zero value.

The process image scans the four-lane mask at 0x1594. If no bit is set, it retries the same key with eight slots and stays wide. Packing produces two bits per lane, so the scan at 0x1628 divides the bit index by two. If eight lanes fail, or either load would cross the end, the ordinary wrapping reader takes over at the current column. No retry advances the source or destination. The scalar caller, tagged search and AArch64 implementation are unchanged.

[Guard-page tests](../../tests/maps.c) exercise switches in every column of widths one through four with padded strides. [DirectMap.frontReply](../../proofs/DirectMap.lean) proves the encoded reply given a valid untagged table and the first matching or vacant slot. This does not verify the machine instructions or the lane selection.

## Results

Counts are faster / open / slower for time and lower / open / higher for counters. Open includes unresolved differences. See the [complete comparisons](history/map_front/comparisons.csv) for every input.

| Inputs | Caller | Compared with | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Batch | Earlier | 8 / 98 / 0 | 8 / 98 / 0 | 8 / 2 / 96 | 0 / 106 / 0 | 1 / 104 / 1 |
| Map | Batch | Clang | 106 / 0 / 0 | 106 / 0 / 0 | 92 / 2 / 12 | 0 / 106 / 0 | 106 / 0 / 0 |
| Map | Batch | GCC | 106 / 0 / 0 | 106 / 0 / 0 | 98 / 2 / 6 | 0 / 106 / 0 | 106 / 0 / 0 |
| Map | Batch | Rust | 106 / 0 / 0 | 106 / 0 / 0 | 102 / 2 / 2 | 63 / 43 / 0 | 106 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 13 / 1 |
| Other | Batch | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 8 / 6 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Both schedule ratios divide Metal time by peer time. Smaller is faster.

| Input | Peer | Prepared | Process |
| --- | --- | ---: | ---: |
| scatter-two | Earlier | 0.701 / 0.703 (faster) | 0.841 / 0.822 (faster) |
| scatter-two | Clang | 0.540 / 0.545 (faster) | 0.598 / 0.606 (faster) |
| scatter-three | Earlier | 0.734 / 0.720 (faster) | 0.830 / 0.839 (faster) |
| scatter-three | Clang | 0.455 / 0.448 (faster) | 0.529 / 0.534 (faster) |
| scatter-four | Earlier | 0.827 / 0.812 (faster) | 0.884 / 0.904 (faster) |
| scatter-four | Clang | 0.453 / 0.451 (faster) | 0.534 / 0.533 (faster) |
| scatter-five | Earlier | 0.839 / 0.825 (faster) | 0.894 / 0.886 (faster) |
| scatter-five | Clang | 0.420 / 0.417 (faster) | 0.509 / 0.504 (faster) |
| front-four | Earlier | 0.335 / 0.339 (faster) | 0.594 / 0.588 (faster) |
| front-four | Clang | 0.334 / 0.336 (faster) | 0.499 / 0.495 (faster) |
| front-eight | Earlier | 0.363 / 0.379 (faster) | 0.619 / 0.623 (faster) |
| front-eight | Clang | 0.307 / 0.318 (faster) | 0.478 / 0.475 (faster) |
| front-deep | Earlier | 0.716 / 0.730 (faster) | 0.836 / 0.832 (faster) |
| front-deep | Clang | 0.616 / 0.623 (faster) | 0.653 / 0.653 (faster) |
| front-wrap | Earlier | 0.722 / 0.717 (faster) | 0.830 / 0.827 (faster) |
| front-wrap | Clang | 0.602 / 0.594 (faster) | 0.639 / 0.636 (faster) |
| compact-far | Earlier | 0.994 / 1.001 (open) | 0.993 / 1.011 (open) |
| compact-far | Clang | 0.511 / 0.514 (faster) | 0.566 / 0.577 (faster) |

The prepared batch program grew from 14,109 to 14,385 bytes and the process program from 13,810 to 14,086. The pinned cross compiler grew from 467,672 to 467,680 bytes. Building the prepared batch image retired 306,597 to 306,598 user instructions against 306,518 to 306,519. Elapsed compilation time was not measured.

On scatter-two the process retired 4,873,331 instructions against 7,394,312 to 7,394,317 for Earlier. Front-eight retired up to 58,144 more despite its time gain. The other 95 increases on maps were at most 86 instructions each. All 14 unrelated controls also increased, so counts include differences outside the reader. Minor faults fell on input 10 and rose on repeat-change and the byte_compare-65536 control. Peak RSS stayed unresolved against Earlier.

Clang used fewer instructions on 2 through 7, base, front-eight, front-four, random, scatter-four and sparse. Edge-eight and tag-displaced stayed open. GCC and Rust also retain instruction wins. The controls include unresolved prepared times against Clang and Rust.

## Method and limitations

The [collector](map_front.py) uses the compiler at `f80f49fd` with only the runtime substituted. The [manifest](history/map_front/programs.json) pins source, binaries and observations. Both modes require the same earlier, scalar and peer binaries as the [previous study](history/map_compact/programs.json). All 102 prior map inputs and 14 controls remain. Four related cases added after selection exercise the last legal four-slot and eight-slot starts, an exhausted eight-slot group and a short tail. The second column changes after 32,769 rows. A dictionary and the operation oracle check replies independently.

Pilot runs tried a fixed width, probing the second half on demand, skipping tagged lanes and a bounded scalar tail. Some sped up short chains while slowing other inputs. In particular a scalar tail with an eight-slot window roughly doubled prepared time on compact-far in exploration. The selected path leaves short tails to the general reader. Pilot samples are excluded. The related cases do not establish performance on unrelated applications.

One group compares Metal batch, an identical copy, Earlier and Clang. The second compares Metal batch, its copy, GCC and Rust. The [raw archive](history/map_front/samples.xz) retains the harness label Kern for the timed caller. Each group uses two seeded schedules with reversed executable assignment. Each input and mode gets five warmups and all 24 orders twice per schedule. Prepared time includes synchronization, insertion, queries and reply construction. Whole-process time includes startup, I/O and exit. All 203,520 launches including 19,200 warmups passed reply checks. A separate audit checked every order and 2,880 paired geometric means.

The [bootstrap](bounded_replay.py) uses the wider endpoints from individual blocks and groups of six consecutive blocks. Each scheme uses 1,728,000 draws for simultaneous 95% intervals over 720 comparisons per schedule. Both schedules and both order medians must agree. All 480 duplicate timing checks stayed open. There is no adjustment across groups, pilots or revisions.

Each separate counter pass covers 4,320 executions and 48 builds. Instructions and minor faults require disjoint ranges and overlapping duplicates. Peak RSS must exceed the 1,748 KiB zero control with a gap greater than twice the 1,748 KiB calibration error. No major faults were recorded.

The four timing schedules on CPU 10 logged 527 observations on AC power in performance mode. Median CPU use ranged from 6.1% to 10.3% and RAM use from 39.0% to 40.2%. Every timing and counter pass flagged CPU pressure, increasing CPU throttle counters and GPU throttling. The first and fourth schedules and both counter passes also flagged I/O pressure. Device and process coverage was partial, short processes can escape sampling, energy counters were missing or restricted and there was no wall power meter.

## Reproduction

Use this study's revision with NumPy, the recorded compilers, cached Cargo dependencies and AArch64 user emulation. Choose distinct unused absolute paths on disk for `prior`, `work`, `fresh` and `out`. For new samples choose a free logical `cpu` with another available for observation. Counters require 4 KiB pages and user instruction counting permission.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1 PYTHONPATH=.
python3 -m evaluation.micro.map_front replay
python3 -m unittest evaluation.micro.test_map_front
mkdir "$prior"
git archive f80f49fd src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.map_front build --work "$work" --prior "$prior"
python3 -m evaluation.micro.map_front verify --work "$work"
make -j1 metal-cross
python3 -m evaluation.micro.test_map_front
python3 tests/maps.py
python3 -m evaluation.micro.map_front collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.map_front export --work "$fresh" --archive "$out" --cpu "$cpu"
```

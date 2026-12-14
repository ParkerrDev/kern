# Checked copies on reused buffers

The [runner](copy_batch.py) extracts the x86-64 `copybytes` helper from
the current compiler and the archived `edges` compiler. It requires each
sequence to occur exactly once in its own compiled CPU program. The
previous program must match the archived executable hash. Both use the
same adapter with separate private words. The third implementation
checks both ranges before calling the system `memmove`. This experiment
measures a helper on warm memory. The [CPU experiment](candidate.md)
separately measures complete requests, including fresh destinations.

## Reproduce

Use x86-64 Linux with the native CPU suite tools. The final interval
analysis also uses NumPy. Select an available logical CPU and a fresh
directory for each seed. The local observer stores process names.
Keep those traces private.

```sh
make kern cross
python3 -B tests/slices.py
python3 -B -m unittest evaluation.micro.test_copy_batch
python3 -B -m evaluation.micro.copy_batch --out build/copies --cpu 10 --seed 652385
python3 -B -m evaluation.micro.copy_batch --replay build/copies
python3 -B -m evaluation.micro.copy_intervals build/copies
```

Use `--previous PATH` to compare against a retained batch directory
from `f33782d` (SSE2), `bfb2988` (first AVX path), `9f24799`
(descending groups), `fbcb60e` (vector alignment and short overlaps)
or `1f7d9df` (128-byte separation). The runner identifies the control by
its pair of pinned
CPU image and helper hashes, requires exactly one copy of the helper
in the image, and copies both into the new result. Replay
requires only the new directory.

Use `--family` to select a workload at collection time. The default
`standard` measures the four original layouts. Each other family tests
13 lengths at six distances in both directions. The source and destination
offsets are compiled into the C harness and recorded in the plan.

| Family | Length range in bytes | Distances in bytes |
| --- | --- | --- |
| `short` and `bursts` | 6 to 250 | 3, 23, 78, 153, 263, 511 |
| `groups` | 195 to 568 | 127, 128, 129, 147, 181, 189 |
| `shifts` | 73 to 8,191 | 1, 7, 16, 31, 32, 63 |
| `lanes` | 319 to 756 | 32, 64, 96, 128, 33, 127 |
| `boundaries` | 157 to 695 | 8, 29, 32, 60, 96, 145 |
| `offsets` | 252 to 747 | 17, 37, 64, 85, 160, 224 |

The `short` and `bursts` grids include both overlapping and disjoint
spans. The default behavior keeps each private hint between calls.
With `--family bursts`, every measured batch makes 4,096 calls and
resets the hint before each group of eight. The libc control writes
a separate unused word at the same frequency. The reset store is timed.
This isolates short sequences on reused buffers. It does not measure
process startup, cold pages or a different libc dispatch decision.

Set `--offset` from 0 through 63 to vary the placement of both adapter
entries within a 64-byte block. The runner checks the actual entry
addresses and the two helper sequences in the linked batch executable.
Replay reads the saved family, placement and control. Use the same
runner and runtime revision that recorded the data.

```sh
python3 -B -m evaluation.micro.copy_batch --out build/shifted --cpu 10 --seed 547013 --family shifts --offset 17
python3 -B -m evaluation.micro.copy_intervals build/shifted
```

Repeat the last command to verify the saved `simultaneous.json`. The
[first analysis](../stats/timings.py) writes raw paired estimates and
pointwise intervals in `intervals.json`. It leaves simultaneous intervals
empty when its 10,000 draws cannot support the family size.
[The second analysis](copy_intervals.py) replays the first and resamples
112,000 samples of complete blocks with replacement, preserving the pairing across
all 280 standard comparisons or 312 comparisons in one shift family. Both analyses require the same point estimates.
The final interval uses two-sided nearest ranks with a Bonferroni
correction for 95% coverage within one run. The extreme tails each have
only ten expected draws. Dependence between blocks and system load
can affect the estimates. There is no joint guarantee across runs.

## Check for placement effects

Run the [placement check](copy_positions.py) with two saved batches
from the same revision, machine, CPU, toolchain, control and grid.
Choose different seeds and different entry offsets for the two runs.
Keep both original directories for replay.

```sh
python3 -B -m evaluation.micro.copy_batch --out build/copies-a --family bursts --cpu 10 --seed 159783 --offset 21
python3 -B -m evaluation.micro.copy_batch --out build/copies-b --family bursts --cpu 10 --seed 283579 --offset 53
python3 -B -m evaluation.micro.copy_positions build/copies-a build/copies-b --cpu 10 --out build/positions
python3 -B -m evaluation.micro.copy_positions build/copies-a build/copies-b --cpu 10 --replay build/positions
```

The same implementation can time differently in the two adapter
positions. For each original batch the check runs two fresh schedules.

* `swapped` puts the previous code first and the current code second.
  The input schedule and output records map back to logical program
  names. Each ratio still divides current time by control time.
* `identical` puts the current code in both positions. In this run
  `Previous` means a second copy of the same code. Its ratio compares
  the first position with the second.

The check compares the linked bytes and symbol addresses for the two
adapters, both hint words, the shared data and the checked libc wrapper.
It stops if either helper no longer fits without moving a symbol. These
are addresses in the executable. The operating system can relocate it.

The `summary` in `positions.json` only calls a result faster or slower
if all four original and swapped simultaneous intervals agree. If the
identical helpers also differ in the same direction on both runs,
both comparisons at that layout stay open. Every other inconclusive
case stays open too. This conservative screen can flag placement or
other repeatable bias. Passing it does not rule out bias. The report
keeps all six sets of estimates and host warnings. The same 95%
correction applies within each run, with no joint guarantee across
runs or grids. Results are unscored.

## What is timed

Each standard block shuffles 35 lengths and four layouts. At each length, two
layouts use disjoint ranges at different alignments and two shift by
four bytes, one in each direction. Six warmup blocks cover all orders
of the three implementations. Each of the six orders appears ten times
in the 60 measured blocks for each length and layout.

The [harness](copy_batch.c) initializes the input and checks one call,
then times a batch of calls with the same addresses. Except for the
fixed 4,096 calls in `bursts`, the count is
512 KiB divided by the length for lengths below 4 KiB, or 4 MiB divided
by the length otherwise, rounded down. Each timed loop includes the
indirect calls and status checks. Dividing the elapsed monotonic
nanoseconds by the call count gives the average for that batch.
The oracle traces each output byte back to its original position after
all the shifts. It also checks the surrounding bytes and disjoint source.
Any error stops the run. The [protected-page tests](../../tests/slices.c)
exercise more alignments, gaps, capacities and invalid requests.

## SSE2 in f33782d on December 14, 2026

On a shared Intel Core i9-14900HX, Linux CPU 10, AC power and the
performance profile, all four runs used the same emitted helper bytes.
The order seeds were 693482, 768294, 652385 and 794513. The first pair
used Clang to assemble the adapter, with a varying temporary object
name in the symbol table. The last pair used GNU as and a fixed object
name, yielding identical full harness binaries. The two assemblers
produced different unused alignment padding between helpers. All runs
recorded rising throttle counters and I/O pressure. Whole-machine
energy and native ARM performance are unknown.

A lead requires the upper bound of the paired geometric time ratio
below one in all four runs. A loss requires the lower bound above one
in all four runs. All other outcomes stay open.

| Control and layout | Leads | Open | Losses |
| --- | ---: | ---: | ---: |
| Earlier Kern, separate | 14 | 12 | 9 |
| Earlier Kern, unaligned | 14 | 11 | 10 |
| Earlier Kern, shift right | 35 | 0 | 0 |
| Earlier Kern, shift left | 31 | 4 | 0 |
| Checked libc, separate | 1 | 10 | 24 |
| Checked libc, unaligned | 1 | 10 | 24 |
| Checked libc, shift right | 3 | 10 | 22 |
| Checked libc, shift left | 13 | 12 | 10 |

At 64 KiB, a shift in either direction took about 6% of earlier Kern
time. Against checked libc, both shifts remained open at this size.
The 19 regressions against earlier Kern were disjoint copies from
768 through 4,501 bytes. Paired ratios in these cells ranged from
1.021 to 1.115 after rounding outward. That SSE2 helper occupies
459 bytes and the archived one occupies 78 bytes. These are public
development observations with no acceptance score.

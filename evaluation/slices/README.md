# Searching slices in four string programs

Each program sums answers over nonempty ASCII arguments up to 256 bytes.
For each task the scan controls use the original field C and Go programs
and the compact Metal spelling. The new versions use the same search
strategy across languages. Their library implementations differ. C uses
glibc memmem, memchr and memcmp. Go uses strings.Contains, strings.Index,
strings.IndexByte and string equality. Metal uses findbytes, findbyte and
cmpbytes with checked ranges. No frozen program or compiler changed.

* **Common** finds the longest substring shared by the two halves, with
  the extra byte on the right. At left start i, search on the right for
  a prefix one byte longer than the best match so far. A hit increases
  best. A miss rules out all longer matches at i, so advance i. The sum
  of i and best rises by one per search. This takes exactly half the input
  length rounded down in searches. Each search can still scan many bytes.
* **Bigrams** counts distinct adjacent byte pairs. Count the pair ending
  at i if it does not occur within the first i bytes. That prefix includes
  every earlier pair, even one overlapping the current pair.
* **Period** finds the first positive shift whose suffix equals the prefix
  of the same length. **Border** returns the length of that overlap.
  A first-byte search skips impossible starts. A miss yields the empty
  suffix and gives period equal to size and border zero.
* **Period4 and border4** instead search for a four-byte prefix whenever
  four bytes remain. After a miss, resume at size minus three. No shorter
  overlap is excluded. Each is a separate comparison against its own
  scan controls. The two filter widths were not paired against each other.

The [Lean model](../../proofs/SliceSearch.lean) proves the maximum for
the common search given the longest match length at each start, the
four-byte miss boundary and the pair index identity. It assumes correct
slice operations. The separate executable check uses one output per
argument for every new Metal version. All 4,692 replies per version,
target and mode agreed, including binary strings through length 11,
boundary lengths and additional byte strings through length 256.
Both targets also rejected 257-byte arguments. The high-byte tests use
one Latin-1 code point per byte to keep the reference offsets identical.

The [prefix forms](prefix.md) revisit the four-byte period and border
programs with shorter source, fresh controls and the earlier losses
retained below.

## Source and image cost

Tokens use o200k_base on complete formatted files. They exclude the
effort to develop each program. All four primary Metal versions fit
below both matched and original C. Go is shorter throughout. The faster
four-byte versions exceed the original C ceiling by 20 and 16 tokens,
so they remain diagnostics. All new Metal images are larger.

| Program | New tokens Metal / C / Go | Original C tokens | Metal scan bytes | New Metal bytes |
| --- | ---: | ---: | ---: | ---: |
| common | 150 / 160 / 122 | 198 | 1575 | 2411 |
| bigrams | 135 / 142 / 108 | 169 | 1572 | 2344 |
| period | 140 / 161 / 137 | 149 | 1493 | 4704 |
| border | 143 / 164 / 140 | 156 | 1508 | 4717 |
| period4 | 169 / 183 / 150 | 149 | 1493 | 4591 |
| border4 | 172 / 186 / 153 | 156 | 1508 | 4604 |

## Paired results

Times are median wall microseconds per argument including launch and
I/O. Each cell gives sessions one and two. The last columns compare
Metal with its own scan using the median within-block ratio and count
of lower times out of 12. The summary prints the second and eleventh
ordered ratios and separate comparisons against each matched peer.

### 256 inputs

| Program | Metal | C | Go | Metal vs scan | Lower blocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| common | 1.3592 / 1.3070 | 2.1474 / 2.1023 | 2.3242 / 2.4857 | 0.322 / 0.315 | 12 / 12 |
| bigrams | 0.9658 / 0.9511 | 1.5730 / 1.5515 | 2.5029 / 2.5131 | 0.714 / 0.694 | 12 / 12 |
| period | 0.7492 / 0.7540 | 1.2496 / 1.2219 | 2.2091 / 2.0824 | 0.948 / 0.947 | 12 / 9 |
| border | 0.7615 / 0.7901 | 1.2416 / 1.2878 | 2.0904 / 2.3256 | 0.984 / 0.943 | 7 / 12 |
| period4 | 0.6984 / 0.6868 | 1.2166 / 1.2106 | 2.1115 / 1.9725 | 0.910 / 0.905 | 11 / 11 |
| border4 | 0.7345 / 0.7319 | 1.2755 / 1.2443 | 2.0809 / 2.1858 | 0.927 / 0.901 | 9 / 12 |

### 4,096 inputs

| Program | Metal | C | Go | Metal vs scan | Lower blocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| common | 0.5432 / 0.5511 | 0.9497 / 0.9460 | 0.4091 / 0.4122 | 0.155 / 0.155 | 12 / 12 |
| bigrams | 0.3719 / 0.3616 | 0.4749 / 0.4587 | 0.5127 / 0.5033 | 0.600 / 0.588 | 12 / 12 |
| period | 0.2231 / 0.2268 | 0.2405 / 0.2380 | 0.3446 / 0.3279 | 0.989 / 1.024 | 8 / 5 |
| border | 0.2249 / 0.2408 | 0.2422 / 0.2599 | 0.3380 / 0.3764 | 0.972 / 0.988 | 9 / 7 |
| period4 | 0.1801 / 0.1722 | 0.2136 / 0.2108 | 0.2754 / 0.2657 | 0.819 / 0.784 | 12 / 12 |
| border4 | 0.1786 / 0.1821 | 0.2201 / 0.2198 | 0.2647 / 0.2785 | 0.790 / 0.774 | 12 / 12 |

At 4,096 inputs common improved in all 24 blocks. The second through
eleventh ratios were 0.152 to 0.162 and 0.149 to 0.162. Metal led C
but trailed Go in all 24 matched blocks. Bigrams improved in all 24
blocks and led both peers throughout at that size. The one-byte period
result changed direction between sessions. These are selected workloads
after exploratory Metal pilots on the same inputs. They do not establish
a field-wide gain. Every session recorded throttling. CPU, I/O and memory
pressure varied. Standalone startup and build times were not measured.

## Replay

Use the compiler at e5d8ccfc on Linux x86-64 with glibc 2.44, GCC
16.2.1, Go 1.26.11, tiktoken 0.14.0, qemu-aarch64-static and the
repository Lean toolchain. Choose an available core and fresh paths.

```sh
make metal metal-cross
python3 -m evaluation.slices.check
python3 -m unittest evaluation.slices.test_slices
python3 -m evaluation.slices.summary
for session in 1 2; do
  for task in common bigrams period border border4 period4; do
    nice -n 15 python3 -m evaluation.slices.run "$task" --cpu 10 --session "$session" "build/$task-$session.json"
  done
done
```

Each run checks 40 individual fixtures, an empty launch, grouped binary
strings and long and short-overlap controls before timing. Each size
has one excluded warmup and two six-block cycles balancing position and
ordered neighbors. All six programs see the same arguments within a
block. All 1,872 launches including warmups had to match their reference
totals. Raw records include hashes, counters and observation gaps.
Detailed host traces stay private. Acceptance remains unscored.

## Runtime follow-up on unchanged sources

The x86-64 findbytes helper now finishes a partial group after an empty
SSE2 mask by testing the last 16 legal starts together. The overlap can
only repeat misses. Scalar searches with at least two bytes in the needle
compare a two-byte prefix before verifying the rest. The [model](../../proofs/WideScan.lean)
covers progress, exclusion of earlier matches, prefix bounds and suffix
equivalence. Protected-page tests exercise every hit position for 1 to
47 legal starts and widths 1 to 16. This evidence does not prove the
assembly implements the model.

The prior compiler at e783238b produced the same images as the first
study. All matched C and Go images also reproduced byte for byte.
Each new Metal image grew by 56 bytes. Common is now 2,467 bytes and
bigrams is 2,400. Period4 and border4 are 4,647 and 4,660 bytes.
Full source costs are unchanged. Both four-byte programs still exceed
the original C ceiling and remain diagnostic. The one-byte period and
border filters use a different helper and were excluded.

Each cell gives the two session medians of paired elapsed time ratios.
Below one favors the new compiler. The count column compares with the
prior compiler over both sessions. Each launch includes startup.

| Search | Inputs | New / prior | Lower out of 24 | New / GCC | New / Go |
|---|---:|---:|---:|---:|---:|
| Common | 256 | .774 / .799 | 24 | .493 / .520 | .460 / .484 |
| Common | 4096 | .650 / .626 | 24 | .369 / .372 | .883 / .893 |
| Bigrams | 256 | .934 / .916 | 21 | .566 / .569 | .356 / .371 |
| Bigrams | 4096 | .893 / .862 | 24 | .701 / .696 | .632 / .637 |
| Period4 | 256 | .991 / 1.005 | 11 | .568 / .573 | .315 / .317 |
| Period4 | 4096 | .989 / .981 | 16 | .806 / .834 | .632 / .625 |
| Border4 | 256 | 1.065 / 1.001 | 9 | .573 / .582 | .312 / .343 |
| Border4 | 4096 | .970 / .971 | 16 | .823 / .797 | .605 / .661 |

At 4,096 inputs Common beat Go in all 24 pairs. The second through
eleventh new/Go ratios were .850 to .926 and .785 to .918. Bigrams
beat its prior image in all 24 pairs at that size. The corresponding
new/prior ranges were .846 to .961 and .835 to .923. These are descriptive
ranges. Both four-byte filters had ranges spanning one against the prior
compiler at both sizes. Border4 regressed at 256 in the first session.

Three exploratory pilots used these inputs before selecting the change.
Both fresh sessions saw CPU pressure and throttling, the first also saw
I/O pressure. Results cover these four programs on one host. They do
not establish improvements to builds, standalone startup, other inputs
or the frozen field. No independent acceptance run was performed.

Use the same tool versions as above. Save the e783238b metal executable
as build/prior before building the revised compiler. Each session checks
the same controls as the first study and all 416 launch replies. Each
program and size has one excluded warmup followed by three four-block
cycles balancing position and ordered neighbors. The summary reads the
checked-in records. Keep fresh host traces private.

```sh
make metal metal-cross
python3 tests/wide_scan.py
python3 -m evaluation.slices.check
python3 -m unittest evaluation.slices.test_slices evaluation.slices.test_runtime
python3 -m evaluation.slices.runtime_summary
for session in 1 2; do
  nice -n 15 python3 -m evaluation.slices.runtime --prior build/prior --cpu 10 --session "$session" "build/runtime$session.json"
done
```

## One pass over adjacent byte pairs

The stamp variants count distinct adjacent pairs without searching a
prefix. Encode bytes a and b as 256a+b. A zero-initialized table records
the last argument position that contained each key. Positions start at
one. Only the first occurrence in that argument changes the table and
increases the total. This takes one pass even for all-distinct pairs.
The table persists across arguments in one invocation.

The two sessions use compiler 806606e2. Rebuilding at 4a8a1c36 reproduced
all six executable hashes. The sessions rerun the slice
programs alongside matched stamp algorithms with the same 40 field
fixtures. Medians are in session order. Build, empty launch and single
argument measure microseconds per command. The final columns measure
microseconds per argument including launch and printing the total.

| Program | Tokens | File bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Metal slice | 135 | 2400 | 232 / 214 | 145 / 137 | 136 / 135 | 0.925 / 0.893 | 0.362 / 0.328 |
| Metal stamp | 128 | 1499 | 224 / 227 | 136 / 134 | 137 / 138 | 0.762 / 0.736 | 0.227 / 0.220 |
| C slice | 142 | 16072 | 24132 / 24284 | 277 / 259 | 266 / 264 | 1.570 / 1.575 | 0.500 / 0.463 |
| C stamp | 148 | 16048 | 24554 / 24575 | 272 / 262 | 268 / 263 | 1.202 / 1.205 | 0.220 / 0.208 |
| Go slice | 108 | 2395638 | 90395 / 87002 | 491 / 562 | 475 / 526 | 2.423 / 2.667 | 0.554 / 0.531 |
| Go stamp | 112 | 2393072 | 85631 / 84910 | 491 / 520 | 477 / 525 | 2.336 / 2.191 | 0.308 / 0.293 |

At 256 arguments Metal stamp beat Metal slice in 23 of 24 pairs, with
median paired time ratios of 0.839 and 0.816. At 4,096 it won all 24
with ratios of 0.624 and 0.679. Against GCC stamp it won all 24 at 256
and only 11 at 4,096. At that larger size the median paired Metal/GCC
ratios were 1.014 and 1.037. The second through eleventh observations
spanned 0.929 to 1.065 and 0.940 to 1.150. A strict lead remains open.
Go stamp had lower source cost and higher median runtime at both sizes.
Tokens cover the entire formatted program with o200k_base and exclude
development effort. Executable bytes exclude dynamic libraries.

**Memory cost.** All three stamp programs reserve 512 KiB of additional
zero-initialized storage on this target. The small executable omits
those zero bytes. With 4,096 field arguments, median Metal minor page
faults per launch rose from 83 to 91 in each session. In a separate
12-launch check on 510 arguments covering all 65,025 pairs of nonzero
bytes, the medians were 59 and 314. The slice counts were
59, 59, 58, 58, 60, 59, 59, 57, 59, 59, 59, 59 and stamp counts were
314, 314, 314, 315, 314, 316, 314, 314, 314, 315, 314, 315.
Neither had major faults. Faults count events, not resident bytes.

PairStamp.lean proves the key range and uniqueness, the initial and
next-argument invariants, preservation on first occurrence and equality
with list membership counting over any sequence of keys. It assumes
the keys are supplied in order. Generated code is checked separately.
Each Metal mode on native x86-64 and emulated Arm64 passed 4,965
individual answers plus grouped totals and rejected a 257-byte argument.
The checks include embedded high bytes, empty arguments and repeated
arguments. NUL cannot appear inside a command-line argument.

Each phase drops a warmup. Each program contributes 6 warm-cache builds,
12 empty launches, 24 single inputs and 12 blocks per batch size per
session. The six-program cycles balance position and ordered neighbors.
Both sessions recorded CPU pressure, throttling and I/O pressure. The
observations are local to these fixtures and lack independent acceptance.
The frozen field stays unchanged.

Use the measured compiler and cross compiler with the study files,
GCC 16.2.1, Go 1.26.11, tiktoken 0.14.0 and the project Lean toolchain.
Choose a free core and fresh paths. Keep detailed host traces private.

```sh
make metal metal-cross build/metalfmt
python3 -m unittest evaluation.slices.test_stamp
python3 -m evaluation.slices.stamp_check
nice -n 15 python3 -m evaluation.slices.stamp --cpu 10 --session 1 build/stamp1.json
nice -n 15 python3 -m evaluation.slices.stamp --cpu 10 --session 2 build/stamp2.json
```

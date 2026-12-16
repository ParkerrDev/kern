# Prefetching both ends of a comparison prefix

**On all 15 offsets where the first 16-byte load spanned two cache lines, Metal Lang beat the previous build and all three external programs between markers.** The median ratio to prior Metal Lang was 0.7951, or 20.5% less time. Rust still won eight other offsets. These are 557-byte records at a stride of 640 bytes on one x86-64 laptop.

The 32 new stride cases exposed a regression. Metal Lang took 13.9% and 14.4% more time than its previous build on 981-byte records at stride 1,024. The other 31 cases produced 26 gains and five unresolved results. We kept the change for the repeated gains across different layouts, with the regression still open.

On the original 304 inputs, 14 improved against prior Metal Lang between markers, 290 stayed unresolved and none clearly regressed. On that clock Metal Lang beat all three external programs on 217 inputs and lost nine. Timed from launch through exit, it beat all three on every original input. All 432 process comparisons against prior Metal Lang, including the field controls, stayed unresolved. The process wins over other languages predate this optimization on the original inputs.

## What the five programs do

The [C source](window_comparisons.py) calls `memcmp` on each pair. The calls are at 0x13e8 in the GCC executable and 0x154b in Clang. Rust compares pairs of strided windows with `cmp`. Its executable calls through the `memcmp` relocation at 0x19f4f. Those three programs and the host libc match the [previous disassembly](suffix_retry.md#what-the-binaries-do). On this machine the AVX2 routine can decide an early mismatch from the first 32 bytes.

For ordered comparisons of 128 to 1,024 bytes, Metal Lang samples the first 32 results as it produces them. A long batch of early differences can select the [compact loop](../../native/task/abi.md). It checks the first 16 bytes of each record with SSE2 and [selects one eight-byte word](selected_word.md). An equal word sends the current pair to the general helper. A decisive result advances the pointers after the comparison. The record order, loads, stores and fallback are unchanged.

The [previous study](copy_tiles.md) found six regressions between the markers in a sweep of 64 starting positions. All six placed the first 16 bytes across a line boundary. An exploratory run with padding after the older copy routine left a gap even with the later instructions at matching addresses. Further short runs tried different hint instructions, distances and endpoints. Those runs informed the choice of candidate. They cannot estimate the effect of any one change. We fixed the [patch, five program hashes and 32 new stride cases](stride_lines.md) in commit `921d1c5` before timing those new cases. The original comparisons and offset sweep reuse layouts seen in development.

Both Metal Lang executables check the lookahead bound at file offset 0x2887. Metal Lang 1e39d92 issues two `prefetcht0` hints 16 strides ahead. The new code issues four `prefetchnta` hints at 0x288c, 0x2891, 0x2896 and 0x289c for bytes 0 and 23 of each operand 24 strides ahead. The first demand load moved from 0x2896 to 0x28a2. The prepared program grew 12 bytes, from 14,334 to 14,346. Both field controls use identical executables across the two Metal Lang builds.

## What the trace establishes

The [Lean checks](../../proofs/ByteOrder.lean) cover the bound on both addresses, the last 24 records and the coverage of a 24-byte prefix by the 64-byte lines containing its endpoints. The [instruction checks](../../tests/optimized.py) cover the emitted guard and four hints. These checks leave the full compiler and hardware behavior outside the proof.

We traced the two prepared executables on 16 packed inputs, eight with alternating positions, the 64 starting offsets and the 32 new stride cases. The [trace reader](hint_trace.py) checks the register values at the guard and the exact sequence of instructions through the first load. It uses QEMU with chaining disabled, one instruction per translation block and a separate check of every reply and marker. The first 32 comparisons per case run before the loop.

| Build | Compact records | Future records | Prefix spans two lines | Hints issued | Records without hints |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior Slop | 210,827 | 208,907 | 70,054 | 417,814 | 1,920 |
| Slop | 210,827 | 207,947 | 69,728 | 831,788 | 2,880 |

The [trace counts](history/prefix_hints/traces.json) count a future pair once, including when the two operands both cross a line. A split prefix may still need only the first 16 bytes. Many hints address the same line twice. Execution under emulation establishes which hints ran. It cannot tell whether a physical processor fetched a line or how long a cache miss took.

A separate check built 480 cases with strides shorter than the record width. The byte oracle runs after all mutations, so a later change can affect an earlier overlapping window. All five executables gave the expected 158,640 comparisons apiece. These runs contribute no timings.

## Between the markers

The primary clock includes the start handshake. Counts in each cell give **faster / unresolved / slower** for Metal Lang against the named build. Joint means Metal Lang beat all three external builds, at least one stayed unresolved with no loss, or at least one beat Metal Lang. Ratios divide Metal Lang time by the reference time. Each median gives equal weight to each input and schedule.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 35 / 13 / 0 | 28 / 20 / 0 | 39 / 9 / 0 | 22 / 26 / 0 | 0.9952 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 14 / 2 / 0 | 15 / 1 / 0 | 14 / 2 / 0 | 1.0003 |
| Uneven lengths | 0 / 32 / 0 | 31 / 1 / 0 | 31 / 1 / 0 | 32 / 0 / 0 | 31 / 1 / 0 | 0.9996 |
| Earlier distributions | 0 / 32 / 0 | 29 / 3 / 0 | 29 / 2 / 1 | 30 / 2 / 0 | 27 / 4 / 1 | 0.9997 |
| Wider records | 0 / 48 / 0 | 47 / 1 / 0 | 46 / 2 / 0 | 47 / 1 / 0 | 46 / 2 / 0 | 1.0025 |
| Changing positions | 6 / 58 / 0 | 60 / 4 / 0 | 56 / 8 / 0 | 55 / 9 / 0 | 52 / 12 / 0 | 0.9980 |
| Matched offsets | 8 / 56 / 0 | 40 / 24 / 0 | 32 / 25 / 7 | 42 / 21 / 1 | 25 / 31 / 8 | 0.9950 |
| **Original 304** | 14 / 290 / 0 | 257 / 47 / 0 | 236 / 60 / 8 | 260 / 43 / 1 | 217 / 78 / 9 | 0.9985 |
| All 64 offsets | 20 / 44 / 0 | 31 / 33 / 0 | 31 / 33 / 0 | 31 / 25 / 8 | 15 / 41 / 8 | 0.9565 |
| Fields with markers | 0 / 16 / 0 | 14 / 2 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 13 / 3 / 0 | 1.0076 |
| Changing alignment | 26 / 5 / 1 | 30 / 2 / 0 | 31 / 1 / 0 | 30 / 2 / 0 | 30 / 2 / 0 | 0.8113 |

## Complete processes

This clock includes launch, input handling and exit on the same trials. Fields without markers have only this clock. The field controls compare the same Metal Lang bytes under two different launch labels.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 1.0005 |
| Batches | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 1.0020 |
| Uneven lengths | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 1.0004 |
| Earlier distributions | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9997 |
| Wider records | 0 / 48 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 0.9996 |
| Changing positions | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 0.9993 |
| Matched offsets | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 0.9992 |
| **Original 304** | 0 / 304 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 0.9997 |
| All 64 offsets | 0 / 64 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 0.9984 |
| Fields with markers | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 0.9986 |
| Changing alignment | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9960 |
| Fields without markers | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 1.0081 |

Across the 304 original inputs the range below covers all 608 process estimates per peer. The last column is the largest upper endpoint across the adjusted intervals.

| Reference | Smallest | Median | Largest | Highest upper limit |
| --- | ---: | ---: | ---: | ---: |
| Prior Slop | 0.9846 | 0.9997 | 1.0184 | 1.0642 |
| GCC C | 0.4032 | 0.7845 | 0.8042 | 0.8166 |
| Clang C | 0.4007 | 0.7808 | 0.8036 | 0.8192 |
| Rust | 0.2668 | 0.7154 | 0.7354 | 0.7494 |

## Which layouts changed

For the [offset sweep](line_sweep.md), each Metal Lang buffer begins 16 bytes into a 64-byte line. The stride is 640. Input offsets 0 through 24 and 48 through 63 keep the prefix in one line. At offsets 25 through 32, the third word could need the next line. At 33 through 47, the first 16 bytes already span two lines.

In the [stride experiment](stride_lines.md), each width has the same sequence of signed answers and mismatch positions at all four strides. Residue 0 keeps the same placement. Residue 32 alternates between two positions and 16 or 48 cycles through four. The record spacing also changes packet length. Compare the two builds within each layout. Comparing raw times across layouts cannot isolate the cost of a line crossing.

| Clock and positions | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Markers, one line | 0 / 41 / 0 | 8 / 33 / 0 | 16 / 25 / 0 | 8 / 25 / 8 | 0 / 33 / 8 | 0.9670 |
| Markers, third word may cross | 5 / 3 / 0 | 8 / 0 / 0 | 0 / 8 / 0 | 8 / 0 / 0 | 0 / 8 / 0 | 0.9386 |
| Markers, first load crosses | 15 / 0 / 0 | 15 / 0 / 0 | 15 / 0 / 0 | 15 / 0 / 0 | 15 / 0 / 0 | 0.7951 |
| Markers, stride mod 64 = 0 | 4 / 3 / 1 | 6 / 2 / 0 | 7 / 1 / 0 | 6 / 2 / 0 | 6 / 2 / 0 | 0.8772 |
| Markers, stride mod 64 = 16 | 7 / 1 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.8053 |
| Markers, stride mod 64 = 32 | 7 / 1 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.8268 |
| Markers, stride mod 64 = 48 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.8038 |
| Process, one line | 0 / 41 / 0 | 41 / 0 / 0 | 41 / 0 / 0 | 41 / 0 / 0 | 41 / 0 / 0 | 0.9993 |
| Process, third word may cross | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 1.0000 |
| Process, first load crosses | 0 / 15 / 0 | 15 / 0 / 0 | 15 / 0 / 0 | 15 / 0 / 0 | 15 / 0 / 0 | 0.9960 |
| Process, stride mod 64 = 0 | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9961 |
| Process, stride mod 64 = 16 | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9956 |
| Process, stride mod 64 = 32 | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9956 |
| Process, stride mod 64 = 48 | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 0.9963 |

Of the 64 offsets, 20 improved over prior Metal Lang between markers. The other 44 stayed unresolved. In addition to the 15 first-load crossings, five of the eight positions where only the third word could need the next line improved. All 41 single-line positions stayed unresolved against prior Metal Lang.

At width 981, the first record starts at offset 34. With a fixed stride of 1,024 the first load crosses a line on every record. Both schedules showed a slowdown against prior Metal Lang. The same ordered records at strides 1,040, 1,056 and 1,072 all improved. The one regression means that a split first load is insufficient to predict a gain. Testing more record widths on either side of a power-of-two stride would help separate spacing from position.

### The six earlier regressions

These inputs lost to the build before the [copy change](copy_tiles.md). The estimates below compare the hint change directly to Metal Lang **with** that copy change, 1e39d92. This is a new comparison. It cannot establish a recovery relative to the older executable. Each schedule shows its ratio and adjusted interval.

| Earlier regression | Clock | Schedule 1 | Schedule 2 | Verdict vs prior Slop |
| --- | --- | ---: | ---: | --- |
| 557-sweep-34 | Markers | 0.7904 [0.7459, 0.8301] | 0.7849 [0.7468, 0.8266] | faster |
| 557-sweep-34 | Process | 0.9919 [0.9750, 1.0030] | 0.9982 [0.9885, 1.0081] | open |
| 557-sweep-36 | Markers | 0.7925 [0.7555, 0.8300] | 0.7841 [0.7543, 0.8143] | faster |
| 557-sweep-36 | Process | 0.9984 [0.9827, 1.0134] | 0.9956 [0.9824, 1.0088] | open |
| 557-sweep-38 | Markers | 0.8034 [0.7663, 0.8422] | 0.7999 [0.7707, 0.8301] | faster |
| 557-sweep-38 | Process | 1.0007 [0.9901, 1.0139] | 0.9994 [0.9854, 1.0168] | open |
| 557-sweep-40 | Markers | 0.7965 [0.7626, 0.8306] | 0.7951 [0.7631, 0.8309] | faster |
| 557-sweep-40 | Process | 0.9871 [0.9597, 1.0053] | 0.9962 [0.9842, 1.0078] | open |
| 557-sweep-43 | Markers | 0.7971 [0.7645, 0.8265] | 0.7935 [0.7587, 0.8276] | faster |
| 557-sweep-43 | Process | 0.9929 [0.9827, 1.0037] | 0.9959 [0.9820, 1.0087] | open |
| 557-sweep-47 | Markers | 0.8002 [0.7669, 0.8344] | 0.7951 [0.7485, 0.8483] | faster |
| 557-sweep-47 | Process | 0.9982 [0.9870, 1.0110] | 0.9929 [0.9801, 1.0074] | open |

### Where Clang still wins

At offset 29 the measured Clang buffers start on a line boundary, so the first 32 bytes occupy positions 29 through 60. Metal Lang's prefix occupies positions 45 through 68. A mismatch in the third word requires the next line. All four packed inputs at that offset lost to Clang between markers. At width 211 Metal Lang took 6.7% and 6.3% less time than prior Metal Lang, yet 18.0% and 13.9% more time than Clang. The same two schedules gave process ratios of 0.7921 and 0.7794 against Clang. At width 1,024 the gains over prior Metal Lang were 8.7% and 10.3%. The two remaining widths were unresolved against prior Metal Lang. Several things differ between the Clang and Metal Lang loops, so the addresses alone cannot explain those results.

## Individual losses

Every slower verdict is listed below with its schedule ratios and adjusted intervals. The [raw schedules](history/prefix_hints/receipts.json) and the [process estimates](history/prefix_hints/wall.json.xz) also include all faster and unresolved comparisons.

| Clock | Study | Input | Reference | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | ---: | ---: |
| Markers | groups | 127-dense | Clang C | 1.0286 [1.0058, 1.0528] | 1.0333 [1.0138, 1.0565] |
| Markers | offsets | 1024-near-0 | Clang C | 1.1492 [1.1037, 1.1958] | 1.1002 [1.0571, 1.1535] |
| Markers | offsets | 1024-packed-29 | Clang C | 1.1523 [1.0717, 1.2350] | 1.0999 [1.0310, 1.1917] |
| Markers | offsets | 1024-quiet-0 | Clang C | 1.0500 [1.0080, 1.0828] | 1.0502 [1.0131, 1.1014] |
| Markers | offsets | 1024-quiet-9 | Rust | 1.0534 [1.0056, 1.1038] | 1.0592 [1.0213, 1.1048] |
| Markers | offsets | 1024-spaced-0 | Clang C | 1.1331 [1.0956, 1.1714] | 1.0835 [1.0432, 1.1303] |
| Markers | offsets | 211-packed-29 | Clang C | 1.1799 [1.1113, 1.2339] | 1.1389 [1.0914, 1.1893] |
| Markers | offsets | 723-packed-29 | Clang C | 1.1800 [1.1062, 1.2473] | 1.1020 [1.0330, 1.1874] |
| Markers | offsets | 865-packed-29 | Clang C | 1.1807 [1.1210, 1.2481] | 1.1123 [1.0318, 1.1942] |
| Markers | sweep | 557-sweep-0 | Rust | 1.0412 [1.0016, 1.0819] | 1.0501 [1.0098, 1.0906] |
| Markers | sweep | 557-sweep-15 | Rust | 1.0868 [1.0401, 1.1415] | 1.0491 [1.0082, 1.0958] |
| Markers | sweep | 557-sweep-48 | Rust | 1.0658 [1.0190, 1.1121] | 1.0643 [1.0019, 1.1292] |
| Markers | sweep | 557-sweep-49 | Rust | 1.0725 [1.0238, 1.1353] | 1.0641 [1.0087, 1.1394] |
| Markers | sweep | 557-sweep-51 | Rust | 1.0634 [1.0079, 1.1082] | 1.0487 [1.0080, 1.1010] |
| Markers | sweep | 557-sweep-59 | Rust | 1.0611 [1.0164, 1.1134] | 1.0594 [1.0089, 1.1054] |
| Markers | sweep | 557-sweep-61 | Rust | 1.0549 [1.0120, 1.0981] | 1.0502 [1.0051, 1.0913] |
| Markers | sweep | 557-sweep-62 | Rust | 1.0846 [1.0074, 1.2241] | 1.0517 [1.0065, 1.0947] |
| Markers | stride | 981-stride-0 | Prior Slop | 1.1393 [1.0998, 1.1787] | 1.1441 [1.0969, 1.1958] |

## Method and limits

There are 432 cases. Each uses two schedules of five warmup blocks and 240 measured blocks. Every block runs all five programs and checks exit status and every reply. All 120 orders occur twice per measured schedule. That makes 1,036,800 timed executions and 21,600 warmups. The 16 field cases with no markers appear only under process time. Prepared cases supply both clocks from one execution. Legacy identifiers in the source, receipts and raw samples stay unchanged.

The [estimator](two_fields.py) takes the geometric mean of paired time ratios. It uses the envelope of simultaneous 95% bootstrap intervals from individual blocks and groups of six consecutive blocks. The adjustment covers all case and peer comparisons within one study, schedule and clock. It does not cover all studies together or the exploratory choices. A faster verdict requires the upper limits and both launch-order medians below one in both schedules. Slower requires the lower limits and medians above one in both. Unresolved includes small effects and conflicting results.

The [host summaries](history/prefix_hints/hosts.json) preserve 1,448 readings from 20 captures at a nominal one-second interval. Every capture reported CPU pressure above 5% and an increase in a throttling counter. Eight reported I/O pressure above 5%. Median system CPU usage ranged from 7.4% to 19.1%. No power profile or AC transition was recorded. The machine reported AC power and the performance profile throughout. The observer ran on logical CPU 6, which also ran other checks. The measured programs ran at low priority on logical CPU 10. Smallest observed clock steps ranged from 26 to 38 ns. Neither these steps nor the intervals bound all sources of error.

The counters cannot attribute throttling to a specific program. Process access and GPU data were partial. Short processes may escape sampling. Energy counters were incomplete and there was no wall power meter. These local development runs leave independent replication, other processors, sustained use, energy and formal acceptance open.

## Replay and reproduce

Run the following from the repository root with Python and NumPy. The first command checks input hashes, launch balance, replies and marker intervals. The second recomputes the process intervals from those same launches. Omit `--replay` to print the saved tables. The last command reports the line placements, guard counts and earlier regressions.

```sh
export OPENBLAS_NUM_THREADS=1
python3 -B -m evaluation.micro.pair_replay --prefix-hints
python3 -B -m evaluation.micro.copy_tiles --prefix-hints --replay
python3 -B -m evaluation.micro.hint_summary
```

To collect new observations on Linux x86-64, set `CPU` to an available logical CPU. Leave another CPU available for the observer. The build needs the Metal Lang tools, GCC, Clang, Rust and the dependencies of the [window study](window_comparisons.py). The trace check also needs `qemu-x86_64-static` with single-instruction translation and instruction logging. Keep the [program hashes](stride_lines.md#fixed-programs), [input and compiler identities](history/prefix_hints/windows.json) and [archive digests](history/prefix_hints/receipts.json) with the results. A different toolchain can produce a different executable.

```sh
set -eu
repo=$PWD
mkdir -p build
d=$(mktemp -d "$PWD/build/prefix_hints.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 1e39d92 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/stride_lines.patch
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.offset_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.switch_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.range_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.line_sweep "$out" --collect "$CPU"
git -C "$repo" archive 921d1c5 evaluation/micro/stride_lines.py | tar -xf -
python3 -B -m evaluation.micro.stride_lines "$out" --collect "$CPU"
cd "$repo"
python3 -B -m evaluation.micro.pair_replay --prefix-hints --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --prefix-hints --hosts "$out" > "$out/export/hosts.json"
python3 -B -m evaluation.micro.copy_tiles --prefix-hints --export "$out/export"
python3 -B -m evaluation.micro.hint_trace "$out/windows-run/prepared" --overlap
python3 -B -m evaluation.micro.hint_trace "$out/windows-run/prepared" --export > "$out/export/traces.json"
```

On matching executables, omit `--export` and the redirection from the last command to check the trace summaries against the archive.

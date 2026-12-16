# Copying disjoint inputs in 16 KiB blocks

**The median ratio of Metal Lang process time to prior Metal Lang was 0.9758 on 304 inputs, a 2.4% reduction.** The new build finished sooner on 233 cases, with 71 unresolved and no clear process losses. Metal Lang beat GCC C, Clang C and Rust on process time for all 304. The [previous build](comparison_wall.md) also beat all three on this measure.

We kept the change for the reduction in complete process time and first-copy costs. It comes with tradeoffs. Between markers, the new build beat prior Metal Lang twice and lost three times on the original cases. It lost another six times on the separate 64-offset sweep, where 63 process comparisons improved. These results do not imply faster comparisons in a long-running process.

## What changed in the executable

In the [previous comparison](comparison_wall.md), most time elapsed outside the markers. All five programs first copy the two inputs. The [generated C](window_comparisons.py) calls `memcpy`. The measured GCC program calls it at 0x129d and 0x12c5, Clang at 0x1347 and 0x135e. The Rust executable calls through the `memcpy` import at 0x19dea and 0x19e18. On this host, `memcpy` and `memmove` resolved to the same glibc routine, `__memcpy_avx_unaligned_erms` at library offset 0x1768c0. Its code includes vector loads, threshold checks, `rep movsb` and a streaming path. Disassembly alone cannot tell us which path won a given trial.

Metal Lang uses its own [checked helper](../../native/task/runtime.s). The [measured change](history/copy_tiles/measured.patch) applies when both ranges are valid, they do not overlap, the count is at least 65,536 and a private hint records a different destination. Before, the helper wrote one byte every 4 KiB from the end, then copied the entire range forward. The new loop copies a suffix of at most 16 KiB at a time. Each block makes those early stores and immediately copies forward before moving to the preceding block. This shortens the gap between the early stores and the copy. A repeated destination still uses one forward copy. No new CPU feature is required.

Both helpers start at file offset 0x13e5. In the new helper the block limit is at relative offset 0x316, the early stores begin at 0x330 and the string move is at 0x343. The helper grew from 1,333 to 1,382 bytes. The prepared comparison executable grew from 14,282 to 14,334 bytes. The word selection at 0x2873 moved to 0x28a4 with identical bytes through the comparison and decision. Code placement and the initial cache state can both affect the timed loop. This experiment does not isolate their effects.

The new layout also adds 48 bytes to each of five x86-64 builds of the search utility. All 24 mapped procedures in each build moved by 48 bytes. We checked every instruction difference inside those spans. Only branch and call displacements changed, preserving their targets. The [search replay](../../tests/search_proofs.py) checks the new image and map hashes. AArch64 images and maps kept their previous hashes.

The [model](../../proofs/ByteCopy.lean) proves that these stores and block moves give the original bytes at all destination offsets under its disjointness and range assumptions. The [guarded native tests](../../tests/slices.c) place both ends next to inaccessible memory, vary the final block around 4 KiB steps, test a one-byte overlap in both directions and change the source before a repeated call. The model does not prove the machine code or the timings.

## Complete processes

We chose process time as the primary measurement for this experiment because both input copies precede the first marker. The [launcher](measure.py) starts the clock immediately before spawning each child and stops after waiting for it to exit. This includes startup, input from memory-backed files, preparation, synchronization, work, output and shutdown. Parent fixture preparation and reply checks fall outside. The Metal Lang executables are static. The C and Rust executables load shared libraries. We cannot attribute their entire time difference to copying.

The three counts in each cell are faster / unresolved / slower. Joint means faster than GCC C, Clang C and Rust together. A single clear loss counts as slower. Prior Metal Lang is the paired control for the compiler change. Ratios divide candidate time by reference time. The median gives every case and schedule equal weight.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows | 3 / 45 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 0.9868 |
| Batches | 15 / 1 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 0.9719 |
| Uneven lengths | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9739 |
| Earlier distributions | 31 / 1 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9755 |
| Wider records | 39 / 9 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 48 / 0 / 0 | 0.9765 |
| Changing positions | 57 / 7 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 0.9752 |
| Matched offsets | 56 / 8 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 0.9747 |
| **Original 304** | 233 / 71 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 304 / 0 / 0 | 0.9758 |
| All 64 offsets | 63 / 1 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 64 / 0 / 0 | 0.9721 |
| Fields with markers | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 0.9997 |
| Fields without markers | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 1.0012 |

The following ranges cover the 608 point estimates per reference in the original 304 cases. The highest upper limit includes interval uncertainty.

| Reference | Smallest | Median | Largest | Highest upper limit |
| --- | ---: | ---: | ---: | ---: |
| Prior Slop | 0.9629 | 0.9758 | 1.0118 | 1.0489 |
| GCC C | 0.3970 | 0.7832 | 0.7987 | 0.8257 |
| Clang C | 0.4020 | 0.7798 | 0.7939 | 0.8237 |
| Rust | 0.2677 | 0.7145 | 0.7338 | 0.7611 |

## Between the markers

The second clock starts after the ready signal and includes the start and done handshake. The program writes its reply afterwards. The 16 field controls without markers use only the process clock. The final 64 offsets probe the same records at different positions and stay outside the original 304.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint | Median vs prior |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows | 0 / 46 / 2 | 33 / 15 / 0 | 29 / 19 / 0 | 39 / 9 / 0 | 26 / 22 / 0 | 1.0184 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 0.9903 |
| Uneven lengths | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 0.9873 |
| Earlier distributions | 0 / 32 / 0 | 29 / 3 / 0 | 29 / 3 / 0 | 32 / 0 / 0 | 29 / 3 / 0 | 0.9908 |
| Wider records | 2 / 45 / 1 | 47 / 1 / 0 | 46 / 2 / 0 | 48 / 0 / 0 | 46 / 2 / 0 | 0.9928 |
| Changing positions | 0 / 64 / 0 | 57 / 7 / 0 | 51 / 13 / 0 | 54 / 9 / 1 | 49 / 14 / 1 | 1.0014 |
| Matched offsets | 0 / 64 / 0 | 41 / 23 / 0 | 34 / 25 / 5 | 42 / 22 / 0 | 27 / 32 / 5 | 1.0109 |
| **Original 304** | 2 / 299 / 3 | 254 / 50 / 0 | 236 / 63 / 5 | 262 / 41 / 1 | 224 / 74 / 6 | 1.0013 |
| All 64 offsets | 0 / 58 / 6 | 31 / 33 / 0 | 23 / 41 / 0 | 30 / 33 / 1 | 7 / 56 / 1 | 1.0324 |
| Fields with markers | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 14 / 2 / 0 | 13 / 3 / 0 | 1.0019 |

## Individual losses

Both schedules must show a loss under the rule below. The brackets give the simultaneous intervals. The [process estimates](history/copy_tiles/wall.json.xz) and [per-study reports](history/copy_tiles) include every unresolved result too.

| Clock | Study | Input | Reference | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | ---: | ---: |
| Markers | windows | 8192-1024-893-512 | Prior Slop | 1.0934 [1.0514, 1.1351] | 1.1030 [1.0537, 1.1783] |
| Markers | windows | 8192-256-244-2048-offset8 | Prior Slop | 1.0406 [1.0121, 1.0683] | 1.0475 [1.0021, 1.1053] |
| Markers | ranges | 509-escape | Prior Slop | 1.0350 [1.0032, 1.0885] | 1.0456 [1.0085, 1.0914] |
| Markers | switches | 663-boundary | Rust | 1.0574 [1.0005, 1.1036] | 1.0648 [1.0214, 1.1032] |
| Markers | offsets | 1024-near-0 | Clang C | 1.0739 [1.0156, 1.1303] | 1.0587 [1.0016, 1.1525] |
| Markers | offsets | 1024-packed-29 | Clang C | 1.1983 [1.1279, 1.2681] | 1.1405 [1.0731, 1.2144] |
| Markers | offsets | 211-packed-29 | Clang C | 1.2443 [1.1865, 1.2978] | 1.1655 [1.1080, 1.2262] |
| Markers | offsets | 723-packed-29 | Clang C | 1.1309 [1.0558, 1.2075] | 1.0581 [1.0042, 1.1142] |
| Markers | offsets | 865-packed-29 | Clang C | 1.1872 [1.1188, 1.2532] | 1.1346 [1.0771, 1.2004] |
| Markers | sweep | 557-sweep-2 | Rust | 1.0576 [1.0054, 1.1172] | 1.0696 [1.0129, 1.1418] |
| Markers | sweep | 557-sweep-34 | Prior Slop | 1.0555 [1.0023, 1.1162] | 1.0456 [1.0051, 1.0893] |
| Markers | sweep | 557-sweep-36 | Prior Slop | 1.0630 [1.0061, 1.1599] | 1.0679 [1.0217, 1.1197] |
| Markers | sweep | 557-sweep-38 | Prior Slop | 1.0524 [1.0113, 1.0959] | 1.0624 [1.0140, 1.1114] |
| Markers | sweep | 557-sweep-40 | Prior Slop | 1.0565 [1.0142, 1.1010] | 1.0545 [1.0014, 1.1122] |
| Markers | sweep | 557-sweep-43 | Prior Slop | 1.0745 [1.0081, 1.1373] | 1.0833 [1.0335, 1.1461] |
| Markers | sweep | 557-sweep-47 | Prior Slop | 1.0683 [1.0158, 1.1288] | 1.0497 [1.0116, 1.0900] |

## Checked copies in isolation

The median of the paired estimates fell 4.9% on discarded memory and 6.9% on resident memory relative to prior Metal Lang. It fell 10.2% on the second copy. The fourth copy showed no clear gains. One aligned 1 MiB case was slower, with ratios of 1.0130 [1.0041, 1.0227] and 1.0132 [1.0021, 1.0271]. Both builds take the same repeated-destination path. We cannot separate the effect of the earlier calls from code layout and noise.

| Destination | Reference | Faster | Open | Slower | Median ratio | Range |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Discarded | Prior Slop | 14 | 10 | 0 | 0.9514 | 0.8784 to 1.0043 |
| Discarded | Checked libc | 21 | 3 | 0 | 0.8121 | 0.7924 to 1.0001 |
| Resident | Prior Slop | 14 | 10 | 0 | 0.9307 | 0.8123 to 1.0056 |
| Resident | Checked libc | 12 | 12 | 0 | 0.9590 | 0.8173 to 1.0386 |
| Second | Prior Slop | 21 | 3 | 0 | 0.8980 | 0.7361 to 1.0056 |
| Second | Checked libc | 21 | 3 | 0 | 0.8916 | 0.7378 to 1.0054 |
| Fourth | Prior Slop | 0 | 23 | 1 | 1.0012 | 0.9906 to 1.0174 |
| Fourth | Checked libc | 0 | 24 | 0 | 0.9994 | 0.9882 to 1.0170 |

The [driver](copy_pages.c) runs the two exact helper bodies from the measured programs and a checked C call to libc `memmove` on disjoint private mappings. The adapters supply the seventh argument and a private hint. The [schedule](copy_pages.py) uses lengths 65,535, 65,536, 65,537, 131,071, 262,144, 524,325, 1,048,576 and 2,097,152. Destination and source offsets are (0, 0), (16, 64) and (23, 11). Each state includes the three controls below the threshold. Both schedule estimates for every case contribute to the median and range.

Discarded means the destination mapping was discarded with `MADV_DONTNEED` before each call. Resident means a byte fill preceded the first copy. Second and fourth mean one or three prior calls to the same destination after that fill. Immediately before the timed call the harness changes source bytes at 4 KiB intervals and the final byte. It checks the return status, every destination byte and the applicable hint. Input setup, source changes and validation are outside the `CLOCK_MONOTONIC_RAW` interval. The call and clock overhead remain. Neither discarded pages nor prefilled pages specify an exact hardware cache state.

We tried several block sizes and directions in exploratory runs before choosing 16 KiB. The later [raw helper measurements](history/copy_tiles/pages.json.xz) include 138,240 timed calls and 2,880 warmups across two schedules. This is local follow-up evidence after tuning. It cannot establish an optimal block size.

## Method and limitations

Each of 400 program cases has two schedules with five warmup blocks and 240 measured blocks. Each block runs all five programs in a shuffled order. Every permutation occurs twice in the measured blocks for each case. That gives 960,000 measured executions and 20,000 warmups. All replies and exit statuses are checked. Of the 304 original inputs, 301 include at least one operand of 64 KiB or more. We retained the smaller inputs as controls. The isolated helper experiment balances all six permutations of three controls 40 times per case and schedule.

The [estimator](two_fields.py) takes the geometric mean of paired time ratios. It takes the outer limits of two bootstrap intervals, resampling individual blocks and groups of six consecutive blocks. The two-sided 95% adjustment covers all cases and peers within each study, clock and schedule, or within one destination state and schedule for isolated copies. It does not cover all experiments or the exploratory choices. Both intervals and both launch-order medians must favor the same program in both schedules. Unresolved includes small differences and conflicting results. It does not establish equality.

All 18 program captures ran on AC power under the performance profile on one Intel Core i9-14900HX laptop. None recorded a profile change. Every capture reported CPU pressure above 5% and an increase in a CPU throttling counter. Eight also reported I/O pressure above 5%. Both isolated copy captures had the CPU warnings too. The [host summaries](history/copy_tiles/hosts.json) preserve 1,336 readings, sampled nominally once per second, with trace digests. The observer ran on logical CPU 6 and the programs ran on CPU 10 at low priority. Other checks also used CPU 6. Median system CPU usage across captures ranged from 7.9% to 18.3%. The smallest observed clock increments ranged from 25 to 36 ns. Clock increments cannot bound the overall measurement error. GPU utilization and process access were partial. Short processes can escape sampling. We had no wall power meter or complete energy counters. A machine-wide counter does not attribute throttling to the measured task. These are local development observations. Independent replication, other processors, sustained use, energy and performance on other languages remain open.

## Replay and reproduce

Run these checks from the repository root. The first replay validates raw schedules, replies and estimates. The others recompute the process intervals and the isolated copy estimates. Omit the replay flag from the last two commands to print the saved tables.

```sh
export OPENBLAS_NUM_THREADS=1
python3 -B -m evaluation.micro.pair_replay --copy-tiles
python3 -B -m evaluation.micro.copy_tiles --replay
python3 -B -m evaluation.micro.copy_pages --replay
```

To collect fresh data, set `CPU` to an available logical CPU and leave at least one other CPU available for the observer. Use Linux x86-64 with the build tools, Clang, GCC, Rust and NumPy. The evidence uses the historical source labels in the measurement files. These commands keep generated files under the checkout's build directory. The replay tools come from the current checkout. The two measured compiler builds differ only by the archived runtime change. The [receipts](history/copy_tiles/receipts.json) bind program sizes and archive digests. The [window report](history/copy_tiles/windows.json) identifies the executables, source, compiler and library.

```sh
repo=$PWD
mkdir -p build
d=$(mktemp -d "$PWD/build/copy_tiles.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 0178c56 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/copy_tiles/measured.patch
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
cd "$repo"
python3 -B -m evaluation.micro.copy_pages --cpu "$CPU" --collect "$out/pages" "$out/windows-run/prepared" "$d/current" "$d/prior"
python3 -B -m evaluation.micro.pair_replay --copy-tiles --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --copy-tiles --hosts "$out" > "$out/export/hosts.json"
python3 -B -m evaluation.micro.copy_tiles --export "$out/export"
```

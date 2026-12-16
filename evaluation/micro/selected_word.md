# Selecting one word after a 16-byte comparison

**On 211-byte records at offset 29, Metal Lang took 14.4% and 15.8% less time than the previous build. Clang still finished first.** The revised x86-64 loop reads the third eight-byte word only when the first two match. The prepared comparison program grew by 40 bytes.

On the original 304 inputs, Metal Lang beat the three external programs together on 204. Clang beat Metal Lang on four. The remaining 96 have at least one unresolved comparison. The [previous study](suffix_retry.md) reported 245 joint wins. Of those, 43 reopened. Two open inputs became wins. One loss became unresolved. Different verdicts across experiments cannot establish a speed change.

The direct comparison against Metal Lang 2e2722e found three faster inputs, 301 open and none slower. Two gains came from a batch where the power profile changed mid-run. The repeats and the [separately planned test at all offsets](line_sweep.md) appear below. These local results leave independent evaluation and acceptance open.

## Where the time went

The [program sources](window_comparisons.py) compare the same pairs in order. GCC and Clang compile the C loop into calls to `memcmp` at 0x13e8 and 0x154b. Rust walks pairs of strided windows. Its call at 0x19f4f uses the relocation at 0x5f070. All three executables and the host libc match the [earlier disassembly](suffix_retry.md#what-the-binaries-do). The selected `__memcmp_avx2_movbe` implementation can decide these early differences from the first 32 bytes.

Why did Clang win on all four packed cases at offset 29? Clang places its input buffers at 0x6040c0 and 0x7040c0. Its 32-byte check reads positions 29 through 60 within a 64-byte line. The Metal Lang buffers start 16 bytes into a line. The previous build always examined positions 45 through 68, crossing into the next line. A stride divisible by 64 repeats that placement on every record. Clang and Metal Lang also execute different instructions, so this comparison alone cannot isolate an alignment cost.

Moving both Metal Lang buffers 48 bytes in an exploratory trial helped all four cases at offset 29. For width 211, the ratio of median times to the unmodified program was 0.596 at offset 29 and 1.502 at offset 51. Padding shifted the problem to other inputs. An unrolled version took 14,378 bytes and needed another end check. These short pilots guided selection. They have no weight in the result counts.

### How the new loop decides

The [measured patch](history/selected_word/measured.patch) keeps the [compiler's sampling rule](../../src/task_repeat.s). It considers the compact path for widths 128 through 1024. Of the first 32 comparisons, at least 12 must be unequal and every first difference must fall within the first 32 bytes. At least 257 records must remain.

1. Compare the first 16 bytes with SSE2. Increment the 16-bit equality mask in a 32-bit register at 0x2873. Its value is now between 1 and 65,536. The low set bit identifies the first difference or position 16 when the first 16 bytes match.
2. At 0x2875 and 0x2878, `bsf` and `and` round that position down to 0, 8 or 16. Load one eight-byte word per input at the selected position. Reverse each word's bytes and compare it as an unsigned integer. All earlier bytes agree.
3. A tie means the first 24 bytes agree. At 0x288c the code retries the current record with the ordinary helper before writing anything. Otherwise it writes the result at 0x289f and advances. It keeps the pointers in registers and checks a precomputed limit before prefetching 16 strides ahead. The previous loop issued hints eight strides ahead and reset a countdown every 32 records.

The [calling convention](../../native/task/abi.md) preserves ordered writes even when a reply changes the next input. The [four new Lean theorems](../../proofs/ByteOrder.lean) cover the selector, hint bound, equality condition and order of an unequal word. They do not verify the full emitted program. The [tests](../../tests/optimized.py) keep the original tight allocation and add space to reach the optimized path. Local instruction traces confirmed that the tight case used the fallback. The larger case made 34 compact stores before retrying the next comparison. With 288, 289 and 290 records, the compact loop emitted 0, 257 and 258 replies. The last two issued pairs of hints on 241 and 242 records. An additional local overlap check compared 158,640 answers per program across 480 inputs.

### Which loads actually ran

The [trace replay](word_reads.py) checks [88 inputs](history/selected_word/loads.json) on both Metal Lang builds using QEMU 11.1.4 with the max CPU model. It checks the reply and markers, reads the registers at the previous byte load (0x287e) or the new word load (0x287b), and compares the address and cursor to the first mismatch in the original input. A second trace uses one instruction per translation block with chaining disabled. It checks the translated bytes against the executable and counts instructions within the compact loop. The first 32 records are outside these counts.

| Inputs | Decisions per build | Instructions before | Instructions after | Crossings before | Crossings after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 211-packed-29 | 3,244 | 123,560 | 87,562 | 3,244 | 1,075 |
| All four packed inputs at offset 29 | 6,463 | 246,137 | 174,397 | 6,463 | 2,214 |
| All 16 packed and eight alternating pairs | 44,939 | 1,711,507 | 1,212,729 | 13,714 | 8,611 |
| All 64 offsets at width 557 | 102,400 | 3,899,648 | 2,763,136 | 36,800 | 28,240 |

The first two rows are subsets of the third. The fourth is separate. A crossing counts a record whose compared bytes span two lines. Both buffers have the same alignment. This counts addresses touched, once per record. It cannot show physical cache misses, speculation or cycles. For a run of `n` compact decisions without a tie, the old trace contains `38n + 3 floor((n - 1) / 32) - 15` instructions. The revised trace contains `27n - 26`. Native timing measures the entire change, including prefetch distance and loop control.

## Results on the original inputs

Each cell counts **faster / open / slower** for the candidate. A joint win requires beating GCC C, Clang C and Rust. A joint loss needs just one of them to win. The transition table compares the original 304 with the preceding study. The additional rows show the effect of replacing both affected batches with their repeats. The field controls are separate. Both Metal Lang builds produced identical field executables.

| Inputs | Prior Slop | GCC C | Clang C | Rust | Joint |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 37 / 11 / 0 | 35 / 13 / 0 | 41 / 7 / 0 | 34 / 14 / 0 |
| Batches | 0 / 16 / 0 | 13 / 3 / 0 | 12 / 4 / 0 | 14 / 2 / 0 | 12 / 4 / 0 |
| Uneven lengths | 0 / 32 / 0 | 31 / 1 / 0 | 28 / 4 / 0 | 32 / 0 / 0 | 28 / 4 / 0 |
| Earlier distributions | 0 / 32 / 0 | 24 / 8 / 0 | 23 / 9 / 0 | 29 / 3 / 0 | 22 / 10 / 0 |
| Wider records | 0 / 48 / 0 | 43 / 5 / 0 | 41 / 7 / 0 | 42 / 6 / 0 | 39 / 9 / 0 |
| Changing positions | 2 / 62 / 0 | 51 / 13 / 0 | 45 / 19 / 0 | 53 / 11 / 0 | 44 / 20 / 0 |
| Matched offsets | 1 / 63 / 0 | 38 / 26 / 0 | 32 / 28 / 4 | 39 / 25 / 0 | 25 / 35 / 4 |
| **Original 304** | 3 / 301 / 0 | 237 / 67 / 0 | 216 / 84 / 4 | 250 / 54 / 0 | 204 / 96 / 4 |
| Earlier distributions, repeat | 0 / 32 / 0 | 30 / 2 / 0 | 30 / 2 / 0 | 32 / 0 / 0 | 30 / 2 / 0 |
| Changing positions, repeat | 3 / 61 / 0 | 54 / 10 / 0 | 45 / 19 / 0 | 53 / 11 / 0 | 45 / 19 / 0 |
| 304 using both repeats | 4 / 300 / 0 | 246 / 58 / 0 | 223 / 77 / 4 | 253 / 51 / 0 | 213 / 87 / 4 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 14 / 2 / 0 | 14 / 2 / 0 |

| Earlier joint result | Now faster | Now open | Now slower |
| --- | ---: | ---: | ---: |
| Faster | 202 | 43 | 0 |
| Open | 2 | 52 | 0 |
| Slower | 0 | 1 | 4 |

Both schedules favored the candidate on all 16 packed layouts against prior Metal Lang, by 0.8% to 15.8% in the point estimates. Only `211-packed-29` cleared both intervals and both order checks. At offset 29, Clang still took the lead at all four widths. At width 1024 and offset zero, `1024-near-0` moved from a loss to open. Its estimates still put Metal Lang 5.7% and 8.5% behind Clang. The interval change gives no evidence of a fix there.

Of the 301 open comparisons against prior Metal Lang, 71 had higher time estimates in both schedules, 94 had lower estimates in both and 136 had mixed directions. For example, `769-equal` took an estimated 4.7% and 4.8% longer. Its lower interval limits were 0.9994 and 0.9912. The repeat also gave higher estimates, by 3.4% and 2.1%, with both intervals including one.

### Repeats after profile changes

The first schedule for changes of position (seed 23550713) began in power saver. The profile, platform and CPU policy changed at reading 7. The second schedule for earlier distributions (seed 83587273) recorded those changes at readings 5 and 8. We repeated each affected study once, with the same seeds and binaries. We kept the first results and report both schedules of both repeats. The repeats share fixtures and launch orders with the originals.

The repeated changes of position ran under the performance profile throughout. The 235-byte alternating case took 11.1% less time than prior Metal Lang in each repeated schedule. It also improved in both original schedules. The 129-byte gain reopened, with one repeated interval reaching 1.0066. The 407- and 552-byte alternating cases cleared the rule only in the repeat.

The repeated earlier distributions also stayed in the performance profile. All 32 remained unresolved against prior Metal Lang. Joint wins in this batch rose from 22 to 30 without any change of executable. Replacing both affected batches would give 213 joint wins instead of 204. This sensitivity is a reason to keep the first results visible.

## All offsets at width 557

[Commit 1a62f5b](https://github.com/ParkerrDev/metal-lang/commit/1a62f5b096fea3ed060022b3b0da8a9c32f26d2d) fixed the inputs, executable hashes and decision rule before timing this family. The [generator](line_sweep.py) moves the same 1,632 record pairs across 64 starting offsets. The stride is 640 bytes. Each of the first 24 positions supplies the first difference 34 times in each direction. Each side contains 1,044,543 bytes. The 64 offsets use the same data and count separately from the earlier 304.

| Reference | Faster | Open | Slower | Schedule 1 | Schedule 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior Slop | 8 | 56 | 0 | 0.9674 | 0.9682 |
| GCC C | 30 | 34 | 0 | 0.8823 | 0.8827 |
| Clang C | 30 | 32 | 2 | 0.9064 | 0.9049 |
| Rust | 30 | 20 | 14 | 0.9300 | 0.9171 |
| Joint | 13 | 35 | 16 | | |

The last two columns are geometric means over the 64 point estimates, giving each starting position equal weight. Values below one favor Metal Lang. These are descriptive summaries for one width and stride. The developers selected the algorithm and the test.

All eight clear gains over prior Metal Lang occur at offsets 25 through 32. These start at positions 41 through 48 within Metal Lang's cache line. Reading 24 bytes crosses the line there. Reading 16 fits. Point estimates fell by 12.8% to 18.6% at those starts. Across all 64, the geometric means fell by 3.3% and 3.2%. Four open cases had higher time estimates in both schedules, at offsets 14, 50, 55 and 59. At 50 they rose by 3.3% and 2.3%.

Only 13 offsets beat all three external programs. Clang won at 25 and 31 despite the improvement against prior Metal Lang. Rust won at 0, 5, 7, 8, 13, 14, 16, 48, 49, 50, 55, 57, 59 and 61. Its point estimates were lower than Metal Lang's in both schedules at 33 offsets. The geometric mean conceals this split. Rust requests 16-byte alignment for each allocation. We did not record the runtime addresses of those allocations in the timed processes.

### Changes and losses

The [table script](word_summary.py) lists every established change against prior Metal Lang and every loss to any peer, including repeats and the separate offset test. Each entry gives candidate time divided by reference time and the simultaneous interval. Decisions use unrounded values.

| Study | Input | Reference | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| switches | 129-pair | Prior Slop | 0.9340 [0.8925, 0.9759] | 0.9512 [0.9094, 0.9950] |
| switches | 235-pair | Prior Slop | 0.8757 [0.8361, 0.9225] | 0.8833 [0.8342, 0.9415] |
| offsets | 1024-packed-29 | Clang C | 1.1645 [1.0915, 1.2515] | 1.1494 [1.0744, 1.2502] |
| offsets | 211-packed-29 | Clang C | 1.2023 [1.1316, 1.2764] | 1.2132 [1.1333, 1.2980] |
| offsets | 211-packed-29 | Prior Slop | 0.8559 [0.8032, 0.9104] | 0.8419 [0.7949, 0.8933] |
| offsets | 723-packed-29 | Clang C | 1.0899 [1.0122, 1.1759] | 1.1246 [1.0538, 1.2011] |
| offsets | 865-packed-29 | Clang C | 1.1203 [1.0434, 1.2050] | 1.1404 [1.0635, 1.2303] |
| repeat | 235-pair | Prior Slop | 0.8894 [0.8543, 0.9231] | 0.8888 [0.8532, 0.9329] |
| repeat | 407-pair | Prior Slop | 0.9497 [0.8970, 0.9908] | 0.9267 [0.8133, 0.9955] |
| repeat | 552-pair | Prior Slop | 0.9434 [0.9018, 0.9826] | 0.9421 [0.8999, 0.9902] |
| sweep | 557-sweep-0 | Rust | 1.0605 [1.0111, 1.1091] | 1.0574 [1.0027, 1.1080] |
| sweep | 557-sweep-13 | Rust | 1.0560 [1.0052, 1.1050] | 1.0556 [1.0072, 1.1031] |
| sweep | 557-sweep-14 | Rust | 1.0835 [1.0415, 1.1255] | 1.0550 [1.0029, 1.1141] |
| sweep | 557-sweep-16 | Rust | 1.0827 [1.0392, 1.1348] | 1.0513 [1.0021, 1.1101] |
| sweep | 557-sweep-25 | Clang C | 1.0702 [1.0214, 1.1222] | 1.0703 [1.0223, 1.1244] |
| sweep | 557-sweep-25 | Prior Slop | 0.8659 [0.8204, 0.9105] | 0.8650 [0.8190, 0.9167] |
| sweep | 557-sweep-26 | Prior Slop | 0.8426 [0.8045, 0.8793] | 0.8450 [0.8035, 0.8910] |
| sweep | 557-sweep-27 | Prior Slop | 0.8521 [0.8165, 0.8976] | 0.8574 [0.8032, 0.9404] |
| sweep | 557-sweep-28 | Prior Slop | 0.8427 [0.7955, 0.8869] | 0.8715 [0.8306, 0.9218] |
| sweep | 557-sweep-29 | Prior Slop | 0.8393 [0.8059, 0.8734] | 0.8566 [0.8227, 0.8919] |
| sweep | 557-sweep-30 | Prior Slop | 0.8359 [0.7891, 0.8775] | 0.8498 [0.8054, 0.8909] |
| sweep | 557-sweep-31 | Clang C | 1.0647 [1.0209, 1.1102] | 1.0514 [1.0033, 1.1054] |
| sweep | 557-sweep-31 | Prior Slop | 0.8507 [0.8024, 0.8953] | 0.8375 [0.7875, 0.8880] |
| sweep | 557-sweep-32 | Prior Slop | 0.8141 [0.7614, 0.8596] | 0.8498 [0.8144, 0.8889] |
| sweep | 557-sweep-48 | Rust | 1.0725 [1.0238, 1.1200] | 1.0596 [1.0161, 1.1130] |
| sweep | 557-sweep-49 | Rust | 1.0516 [1.0078, 1.0914] | 1.0493 [1.0022, 1.0929] |
| sweep | 557-sweep-5 | Rust | 1.0793 [1.0235, 1.1265] | 1.0537 [1.0067, 1.1092] |
| sweep | 557-sweep-50 | Rust | 1.0821 [1.0037, 1.2078] | 1.0946 [1.0239, 1.2183] |
| sweep | 557-sweep-55 | Rust | 1.0821 [1.0325, 1.1451] | 1.0716 [1.0171, 1.1304] |
| sweep | 557-sweep-57 | Rust | 1.0488 [1.0005, 1.0915] | 1.0615 [1.0193, 1.1058] |
| sweep | 557-sweep-59 | Rust | 1.0909 [1.0205, 1.2698] | 1.0632 [1.0096, 1.1228] |
| sweep | 557-sweep-61 | Rust | 1.0646 [1.0206, 1.1105] | 1.0556 [1.0001, 1.1132] |
| sweep | 557-sweep-7 | Rust | 1.0544 [1.0072, 1.1019] | 1.0487 [1.0018, 1.0992] |
| sweep | 557-sweep-8 | Rust | 1.0682 [1.0275, 1.1080] | 1.0558 [1.0084, 1.1160] |

## Measurement limits

The [continuity tests](test_pairs.py) check the earlier input and reply hashes, measurement modules, tool versions, libc and external programs. The earlier candidate becomes the current release control. The historical labels `Kern` and `Prior` identify the new build and Metal Lang 2e2722e. GCC 16.2.1 and Clang 23.1.5 compile the same C source. Rust uses version 1.99.0.

The [harness](measure.py) checked 1,190,400 measured replies and 24,800 warmups for 304 original inputs, 32 field controls, 96 repeats and 64 new offsets. Each case had two schedules of five warmup blocks and 240 measured blocks. All five programs ran in every block. Each of the 120 launch orders occurred twice after warmup. Prepared timing starts after loading the input and includes synchronization. Process timing includes startup, I/O and exit. The [field checks](field_checks.py) also compare mixed inputs.

The [estimator](two_fields.py) takes the geometric mean of paired time ratios. It uses the outer limits from simultaneous 95% bootstrap intervals resampling single blocks and groups of six. Both intervals and both launch-order medians in each schedule must agree on direction. Multiplicity correction covers one study in one schedule. It does not cover the search across pilots, revisions, repeats or studies.

### File sizes

| Bytes | Slop 2e2722e | Candidate |
| --- | ---: | ---: |
| Prepared comparison program | 14,242 | 14,282 |
| Whole field program | 12,756 | 12,756 |
| Prepared field program | 13,062 | 13,062 |
| Native compiler text | 239,676 | 239,744 |
| Cross-compiler text | 275,320 | 275,388 |
| Stripped native compiler | 247,960 | 248,000 |
| Stripped cross-compiler | 283,640 | 283,640 |

GNU `size` and `objcopy --strip-all` measured the study builds. Both compiler text sections grew by 68 bytes. The GCC, Clang and Rust comparison programs were 16,712, 16,736 and 526,920 bytes, excluding dynamic libraries. Metal Lang has no dynamic section. [Earlier memory readings](marker_memory.md) cover different builds. The timing run leaves compilation time, peak memory and energy cost open.

### Host conditions

A Core i9-14900HX ran on AC. We pinned timed programs to CPU 10 at nice level 15 with idle I/O priority. The observer shared CPU 6 with some correctness checks and sample verification. The [host summaries](history/selected_word/hosts.json) include 1,791 readings across 22 captures. Per-capture medians ranged from 11.2 to 20.0% system CPU use, 93 to 95 °C package temperature and 41.4 to 44.3% RAM use. CPU 10 had 100% median use. Median activity was 0.3 to 10.8% and 0.0% on the two SSDs. The discrete GPU reported 0% median use and 3.86 to 3.96 W median draw.

CPU pressure exceeded 5% in 22 captures, CPU throttle counters rose in 22, I/O pressure exceeded 5% in 11 and GPU throttling was flagged in 16. The observer sampled once per second, used 3.00 to 3.80% of a core and saw minimum clock steps of 26 to 40 ns. It could miss short processes and had partial access to process data. Integrated GPU use, full energy counters and wall power were unavailable. Process traces stay on the measurement host.

## Evidence and replay

The [windows](history/selected_word/windows.json), [batches](history/selected_word/records.json), [uneven widths](history/selected_word/edges.json), [earlier distributions](history/selected_word/groups.json), [wider records](history/selected_word/ranges.json), [changes of position](history/selected_word/switches.json), [matched offsets](history/selected_word/offsets.json), [repeated position changes](history/selected_word/repeat.json), [repeated earlier distributions](history/selected_word/regroup.json), [all 64 starting offsets](history/selected_word/sweep.json) and [fields](history/selected_word/fields.json) include all measured comparisons. Individual timings and warmups are available for [windows, batches and fields](history/selected_word/samples.xz), [uneven widths](history/selected_word/edges.xz), [earlier distributions](history/selected_word/groups.xz), [wider records](history/selected_word/ranges.xz), [changes of position](history/selected_word/switches.xz), [matched offsets](history/selected_word/offsets.xz), [repeated position changes](history/selected_word/repeat.xz), [repeated earlier distributions](history/selected_word/regroup.xz) and [the full offset test](history/selected_word/sweep.xz). The [receipts](history/selected_word/receipts.json) bind the sample hashes and executable sizes. Recompute expected replies, schedules, ratios, intervals and verdicts with Python, NumPy and the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --selected-word
python3 -B -m evaluation.micro.word_summary
python3 -B -m unittest evaluation.micro.test_pairs evaluation.micro.test_line_sweep
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. The study used nice level 15, idle I/O priority and CPU affinity 6,10 with CPU 10 selected for timing. Use available CPUs on the replication host. Compiler debug information can include absolute paths. Compare the produced programs and source changes.

```sh
set -eu
repo=$PWD
mkdir -p build
d=$(mktemp -d "$PWD/build/selected_word.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 2e2722e | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/selected_word/measured.patch
git archive 1a62f5b evaluation/micro/line_sweep.py | tar -xf - -C "$d/current"
git archive HEAD evaluation/micro/pair_replay.py | tar -xf - -C "$d/current"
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
mkdir "$PWD/build/repeat"
ln -s "$out/windows-run" "$PWD/build/repeat/windows-run"
python3 -B -m evaluation.micro.switch_records "$PWD/build/repeat" --collect "$CPU"
ln -s "$PWD/build/repeat/switches" "$out/repeat"
python3 -B -m evaluation.micro.line_sweep "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$PWD/build/repeat" --collect "$CPU"
ln -s "$PWD/build/repeat/groups" "$out/regroup"
python3 -B -m evaluation.micro.pair_replay --selected-word --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --selected-word --hosts "$out" > "$out/export/hosts.json"
```

To verify the execution counts, run the following from the same shell with QEMU 11.1.4 for x86-64. The replay checks the executable hashes before running either image. Other QEMU versions may produce a different trace format.

```sh
cd "$repo"
python3 -B -m evaluation.micro.word_reads "$out/windows-run/prepared"
```

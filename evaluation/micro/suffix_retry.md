# Resuming comparisons after an equal prefix

**Metal Lang took less time than Metal Lang 85ce9b3 on 29 of 304 x86-64 comparison inputs.** The other 275 results remain unresolved. The prepared program grew by 52 bytes.

Metal Lang beat all three external programs on 245 inputs. At least one beat Metal Lang on 5. The other 54 have no established loss and at least one open comparison. These are development inputs on one shared laptop. CPU pressure and rising throttle counters affected both schedules. Independent replication and acceptance remain open.

The [previous study](short_masks.md) found 19 inputs where an external program won. Twelve now favor Metal Lang against all three programs. Two remain open. Five still favor Clang. All 14 that left the loss column improved in a paired comparison against 85ce9b3. Across the rest of the suite, 8 earlier wins reopened and 14 open inputs became wins. A change in external verdict between studies alone cannot establish a speedup.

## What the binaries do

The [source generator](window_comparisons.py) gives each program the same width, stride, offset and records. Both C builds loop over `memcmp`. Rust zips two sequences of slice windows, steps by the stride and compares each pair. The measured GCC and Clang binaries call `memcmp` at 0x13e8 and 0x154b. The Rust binary calls it through the relocation at 0x5f070 from 0x19f4f. The three binaries match the [previous study](short_masks.md). The host's libc selected `__memcmp_avx2_movbe` at 0x176160. After checking 32 bytes at 0x17616e and 0x176172 it can return on the first nonzero incremented mask. Every new record gets that early check.

Metal Lang 85ce9b3 could lose this advantage after one matching 64-byte prefix. For widths up to 768, a single late difference could send multiple records through full reverse scans. A few equal records could leave the rest of a batch on the general helper. At larger widths a second matching prefix in close succession also ended the inline loop, even if both records differed later.

The [measured patch](history/suffix_retry/measured.patch) changes how the [x86-64 loop](../../src/task_repeat.s) handles these matches. The first 32 samples, 24-byte comparison, guarded lookahead and AVX2 checks remain the same.

* **128 through 768 bytes.** On an isolated match at 0x28ab, scan backwards from the end of this record. The final 64-byte group starts at offset 1 through 64. The prefix already covered every preceding byte. At 0x27b0 a mode check lets the loop skip recomparing that prefix. The next record starts with the early check again.
* **A second close match.** If fewer than two decisive prefixes intervened, use full scans. At 0x28e9 the countdown accounts for the earlier retry. A late difference still resets the full budget.
* **769 through 1024 bytes.** At 0x28c6 advance both pointers by 64 and reduce the length by 64. The [helper](../../native/task/runtime.s) compares the remaining bytes. At 0x2892 the order byte distinguishes a late difference from equality. A second close match after equality returns to the ordinary loop. A late difference lets the next record try the prefix again.
* **Order of effects.** The common store precedes any load of the next record. The [register contract](../../native/task/abi.md#byte-comparison) describes both retry modes. The [Lean proofs](../../proofs/ByteOrder.lean) check the last reverse group, skipped prefix, equality flag and countdown. The [differential tests](../../tests/optimized.py) include an answer that changes byte 64 of the next record. A proof of the full emitted program remains open.

### Which paths ran

The [trace replay](suffix_trace.py) checks the [execution counts](history/suffix_retry/trace.json) for both measured Metal Lang programs on 64 changing-position inputs and 64 matched layouts. QEMU 11.1.4 used its max CPU model and disabled translation block chaining. Each translated block must match the executable bytes. Every run checks the reply, both markers and the accounting for all outputs. These runs are separate from the native timings.

| Input | Records | Ordinary loop before / after | Reverse groups before / after | Single reverse retries after | Helper retries before / after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 211-near-0 | 3,276 | 3,219 / 0 | 27 / 1,212 | 404 | 0 / 0 |
| 211-spaced-51 | 3,276 | 0 / 0 | 9,537 / 1,077 | 359 | 0 / 0 |
| 723-near-0 | 1,260 | 0 / 0 | 4,939 / 1,672 | 152 | 0 / 0 |
| 723-spaced-29 | 1,260 | 0 / 0 | 4,411 / 1,485 | 135 | 0 / 0 |
| 723-quiet-0 | 1,260 | 1,160 / 1,160 | 33 / 33 | 1 | 0 / 0 |
| 768-runs | 1,337 | 0 / 0 | 7,414 / 7,414 | 12 | 0 / 0 |
| 769-runs | 1,260 | 1,202 / 0 | 0 / 0 | 0 | 1 / 627 |
| 865-quiet-0 | 1,092 | 994 / 994 | 0 / 0 | 0 | 1 / 1 |

The ordinary loop column counts whole records after fallback. Reverse groups count 64-byte steps from the end and exclude the head at offset zero. Helper retries exclude initial samples and ordinary loop calls. The outside programs use different loops and have no corresponding counts.

For `211-near-0`, the previous build left the inline loop after 25 post-sample answers. The candidate kept it for all 3,244. For `723-near-0`, both builds stayed inline. The candidate needed 1,672 reverse groups to resolve 152 matching heads. The previous build used 4,939 groups. On `769-runs`, early and late differences alternate in runs of 57. The candidate called the helper on 627 suffixes, then resumed the head check each time.

### Where alignment matters

Each family of [matched layouts](offset_records.py) uses identical records at four starting offsets. The stride is a multiple of 64. For each Metal Lang build, the recorded path counts were identical across all four starts within each family. The counts cannot explain the four losses to Clang on packed differences at offset 29.

The host reports 64-byte cache lines. In Clang's image the buffers start at 0x6040c0 and 0x7040c0. Its first 32-byte comparison covers positions 29 through 60 in a line. GCC places its buffers at 0x384090 and 0x284090, both 16 bytes into a line. Metal Lang also starts 16 bytes in. Its 24-byte check spans positions 45 through 68 across two lines per input. This is consistent with an alignment penalty. The instructions differ too, so the timing comparison cannot isolate the cause.

### Pilots and controls

Short exploratory trials guided this patch. A version that always called the helper on a matching head took about 25% more median time than 85ce9b3 on the 129-byte runs input even when the call skipped 64 bytes. The candidate keeps that work inline. An alternative with different branching and an extra prefetch for byte 63 took about 14% to 21% more median time than 85ce9b3 on the four packed cases at offset 29. The measured patch retains the single hint. These are selection observations. The two schedules below test the combined patch.

The [trace tests](test_pairs.py) reject altered translated bytes, a jump to an unknown translation and malformed or missing visits. Additional local checks compared all five executable replies on 480 overlapping layouts and exercised the candidate under QEMU with AVX disabled, AVX2 disabled and the max CPU model. The archived counts cover only the max CPU model and the 128 inputs above.

## Results

Each cell counts **faster / open / slower** for the candidate. An open comparison leaves the direction uncertain. Both Metal Lang builds produced byte-identical field controls.

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 41 / 7 / 0 | 42 / 6 / 0 | 42 / 6 / 0 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 |
| Uneven | 0 / 32 / 0 | 32 / 0 / 0 | 32 / 0 / 0 | 32 / 0 / 0 |
| Earlier distributions | 0 / 32 / 0 | 31 / 1 / 0 | 30 / 2 / 0 | 32 / 0 / 0 |
| Wider records | 0 / 48 / 0 | 47 / 1 / 0 | 47 / 1 / 0 | 46 / 2 / 0 |
| Changing positions | 13 / 51 / 0 | 60 / 4 / 0 | 54 / 10 / 0 | 56 / 8 / 0 |
| Matched offsets | 16 / 48 / 0 | 46 / 18 / 0 | 39 / 20 / 5 | 40 / 24 / 0 |
| **All comparison cases** | 29 / 275 / 0 | 272 / 32 / 0 | 259 / 40 / 5 | 263 / 41 / 0 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| All cases | 29 / 307 / 0 | 304 / 32 / 0 | 291 / 40 / 5 | 294 / 42 / 0 |

* **Seven or eight early differences between matches.** All 16 matched layouts at widths 211 and 723 improved against prior Metal Lang. Time estimates fell by 20.8% to 36.9% across the two schedules. Fifteen beat all external controls. At 723 bytes, offset zero, with seven early differences, the comparison against Clang remains open.
* **Alternating runs at width 769.** Time fell by 7.5% and 9.6% against prior Metal Lang. The first interval against Clang still includes one. The same width with one equal record in 23 took an estimated 2.8% and 2.3% more time than prior Metal Lang. Both of those intervals include one.
* **Remaining losses.** The four packed cases at offset 29 took 11.6% to 43.9% more time than Clang. A fifth loss at width 1024 and offset zero took 5.2% and 9.3% more time. All five remain open against prior Metal Lang.

### Time ratios

Each cell gives the candidate time divided by the control time and the simultaneous interval. Values below one favor Metal Lang. The table includes every change established against the previous build, every remaining loss and selected open comparisons. Decisions use unrounded values.

| Study | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| switches | 129-equal | Prior Slop | 0.9553 [0.9228, 0.9871] | 0.9545 [0.9279, 0.9889] |
| switches | 235-equal | Prior Slop | 0.8548 [0.8334, 0.8800] | 0.8445 [0.8117, 0.8715] |
| switches | 235-outlier | Prior Slop | 0.8858 [0.8504, 0.9221] | 0.8865 [0.8544, 0.9239] |
| switches | 350-equal | Prior Slop | 0.9337 [0.8916, 0.9817] | 0.9400 [0.8928, 0.9999] |
| switches | 407-equal | Prior Slop | 0.9105 [0.8768, 0.9434] | 0.9165 [0.8881, 0.9436] |
| switches | 407-outlier | Prior Slop | 0.9541 [0.9201, 0.9947] | 0.9458 [0.9164, 0.9803] |
| switches | 552-equal | Prior Slop | 0.8893 [0.8563, 0.9328] | 0.8823 [0.8472, 0.9291] |
| switches | 552-outlier | Prior Slop | 0.9167 [0.8849, 0.9471] | 0.9118 [0.8821, 0.9440] |
| switches | 663-equal | Prior Slop | 0.8711 [0.8372, 0.9113] | 0.8736 [0.8363, 0.9229] |
| switches | 663-outlier | Prior Slop | 0.8777 [0.8449, 0.9163] | 0.8766 [0.8039, 0.9199] |
| switches | 768-equal | Prior Slop | 0.8366 [0.7828, 0.8681] | 0.8486 [0.8060, 0.8998] |
| switches | 768-outlier | Prior Slop | 0.8632 [0.8270, 0.8989] | 0.8549 [0.8215, 0.8935] |
| switches | 769-equal | Prior Slop | 1.0277 [0.9933, 1.0636] | 1.0227 [0.9634, 1.1181] |
| switches | 769-equal | Clang | 0.8778 [0.8409, 0.9136] | 0.9039 [0.8590, 0.9851] |
| switches | 769-runs | Prior Slop | 0.9250 [0.8856, 0.9714] | 0.9037 [0.8723, 0.9318] |
| switches | 769-runs | Clang | 0.9746 [0.9268, 1.0239] | 0.9469 [0.9117, 0.9761] |
| offsets | 1024-near-0 | Prior Slop | 0.9968 [0.9424, 1.0527] | 0.9928 [0.9449, 1.0349] |
| offsets | 1024-near-0 | Clang | 1.0516 [1.0123, 1.1016] | 1.0925 [1.0571, 1.1302] |
| offsets | 1024-packed-29 | Clang | 1.1157 [1.0310, 1.1948] | 1.2017 [1.1178, 1.3472] |
| offsets | 211-near-0 | Prior Slop | 0.6848 [0.6676, 0.7053] | 0.6773 [0.6523, 0.7037] |
| offsets | 211-near-0 | Clang | 0.7921 [0.7657, 0.8194] | 0.8017 [0.7745, 0.8310] |
| offsets | 211-near-29 | Prior Slop | 0.6612 [0.6388, 0.6847] | 0.6720 [0.6515, 0.6944] |
| offsets | 211-near-51 | Prior Slop | 0.6824 [0.6578, 0.7073] | 0.6809 [0.6573, 0.7061] |
| offsets | 211-near-9 | Prior Slop | 0.6315 [0.6081, 0.6502] | 0.6418 [0.6187, 0.6719] |
| offsets | 211-packed-29 | Prior Slop | 1.0054 [0.9633, 1.0407] | 1.0123 [0.9791, 1.0465] |
| offsets | 211-packed-29 | Clang | 1.3852 [1.3057, 1.4528] | 1.4392 [1.3839, 1.4948] |
| offsets | 211-spaced-0 | Prior Slop | 0.7705 [0.7386, 0.8084] | 0.7543 [0.7289, 0.7866] |
| offsets | 211-spaced-29 | Prior Slop | 0.7787 [0.7477, 0.8124] | 0.7745 [0.7494, 0.8001] |
| offsets | 211-spaced-51 | Prior Slop | 0.7569 [0.7276, 0.7937] | 0.7500 [0.7132, 0.7892] |
| offsets | 211-spaced-9 | Prior Slop | 0.7617 [0.7392, 0.7864] | 0.7509 [0.7257, 0.7756] |
| offsets | 723-near-0 | Prior Slop | 0.7633 [0.7348, 0.7884] | 0.7542 [0.7213, 0.7927] |
| offsets | 723-near-0 | Clang | 0.9283 [0.8806, 0.9682] | 0.9605 [0.9162, 1.0121] |
| offsets | 723-near-29 | Prior Slop | 0.7924 [0.7657, 0.8253] | 0.7809 [0.7500, 0.8062] |
| offsets | 723-near-51 | Prior Slop | 0.7518 [0.7228, 0.7854] | 0.7488 [0.7122, 0.7842] |
| offsets | 723-near-9 | Prior Slop | 0.7562 [0.7267, 0.7974] | 0.7564 [0.7329, 0.7794] |
| offsets | 723-packed-29 | Clang | 1.1618 [1.1090, 1.2199] | 1.1621 [1.0895, 1.2380] |
| offsets | 723-quiet-0 | Prior Slop | 1.0116 [0.9794, 1.0505] | 0.9887 [0.9621, 1.0161] |
| offsets | 723-quiet-0 | Clang | 0.9771 [0.9457, 1.0147] | 0.9678 [0.9265, 1.0029] |
| offsets | 723-spaced-0 | Prior Slop | 0.7552 [0.7144, 0.7933] | 0.7608 [0.7355, 0.7902] |
| offsets | 723-spaced-29 | Prior Slop | 0.7857 [0.7527, 0.8218] | 0.7888 [0.7543, 0.8276] |
| offsets | 723-spaced-51 | Prior Slop | 0.7661 [0.7323, 0.8027] | 0.7633 [0.7393, 0.7884] |
| offsets | 723-spaced-9 | Prior Slop | 0.7615 [0.7285, 0.7960] | 0.7585 [0.7343, 0.7827] |
| offsets | 865-packed-29 | Clang | 1.1426 [1.0756, 1.2167] | 1.1834 [1.0950, 1.2592] |

## What the timings establish

The [test suite](test_pairs.py) checks that each input, expected reply, measurement module and external executable matches the [preceding experiment](short_masks.md). The old Metal Lang executable becomes the new release control. The historical data labels `Kern` and `Prior` denote the candidate and Metal Lang 85ce9b3. GCC 16.2.1 and Clang 23.1.5 compile the same C source. Rust uses version 1.99.0. These are results for particular programs on one shared computer.

The [harness](measure.py) checked 806,400 measured replies and 16,800 warmups. Each case used two schedules with five warmup blocks followed by 240 measured blocks. Each block runs all five programs. Every permutation occurs twice after warmup. Prepared times start after loading inputs and include synchronization. Whole-program times include startup, I/O and exit. The field controls use [additional correctness probes](field_checks.py).

The [estimator](two_fields.py) computes the geometric mean of paired time ratios. It uses the outer limits of two simultaneous 95% bootstrap intervals, resampling individual blocks and groups of six. Both schedules must agree on direction, including both launch-order medians in each. Each correction covers one study and schedule. It does not cover selection across studies, previous versions or pilots. Results inside each family of four offsets share data.

### File sizes

| Bytes | Slop 85ce9b3 | Candidate |
| --- | ---: | ---: |
| Prepared comparison program | 14,190 | 14,242 |
| Whole field program | 12,756 | 12,756 |
| Prepared field program | 13,062 | 13,062 |
| Native compiler text | 239,122 | 239,178 |
| Cross-compiler text | 274,766 | 274,822 |
| Stripped native compiler | 247,656 | 247,712 |
| Stripped cross-compiler | 283,640 | 283,640 |

The comparison program grew by 52 bytes. Both compiler text sizes increased by 56 bytes. The stripped cross-compiler stayed the same size. GNU `size` and `objcopy --strip-all` measured the study builds. The GCC, Clang and Rust comparison programs occupy 16,712, 16,736 and 526,920 bytes. Those sizes exclude dynamically linked libraries. Metal Lang has no dynamic section. These measurements do not settle compilation time, memory use or energy cost. A [separate memory study](marker_memory.md) sampled each program after preparation and after the comparison, before it sent its reply.

### System load

* The Core i9-14900HX ran on AC in the performance profile. Timed processes ran at low priority on CPU 10. The observer ran on CPU 6 alongside correctness work during part of the study. Across [1,051 sensor readings](history/suffix_retry/hosts.json) in 16 captures, per-capture medians ranged from 8.0% to 18.1% for system CPU use, 94 to 96 °C for package temperature and 38.3% to 40.1% for RAM use. CPU 10 had 100% median utilization in every capture. The busier SSD ranged from 0.0% to 8.7% active. The other SSD and discrete GPU had zero median activity.
* All 16 captures reported CPU pressure above 5% and rising throttle counters. I/O pressure exceeded 5% in 8 captures. The observer flagged GPU throttling during the second schedule for earlier distributions (seed 83587273). The one-second observer used 2.61% to 3.16% of a core and saw minimum clock steps of 25 to 33 ns. Sampling can miss short processes. Access to processes was partial. Integrated GPU utilization, full energy measurements and wall power were unavailable. Private process traces remain on the measurement host.

## Evidence and replay

The [windows](history/suffix_retry/windows.json), [batches](history/suffix_retry/records.json), [uneven widths](history/suffix_retry/edges.json), [earlier distributions](history/suffix_retry/groups.json), [wider records](history/suffix_retry/ranges.json), [changes of position](history/suffix_retry/switches.json), [matched offsets](history/suffix_retry/offsets.json) and [fields](history/suffix_retry/fields.json) include all measured comparisons. Individual timings and warmups are available for [windows, batches and fields](history/suffix_retry/samples.xz), [uneven widths](history/suffix_retry/edges.xz), [earlier distributions](history/suffix_retry/groups.xz), [wider records](history/suffix_retry/ranges.xz), [changes of position](history/suffix_retry/switches.xz) and [matched offsets](history/suffix_retry/offsets.xz). The [receipts](history/suffix_retry/receipts.json) bind the sample hashes and executable sizes. Recompute expected replies, schedules, ratios, intervals and verdicts with Python, NumPy and the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --suffix-retry
python3 -B -m unittest evaluation.micro.test_pairs
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. The study used nice level 15, idle I/O priority and CPU affinity 6,10 with CPU 10 selected for timing. Use available CPUs on the replication host. Compiler debug information can include absolute paths. Compare the produced programs and source changes.

```sh
set -eu
repo=$PWD
mkdir -p build
d=$(mktemp -d "$PWD/build/suffix_retry.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 85ce9b3 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/suffix_retry/measured.patch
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
python3 -B -m evaluation.micro.pair_replay --suffix-retry --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --suffix-retry --hosts "$out" > "$out/export/hosts.json"
```

To verify the execution counts, run the following from the same shell with QEMU 11.1.4 for x86-64. The replay checks the executable hashes before running either image. Other QEMU versions may produce a different trace format.

```sh
cd "$repo"
python3 -B -m evaluation.micro.suffix_trace "$out/windows-run/prepared"
```

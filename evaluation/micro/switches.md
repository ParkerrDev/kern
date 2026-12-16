# A rejected change to x86-64 byte comparison

**This patch was rejected.** The new loop was slower than Metal Lang 822b54a on nine of 64 fresh inputs. The largest regression was 56.0% in one schedule and 52.6% in the other. The implementation and raw measurements are archived here so later work can reproduce the failure.

The candidate improved on all 16 record comparisons that [previously lost to Clang](ranges.md). Fifteen beat the measured GCC C, Clang C and Rust programs in both launch schedules. The remaining case, `512-moving`, took 16.3% and 17.1% less time than prior Metal Lang. Its first interval against Clang still crosses one, leaving that comparison open.

On 383-byte records with differences in the first 64 bytes, Metal Lang took 41.7% and 41.2% less time than its previous build, and 7.6% and 8.7% less than Clang. The comparison program grew by 64 bytes. These are development measurements on one shared laptop. Independent replication and acceptance remain open.

## Why the earlier loop fell behind

The [previous study](ranges.md) found 16 cases where Clang beat Metal Lang. Eight started with differences spread throughout each record and then switched to differences in the first 64 bytes. Five moved differences from the first 64 to the last 128 bytes. In the [source used for the two C programs](window_comparisons.py), each record gets a separate `memcmp` call. The GCC and Clang binaries call it at 0x13e8 and 0x154b respectively. Clang turns the sign into one byte using a test, a conditional set, a shift and a subtraction. The Rust source zips two window iterators, steps by the same stride and compares each pair of slices. Its binary also calls `memcmp` at 0x19f4f and checks the output vector capacity at 0x19f69. These three programs share the same library. On this host the resolved glibc routine `__memcmp_avx2_movbe` starts at 0x176160. For long records each of the first four 32-byte equality masks can send execution straight to the differing vector.

[Metal Lang 822b54a](https://github.com/ParkerrDev/metal-lang/commit/822b54af4f4342abf73a485dd9030204252c5cf1) could pick an inline AVX2 loop after 32 real answers. When a prefix matched in the prefix scan, or the full scan saw a run of early or equal records, Metal Lang left the inline loop for the rest of the batch. Returning to the general helper made subsequent changes expensive.

## What the candidate emitted

The candidate's loop recognizer still checks the stride, input and output bounds, and the representability of the final position. Results are stored in order. At least 257 records must remain after the sample. The [measured patch](history/switches/measured.patch) changes the x86-64 loop selected by `--opt`. Offsets below refer to the comparison program in the [receipts](history/switches/receipts.json).

* At 0x25a1, widths from 128 through 768 bytes can enter the sampler. The [helper](../../native/task/runtime.s) supplies a vector start and a lane for each mismatch. At 0x25de Metal Lang adds the lane before subtracting the record base. This keeps the two halves of a 32-byte vector in distinct 16-byte bins, even when AVX2 is already active. A 64-bit mask covers all 48 possible bins.
* At 0x2632 Metal Lang admits at most 20 equal results out of 32. At least two distinct bins in the first 64 bytes and none later select the prefix scan. The full scan needs four bins anywhere for widths below 384, four from offset 192 onward through width 512, or eight from offset 320 onward for larger records. A failed condition leaves the ordered helper in charge.
* At 0x278d a matching prefix sends the same record to the full scan. No answer has been written. The suffix may decide either order or all the bytes may be equal. The full scan uses groups of 64 bytes, working backward to the first group. Each earlier difference takes precedence over later differences.
* The initial countdown is 32. A difference after the first 64 bytes resets it. After a prefix miss the full scan uses a shorter countdown, eight below width 256 and two otherwise. At 0x27c4, expiry on an early mismatch chooses the prefix scan for the next record. Expiry on equality returns to the ordered helper. Both inline scans share the same CPU feature check.

The [validation patch](history/switches/validation.patch) includes the candidate's register contract, proofs and differential tests. The contract describes the sentinel, counter and first-byte shortcut. The Lean proofs bound the groups and the number of retries and check the offset calculation, countdown and first differing byte. They assume the register contract and the loop match. The differential tests cover widths 127 through 769, both sides of each threshold, repeated changes and a retry whose answer changes the next input. QEMU instruction traces exercised both directions of the switch at short and long widths on the max profile. With AVX2 disabled, the max profile skipped both scans. The qemu64 profile with AVX disabled also skipped them.

## Earlier pilots

A pilot that restarted the 32-record sample could repeat the CPU probe while the helper was still using short vectors. With one equal record in every 24 at width 191, its median was over three times that of prior Metal Lang. A second version kept a long countdown after a prefix miss. With one late difference in every 33 records at width 768, it cost about 60% extra in the pilot. A smaller version removed the first-byte shortcut. On a 512-byte batch with three of four records differing immediately, that cost about 50% extra. These short runs guided development. Only the frozen candidate appears in the paired measurements below.

## Paired results

Each entry counts **faster / open / slower** outcomes for Metal Lang. Each input and mode counts once. Open means the intervals or launch orders did not establish a direction. The first five rows repeat all earlier comparison cases. The two field rows measure unchanged Metal Lang programs.

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 39 / 9 / 0 | 39 / 9 / 0 | 40 / 8 / 0 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 |
| Uneven | 0 / 32 / 0 | 32 / 0 / 0 | 31 / 1 / 0 | 32 / 0 / 0 |
| Earlier distributions | 3 / 29 / 0 | 28 / 4 / 0 | 28 / 3 / 1 | 31 / 1 / 0 |
| Wider records | 20 / 28 / 0 | 47 / 1 / 0 | 45 / 3 / 0 | 46 / 2 / 0 |
| New inputs | 21 / 34 / 9 | 48 / 11 / 5 | 41 / 14 / 9 | 44 / 15 / 5 |
| **All comparison cases** | 44 / 187 / 9 | 209 / 26 / 5 | 199 / 31 / 10 | 208 / 27 / 5 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 14 / 2 / 0 |
| All cases | 44 / 219 / 9 | 241 / 26 / 5 | 231 / 31 / 10 | 238 / 29 / 5 |

Of the 176 repeated comparisons, Metal Lang beat all three external programs on 152. Another 23 were unresolved without a loss. Clang beat Metal Lang on `127-dense` by elapsed time. Metal Lang took 2.7% and 3.8% longer. This width is below the cutoff and the comparison with prior Metal Lang stayed open. Directly against the previous build, 23 comparisons improved, 153 stayed open and none showed a clear slowdown.

The earlier `191-changing` batch starts with 14 unequal records in the first 32. The new threshold admits that sample. Metal Lang took 20.1% and 20.5% less time than its previous build and 18.0% and 17.7% less than Clang. The wider `512-escape` batch moves differences from the head to the tail. This version can keep using AVX2 after the first matching prefix. It took 12.7% and 11.8% less time than prior Metal Lang and 8.5% and 7.0% less than Clang. The experiment measures all changes together. It cannot assign each gain to an individual instruction.

On the 64 new cases, the candidate beat all three external programs on 40, left 15 unresolved without a loss and lost at least one comparison on nine. Against prior Metal Lang it was faster on 21, unresolved on 34 and slower on nine. The regressions fall into two patterns.

* **Two fixed positions.** Alternating between byte 0 and byte 16 occupied two bins and admitted the prefix scan. The old helper can answer after just one or two 16-byte comparisons. The new path always compares 64 bytes and can pay for a CPU probe. Every tested width from 129 through 768 regressed on this distribution. At 663 bytes it took 52.6% and 56.0% longer than prior Metal Lang.
* **Two separated groups.** Alternating 16 early with 16 late differences admitted a full scan at widths 663 and 768. The samples had enough distinct later bins, but there were no differences between offsets 128 and 319. Long reverse scans then did unnecessary work. At 768 bytes this cost 15.1% and 16.7% over prior Metal Lang.

The two kinds of loss answer different questions. At width 769 the candidate still lost three comparisons to Clang, outside the changed width range. At width 129 the two-position case got slower than prior Metal Lang even though Clang did not establish a lead. Open results do not establish equivalence.

### New inputs

Each pattern runs at widths 129, 235, 350, 407, 552, 663, 768 and 769. For a given width all eight inputs use the same original bytes, offset, stride and random positions. The [generator](switch_records.py) flips the chosen byte. When a second byte fits it can favor the opposite order. The last width lies outside the new limit. The patch was frozen before these inputs were generated. They test ideas explored during development and cannot substitute for independent evaluation.

| Position of first difference | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| First and last 64 bytes in alternating runs of 57 | 6 / 2 / 0 | 8 / 0 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |
| First 64, with every 23rd record equal | 5 / 3 / 0 | 6 / 2 / 0 | 5 / 1 / 2 | 7 / 1 / 0 |
| First 64, with every 33rd in the last 128 | 7 / 1 / 0 | 6 / 2 / 0 | 6 / 1 / 1 | 6 / 2 / 0 |
| First and last 128 in alternating runs of 16 | 0 / 6 / 2 | 6 / 2 / 0 | 6 / 2 / 0 | 6 / 2 / 0 |
| First byte on three of four records, uniform otherwise | 0 / 8 / 0 | 7 / 1 / 0 | 5 / 3 / 0 | 6 / 2 / 0 |
| Uniform positions throughout | 3 / 5 / 0 | 8 / 0 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |
| Alternating offsets 63 and 64 | 0 / 8 / 0 | 6 / 2 / 0 | 5 / 3 / 0 | 5 / 3 / 0 |
| Alternating offsets 0 and 16 | 0 / 1 / 7 | 1 / 2 / 5 | 0 / 2 / 6 | 0 / 3 / 5 |

### Selected ratios

Each value is the geometric mean of Metal Lang time divided by control time, followed by the simultaneous interval. Below one favors Metal Lang. The table includes every established loss. Decisions use unrounded values.

| Study | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| Repeated | 127-dense | Prior Slop | 1.0120 [0.9877, 1.0414] | 0.9923 [0.9592, 1.0263] |
| Repeated | 127-dense | Clang | 1.0270 [1.0007, 1.0566] | 1.0377 [1.0127, 1.0668] |
| Repeated | 191-changing | Prior Slop | 0.7988 [0.7742, 0.8223] | 0.7950 [0.7432, 0.8232] |
| Repeated | 191-changing | Clang | 0.8205 [0.7998, 0.8437] | 0.8231 [0.7960, 0.8483] |
| Repeated | 384-dense | Prior Slop | 1.0131 [0.9802, 1.0503] | 0.9982 [0.9636, 1.0395] |
| Repeated | 384-dense | Clang | 0.7963 [0.7736, 0.8249] | 0.7896 [0.7603, 0.8218] |
| Repeated | 383-head | Prior Slop | 0.5834 [0.5554, 0.6133] | 0.5882 [0.5635, 0.6135] |
| Repeated | 383-head | Clang | 0.9241 [0.8841, 0.9667] | 0.9128 [0.8699, 0.9550] |
| Repeated | 384-moving | Prior Slop | 0.8312 [0.8033, 0.8693] | 0.8118 [0.7815, 0.8375] |
| Repeated | 384-moving | Clang | 0.8273 [0.7864, 0.8684] | 0.8285 [0.7989, 0.8606] |
| Repeated | 433-moving | Prior Slop | 0.7883 [0.7533, 0.8235] | 0.7988 [0.7687, 0.8355] |
| Repeated | 433-moving | Clang | 0.8867 [0.8533, 0.9243] | 0.8777 [0.8362, 0.9244] |
| Repeated | 512-escape | Prior Slop | 0.8730 [0.8462, 0.8995] | 0.8822 [0.8526, 0.9158] |
| Repeated | 512-escape | Clang | 0.9151 [0.8881, 0.9421] | 0.9297 [0.8944, 0.9677] |
| Repeated | 512-moving | Prior Slop | 0.8367 [0.8053, 0.9003] | 0.8290 [0.8064, 0.8526] |
| Repeated | 512-moving | Clang | 0.9345 [0.8860, 1.0205] | 0.9299 [0.8912, 0.9634] |
| Repeated | 513-moving | Prior Slop | 0.7971 [0.7690, 0.8300] | 0.8087 [0.7742, 0.8486] |
| Repeated | 513-moving | Clang | 0.8628 [0.8302, 0.8987] | 0.8832 [0.8411, 0.9214] |
| New | 129-outlier | Prior Slop | 0.9476 [0.9214, 0.9786] | 0.9291 [0.9010, 0.9579] |
| New | 129-outlier | Clang | 0.7884 [0.7580, 0.8153] | 0.7768 [0.7543, 0.8000] |
| New | 129-pair | Prior Slop | 1.1630 [1.1242, 1.2076] | 1.1543 [1.0842, 1.2241] |
| New | 235-pair | Prior Slop | 1.3382 [1.2849, 1.3858] | 1.3154 [1.2633, 1.3551] |
| New | 235-pair | GCC | 1.1302 [1.0976, 1.1670] | 1.0988 [1.0661, 1.1277] |
| New | 235-pair | Clang | 1.1338 [1.0695, 1.1880] | 1.1238 [1.0913, 1.1532] |
| New | 235-pair | Rust | 1.0976 [1.0656, 1.1332] | 1.0675 [1.0375, 1.0968] |
| New | 350-pair | Prior Slop | 1.2560 [1.2134, 1.2990] | 1.2499 [1.1910, 1.3037] |
| New | 350-pair | GCC | 1.1296 [1.0793, 1.1752] | 1.1110 [1.0637, 1.1598] |
| New | 350-pair | Clang | 1.1304 [1.0734, 1.1799] | 1.1283 [1.0857, 1.1739] |
| New | 350-pair | Rust | 1.0965 [1.0491, 1.1392] | 1.0800 [1.0350, 1.1247] |
| New | 407-pair | Prior Slop | 1.2543 [1.1864, 1.3068] | 1.2465 [1.1858, 1.3064] |
| New | 407-pair | GCC | 1.1810 [1.1419, 1.2228] | 1.1614 [1.0977, 1.2209] |
| New | 407-pair | Clang | 1.1487 [1.1049, 1.1911] | 1.1334 [1.0922, 1.1845] |
| New | 407-pair | Rust | 1.1088 [1.0666, 1.1470] | 1.0961 [1.0408, 1.1534] |
| New | 407-runs | Prior Slop | 0.8675 [0.8388, 0.9051] | 0.8569 [0.8252, 0.8894] |
| New | 407-runs | Clang | 0.8695 [0.8402, 0.9081] | 0.8500 [0.8146, 0.8895] |
| New | 552-equal | Prior Slop | 0.8417 [0.8043, 0.8731] | 0.8533 [0.8285, 0.8780] |
| New | 552-equal | Clang | 0.8203 [0.7824, 0.8565] | 0.8297 [0.8007, 0.8614] |
| New | 552-pair | Prior Slop | 1.0813 [1.0350, 1.1280] | 1.0828 [1.0262, 1.1312] |
| New | 663-alternating | Prior Slop | 1.1051 [1.0577, 1.1500] | 1.1157 [1.0906, 1.1422] |
| New | 663-equal | Clang | 1.0483 [1.0051, 1.0884] | 1.0424 [1.0008, 1.0810] |
| New | 663-pair | Prior Slop | 1.5263 [1.4482, 1.6171] | 1.5602 [1.4804, 1.6519] |
| New | 663-pair | GCC | 1.4245 [1.3229, 1.5292] | 1.4334 [1.3565, 1.5091] |
| New | 663-pair | Clang | 1.4768 [1.3832, 1.5730] | 1.4762 [1.3979, 1.5566] |
| New | 663-pair | Rust | 1.4742 [1.3613, 1.5887] | 1.5044 [1.4388, 1.5755] |
| New | 768-alternating | Prior Slop | 1.1510 [1.1024, 1.1888] | 1.1674 [1.1326, 1.2099] |
| New | 768-alternating | Clang | 0.9920 [0.9533, 1.0234] | 1.0072 [0.9730, 1.0478] |
| New | 768-pair | Prior Slop | 1.1837 [1.1394, 1.2298] | 1.2311 [1.1631, 1.2990] |
| New | 768-pair | GCC | 1.1196 [1.0688, 1.1708] | 1.1276 [1.0611, 1.1922] |
| New | 768-pair | Clang | 1.1414 [1.0892, 1.1954] | 1.1515 [1.0792, 1.2196] |
| New | 768-pair | Rust | 1.1830 [1.1371, 1.2255] | 1.1802 [1.1108, 1.2528] |
| New | 769-boundary | Prior Slop | 1.0017 [0.9616, 1.0457] | 1.0026 [0.9510, 1.0675] |
| New | 769-boundary | Clang | 0.9544 [0.9082, 1.0009] | 0.9583 [0.9080, 1.0238] |
| New | 769-equal | Clang | 1.1972 [1.1519, 1.2538] | 1.1814 [1.1372, 1.2329] |
| New | 769-outlier | Clang | 1.2554 [1.2046, 1.3226] | 1.2218 [1.1553, 1.2855] |
| New | 769-pair | Clang | 1.3148 [1.2476, 1.3834] | 1.3243 [1.2604, 1.3968] |

## Size and scope

| Bytes | Slop 822b54a | Measured patch |
| --- | ---: | ---: |
| Prepared comparison program | 13,914 | 13,978 |
| Whole field program | 12,756 | 12,756 |
| Prepared field program | 13,062 | 13,062 |
| Native compiler text | 235,023 | 235,087 |
| Cross-compiler text | 269,881 | 269,945 |
| Stripped native compiler | 241,624 | 241,688 |
| Stripped cross-compiler | 275,896 | 275,960 |

The experimental comparison program and each compiler grew by 64 bytes. The prepared GCC C, Clang C and Rust comparison programs were 16,712, 16,736 and 526,920 bytes. File sizes exclude shared libraries. These three link libc dynamically. Metal Lang has no dynamic section. Compiler sizes use GNU `size` and `objcopy --strip-all` on the study builds. An isolated build on top of 087d2fe reproduced all three timed Metal Lang programs byte for byte. Compilation speed, peak memory and energy remain unmeasured here.

## Measurement conditions

* Both schedules include 48 [moving windows](argument_windows.py), 16 [batches](argument_records.py), 32 [uneven widths](pair_edges.py), 32 [earlier distributions](group_records.py), 48 [wider inputs](range_records.py), 64 [new comparisons](switch_records.py) and 16 [field inputs](four_fields.py) in two modes. The archived labels `Kern` and `Prior` denote Metal Lang with the patch and Metal Lang 822b54a. The external controls use GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. [Tests](test_pairs.py) verify continuity of executables, inputs and replies. An independent byte loop checks the new records and untouched gaps. [Field probes](field_checks.py) add 128 requests per executable and mode.
* The [timer](measure.py) checked all 652,800 measured replies and 13,600 warmups. Each case used two schedules of five warmup blocks and 240 measured blocks. Each permutation of the five programs occurs twice after warmup. Prepared timing starts after input loading and includes synchronization. Whole-program timing includes startup, I/O and exit.
* The [estimator](two_fields.py) takes the outer limits of two simultaneous 95% bootstrap intervals. One resamples individual blocks, the other groups of six. Both intervals and both launch-order medians must agree on a direction in both schedules. The correction covers cases and peers within one study and schedule. It does not cover selection across studies, versions or pilots.
* The Core i9-14900HX ran on AC in the performance profile. Timed processes ran at low priority on CPU 10. The observer ran on CPU 6 alongside correctness work during part of the study. Across [849 sensor readings](history/switches/hosts.json) in 14 captures, per-capture medians ranged from 10.9% to 17.1% for system CPU use, 93 to 95 °C for package temperature and 38.6% to 41.7% for RAM use. CPU 10 had 100% median utilization in every capture. The busier SSD ranged from 0.1% to 7.7% active. The other SSD and discrete GPU had zero median activity.
* Every capture reported CPU pressure above 5% and rising throttle counters. Eight reported I/O pressure above 5%. The one-second observer used 2.90% to 3.38% of a core and saw minimum clock steps of 26 to 35 ns. Sampling can miss short processes. Access to processes was partial. Integrated GPU utilization, full energy measurements and wall power were unavailable. Private process traces remain on the measurement host.

## Evidence and replay

The [windows](history/switches/windows.json), [batches](history/switches/records.json), [uneven widths](history/switches/edges.json), [earlier distributions](history/switches/groups.json), [wider records](history/switches/ranges.json), [new inputs](history/switches/switches.json) and [fields](history/switches/fields.json) include all measured comparisons. Individual timings and warmups are available for [windows, batches and fields](history/switches/samples.xz), [uneven widths](history/switches/edges.xz), [earlier distributions](history/switches/groups.xz), [wider records](history/switches/ranges.xz) and [new inputs](history/switches/switches.xz). The [receipts](history/switches/receipts.json) bind the sample hashes and executable sizes. Recompute expected replies, schedules, ratios, intervals and verdicts with Python, NumPy and the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --switches
python3 -B -m unittest evaluation.micro.test_pairs
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. Compiler debug information can include absolute paths. Compare the produced programs and source changes.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/switches.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 822b54a | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/switches/measured.patch
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/switches/validation.patch
git archive HEAD evaluation/micro/pair_replay.py evaluation/micro/switch_records.py | tar -xf - -C "$d/current"
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
make -j1 kern kern-cross build/kern-frame build/kern-head build/kern-leaf
PYTHONPATH=. python3 -B tests/optimized.py
make -j1 micro-test
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.range_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.switch_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.pair_replay --switches --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --switches --hosts "$out" > "$out/export/hosts.json"
```

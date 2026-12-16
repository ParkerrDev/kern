# Choosing the x86-64 byte comparison scan by mismatch position

**Metal Lang improved on 39 of 240 record comparisons against Metal Lang 822b54a.** The other 201 remain unresolved. On this laptop Metal Lang beat all three external programs on 171 inputs. Clang beat Metal Lang on three. The remaining 66 include at least one unresolved comparison and no established loss.

The [earlier study](ranges.md) identified 16 losses to Clang. The revised loop took less time than prior Metal Lang on all 16 and beat all three external programs on 13. Three remain open against Clang, including `383-head`. On that input Metal Lang took 39.2% and 40.8% less time than its previous build. Its first interval against Clang still includes one.

The comparison program grew by 76 bytes. The inputs were used during development, including the [nine regressions](switches.md) that motivated stricter conditions for entering the new scans. This is a local measurement on a shared laptop. Independent replication and acceptance remain open.

## Why the earlier loop fell behind

The [previous study](ranges.md) found 16 cases where Clang beat Metal Lang. Eight started with differences spread throughout each record and then switched to differences in the first 64 bytes. Five moved differences from the first 64 to the last 128 bytes. In the [source used for the two C programs](window_comparisons.py), each record gets a separate `memcmp` call. The GCC and Clang binaries call it at 0x13e8 and 0x154b respectively. Clang turns the sign into one byte using a test, a conditional set, a shift and a subtraction. The Rust source zips two window iterators, steps by the same stride and compares each pair of slices. Its binary also calls `memcmp` at 0x19f4f and checks the output vector capacity at 0x19f69. These three programs share the same library. On this host the resolved glibc routine `__memcmp_avx2_movbe` starts at 0x176160. For long records each of the first four 32-byte equality masks can send execution straight to the differing vector.

[Metal Lang 822b54a](https://github.com/ParkerrDev/metal-lang/commit/822b54af4f4342abf73a485dd9030204252c5cf1) could pick an inline AVX2 loop after 32 real answers. When a prefix matched in the prefix scan, or the full scan saw a run of early or equal records, Metal Lang left the inline loop for the rest of the batch. Returning to the general helper made subsequent changes expensive.

## What the compiler emits

The [loop recognizer](../../src/task_repeat.s) still checks the stride, input and output bounds, and the representability of the final position. Results are stored in order. At least 257 records must remain after the sample. The [measured patch](history/spread/measured.patch) changes the x86-64 loop selected by `--opt`. Offsets below refer to the comparison program in the [receipts](history/spread/receipts.json).

* At 0x25a1, widths from 128 through 768 bytes can enter the sampler. The [helper](../../native/task/runtime.s) supplies a vector start and a lane for each mismatch. At 0x25de Metal Lang adds the lane before subtracting the record base. This keeps the two halves of a 32-byte vector in distinct 16-byte bins, even when AVX2 is already active. A 64-bit mask covers all 48 possible bins.
* At 0x2632 Metal Lang admits at most 20 equal results out of 32. All four bins in the first 64 bytes and none later select the prefix scan. The full scan needs four bins anywhere for widths below 384, four from offset 192 onward through width 512, or eight from offset 320 onward for larger records. At 0x2674 the last group also needs a difference between offsets 128 and 319. A failed condition leaves the ordered helper in charge.
* At 0x2799 a matching prefix sends the same record to the full scan. No answer has been written. The suffix may decide either order or all the bytes may be equal. The full scan uses groups of 64 bytes, working backward to the first group. Each earlier difference takes precedence over later differences.
* The initial countdown is 32. A difference after the first 64 bytes resets it. After a prefix miss the full scan uses a shorter countdown, eight below width 256 and two otherwise. At 0x27d0, expiry on an early mismatch chooses the prefix scan for the next record. Expiry on equality returns to the ordered helper. Both inline scans share the same CPU feature check.

The [register contract](../../native/task/abi.md#byte-comparison) describes the sentinel, counter and first-byte shortcut. The [Lean proofs](../../proofs/ByteOrder.lean) bound the groups and the number of retries and check the offset calculation, countdown and first differing byte. They assume the register contract and the loop match. The [guarded helper tests](../../tests/slices.c) call the [actual comparison code](../../tests/slices.py) at every possible first mismatch for each width from 128 through 768. They compare the computed offset with the first byte changed, under three initial feature states. The [differential tests](../../tests/optimized.py) cover widths 127 through 769, both sides of each threshold, repeated changes and a retry whose answer changes the next input. QEMU instruction traces exercised both directions of the switch at short and long widths on the max profile. With AVX2 disabled, the max profile skipped both scans. The qemu64 profile with AVX disabled also skipped them.

## What failed in development

A pilot that restarted the 32-record sample could repeat the CPU probe while the helper was still using short vectors. With one equal record in every 24 at width 191, its median was over three times that of prior Metal Lang. A second version kept a long countdown after a prefix miss. With one late difference in every 33 records at width 768, it cost about 60% extra in the pilot. A smaller version removed the first-byte shortcut. On a 512-byte batch with three of four records differing immediately, that cost about 50% extra. These short runs guided development. The [first complete experiment](switches.md) then exposed nine regressions. Seven alternated between offsets 0 and 16. The other two alternated runs of early and late differences in wide records. The new admission checks keep both patterns on the ordered helper. They address the observed failures, with no guarantee for unseen distributions.

## Paired results

Each entry counts **faster / open / slower** outcomes for Metal Lang. Each input and mode counts once. Open means the intervals or launch orders did not establish a direction. The first five rows repeat all earlier comparison cases. The two field rows measure unchanged Metal Lang programs.

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 35 / 13 / 0 | 37 / 11 / 0 | 39 / 9 / 0 |
| Batches | 0 / 16 / 0 | 14 / 2 / 0 | 14 / 2 / 0 | 15 / 1 / 0 |
| Uneven | 0 / 32 / 0 | 31 / 1 / 0 | 31 / 1 / 0 | 32 / 0 / 0 |
| Earlier distributions | 3 / 29 / 0 | 30 / 2 / 0 | 29 / 3 / 0 | 32 / 0 / 0 |
| Wider records | 19 / 29 / 0 | 38 / 10 / 0 | 34 / 14 / 0 | 37 / 11 / 0 |
| Changes of position | 17 / 47 / 0 | 45 / 19 / 0 | 35 / 26 / 3 | 42 / 22 / 0 |
| **All comparison cases** | 39 / 201 / 0 | 193 / 47 / 0 | 180 / 57 / 3 | 197 / 43 / 0 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| All cases | 39 / 233 / 0 | 225 / 47 / 0 | 212 / 57 / 3 | 228 / 44 / 0 |

**The first 176 comparisons.** Metal Lang beat all three external programs on 140. Another 36 had at least one open comparison. Against the previous build 22 improved and 154 stayed open. The three former losses still open against Clang were `383-head`, `383-moving` and `433-escape`. The unchanged field controls stayed open against the previous build in both modes.

**The 64 retested inputs.** Metal Lang beat all three external programs on 31. Another 30 were unresolved without a loss. Clang won the remaining three. Against Metal Lang 822b54a, 17 cases improved and 47 stayed open. The nine regressions from the [rejected experiment](switches.md) are all open against 822b54a in this run. That leaves uncertainty about their actual cost. For instance, the two-position input at width 663 was 0.3% faster in one schedule and 2.8% slower in the other. The comparisons use the same baseline in both studies. Comparing the two experimental builds to each other would need paired trials of their own.

**Which scan ran.** In a separate check with QEMU's max CPU profile, all 30 replies matched for 15 inputs on each of the two measured binaries. On all nine earlier regressions both binaries reached the sample check at 0x2632. Only the rejected version entered the inline scans. Its entry at 0x26e9 led to the head load at 0x275c in all nine cases and the suffix load at 0x271e in the two alternating cases. The revised version skipped the entry at 0x26f5 on all nine. On `407-runs`, `552-equal` and `663-uniform` the revised version reached both 0x272a and 0x2768. Both binaries skipped the sample check on all three losses at width 769. The emulated runs supply path evidence only.

**Remaining losses.** At width 769 the sampler never runs. Clang beat Metal Lang when early differences alternated between offsets 0 and 16, when every 23rd record was equal and when every 33rd record differed late. Metal Lang took 37.5% and 29.2% more time on the two-position input. Those short prefixes make the cost of resolving the first 32 bytes worth investigating.

**Changes within a batch.** On 512-byte records whose differences move toward the head, Metal Lang took 17.2% and 20.4% less time than its previous build and 5.4% and 8.4% less than Clang. On the reverse transition, Metal Lang took 12.6% and 12.5% less time than its previous build and 8.7% and 9.4% less than Clang. These measurements include every part of the patch and cannot isolate the effect of an individual instruction.

### Repeating the 64 inputs that informed the change

Each pattern runs at widths 129, 235, 350, 407, 552, 663, 768 and 769. For a given width all eight inputs use the same original bytes, offset, stride and random positions. The [generator](switch_records.py) flips the chosen byte. When a second byte fits it can favor the opposite order. The last width lies outside the new limit. The previous experiment used all 64 inputs. Its losses informed this revision, so none of these results constitute independent evaluation.

| Position of first difference | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| First and last 64 bytes in alternating runs of 57 | 6 / 2 / 0 | 8 / 0 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |
| First 64, with every 23rd record equal | 4 / 4 / 0 | 4 / 4 / 0 | 3 / 4 / 1 | 5 / 3 / 0 |
| First 64, with every 33rd in the last 128 | 5 / 3 / 0 | 4 / 4 / 0 | 5 / 2 / 1 | 5 / 3 / 0 |
| First and last 128 in alternating runs of 16 | 0 / 8 / 0 | 8 / 0 / 0 | 8 / 0 / 0 | 8 / 0 / 0 |
| First byte on three of four records, uniform otherwise | 0 / 8 / 0 | 5 / 3 / 0 | 2 / 6 / 0 | 5 / 3 / 0 |
| Uniform positions throughout | 2 / 6 / 0 | 6 / 2 / 0 | 6 / 2 / 0 | 6 / 2 / 0 |
| Alternating offsets 63 and 64 | 0 / 8 / 0 | 5 / 3 / 0 | 1 / 7 / 0 | 3 / 5 / 0 |
| Alternating offsets 0 and 16 | 0 / 8 / 0 | 5 / 3 / 0 | 3 / 4 / 1 | 3 / 5 / 0 |

### Selected ratios

Each value is the geometric mean of Metal Lang time divided by control time, followed by the simultaneous interval. Below one favors Metal Lang. The table includes every established loss. Decisions use unrounded values.

| Study | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| Repeated | 191-changing | Prior Slop | 0.8010 [0.7737, 0.8314] | 0.8134 [0.7779, 0.8499] |
| Repeated | 191-changing | Clang | 0.8256 [0.7974, 0.8571] | 0.8262 [0.7936, 0.8674] |
| Repeated | 384-dense | Prior Slop | 1.0025 [0.9662, 1.0405] | 0.9929 [0.9589, 1.0227] |
| Repeated | 384-dense | Clang | 0.7798 [0.7544, 0.8067] | 0.7730 [0.7525, 0.7925] |
| Repeated | 383-head | Prior Slop | 0.6076 [0.5820, 0.6381] | 0.5924 [0.5585, 0.6240] |
| Repeated | 383-head | Clang | 0.9650 [0.9129, 1.0206] | 0.9381 [0.8988, 0.9931] |
| Repeated | 383-moving | Prior Slop | 0.7059 [0.6843, 0.7335] | 0.6981 [0.6140, 0.7844] |
| Repeated | 383-moving | Clang | 0.9118 [0.8844, 0.9482] | 0.9448 [0.8640, 1.0894] |
| Repeated | 384-moving | Prior Slop | 0.8172 [0.7904, 0.8471] | 0.8135 [0.7512, 0.8595] |
| Repeated | 384-moving | Clang | 0.8379 [0.8039, 0.8714] | 0.8286 [0.7886, 0.8800] |
| Repeated | 433-escape | Prior Slop | 0.8677 [0.8290, 0.9458] | 0.8689 [0.8118, 0.9554] |
| Repeated | 433-escape | Clang | 0.8844 [0.8447, 0.9678] | 0.9122 [0.8467, 1.0434] |
| Repeated | 433-moving | Prior Slop | 0.7738 [0.7462, 0.7995] | 0.7636 [0.6772, 0.8215] |
| Repeated | 433-moving | Clang | 0.8853 [0.8468, 0.9192] | 0.8708 [0.8282, 0.9106] |
| Repeated | 512-escape | Prior Slop | 0.8740 [0.8483, 0.9040] | 0.8751 [0.8430, 0.9031] |
| Repeated | 512-escape | Clang | 0.9128 [0.8827, 0.9444] | 0.9056 [0.8385, 0.9442] |
| Repeated | 512-moving | Prior Slop | 0.8281 [0.8024, 0.8569] | 0.7961 [0.7061, 0.8518] |
| Repeated | 512-moving | Clang | 0.9464 [0.9103, 0.9850] | 0.9157 [0.8331, 0.9636] |
| Repeated | 513-moving | Prior Slop | 0.7900 [0.7591, 0.8199] | 0.7764 [0.7020, 0.8233] |
| Repeated | 513-moving | Clang | 0.8697 [0.8359, 0.9015] | 0.8821 [0.8367, 0.9763] |
| Retested | 129-outlier | Prior Slop | 0.9142 [0.8523, 0.9462] | 0.9486 [0.8942, 1.0419] |
| Retested | 129-outlier | Clang | 0.7849 [0.7337, 0.8139] | 0.8177 [0.7589, 0.9292] |
| Retested | 129-pair | Prior Slop | 1.0042 [0.9760, 1.0305] | 1.0119 [0.9790, 1.0518] |
| Retested | 129-pair | Clang | 0.9005 [0.8640, 0.9315] | 0.8934 [0.8558, 0.9372] |
| Retested | 235-pair | Prior Slop | 1.0028 [0.9733, 1.0376] | 1.0253 [0.9716, 1.1402] |
| Retested | 235-pair | Clang | 0.8773 [0.8512, 0.9077] | 0.8746 [0.8186, 0.9756] |
| Retested | 350-pair | Prior Slop | 1.0098 [0.9724, 1.0564] | 1.0056 [0.9635, 1.0521] |
| Retested | 350-pair | Clang | 0.9514 [0.8939, 1.0620] | 0.9082 [0.8555, 0.9690] |
| Retested | 407-pair | Prior Slop | 1.0096 [0.9435, 1.1193] | 0.9800 [0.8714, 1.0433] |
| Retested | 407-pair | Clang | 0.9388 [0.8992, 0.9863] | 0.9235 [0.8801, 0.9718] |
| Retested | 407-runs | Prior Slop | 0.8595 [0.8201, 0.9302] | 0.8561 [0.8207, 0.8954] |
| Retested | 407-runs | Clang | 0.8836 [0.8357, 0.9779] | 0.8550 [0.8268, 0.8884] |
| Retested | 552-equal | Prior Slop | 0.8427 [0.7773, 0.8783] | 0.8534 [0.8235, 0.8854] |
| Retested | 552-equal | Clang | 0.8598 [0.7868, 0.9621] | 0.8331 [0.7962, 0.8675] |
| Retested | 552-pair | Prior Slop | 0.9783 [0.8687, 1.0300] | 0.9949 [0.9538, 1.0402] |
| Retested | 552-pair | Clang | 0.9699 [0.9327, 1.0063] | 0.9371 [0.8919, 0.9801] |
| Retested | 663-alternating | Prior Slop | 1.0060 [0.9700, 1.0450] | 1.0081 [0.9731, 1.0395] |
| Retested | 663-alternating | Clang | 0.9377 [0.8958, 0.9766] | 0.9277 [0.8948, 0.9610] |
| Retested | 663-pair | Prior Slop | 0.9966 [0.9524, 1.0423] | 1.0276 [0.9765, 1.0867] |
| Retested | 663-pair | Clang | 1.0056 [0.9388, 1.0598] | 0.9634 [0.9117, 1.0218] |
| Retested | 768-alternating | Prior Slop | 1.0067 [0.9750, 1.0412] | 0.9951 [0.9595, 1.0253] |
| Retested | 768-alternating | Clang | 0.9004 [0.8720, 0.9342] | 0.8701 [0.8374, 0.8967] |
| Retested | 768-pair | Prior Slop | 1.0065 [0.9586, 1.0534] | 0.9968 [0.9459, 1.0559] |
| Retested | 768-pair | Clang | 0.9766 [0.9258, 1.0240] | 0.9486 [0.8958, 1.0105] |
| Retested | 769-boundary | Prior Slop | 1.0066 [0.9440, 1.1344] | 1.0047 [0.9674, 1.0441] |
| Retested | 769-boundary | Clang | 0.9956 [0.8711, 1.1275] | 0.9769 [0.9336, 1.0241] |
| Retested | 769-equal | Clang | 1.2099 [1.1533, 1.2637] | 1.1993 [1.1294, 1.3482] |
| Retested | 769-outlier | Clang | 1.2163 [1.0926, 1.2777] | 1.2395 [1.1688, 1.3948] |
| Retested | 769-pair | Clang | 1.3749 [1.3083, 1.4464] | 1.2917 [1.2136, 1.3655] |

## Size and scope

| Bytes | Slop 822b54a | Measured patch |
| --- | ---: | ---: |
| Prepared comparison program | 13,914 | 13,990 |
| Whole field program | 12,756 | 12,756 |
| Prepared field program | 13,062 | 13,062 |
| Native compiler text | 235,023 | 235,103 |
| Cross-compiler text | 269,881 | 269,961 |
| Stripped native compiler | 241,624 | 241,704 |
| Stripped cross-compiler | 275,896 | 275,976 |

The comparison program grew by 76 bytes. Each compiler grew by 80 bytes. The prepared GCC C, Clang C and Rust comparison programs were 16,712, 16,736 and 526,920 bytes. File sizes exclude shared libraries. These three link libc dynamically. Metal Lang has no dynamic section. Compiler sizes use GNU `size` and `objcopy --strip-all` on the study builds. The integrated compiler reproduced all three timed Metal Lang programs byte for byte. Compilation speed, peak memory and energy remain unmeasured here.

## Measurement conditions

* Both schedules include 48 [moving windows](argument_windows.py), 16 [batches](argument_records.py), 32 [uneven widths](pair_edges.py), 32 [earlier distributions](group_records.py), 48 [wider inputs](range_records.py), 64 [repeated comparisons](switch_records.py) and 16 [field inputs](four_fields.py) in two modes. The archived labels `Kern` and `Prior` denote Metal Lang with the patch and Metal Lang 822b54a. The external controls use GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. [Tests](test_pairs.py) verify continuity of executables, inputs and replies. An independent byte loop checks the repeated records and untouched gaps. [Field probes](field_checks.py) add 128 requests per executable and mode.
* The [timer](measure.py) checked all 652,800 measured replies and 13,600 warmups. Each case used two schedules of five warmup blocks and 240 measured blocks. Each permutation of the five programs occurs twice after warmup. Prepared timing starts after input loading and includes synchronization. Whole-program timing includes startup, I/O and exit.
* The [estimator](two_fields.py) takes the outer limits of two simultaneous 95% bootstrap intervals. One resamples individual blocks, the other groups of six. Both intervals and both launch-order medians must agree on a direction in both schedules. The correction covers cases and peers within one study and schedule. It does not cover selection across studies, versions or pilots.
* The Core i9-14900HX ran on AC in the performance profile. Timed processes ran at low priority on CPU 10. The observer ran on CPU 6 alongside correctness work during part of the study. Across [881 sensor readings](history/spread/hosts.json) in 14 captures, per-capture medians ranged from 9.0% to 17.5% for system CPU use, 93 to 95 °C for package temperature and 40.8% to 43.4% for RAM use. CPU 10 had 100% median utilization in every capture. The busier SSD ranged from 0.3% to 6.2% active. The other SSD and discrete GPU had zero median activity.
* Every capture reported CPU pressure above 5% and rising throttle counters. Five reported I/O pressure above 5% and one reported memory pressure above 5%. The one-second observer used 2.91% to 3.60% of a core and saw minimum clock steps of 26 to 36 ns. Sampling can miss short processes. Access to processes was partial. Integrated GPU utilization, full energy measurements and wall power were unavailable. Private process traces remain on the measurement host.

## Evidence and replay

The [windows](history/spread/windows.json), [batches](history/spread/records.json), [uneven widths](history/spread/edges.json), [earlier distributions](history/spread/groups.json), [wider records](history/spread/ranges.json), [changes of position](history/spread/switches.json) and [fields](history/spread/fields.json) include all measured comparisons. Individual timings and warmups are available for [windows, batches and fields](history/spread/samples.xz), [uneven widths](history/spread/edges.xz), [earlier distributions](history/spread/groups.xz), [wider records](history/spread/ranges.xz) and [changes of position](history/spread/switches.xz). The [receipts](history/spread/receipts.json) bind the sample hashes and executable sizes. Recompute expected replies, schedules, ratios, intervals and verdicts with Python, NumPy and the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --spread
python3 -B -m unittest evaluation.micro.test_pairs
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. The study used nice level 15, idle I/O priority and CPU affinity 6,10 with CPU 10 selected for timing. Use available CPUs on the replication host. Compiler debug information can include absolute paths. Compare the produced programs and source changes.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/spread.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 822b54a | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/spread/measured.patch
git archive HEAD evaluation/micro/pair_replay.py evaluation/micro/switch_records.py | tar -xf - -C "$d/current"
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.switch_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.range_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.pair_replay --spread --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --spread --hosts "$out" > "$out/export/hosts.json"
```

To inspect one decision in the prepared program after capture, run the following in the study directory with Bash and QEMU for x86-64. Substitute another width and pattern in the packet call to repeat a case. The two `G` bytes admit the calculation and acknowledge its completion. In the translated blocks, subtract the ELF load base before checking offsets.

```sh
python3 -B - <<'PY'
from pathlib import Path
from evaluation.micro.switch_records import packet
item,reply = packet(663,"pair")
Path("build/input").write_bytes(item.packet)
Path("build/expected").write_bytes(reply)
PY
printf GG >build/go
env -i LC_ALL=C "$(command -v qemu-x86_64-static)" -cpu max -d in_asm -D build/blocks.log \
    "$out/windows-run/prepared/Kern/program" byte_compare \
    <build/input >build/actual 3<build/go 4>build/markers
cmp build/expected build/actual
printf RD | cmp - build/markers
```

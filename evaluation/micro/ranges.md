# Comparing records through 512 bytes on x86-64

On dense 384-byte records, Metal Lang used 21.1% and 20.7% less time than Clang C across two launch schedules, 22.1% and 21.0% less than GCC C, and 27.1% and 25.2% less than the previous Metal Lang build. The comparison program shrank by 32 bytes. When the position of the first difference shifted during a batch, the initial samples often led to a poor choice. Metal Lang still lost to Clang on 16 of the 176 comparison cases.

These are local results on one hot, shared laptop. All twelve captures showed rising CPU throttle counters. Independent replication and acceptance remain open.

## Why the old loop lost at 384 bytes

The [C source](window_comparisons.py) compares the same two records with `memcmp` and writes the sign. In the timed x86-64 executables GCC calls it at 0x13e8 and Clang at 0x154b. The AVX2 implementation in this machine's glibc 2.44 checks four individual 32-byte vectors near the start. It can exit on an early difference or reduce several equality masks before looking for the first mismatch.

[Prior Metal Lang](https://github.com/ParkerrDev/metal-lang/commit/206ca56610e524a79f407b6db88b6c03b744dd4e) limited its adaptive scan to widths 128 through 383. At file offset 0x25a1 the old image compared `width - 128` with 255. The 384-byte batch therefore went to the [general helper](../../native/task/runtime.s) for every record. In the [earlier experiment](groups.md), both C builds beat Metal Lang on dense 384-byte records. That result motivated a test across widths and mismatch positions.

## What changed

The [compiler](../../src/task_repeat.s) still requires a checked loop with invariant bounds, stride and width. Both implementations write records in the original order, even if a write changes a later input. With `--opt` on x86-64 the width check now covers 128 through 512. The loop uses actual outputs from the first 32 comparisons to choose how it will continue.

* **Measure the spread.** Subtract the left base of the current record from the left cursor returned by the helper. Set a bit for each 16-byte region observed on unequal records. This estimates where differences occur. The helper can report the beginning of a vector. These bits only select an algorithm.
* **Check the first 64 bytes alone when they have been decisive.** At widths 384 through 512, this requires all four first regions to be occupied and no others. A mismatch decides the record. A matching prefix leaves a negative sentinel in R11D. At 0x2776 the code checks that sentinel and returns to the ordered helper for this same record before using a position or writing an answer.
* **Search from the end when differences vary.** For the wider records require four occupied regions from offset 192 onward. Shorter records still require four regions anywhere. Each iteration walks back one 64-byte group while more than 64 bytes remain. A final group at offset zero can overlap the previous load. The earliest mismatch wins. After 32 consecutive equal or early outcomes, switch back to the ordinary helper.
* **Reuse a confirmed AVX2 decision.** At 0x2687 the loop checks for feature value 2, which the helper may have established while producing the first 32 results. Otherwise it checks CPU and OS support. Both vector paths require at least 16 unequal samples and at least 257 more records. Failed checks leave the ordered helper in charge.

The [register contract](../../native/task/abi.md#byte-comparison) describes the two paths. The [Lean model](../../proofs/ByteOrder.lean) bounds the scan to eight groups. It proves that an unequal head supplies a safe index and the correct sign. It also checks the bin cutoffs and countdown. The proofs assume correct instruction semantics and loop recognition. The [differential tests](../../tests/optimized.py) exercise all widths from 127 through 513, both sides of the admission thresholds, writes into future records and matching prefixes followed by different suffixes. QEMU instruction traces exercised the prefix and full scans under the max profile. The max profile with AVX2 disabled and qemu64 with AVX disabled skipped both scans.

### Rejected experiments

In exploratory runs, extending the old scan to 1,024 bytes lost time on wider inputs. Even at 512 bytes scanning the whole record could cost about 32% more than prior Metal Lang when every difference fell within the first 64 bytes. We also tried unrolling the scan, clamping each group separately and switching back solely on the basis of recent outcomes. These runs informed the selection rule. The tables use only the frozen [measured patch](history/ranges/measured.patch). They cannot separate the effects of the different changes.

## Results

Rows count **faster / open / slower** results for Metal Lang. Open means that the intervals or launch orders did not establish a direction. Each input and timing mode counts once. The first four rows repeat [previous comparisons](groups.md).

| Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Windows | 0 / 48 / 0 | 34 / 14 / 0 | 32 / 16 / 0 | 39 / 9 / 0 |
| Batches | 0 / 16 / 0 | 15 / 1 / 0 | 15 / 1 / 0 | 15 / 1 / 0 |
| Uneven | 0 / 32 / 0 | 32 / 0 / 0 | 31 / 1 / 0 | 32 / 0 / 0 |
| Earlier distributions | 6 / 26 / 0 | 26 / 6 / 0 | 25 / 6 / 1 | 32 / 0 / 0 |
| New inputs | 25 / 23 / 0 | 25 / 14 / 9 | 26 / 7 / 15 | 32 / 12 / 4 |
| **All comparison cases** | 31 / 145 / 0 | 132 / 35 / 9 | 129 / 31 / 16 | 150 / 22 / 4 |
| Fields, process | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| All cases | 31 / 177 / 0 | 164 / 35 / 9 | 161 / 31 / 16 | 181 / 23 / 4 |

Metal Lang beat all three external programs on 99 of the 128 repeated comparisons. Another 28 had at least one open result and no loss. On the remaining case, `191-changing`, Metal Lang took 4.8% and 3.6% longer than Clang. Eighteen of the first 32 records were equal, so the loop stayed with the helper. The comparison with prior Metal Lang was open.

Among the 48 new comparisons, Metal Lang beat all three on 24, had nine unresolved without a loss and lost at least one comparison on 15. It improved on prior Metal Lang in 25 new cases and six repeated ones. No slowdown against prior Metal Lang cleared the decision rule. Open comparisons leave room for regressions. Both field programs were byte-identical to prior Metal Lang and serve as controls.

Three patterns explain where to investigate next.

* **A sharp boundary at 384.** When differences stayed in the first 64 bytes, Metal Lang took 67.1% and 64.8% longer than Clang at width 383. At 384 it took 13.1% and 14.3% less. Only the latter can choose the prefix scan. Widths use different seeds and buffers, so this comparison cannot isolate the effect of changing one byte. At width 513, beyond the new limit, all three external builds beat Metal Lang on this distribution.
* **Differences move to the front.** All eight `moving` cases lost to Clang. At 512 bytes Metal Lang took 5.7% and 5.1% less time than prior Metal Lang while still taking 16.7% and 19.2% longer than Clang. A full scan can retire to the helper but cannot switch to the prefix scan mid-batch.
* **Differences move to the end.** Five `escape` cases lost to Clang at widths 401, 433, 471, 509 and 512. A matching prefix triggers a retry and leaves the remaining records on the helper. At 512 bytes Metal Lang took 8.8% and 10.8% longer than Clang.

### Fresh inputs

Eight widths (383, 384, 401, 433, 471, 509, 512 and 513) each use six distributions. The [generator](range_records.py) varies start offsets and stride. Each distribution uses the same two original buffers and the same random sequence for a given width. The first and last widths bracket the newly eligible range. These inputs were added after freezing the patch. They include the kinds of mismatch patterns we explored in pilots, so they are not an independent evaluation.

| Distribution | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| First 64 bytes | 6 / 2 / 0 | 6 / 0 / 2 | 5 / 1 / 2 | 6 / 0 / 2 |
| First 64 then last 128 | 0 / 8 / 0 | 0 / 6 / 2 | 0 / 3 / 5 | 4 / 4 / 0 |
| Uniform positions | 6 / 2 / 0 | 7 / 1 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |
| Last 128 bytes | 7 / 1 / 0 | 7 / 1 / 0 | 7 / 1 / 0 | 8 / 0 / 0 |
| Uniform then first 64 | 6 / 2 / 0 | 0 / 3 / 5 | 0 / 0 / 8 | 0 / 6 / 2 |
| Equal throughout | 0 / 8 / 0 | 5 / 3 / 0 | 7 / 1 / 0 | 7 / 1 / 0 |

Both transitions happen after the first quarter of each batch. The first changed byte is inverted. When there is room, the next byte is set to favor the opposite order or to match. Equal controls leave every byte unchanged.

### Selected ratios

Each value is the geometric mean of Metal Lang time divided by control time, followed by the simultaneous interval. Below one favors Metal Lang. The table includes every established loss. Decisions use unrounded values. For example, the lower bound shown as 1.000 for the second Clang comparison on 509-moving is 1.0002 at four decimal places.

| Study | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| Repeated | 191-changing | Prior Slop | 0.998 [0.969, 1.025] | 1.004 [0.981, 1.028] |
| Repeated | 191-changing | Clang | 1.048 [1.023, 1.074] | 1.036 [1.005, 1.066] |
| Repeated | 384-changing | Prior Slop | 0.914 [0.883, 0.943] | 0.920 [0.896, 0.943] |
| Repeated | 384-changing | Clang | 0.904 [0.873, 0.931] | 0.902 [0.880, 0.924] |
| Repeated | 384-dense | Prior Slop | 0.729 [0.706, 0.749] | 0.748 [0.724, 0.777] |
| Repeated | 384-dense | GCC | 0.779 [0.751, 0.804] | 0.790 [0.761, 0.826] |
| Repeated | 384-dense | Clang | 0.789 [0.767, 0.810] | 0.793 [0.759, 0.828] |
| Repeated | 384-dense | Rust | 0.719 [0.697, 0.738] | 0.729 [0.703, 0.758] |
| Repeated | 384-scattered | Prior Slop | 0.767 [0.748, 0.785] | 0.771 [0.745, 0.804] |
| Repeated | 384-scattered | Clang | 0.796 [0.776, 0.814] | 0.789 [0.759, 0.823] |
| New | 383-head | Prior Slop | 0.979 [0.949, 1.018] | 0.972 [0.940, 1.004] |
| New | 383-head | GCC | 1.648 [1.579, 1.719] | 1.630 [1.560, 1.689] |
| New | 383-head | Clang | 1.671 [1.612, 1.738] | 1.648 [1.601, 1.702] |
| New | 383-head | Rust | 1.474 [1.418, 1.533] | 1.439 [1.396, 1.485] |
| New | 383-moving | GCC | 1.286 [1.243, 1.334] | 1.303 [1.256, 1.354] |
| New | 383-moving | Clang | 1.301 [1.256, 1.349] | 1.328 [1.287, 1.377] |
| New | 383-moving | Rust | 1.178 [1.141, 1.220] | 1.200 [1.163, 1.243] |
| New | 384-head | Prior Slop | 0.782 [0.751, 0.815] | 0.773 [0.741, 0.810] |
| New | 384-head | Clang | 0.869 [0.832, 0.913] | 0.857 [0.816, 0.902] |
| New | 384-moving | GCC | 1.032 [1.001, 1.061] | 1.041 [1.001, 1.082] |
| New | 384-moving | Clang | 1.044 [1.014, 1.079] | 1.062 [1.028, 1.099] |
| New | 401-escape | GCC | 1.058 [1.030, 1.088] | 1.057 [1.028, 1.083] |
| New | 401-escape | Clang | 1.059 [1.030, 1.089] | 1.048 [1.023, 1.070] |
| New | 401-moving | GCC | 1.052 [1.017, 1.085] | 1.067 [1.017, 1.128] |
| New | 401-moving | Clang | 1.036 [1.010, 1.065] | 1.049 [1.002, 1.116] |
| New | 433-escape | Clang | 1.041 [1.013, 1.066] | 1.045 [1.014, 1.075] |
| New | 433-moving | Clang | 1.150 [1.107, 1.190] | 1.160 [1.116, 1.209] |
| New | 471-escape | Clang | 1.061 [1.031, 1.088] | 1.046 [1.016, 1.074] |
| New | 471-moving | GCC | 1.053 [1.016, 1.090] | 1.036 [1.010, 1.062] |
| New | 471-moving | Clang | 1.056 [1.003, 1.104] | 1.047 [1.010, 1.078] |
| New | 509-escape | GCC | 1.072 [1.047, 1.100] | 1.071 [1.045, 1.101] |
| New | 509-escape | Clang | 1.074 [1.047, 1.103] | 1.071 [1.039, 1.103] |
| New | 509-moving | Clang | 1.054 [1.006, 1.103] | 1.044 [1.000, 1.088] |
| New | 512-escape | Prior Slop | 0.979 [0.942, 1.016] | 0.971 [0.899, 1.022] |
| New | 512-escape | Clang | 1.088 [1.053, 1.127] | 1.108 [1.073, 1.153] |
| New | 512-moving | Prior Slop | 0.943 [0.910, 0.977] | 0.949 [0.911, 0.981] |
| New | 512-moving | Clang | 1.167 [1.124, 1.214] | 1.192 [1.152, 1.231] |
| New | 512-uniform | Prior Slop | 0.857 [0.831, 0.882] | 0.845 [0.815, 0.870] |
| New | 512-uniform | Clang | 0.879 [0.850, 0.907] | 0.883 [0.866, 0.902] |
| New | 513-head | GCC | 1.178 [1.140, 1.226] | 1.160 [1.122, 1.195] |
| New | 513-head | Clang | 1.123 [1.077, 1.175] | 1.129 [1.093, 1.162] |
| New | 513-head | Rust | 1.045 [1.005, 1.091] | 1.041 [1.015, 1.067] |
| New | 513-moving | GCC | 1.146 [1.091, 1.199] | 1.143 [1.101, 1.183] |
| New | 513-moving | Clang | 1.135 [1.089, 1.180] | 1.118 [1.086, 1.153] |
| New | 513-moving | Rust | 1.074 [1.042, 1.115] | 1.042 [1.001, 1.078] |
| New | 513-uniform | Prior Slop | 1.001 [0.965, 1.032] | 1.013 [0.983, 1.066] |
| New | 513-uniform | Clang | 1.021 [0.986, 1.054] | 1.042 [1.011, 1.094] |

## Size and scope

| Bytes | Slop 206ca56 | Measured patch |
| --- | ---: | ---: |
| Prepared comparison program | 13,946 | 13,914 |
| Whole field program | 12,756 | 12,756 |
| Prepared field program | 13,062 | 13,062 |
| Native compiler text | 221,456 | 221,424 |
| Cross-compiler text | 244,117 | 244,085 |
| Stripped native compiler | 229,328 | 229,296 |
| Stripped cross-compiler | 251,408 | 251,376 |

The scan uses a single body and a fixed group at offset zero. That replaces the previous three copies of the inner step. The prepared GCC C, Clang C and Rust comparison programs are 16,712, 16,736 and 526,920 bytes respectively. These file sizes exclude shared libraries. Those three use dynamic libc. Metal Lang has no dynamic section. The compiler sizes use GNU `size` and `objcopy --strip-all` on the two study builds. The integrated compiler reproduced the three timed Metal Lang programs byte for byte. Compilation speed, peak memory and energy remain unmeasured here.

## Measurement conditions

* The 48 [moving windows](argument_windows.py), 16 [batches](argument_records.py), 32 [uneven widths](pair_edges.py), 32 [previous distributions](group_records.py) and 16 [field inputs](four_fields.py) in two modes reproduce the previous 160 cases. The same five comparison programs ran the [48 new cases](range_records.py). The frozen data format uses `Kern` for Metal Lang with the patch and `Prior` for Metal Lang 206ca56. The external controls use GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. [Continuity checks](test_pairs.py) verify the executable hashes, input bytes and expected replies. Independent byte loops check the added records and gaps. [Field probes](field_checks.py) cover 128 additional requests per executable and mode.
* The [timer](measure.py) checked all 499,200 measured replies and 10,400 warmups. Each case used two launch schedules. Each schedule ran five warmup blocks, then 240 measured blocks, using each permutation of the five executables twice after warmup. Prepared times start after input loading and include synchronization. Whole-program times include startup, I/O and exit.
* The [estimator](two_fields.py) uses the outer limits of two simultaneous 95% bootstrap intervals. One resamples individual blocks, the other groups of six. Both intervals and both launch-order medians must agree on a direction in both schedules. The correction covers cases and peers within one study and schedule. It does not cover selection across studies, versions or pilots.
* The Core i9-14900HX ran on AC power in the performance profile. Timings ran at low priority on logical CPU 10 and the observer on CPU 6. Correctness jobs ran concurrently during part of the study. Across [667 sensor readings](history/ranges/hosts.json) in twelve captures, per-capture medians ranged from 5.0% to 21.5% system CPU use, 93 to 95 °C package temperature and 40.1% to 41.9% RAM use. CPU 10 was at 100% by median in each capture. The busier SSD ranged from 0.3% to 18.2% active. The other SSD and discrete GPU had zero median activity.
* Every capture reported CPU pressure above 5% and increasing throttle counters. Six reported I/O pressure above 5%. The observer requested one-second samples, used 3.06% to 3.77% of one core and saw minimum clock steps of 26 to 38 ns. Process visibility was partial and sampling can miss short jobs. Integrated GPU utilization, complete energy counters and wall power were unavailable. The published summaries omit private process traces.

## Evidence and replay

The [windows](history/ranges/windows.json), [batches](history/ranges/records.json), [uneven widths](history/ranges/edges.json), [earlier distributions](history/ranges/groups.json), [new inputs](history/ranges/ranges.json) and [fields](history/ranges/fields.json) include every comparison. Individual timings include warmups for [windows, batches and fields](history/ranges/samples.xz), [uneven widths](history/ranges/edges.xz), [earlier distributions](history/ranges/groups.xz) and [new inputs](history/ranges/ranges.xz). The [receipts](history/ranges/receipts.json) bind timing hashes and executable sizes. Recompute answers, schedules, ratios, intervals and verdicts with the [offline replay](pair_replay.py), Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --ranges
python3 -B -m unittest evaluation.micro.test_pairs
```

For a new capture, start from the revision introducing this report on Linux x86-64. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. Compiler debug information can include absolute paths. Compare the produced programs and the source changes.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/ranges.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 206ca56 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/ranges/measured.patch
git archive HEAD evaluation/micro/pair_replay.py evaluation/micro/range_records.py | tar -xf - -C "$d/current"
make -j1 -C "$d/prior" slop slop-cross
make -j1 -C "$d/current" slop slop-cross
cd "$d/current"
out="$PWD/build/run"
prior="$d/prior/slop-cross"
python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
python3 -B -m evaluation.micro.field_checks "$out/fields"
python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
python3 -B -m evaluation.micro.group_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.range_records "$out" --collect "$CPU"
python3 -B -m evaluation.micro.pair_replay --ranges --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --ranges --hosts "$out" > "$out/export/hosts.json"
```

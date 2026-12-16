# Adaptive byte comparison in x86-64 loops

Metal Lang took **26.7% less time than Clang in both schedules** on mixed 256-byte records. In the [previous comparison](strided.md) Metal Lang took 9.1% and 8.5% longer than that same Clang program. The new program also took 34.6% and 34.3% less time than [prior Metal Lang](https://github.com/ParkerrDev/metal-lang/commit/c52dbd725488abeed0644326c9c4d7228fe3299f) on this input. The executable grew by 584 bytes.

Across 128 comparison cases Metal Lang beat all three external builds in 93. Another 34 had at least one unresolved comparison. **Dense 384-byte records still favor both C builds.** On those records Metal Lang took 5.7% and 5.3% longer than GCC, and 6.4% and 5.1% longer than Clang. This width uses the existing helper. These are local observations from two launch schedules on one laptop.

## What changed in the machine code

The [C loop](window_comparisons.py) calls `memcmp`, stores the sign and advances. In the Clang 23.1.5 executable the call is at 0x154b. This machine's glibc 2.44 AVX2 implementation checks four successive 32-byte pieces near the start. It can reduce four equality vectors near the end with `vpand` and locate a mismatch with `tzcnt`. Metal Lang's [ordered helper](../../native/task/runtime.s) can branch after each 16-byte comparison in the first 128 bytes. When the mismatch position varies, the branch outcomes vary. The timings cover the entire change. We did not measure branch misses.

The [compiler](../../src/task_repeat.s) keeps the existing [checked loop](strided.md) and fallback. It changes how an eligible x86-64 loop built with `--opt` handles widths from 128 through 383.

1. Compare the first 32 records with the ordered helper. Write each output immediately. At file offset 0x25e0 in the prepared image, `bts` marks a bit based on the helper's left cursor relative to the record position. Only unequal comparisons contribute to this estimate of how widely the mismatch positions vary. At 0x25f4, `adc ecx,256` counts completed records and uses the carry from `cmp al,1` to count equal results. XMM8 and XMM9 keep this state across calls.
2. Require at least 16 unequal records, four distinct cursor bins and 257 remaining records before checking AVX2 and OS vector support. When any condition fails, continue with the helper. The sample changes only the choice of algorithm.
3. In the new loop, check the first byte. If equal, start with the last byte as the answer and scan backward in 64-byte groups. At 0x26e3 and 0x26e7, two `vpmovmskb` instructions extract the equality bits. Incrementing the combined 64-bit mask carries to the first unequal byte. At 0x26f5, `bsf` finds its position. On wraparound the zero flag prevents `cmovne` from selecting an undefined position. An earlier difference supersedes any later one.
4. Clamp the final group to offset zero. It can overlap an earlier load. If every byte matches, the two last bytes still compare equal. Stores stay in forward record order, so a write can change a future input. After 16 consecutive equal records the loop clears the upper vector lanes and returns to the ordered helper.

The [calling convention](../../native/task/abi.md#byte-comparison) describes the registers. [Lean](../../proofs/ByteOrder.lean) checks both counters, the remaining span, the return to the helper, group bounds, the initial candidate and a step preserving lexicographic order across an overlap. These lemmas assume correct loop matching and instruction behavior. [Differential tests](../../tests/optimized.py) cover every width from 127 through 384, threshold boundaries and outputs that change later inputs. QEMU traces of this fixture showed the new vector masks on the AVX2 profile only. The baseline, AVX-only and AVX2 runs all produced the expected bytes.

## How the selection rule failed and changed

The [first patch](history/groups/measured.patch) used four SSE2 masks per group. It switched when the first 32 records included at least four equal and four unequal outcomes. It never reconsidered that decision. It beat Clang on mixed 256-byte records by 12.5% and 13.8%.

We froze that patch before adding [32 more inputs](group_records.py). They use widths 127, 129, 191, 239, 273, 335, 383 and 384 with varying start offsets and gaps between records. Each width has four distributions. Scattered inputs change about three quarters of the records. Sparse inputs change about one in 32. Dense inputs change every record. Changing inputs alter about half of the first half, then leave the rest equal. Widths 127 and 384 fall outside the new loop.

The first patch switched in 12 of these cases. It improved on prior Metal Lang in six, left one open and **regressed in five**. All five regressions were changing inputs. For 335-byte records it took 20.5% and 15.7% longer. Dense inputs kept using the ordinary helper and lost to Clang at six widths. Another loss occurred in a repeated batch with 1,984 windows of 8,192 bytes, stride 512 and a mismatch at byte 207. Both Clang and Rust won that case.

The [second patch](history/phase/measured.patch) uses the spread of mismatch positions, AVX2 and an exit for long runs of equal records. We explored several loop unroll factors and rules for leaving the scan. The final inner loop handles up to three 64-byte groups per iteration. Neither the pilot runs nor tests of discarded prototypes enter the counts. We used the new inputs during development of this version, so its results on them require independent confirmation. We cannot attribute the change to a single instruction or rule.

## Results

Each cell counts **faster / open / slower** comparisons for Metal Lang. Open means the intervals or launch orders did not establish a direction. Every case has equal weight. Both builds were compared with the same prior Metal Lang and external executables, in separate captures.

| Experiment and input | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| First, moving windows | 0 / 48 / 0 | 37 / 11 / 0 | 39 / 9 / 0 | 38 / 10 / 0 |
| First, batches | 2 / 14 / 0 | 15 / 1 / 0 | 14 / 1 / 1 | 15 / 0 / 1 |
| First, uneven widths | 0 / 32 / 0 | 31 / 1 / 0 | 29 / 3 / 0 | 32 / 0 / 0 |
| First, additional records | 6 / 21 / 5 | 11 / 12 / 9 | 8 / 13 / 11 | 19 / 10 / 3 |
| **First, 128 comparison cases** | 8 / 115 / 5 | 94 / 25 / 9 | 90 / 26 / 12 | 104 / 20 / 4 |
| First, fields whole program | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| First, fields prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| First, all 160 cases | 8 / 147 / 5 | 126 / 25 / 9 | 122 / 26 / 12 | 135 / 21 / 4 |
| Second, moving windows | 0 / 48 / 0 | 34 / 14 / 0 | 37 / 11 / 0 | 41 / 7 / 0 |
| Second, batches | 2 / 14 / 0 | 15 / 1 / 0 | 14 / 2 / 0 | 15 / 1 / 0 |
| Second, uneven widths | 0 / 32 / 0 | 30 / 2 / 0 | 30 / 2 / 0 | 32 / 0 / 0 |
| Second, additional records | 14 / 18 / 0 | 22 / 9 / 1 | 20 / 11 / 1 | 29 / 3 / 0 |
| **Second, 128 comparison cases** | 16 / 112 / 0 | 101 / 26 / 1 | 101 / 26 / 1 | 117 / 11 / 0 |
| Second, fields whole program | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Second, fields prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 15 / 1 / 0 |
| Second, all 160 cases | 16 / 144 / 0 | 133 / 26 / 1 | 133 / 26 / 1 | 148 / 12 / 0 |

Compared with prior Metal Lang, the second patch improved the two mixed batches and 14 additional inputs. The latter include all six eligible scattered and all six eligible dense widths, plus the changing 129-byte and 383-byte cases. The three other earlier regressions are open. No comparison with prior Metal Lang established a regression in the second experiment. The remaining 112 open comparisons with prior Metal Lang do not establish equivalence.

The first experiment had 84 wins over all three external builds, 32 cases with at least one unresolved comparison and no loss, and 12 with at least one loss. Of those 12 cases, the 8,192-byte batch remains open in the second experiment, as does 335-changing against both C builds. A change of verdict across captures does not by itself establish an improvement. The two field programs were byte-identical across all Metal Lang builds. None of those 32 controls established a difference between Metal Lang versions in either experiment.

### Paired ratios

Each entry gives the geometric mean of Metal Lang time divided by control time and its simultaneous interval. Values below one favor Metal Lang. The mixed batches compare two 1 MiB buffers.

| Patch | Input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| First | 128-mixed | Prior Slop | 0.643 [0.623, 0.664] | 0.627 [0.616, 0.641] |
| First | 128-mixed | GCC | 0.602 [0.582, 0.623] | 0.574 [0.560, 0.588] |
| First | 128-mixed | Clang | 0.649 [0.627, 0.677] | 0.610 [0.592, 0.628] |
| First | 128-mixed | Rust | 0.506 [0.490, 0.525] | 0.483 [0.472, 0.496] |
| First | 256-mixed | Prior Slop | 0.781 [0.758, 0.804] | 0.770 [0.747, 0.798] |
| First | 256-mixed | GCC | 0.815 [0.786, 0.843] | 0.798 [0.773, 0.827] |
| First | 256-mixed | Clang | 0.875 [0.848, 0.902] | 0.862 [0.834, 0.893] |
| First | 256-mixed | Rust | 0.735 [0.715, 0.757] | 0.729 [0.709, 0.754] |
| First | 8192-512-207-1984 | Clang | 1.064 [1.026, 1.113] | 1.032 [1.001, 1.068] |
| First | 8192-512-207-1984 | Rust | 1.064 [1.033, 1.105] | 1.050 [1.023, 1.083] |
| First | 129-changing | Prior Slop | 1.077 [1.049, 1.102] | 1.094 [1.071, 1.118] |
| First | 239-changing | Prior Slop | 1.080 [1.055, 1.106] | 1.087 [1.055, 1.128] |
| First | 273-changing | Prior Slop | 1.140 [1.096, 1.191] | 1.121 [1.079, 1.170] |
| First | 335-changing | Prior Slop | 1.205 [1.171, 1.244] | 1.157 [1.120, 1.197] |
| First | 383-changing | Prior Slop | 1.145 [1.104, 1.193] | 1.115 [1.045, 1.183] |
| First | 239-dense | Clang | 1.271 [1.204, 1.316] | 1.287 [1.259, 1.315] |
| First | 335-dense | Rust | 0.965 [0.939, 0.996] | 0.975 [0.950, 1.004] |
| First | 384-dense | GCC | 1.067 [1.028, 1.103] | 1.080 [1.043, 1.120] |
| First | 384-dense | Clang | 1.074 [1.040, 1.115] | 1.083 [1.051, 1.119] |
| Second | 128-mixed | Prior Slop | 0.565 [0.547, 0.587] | 0.561 [0.546, 0.576] |
| Second | 128-mixed | GCC | 0.530 [0.513, 0.549] | 0.509 [0.496, 0.522] |
| Second | 128-mixed | Clang | 0.567 [0.547, 0.588] | 0.558 [0.544, 0.573] |
| Second | 128-mixed | Rust | 0.440 [0.423, 0.459] | 0.433 [0.421, 0.446] |
| Second | 256-mixed | Prior Slop | 0.654 [0.637, 0.672] | 0.657 [0.637, 0.678] |
| Second | 256-mixed | GCC | 0.689 [0.670, 0.710] | 0.682 [0.664, 0.704] |
| Second | 256-mixed | Clang | 0.733 [0.715, 0.754] | 0.733 [0.712, 0.758] |
| Second | 256-mixed | Rust | 0.605 [0.589, 0.622] | 0.611 [0.594, 0.631] |
| Second | 8192-512-207-1984 | Clang | 1.046 [1.004, 1.085] | 1.028 [0.980, 1.078] |
| Second | 8192-512-207-1984 | Rust | 1.032 [1.004, 1.064] | 1.019 [0.982, 1.060] |
| Second | 129-changing | Prior Slop | 0.794 [0.768, 0.816] | 0.791 [0.768, 0.818] |
| Second | 239-changing | Prior Slop | 0.993 [0.970, 1.017] | 0.998 [0.971, 1.022] |
| Second | 273-changing | Prior Slop | 0.990 [0.951, 1.025] | 0.990 [0.959, 1.017] |
| Second | 335-changing | Prior Slop | 0.979 [0.943, 1.020] | 0.958 [0.921, 0.991] |
| Second | 383-changing | Prior Slop | 0.959 [0.921, 0.994] | 0.960 [0.934, 0.992] |
| Second | 239-dense | Clang | 0.732 [0.710, 0.758] | 0.717 [0.696, 0.737] |
| Second | 335-dense | Rust | 0.721 [0.702, 0.738] | 0.712 [0.690, 0.736] |
| Second | 384-dense | GCC | 1.057 [1.024, 1.088] | 1.053 [1.024, 1.080] |
| Second | 384-dense | Clang | 1.064 [1.033, 1.095] | 1.051 [1.024, 1.077] |

## Footprint

| Bytes | Prior Slop | First patch | Second patch |
| --- | ---: | ---: | ---: |
| Prepared comparison program | 13,362 | 13,678 | 13,946 |
| Fields, whole program | 12,756 | 12,756 | 12,756 |
| Fields, prepared | 13,062 | 13,062 | 13,062 |
| Native compiler text | 208,918 | 209,329 | 209,601 |
| Cross-compiler text | 223,857 | 224,268 | 224,540 |
| Stripped native compiler | 215,936 | 216,248 | 216,520 |
| Stripped cross-compiler | 230,392 | 230,616 | 230,888 |

GNU `size` and `objcopy --strip-all` measured the three study builds. File sizes exclude shared libraries. The prepared GCC, Clang and Rust executables use dynamic libc and occupy 16,712, 16,736 and 526,920 bytes respectively. Metal Lang has no dynamic section. The compiler integrated with master reproduced all three Metal Lang programs from the second experiment byte for byte. Compile latency, working memory and energy remain unmeasured here.

## Measurement conditions

* The [windows](argument_windows.py), [batches](argument_records.py), [uneven widths](pair_edges.py) and [fields](four_fields.py) repeat the [earlier inputs](strided.md). The labels `Kern` and `Prior` in the historical data format identify the Metal Lang candidate for that experiment and Metal Lang c52dbd7. The controls use GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. [Continuity tests](test_pairs.py) compare the program hashes, check expected replies and independently scan the additional records byte by byte. The [field checks](field_checks.py) exercise 128 more requests per field executable and mode.
* The [timer](measure.py) checked every reply in 384,000 measured runs and 8,000 warmups per experiment. Each case used two launch schedules, five warmup blocks and 240 measured blocks per schedule. Each permutation of the five executables ran twice after warmup. Prepared durations include synchronization after input loading. Whole-program durations include startup, I/O and exit.
* The [analysis](two_fields.py) combines two simultaneous 95% bootstrap intervals by taking the outer limits. One resamples individual blocks and one resamples groups of six. Both intervals and both launch-order medians must favor the same side in both schedules. The correction covers cases and peers within each study and schedule. It does not cover selection across studies, versions or pilots.
* Both experiments used a Core i9-14900HX on AC in performance mode. Low-priority captures ran on logical CPU 10 while the observer ran on CPU 6. Other work, including verification, ran concurrently. Every capture flagged CPU pressure and an increasing throttle counter. One of ten captures in the first experiment flagged I/O pressure. In the second, seven flagged I/O pressure and one flagged memory pressure.
* The [first 475 sensor readings](history/groups/hosts.json) show per-capture medians of 11.7% to 23.1% CPU utilization across the machine, 93 to 95 °C package temperature, 39.7% to 42.6% RAM use and 0.6% to 9.8% activity on the busier SSD. The [second 493 readings](history/phase/hosts.json) give 15.1% to 38.8% CPU use, 94 to 95 °C, 40.1% to 45.3% RAM use and 0.4% to 16.8% SSD activity. The timed CPU had 100% median use throughout. On the second mixed 256-byte study, absolute Metal Lang medians differed between schedules (47,965 and 38,861 ns) even with nearly identical paired ratios.
* The observer requested one-second samples. It used 2.92% to 3.94% of one core in the first experiment and 3.21% to 4.28% in the second. The smallest observed clock steps per capture ranged from 26 to 46 ns. Process visibility was partial and short-lived processes can escape sampling. The discrete GPU had zero median utilization. Integrated GPU utilization, full energy counters and wall power were unavailable. The public summaries omit private process records. Independent replication and acceptance remain open.

## Evidence and replay

| Study | First patch | Second patch |
| --- | --- | --- |
| Moving windows | [48 cases](history/groups/windows.json) | [48 cases](history/phase/windows.json) |
| Batches | [16 cases](history/groups/records.json) | [16 cases](history/phase/records.json) |
| Uneven widths | [32 cases](history/groups/edges.json) | [32 cases](history/phase/edges.json) |
| Additional records | [32 cases](history/groups/groups.json) | [32 cases](history/phase/groups.json) |
| Fields | [32 controls](history/groups/fields.json) | [32 controls](history/phase/fields.json) |
| Timings with warmups | [Windows, batches and fields](history/groups/samples.xz), [uneven widths](history/groups/edges.xz), [additional records](history/groups/groups.xz) | [Windows, batches and fields](history/phase/samples.xz), [uneven widths](history/phase/edges.xz), [additional records](history/phase/groups.xz) |
| Checksums and sizes | [First receipts](history/groups/receipts.json) | [Second receipts](history/phase/receipts.json) |

The [offline replay](pair_replay.py) checks expected answers, schedules, intervals and verdicts for both builds with Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --groups
python3 -B -m unittest evaluation.micro.test_pairs
```

For a fresh Linux x86-64 capture, start at the revision introducing this report. Set `CPU` to a logical CPU and leave another for observation. Use disk-backed storage. The two patches apply separately to c52dbd7. The commands below select the second patch. Set `study=groups` for the first one. Compiler debug information can include absolute paths, so compare the resulting programs as well as the source changes.

```sh
set -eu
study=phase
mkdir -p build
d=$(mktemp -d "$PWD/build/adaptive.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive c52dbd7 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/"$study"/measured.patch
git archive HEAD evaluation/micro/pair_replay.py evaluation/micro/group_records.py | tar -xf - -C "$d/current"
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
python3 -B -m evaluation.micro.pair_replay --groups --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --groups --hosts "$out" > "$out/export/hosts.json"
```

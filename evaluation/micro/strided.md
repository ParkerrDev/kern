# Strided byte comparisons on x86-64

Metal Lang took **42.6% and 41.3% less time** than [prior Metal Lang](https://github.com/ParkerrDev/metal-lang/commit/17a804818aad012c787dbd61f881d962d4605202) on the equal 32-byte batch. In the [previous study](pairs.md) Clang won that batch. This time Metal Lang took 18.4% and 16.6% less time than the same Clang executable. The two numbers in each comparison come from separate launch schedules on one laptop.

**Mixed 256-byte records still favor Clang.** Metal Lang took 9.1% and 8.5% longer, even after improving on prior Metal Lang. The prepared Metal Lang program also grew by 324 bytes.

## What changed in the machine code

In the [C loop](window_comparisons.py), each iteration calls `memcmp`, writes one ordering byte and advances the input and output. In the timed Clang 23.1.5 image the call is at 0x154b. R14 holds the input position, RBX the output index, RBP the stride and R13 the last allowed position. They survive the call. Prior Metal Lang reloaded and stored both counters through the frame and checked both additions on every iteration. In its prepared image, the input update starts at file offset 0x242e.

The [Metal Lang compiler](../../src/task_repeat.s) now recognizes a complete checked loop like this one with `--opt` on x86-64.

```text
while pos<=last {
  out[count]=cmpbytes(a,pos,b,pos,width)+1;
  pos=pos+step;
  count=count+1;
}
```

Either update can come first. The bias can be any integer from 1 through 254. The two locals must be distinct, and the limit, width and stride must be unchanged frame reads. The compiler requires short frame displacements, a deferred output index, the shared-start comparison and both original overflow branches. It leaves other loops alone.

* Before any store, Metal Lang checks that both input ranges fit at the last position, the stride is positive, the last position plus stride fits signed arithmetic and the output has room even for a stride of one. A failed check starts the original loop from its original state. A sparse output may still fit. An empty loop still ignores invalid operands.
* The fast loop carries its counters in registers. At widths 17 through 65 it compares the prefix ending just before the last byte with overlapping SSE2 windows. A single mask test at file offset 0x252f checks for an equal prefix. If it matches, the last byte decides the order. An earlier difference sends that record and all subsequent records to the [ordered helper](../../native/task/runtime.s). Other widths use that helper throughout.
* Both paths store each output before reading the next record. This preserves the result when the output overwrites a future input. The [calling convention](../../native/task/abi.md#byte-comparison), [range and prefix proofs](../../proofs/ByteOrder.lean) and [differential tests](../../tests/optimized.py) cover these decisions at different levels. The Lean model assumes a correct loop match and correct instruction decoding.

Development runs tried moving the guard, carrying registers through a call and selecting the first different byte on every record. They informed the choice of prefix test. Two faulty prototypes failed the output check and were discarded. The counts below include only the frozen [measured patch](history/strided/measured.patch). The study cannot separate loop versioning from the prefix test, and the repeated inputs cannot provide independent confirmation.

## Results

Each cell counts cases **faster / open / slower** for Metal Lang. Open means the intervals or launch orders do not establish a consistent direction. Each case has equal weight.

| Input | Prior Slop | GCC C | Clang C | Rust |
| --- | ---: | ---: | ---: | ---: |
| Moving windows | 27 / 21 / 0 | 38 / 10 / 0 | 41 / 7 / 0 | 40 / 8 / 0 |
| Batches | 11 / 5 / 0 | 14 / 2 / 0 | 12 / 3 / 1 | 15 / 1 / 0 |
| Uneven widths | 32 / 0 / 0 | 31 / 1 / 0 | 31 / 1 / 0 | 32 / 0 / 0 |
| **Changed programs, 96 cases** | **70 / 26 / 0** | **83 / 13 / 0** | **84 / 11 / 1** | **87 / 9 / 0** |
| Fields, whole program | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Fields, prepared | 0 / 16 / 0 | 15 / 1 / 0 | 16 / 0 / 0 | 14 / 2 / 0 |
| All 128 cases | 70 / 58 / 0 | 114 / 14 / 0 | 116 / 11 / 1 | 117 / 11 / 0 |

Metal Lang beat all three external programs on **78 of the 96** cases that exercised the new code. Seventeen others have at least one open comparison. Equal 33-byte records remain open against both C builds. Equal 64-byte and mixed 128-byte batches remain open against Clang. At 1,024 windows of 8,192 bytes with stride 256 and a difference at byte 244, all three external comparisons are open.

The only regression against prior Metal Lang in the previous study was equal 47-byte records. The new program took 33.5% and 32.8% less time than that version on those records. Both field executables have identical bytes in the two Metal Lang builds. Their 32 comparisons with prior Metal Lang serve as a noise check. None established a difference.

### Selected paired timings

Each ratio is the geometric mean of Metal Lang time divided by control time, followed by the simultaneous interval. Below one favors Metal Lang. The two schedules had median Metal Lang times of 44,343 and 44,615 ns for the full equal 32-byte batch, and 55,883 and 55,890.5 ns for the mixed 256-byte batch. Each batch uses two 1 MiB buffers.

| Prepared input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- |
| 32-equal | Prior Slop | 0.574 [0.556, 0.592] | 0.587 [0.571, 0.606] |
| 32-equal | GCC | 0.738 [0.711, 0.762] | 0.760 [0.731, 0.788] |
| 32-equal | Clang | 0.816 [0.795, 0.838] | 0.834 [0.799, 0.904] |
| 32-equal | Rust | 0.409 [0.399, 0.421] | 0.418 [0.404, 0.433] |
| 32-mixed | Prior Slop | 0.841 [0.814, 0.869] | 0.838 [0.821, 0.856] |
| 32-mixed | Clang | 0.554 [0.539, 0.571] | 0.558 [0.547, 0.571] |
| 17-last | Prior Slop | 0.581 [0.556, 0.626] | 0.579 [0.564, 0.593] |
| 17-last | Clang | 0.721 [0.684, 0.792] | 0.697 [0.674, 0.718] |
| 33-equal | GCC | 0.870 [0.822, 1.020] | 0.828 [0.800, 0.861] |
| 33-equal | Clang | 0.902 [0.853, 1.056] | 0.871 [0.844, 0.905] |
| 47-equal | Prior Slop | 0.665 [0.644, 0.686] | 0.672 [0.650, 0.697] |
| 47-equal | Clang | 0.963 [0.928, 0.993] | 0.955 [0.922, 0.989] |
| 64-equal | Clang | 0.946 [0.911, 0.984] | 0.947 [0.908, 1.002] |
| 128-mixed | Clang | 0.978 [0.954, 1.004] | 0.985 [0.958, 1.022] |
| 256-mixed | Prior Slop | 0.915 [0.882, 0.947] | 0.919 [0.896, 0.941] |
| 256-mixed | GCC | 1.010 [0.978, 1.038] | 1.019 [0.995, 1.044] |
| 256-mixed | Clang | 1.091 [1.065, 1.125] | 1.085 [1.048, 1.117] |
| 256-mixed | Rust | 0.916 [0.895, 0.944] | 0.927 [0.909, 0.948] |
| 8192-256-244-1024 | Prior Slop | 0.911 [0.881, 0.942] | 0.912 [0.867, 0.965] |
| 8192-256-244-1024 | GCC | 0.955 [0.923, 0.988] | 0.959 [0.919, 1.011] |
| 8192-256-244-1024 | Clang | 0.947 [0.913, 0.984] | 0.951 [0.913, 1.006] |
| 8192-256-244-1024 | Rust | 0.919 [0.879, 0.958] | 0.954 [0.916, 1.009] |

## Size and scope

| Bytes | Prior Slop | Measured patch |
| --- | ---: | ---: |
| Prepared windows, batches and uneven records | 13,038 | 13,362 |
| Fields, whole program | 12,756 | 12,756 |
| Fields, prepared | 13,062 | 13,062 |
| Native compiler text | 207,287 | 208,750 |
| Cross-compiler text | 222,226 | 223,689 |
| Stripped native compiler | 215,448 | 215,768 |
| Stripped cross-compiler | 230,392 | 230,392 |

The prepared window files were 16,712 bytes for GCC, 16,736 for Clang and 526,920 for Rust. These three use dynamic libc. Metal Lang has no dynamic section. Sizes exclude shared libraries. GNU `size` and `objcopy --strip-all` measure the two study builds. The integrated compiler also reproduced all three timed Metal Lang programs byte for byte. Compile latency, peak memory and energy remain unmeasured here.

## Method and limitations

* The [window](argument_windows.py), [batch](argument_records.py), [uneven width](pair_edges.py) and [field](four_fields.py) inputs, expected replies and control binaries match [the earlier study](pairs.md). The historical data keys `Kern` and `Prior` identify the candidate and Metal Lang 17a8048. The control toolchains were GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0. The [continuity checks](test_pairs.py) compare the executable hashes and independently scan the uneven inputs for the first different byte. [Additional checks](field_checks.py) cover 128 mixed requests per field executable and mode.
* The [timer](measure.py) checked each reply in 307,200 measured processes and 6,400 warmups. Prepared timings start after input loading and include synchronization. Whole-program timings include startup, I/O and exit. Each of two schedules used five warmup blocks and 240 measured blocks per case, with every permutation of the five programs twice after warmup.
* The [analysis](two_fields.py) takes the outer limits of two 95% simultaneous bootstrap intervals, resampling single blocks and groups of six. Both intervals and both launch-order medians must agree in both schedules. The correction covers all cases and peers within a study and schedule. It does not cover selection across studies or pilots.
* Eight low-priority captures ran on logical CPU 10 of one Core i9-14900HX on AC in performance mode. The observer used CPU 6. Other work, including correctness checks, ran concurrently. Every capture reported CPU pressure and an increasing throttle counter. Six flagged I/O pressure. The [297 sensor readings](history/strided/hosts.json) give per-capture medians ranging from 7.3% to 9.8% CPU use across the machine, 93 to 95 °C CPU package temperature, 37.9% to 40.8% RAM use and 1.7% to 9.6% activity on the busier SSD. The timed CPU had 100% median use throughout.
* The observer requested one-second samples and used 2.47% to 2.85% of one core per capture. Its smallest observed clock steps were 27 to 32 ns. Process visibility was partial and short-lived processes can escape sampling. Discrete GPU utilization had a median of zero. Integrated GPU utilization was unavailable. Wall power and complete energy counters were unavailable. The public summaries omit private process records. Independent replication and acceptance remain open.

## Evidence and replay

The [window](history/strided/windows.json), [batch](history/strided/records.json), [field](history/strided/fields.json) and [uneven](history/strided/edges.json) reports include all comparisons. The [first three studies](history/strided/samples.xz) and [uneven records](history/strided/edges.xz) retain individual trials including warmups. The [receipts](history/strided/receipts.json) bind the timing files and program sizes. To recompute the answers, schedules, intervals and verdicts with Python and NumPy, run the [offline replay](pair_replay.py).

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay --strided
python3 -B -m unittest evaluation.micro.test_pairs
```

For a fresh Linux x86-64 run, start at the revision introducing this report. Set `CPU` to a logical CPU and leave another for observation. Use a disk-backed build directory. The patch applies to 17a8048 before later WebAssembly changes.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/strided.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/current"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior current
do
    git archive 17a8048 | tar -xf - -C "$d/$tree"
done
patch --batch --fuzz=0 -p0 -d "$d/current" < evaluation/micro/history/strided/measured.patch
git archive HEAD evaluation/micro/pair_replay.py | tar -xf - -C "$d/current"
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
python3 -B -m evaluation.micro.pair_replay --export "$out" "$out/export"
python3 -B -m evaluation.micro.pair_replay --hosts "$out" > "$out/export/hosts.json"
```

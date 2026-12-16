# Delay CPU detection for repeated byte comparisons

On one x86-64 laptop Metal Lang took 9.3% and 11.5% less time than [prior Metal Lang](https://github.com/ParkerrDev/metal-lang/commit/eef00cd918614d02f8662c52cc9bb34d204c512a) to return 512 orderings of 8,192-byte windows with the first difference at byte 207. GCC still took less time on that input. The same first difference with 4 or 16 windows at half the stride finished faster in Metal Lang than in all three external programs.

The ordered layout improved 10 of 32 prepared window cases against prior Metal Lang. The remaining 22 and all 32 four-field comparisons with prior Metal Lang were inconclusive. Its executables grew by 32 to 36 bytes. These local observations leave acceptance and independent replication open.

## Why another comparison before detection helps

The [previous study](retained.md) found repeated losses at byte 207. The [window sources](window_comparisons.py) ask C for the sign of `memcmp` and Rust for slice ordering. The prepared GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0 binaries call `memcmp` at 0x13e8, 0x154b and 0x19f4f. The selected glibc 2.44 AVX2 implementation keeps four vector masks to locate the first difference. The library resolves the CPU implementation outside the steady comparison loop.

Prior Metal Lang enters the checked comparison at file offset 0x1c4c from 0x23b1. A call with 128 equal bytes could advance the feature counter even when the next group differed. On long inputs the next pending call could execute `cpuid` and `xgetbv`. Subsequent long comparisons can reuse the partial AVX decision, test a 256-byte group with `vptest` at 0x236b and revisit unequal groups in SSE2. Byte 207 repeatedly falls in such a group. The tests below measure entire requests and do not isolate the cost of each instruction.

The [ordered comparison](../../native/task/runtime.s) still checks the first 128 bytes in order. When the decision byte is zero or absent and the length is 384 through 131,071, it tries three 64-byte SSE2 groups before spending a deferred call. Each group can return immediately. The length test at 0x209b compares against 320 after a 64-byte shift. At 0x20c7 the code saves a further shift of 192 for use after equality. Windows in this test start 13 bytes into aligned buffers. The three groups at file offsets 0x20d0, 0x2113 and 0x2156 start at bytes 115, 179 and 243. A difference at 207 returns from the second group before advancing the counter on every iteration. Moving a difference from 242 to 243 forces Metal Lang to check a third group. The timed requests include the cost of the surrounding loop.

Shorter inputs with an empty decision finish in SSE2. At 128 KiB and above the earlier 21 triples still run. Pending, partial and completed decisions keep their earlier dispatch points. The [runtime notes](../../native/task/abi.md) describe the alignment rules. The [proofs](../../proofs/ByteOrder.lean) cover the offsets and the ordering after a matching prefix. The [guard tests](../../tests/slices.c) check both sides of the boundary, conflicting later answers, all 16 right alignments and different feature bytes.

## Which layout to keep

The [compact variant](history/triple/compact.patch) starts a triple after only 64 ordered bytes for lengths of at least 320 without the cached AVX2 shortcut. It saves space and won more cases against prior Metal Lang. It also regressed at bytes 127 and 893. The ordered layout keeps the earlier check through 127 and limits the extra work to an unknown decision. Avoiding those two observed regressions drove the choice of layout. Separate runs against fixed controls cannot establish a direct difference between the layouts.

Each entry counts **faster / open / slower** comparisons with the indicated control. Open includes wide intervals and disagreement between schedules or launch orders.

| Workload | Control | Ordered, selected | Compact |
| --- | --- | ---: | ---: |
| Windows, prepared | Prior Slop | 10 / 22 / 0 | 12 / 18 / 2 |
| Windows, prepared | GCC C | 6 / 22 / 4 | 8 / 22 / 2 |
| Windows, prepared | Clang C | 7 / 22 / 3 | 9 / 19 / 4 |
| Windows, prepared | Rust | 7 / 24 / 1 | 9 / 20 / 3 |
| Fields, whole program | Prior Slop | 0 / 16 / 0 | 0 / 16 / 0 |
| Fields, whole program | GCC C, Clang C and Rust | 48 / 0 / 0 | 48 / 0 / 0 |
| Fields, prepared | Prior Slop | 0 / 16 / 0 | 0 / 16 / 0 |
| Fields, prepared | GCC C and Clang C | 32 / 0 / 0 | 32 / 0 / 0 |
| Fields, prepared | Rust | 11 / 5 / 0 | 12 / 4 / 0 |

A ratio below one favors the tested Metal Lang layout. Window parameters give width, stride, first differing byte and number of comparisons. Offsets start at zero. Brackets give the simultaneous interval within each schedule.

| Layout | Windows | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- | --- |
| Ordered | 8192, 512, 207, 512 | Prior Slop | 0.907 [0.855, 0.976] | 0.885 [0.838, 0.933] |
| Ordered | 8192, 512, 207, 512 | GCC | 1.077 [1.004, 1.158] | 1.061 [1.012, 1.117] |
| Ordered | 65536, 512, 207, 512 | Prior Slop | 0.898 [0.837, 0.948] | 0.900 [0.857, 0.948] |
| Ordered | 131071, 512, 207, 512 | Prior Slop | 0.894 [0.855, 0.942] | 0.872 [0.818, 0.920] |
| Ordered | 8192, 256, 207, 16 | GCC | 0.821 [0.776, 0.867] | 0.791 [0.719, 0.848] |
| Ordered | 8192, 256, 244, 1024 | GCC | 1.094 [1.014, 1.160] | 1.077 [1.021, 1.131] |
| Compact | 8192, 256, 127, 1024 | Prior Slop | 1.056 [1.015, 1.097] | 1.069 [1.025, 1.113] |
| Ordered | 8192, 256, 127, 1024 | Prior Slop | 0.993 [0.943, 1.036] | 1.007 [0.936, 1.083] |
| Compact | 8192, 1024, 893, 512 | Prior Slop | 1.053 [1.010, 1.097] | 1.079 [1.002, 1.173] |
| Ordered | 8192, 1024, 893, 512 | Prior Slop | 0.999 [0.963, 1.032] | 0.971 [0.907, 1.031] |

At width 8,192, stride 256 and 1,024 windows the ordered layout lost to Clang at 242, to both C programs at 243 and to all three at 244. It also lost to GCC at width 131,072, stride 256, position 128 and 1,024 windows. Longer equal prefixes, other alignments and different CPUs need further measurement.

| Executable bytes | Prior Slop | Ordered | Compact |
| --- | ---: | ---: | ---: |
| Windows, prepared | 13,022 | 13,054 | 13,014 |
| Fields, prepared | 13,062 | 13,098 | 13,058 |
| Fields, whole program | 12,760 | 12,792 | 12,752 |

## What the timings cover

The [window study](triple_windows.py) keeps all 16 earlier inputs and adds 16, including equal windows, later differences, short loops and differences near the compact boundary. It checks every signed ordering encoded as 0, 1 or 2. A later difference in the opposite direction tests address order. The [four-field study](four_fields.py) combines three comparisons and one search. An [extra check](field_checks.py) runs 128 mixed inputs per program and mode. The historical `Kern` key identifies the Metal Lang candidate. Both layouts use the same prior Metal Lang, GCC, Clang and Rust images for each workload and mode.

Whole-program time spans launch through exit. Prepared time starts after loading the request and includes synchronization and computation. Each of two schedules uses five warmups and 240 measured blocks per input. All 120 launch orders occur twice after warmup. The [analysis](two_fields.py) compares paired geometric mean time ratios. It takes the outer bounds from resampling single blocks and groups of six, with simultaneous 95% coverage targeted across cases, modes and peers within each study and schedule. Both schedules and both order medians must agree. The intervals do not account for selecting layouts, pilot trials, multiple studies or differences between machines.

All eight captures used logical CPU 10 on one Core i9-14900HX on AC in performance mode. The observer ran off the timed CPU. Every capture flagged CPU pressure and increases in a CPU throttle counter. Five flagged I/O pressure. One ordered fields capture reported GPU throttling. Other work, including guard checks, ran on the machine. The reports cannot attribute individual delays or establish energy use. Process inventories remain local.

| Layout | Results | Data |
| --- | --- | --- |
| Ordered | [Windows](history/triple/ordered/windows.json), [fields](history/triple/ordered/fields.json) | [Samples](history/triple/ordered/samples.xz), [hashes and sizes](history/triple/ordered/receipts.json) |
| Compact | [Windows](history/triple/compact/windows.json), [fields](history/triple/compact/fields.json) | [Samples](history/triple/compact/samples.xz), [hashes and sizes](history/triple/compact/receipts.json) |

## Reproduce the comparison

Each archive has 156,800 program trials including warmups. The [replay](triple_replay.py) checks the four sets of program records in each archive against fresh expected replies and recomputes all intervals and verdicts with Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.triple_replay
```

For fresh measurements start at this revision on Linux x86-64 with the offline build tools, NumPy, an available logical CPU in `CPU` and a separate CPU for observation. The measured compilers used the same inputs as `eef00cd` apart from the runtime. After incorporating the WebAssembly and worker changes through `28a399b`, the combined compiler reproduced the selected layout's three measured executables byte for byte. The recorded compiler hashes still identify the original timing runs. Use a disk-backed build directory.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/triple.XXXXXXXX")
mkdir "$d/prior" "$d/ordered" "$d/compact" "$d/tmp"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior ordered compact
do
    git archive eef00cd | tar -xf - -C "$d/$tree"
done
for tree in ordered compact
do
    git archive HEAD native/task/runtime.s evaluation/micro | tar -xf - -C "$d/$tree"
done
patch -p1 -d "$d/compact" < evaluation/micro/history/triple/compact.patch
for tree in prior ordered compact
do
    make -j1 -C "$d/$tree" slop-cross
done
for tree in compact ordered
do
    (
        cd "$d/$tree"
        out="$PWD/build/run"
        prior="$d/prior/slop-cross"
        python3 -B -m evaluation.micro.triple_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
        python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
        python3 -B -m evaluation.micro.field_checks "$out/fields"
        python3 -B -m evaluation.micro.triple_replay --export "$out" "$out/export"
    )
done
```

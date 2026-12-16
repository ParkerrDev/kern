# Comparing short byte slices on x86-64

In [the previous study](arguments.md), Metal Lang lost the mixed 32-byte batch to both C builds and Rust. The new Metal Lang executable took **65.2% and 64.9% less time** than [prior Metal Lang](https://github.com/ParkerrDev/metal-lang/commit/7790686d2a5d858bc051ba5b19024f2956132db1) on that batch. It also beat all three external programs there. Equal 32-byte records tell a different story. Clang still finished first, and the comparison with prior Metal Lang was inconclusive.

The selected version improved 31 of 128 comparisons with prior Metal Lang on this laptop. One regressed. Equal 47-byte records took **4.1% and 4.0% longer**. The other 96 comparisons remain open. The three Metal Lang programs grew by 144 to 156 bytes.

## What changed

The [moving-window programs](window_comparisons.py) compare two slices at the same offset and return an ordering byte for each position. The C sources use `memcmp`. Rust compares slices. In the prepared executables GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0 call `memcmp` at 0x13e8, 0x154b and 0x19f4f respectively. On this host the resolved glibc 2.44 entry (`__memcmp_avx2_movbe`, file offset 0x176160) compares 32 bytes with `vpcmpeqb`, extracts the equality bits with `vpmovmskb`, increments the mask and branches on a mismatch.

Prior Metal Lang checked one 16-byte vector before choosing the next window. When the first mismatch moves around, the branches depend on its position. The new [runtime](../../native/task/runtime.s) can resolve both ends together using baseline x86-64 instructions.

* For 8 to 16 bytes, load the first words and use two `cmove` instructions to select the last words if the first pair matched. Reverse the bytes before comparing the selected words as unsigned integers.
* For 17 to 32 bytes, concatenate the SSE2 equality masks of the first and last 16 bytes. For 33 to 64 bytes, do the same with two 32-byte windows. The selected version first checks whether byte zero already decides the result.
* Incrementing the combined mask carries through the matching prefix. Force the high bit to one before finding the first set bit. This gives `bsf` a nonzero input even for equal slices. Equality and a last-byte mismatch both select the final byte, whose comparison gives the correct sign.
* For a window of width `w` in a slice of length `n`, bit `i` refers to byte `i` in the first half and byte `n + i - 2*w` in the second. Repeated bytes in the second half can only matter after the entire first half matched. Both windows stay inside the slice.

The [compiler](../../src/task_opt.s) checks a shared start against the smaller capacity when the complete argument list has no effects and both starts read the same frame slot. Distinct starts keep separate checks. For `cmpbytes(...) + k` with a signed literal from 1 through 254, the only possible successful results lie in 0 through 255. The [expression compiler](../../src/task_expr.s) uses a 32-bit addition and the [store](../../src/task_native.s) retains the destination check. A [simple frame index](../../src/task_index.s) can be read after evaluating the value because that expression cannot change the caller's slot. Computed indices keep their evaluation order.

In the selected prepared program, the call at file offset 0x2403 still checks the returned status. The instructions starting at 0x2410 add the bias, load the index and check the output capacity.

```asm
add eax,1
mov rcx,[rbp-0x58]
cmp rcx,0x400000
```

[Guarded-page tests](../../tests/slices.c) exercise lengths 8 through 64 and all 16 alignments. [Compiler tests](../../tests/optimized.py) include different capacities, signed frame displacements, byte range failures, invalid indices and operand effects. The [byte-order](../../proofs/ByteOrder.lean) and [frame](../../proofs/Optimized.lean) proofs cover the mask, address, bound and reload rules under their stated assumptions. Instruction selection and the implementation of the compiler still depend on tests.

## Why keep the first-byte check

Development trials varied mask selection, word selection, argument checks and store instructions. **Full** evaluates both windows directly. Its first follow-up on uneven widths showed six regressions against prior Metal Lang when the first byte differed, at lengths 17, 23, 31, 33, 47 and 63. **Early**, the version in the compiler, adds the first-byte check for 17 through 64 bytes and defers frame index loads. It beat prior Metal Lang on all six of those cases and regressed on equal 47-byte records. These are separate runs against the same controls. They do not isolate the effect of either change or give a paired comparison between Full and Early. The pilots and the Full results informed the choice, so these inputs cannot serve as independent confirmation.

Counts show **faster / open / slower** for Metal Lang against each control. Open includes disagreement between schedules or launch orders. Counts give each request the same weight and do not estimate time saved across applications.

| Version | Inputs | Prior Slop | GCC C | Clang C | Rust |
| --- | --- | ---: | ---: | ---: | ---: |
| Full | Windows | 0 / 48 / 0 | 20 / 28 / 0 | 12 / 36 / 0 | 19 / 28 / 1 |
| Full | Fields, whole program | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Full | Fields, prepared | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 14 / 2 / 0 |
| Full | Batches | 5 / 11 / 0 | 9 / 2 / 5 | 9 / 1 / 6 | 14 / 2 / 0 |
| Full | Uneven | 14 / 12 / 6 | 8 / 0 / 24 | 8 / 0 / 24 | 32 / 0 / 0 |
| Full | **Total** | 19 / 103 / 6 | 69 / 30 / 29 | 61 / 37 / 30 | 95 / 32 / 1 |
| Early | Windows | 1 / 47 / 0 | 18 / 29 / 1 | 14 / 32 / 2 | 18 / 29 / 1 |
| Early | Fields, whole program | 0 / 16 / 0 | 16 / 0 / 0 | 16 / 0 / 0 | 16 / 0 / 0 |
| Early | Fields, prepared | 0 / 16 / 0 | 14 / 2 / 0 | 16 / 0 / 0 | 14 / 2 / 0 |
| Early | Batches | 7 / 9 / 0 | 8 / 2 / 6 | 8 / 2 / 6 | 13 / 3 / 0 |
| Early | Uneven | 23 / 8 / 1 | 14 / 0 / 18 | 14 / 0 / 18 | 32 / 0 / 0 |
| Early | **Total** | 31 / 96 / 1 | 70 / 33 / 25 | 68 / 34 / 26 | 93 / 34 / 1 |

In Early, all four mixed batches at 8, 16, 32 and 64 bytes beat the three external programs. Both C builds still beat Metal Lang on those four equal batches and on the mixed 128-byte and 256-byte batches. The uneven lengths show the same split. Both C builds won all eight equal and all eight last-byte cases plus the two shortest first-byte cases.

For 1,024 windows of 8,192 bytes with stride 256, Clang won at first differences 242 and 244, GCC at 243 and Rust at 244. Metal Lang beat all three controls at each of those positions when the count increased to 3,968. The shorter cases remain losses.

### Selected timing ratios

Each cell gives the geometric mean of Metal Lang time divided by control time, then the simultaneous interval in brackets. Below one favors Metal Lang. All rows use Early unless marked Full. Long window labels list length, stride, first differing byte and count.

| Prepared input | Control | Schedule 1 | Schedule 2 |
| --- | --- | --- | --- |
| 8-mixed | Prior Slop | 0.475 [0.467, 0.486] | 0.474 [0.466, 0.482] |
| 16-mixed | Prior Slop | 0.457 [0.448, 0.468] | 0.452 [0.445, 0.459] |
| 32-mixed | Prior Slop | 0.348 [0.341, 0.356] | 0.351 [0.345, 0.358] |
| 32-mixed | GCC | 0.621 [0.609, 0.635] | 0.622 [0.610, 0.634] |
| 32-mixed | Clang | 0.660 [0.645, 0.676] | 0.671 [0.659, 0.685] |
| 32-mixed | Rust | 0.492 [0.479, 0.503] | 0.496 [0.485, 0.507] |
| 64-mixed | Prior Slop | 0.370 [0.355, 0.409] | 0.366 [0.354, 0.381] |
| 16-equal | Prior Slop | 0.919 [0.900, 0.940] | 0.912 [0.895, 0.929] |
| 32-equal | Prior Slop | 1.007 [0.977, 1.040] | 1.008 [0.982, 1.032] |
| 32-equal | GCC | 1.333 [1.284, 1.412] | 1.316 [1.280, 1.352] |
| 32-equal | Clang | 1.432 [1.380, 1.519] | 1.426 [1.387, 1.462] |
| 32-equal | Rust | 0.728 [0.705, 0.761] | 0.717 [0.701, 0.734] |
| 33-first | Prior Slop | 0.861 [0.820, 0.899] | 0.849 [0.825, 0.875] |
| 47-first | Prior Slop | 0.861 [0.833, 0.891] | 0.848 [0.820, 0.877] |
| 47-mixed | Prior Slop | 0.382 [0.375, 0.392] | 0.379 [0.370, 0.390] |
| 47-equal | Prior Slop | 1.041 [1.011, 1.076] | 1.040 [1.019, 1.061] |
| 63-equal | Prior Slop | 1.044 [1.006, 1.088] | 1.023 [0.977, 1.059] |
| 8192-256-242-1024 | Clang | 1.078 [1.027, 1.129] | 1.085 [1.043, 1.127] |
| 8192-256-243-1024 | GCC | 1.064 [1.018, 1.123] | 1.059 [1.028, 1.093] |
| 8192-256-244-1024 | Clang | 1.071 [1.022, 1.136] | 1.071 [1.035, 1.108] |
| 8192-256-244-1024 | Rust | 1.047 [1.003, 1.111] | 1.048 [1.012, 1.086] |
| Full, 32-mixed | Prior Slop | 0.321 [0.313, 0.328] | 0.318 [0.311, 0.326] |
| Full, 33-first | Prior Slop | 1.284 [1.242, 1.340] | 1.247 [1.193, 1.299] |
| Full, 47-first | Prior Slop | 1.253 [1.214, 1.291] | 1.246 [1.202, 1.287] |
| Full, 47-equal | Prior Slop | 1.010 [0.975, 1.053] | 1.001 [0.976, 1.029] |

## Program and compiler sizes

| Bytes | Prior Slop | Full | Early |
| --- | ---: | ---: | ---: |
| Prepared windows, batches and uneven records | 12,894 | 13,026 | 13,038 |
| Fields, whole program | 12,600 | 12,740 | 12,756 |
| Fields, prepared | 12,906 | 13,046 | 13,062 |
| Native compiler text | 202,473 | 202,944 | 203,109 |
| Cross-compiler text | 216,431 | 216,894 | 217,059 |
| Stripped native compiler | 210,224 | 210,232 | 210,232 |
| Stripped cross-compiler | 223,616 | 223,616 | 223,616 |

The prepared window executables used 16,712 bytes for GCC, 16,736 for Clang and 526,920 for Rust. Both C builds and Rust load libc dynamically. The Metal Lang executable has no dynamic section. File sizes exclude shared libraries and reflect the [study build flags](images.py). They do not measure the resident working set.

Compiler measurements use GNU `size` and `objcopy --strip-all` on the three study builds. After integrating the worker, WebAssembly and [AVX2 scan changes](https://github.com/ParkerrDev/metal-lang/commit/924a8fa7081f69aa6be4068435daa023404a06c9), the compiler reproduced all three Early program files byte for byte. This study leaves compile time and peak compiler memory unmeasured.

## Inputs and limits

* The [window study](argument_windows.py) has 32 existing cases and 16 additional starting alignments. The [field study](four_fields.py) runs three comparisons and a search, in both whole-program and prepared modes. The [additional field checks](field_checks.py) test 128 mixed requests per executable and mode.
* The [batch study](argument_records.py) adds four longer window requests and six record widths. For each width the two 1 MiB buffers are either equal or have one byte changed in roughly three quarters of the records. The stride is the greater of 16 and the width.
* The [uneven records](pair_edges.py) use 9, 15, 17, 23, 31, 33, 47 and 63 bytes. Each width uses a seeded start in the first 16 bytes and a stride rounded up to a multiple of 16. The four cases are equal, first byte changed, last byte changed and a mixture. The mixture changes one to four distinct bytes in about three quarters of records. An [independent byte loop](test_pairs.py) checks each reply and verifies that every position occurs as the first mismatch.
* The window, batch and uneven studies reuse identical executables. Prior Metal Lang and all external binaries for the repeated inputs match the [previous study](arguments.md). Historical data keys `Kern` and `Prior` denote the candidate and the control built by Metal Lang 7790686 respectively.

The [timer](measure.py) launches a fresh process for every trial and checks every reply. Whole-program timings include launch, I/O and exit. Prepared timings start after the request is loaded and include synchronization and computation. The two versions together have 614,400 timed process trials and 12,800 warmups.

The [analysis](two_fields.py) uses two schedules per study, each with five warmup blocks and 240 measured blocks per input. Each of the 120 launch orders occurs twice after warmup. Reported limits enclose both 95% simultaneous bootstrap intervals, one resampling individual blocks and the other resampling groups of six. Both intervals and both launch-order medians must favor the same side in both schedules. The correction covers cases, modes and controls within one study and schedule. It does not cover selection among pilots, versions or studies.

All 16 captures ran at low priority on logical CPU 10 of one Core i9-14900HX on AC in performance mode, with observation off the timed CPU. All flagged CPU pressure and a rising throttle counter. Five flagged I/O pressure. Other workloads, including correctness checks, ran concurrently. Process samples cannot attribute every delay, and these runs establish no energy advantage. Independent replication and acceptance remain open.

## Evidence and replay

| Version | Exact source changes | Results | Per-process samples including warmups | Sizes and hashes |
| --- | --- | --- | --- | --- |
| Full | [Patch](history/pairs/full/measured.patch) | [windows](history/pairs/full/windows.json) · [records](history/pairs/full/records.json) · [fields](history/pairs/full/fields.json) · [edges](history/pairs/full/edges.json) | [Original studies](history/pairs/full/samples.xz) · [Uneven](history/pairs/full/edges.xz) | [Receipts](history/pairs/full/receipts.json) |
| Early | [Patch](history/pairs/early/measured.patch) | [windows](history/pairs/early/windows.json) · [records](history/pairs/early/records.json) · [fields](history/pairs/early/fields.json) · [edges](history/pairs/early/edges.json) | [Original studies](history/pairs/early/samples.xz) · [Uneven](history/pairs/early/edges.xz) | [Receipts](history/pairs/early/receipts.json) |

The [replay](pair_replay.py) checks the fixtures, recorded answer hashes and launch orders and recomputes intervals and verdicts. It needs Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.pair_replay
```

For fresh timings on Linux x86-64, use the revision introducing this report and a disk-backed build directory. Set `CPU` to an available logical CPU and leave another available for observation. Each source patch applies to 7790686 before subsequent compiler changes. The Full patch is for reproducing that experiment only.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/pairs.XXXXXXXX")
mkdir "$d/tmp" "$d/prior" "$d/full" "$d/early"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
for tree in prior full early
do
    git archive 7790686 | tar -xf - -C "$d/$tree"
    if test "$tree" != prior
    then
        patch --batch --fuzz=0 -p0 -d "$d/$tree" < "evaluation/micro/history/pairs/$tree/measured.patch"
        git archive HEAD evaluation/micro | tar -xf - -C "$d/$tree"
    fi
    make -j1 -C "$d/$tree" slop slop-cross
done
for tree in full early
do
    (
        cd "$d/$tree"
        out="$PWD/build/run"
        prior="$d/prior/slop-cross"
        python3 -B -m evaluation.micro.argument_windows "$out/windows-run" --prior "$prior" --collect "$CPU"
        python3 -B -m evaluation.micro.argument_records "$out" --collect "$CPU"
        python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
        python3 -B -m evaluation.micro.field_checks "$out/fields"
        python3 -B -m evaluation.micro.pair_edges "$out" --collect "$CPU"
        python3 -B -m evaluation.micro.pair_replay --export "$out" "$out/export"
    )
done
```

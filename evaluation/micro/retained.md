# Reuse SSE2 masks for byte comparison and search

On one x86-64 laptop the selected layout reduced time by 11.7% for an isolated 4,096-byte comparison with the first difference at byte 128 and a fresh feature decision. It still took 15.5% longer than bounds-checked libc. All 48 program comparisons with prior Metal Lang remained open. The measured Metal Lang executables grew by 88 to 92 bytes.

## What the other programs do

The [moving window programs](window_comparisons.py) return the ordering of every pair of slices. GCC 16.2.1, Clang 23.1.5 and Rust 1.99.0 used the same libc comparison. The call sites in the prepared executables were 0x13e8, 0x154b and 0x19f4f respectively. The C sources use `memcmp`. Rust uses slice ordering on windows sampled at the requested stride. The [four-field sources](four_fields.py) also exercise byte search.

The host's glibc 2.44 selected AVX2. In the comparison at 0x176160, four 32-byte equality vectors feed three `vpand` instructions at 0x17621b through 0x176223. Search uses `vpor` at 0x175fd4 through 0x175fdc. The instructions have separate destinations, leaving masks available to locate the first decisive byte. The installed library and tool hashes are in the [program records](history/retained/fields.json). Offsets are specific to these binaries.

Metal Lang has to work before AVX2 support is known. Its SSE2 instructions overwrite an operand. Earlier versions combined four 16-byte masks and then read a decisive group again. The [runtime](../../native/task/runtime.s) now keeps A, A & B, C and A & B & C & D for comparison. When B matters, all bits of A are one. When D matters, A through C are all ones. Search uses OR and earlier masks of zero. Both paths resolve the first decisive vector from registers. Comparison reads just the two differing bytes again for their order.

For lengths of at least 256, a second equal 64-byte prefix also lets the ordinary narrow loop advance a group. The 4 KiB probe window for long inputs still starts earlier. Comparison keeps the initial feature byte across the prefix. Shared counter changes still use conditional atomic updates. The [ABI](../../native/task/abi.md) describes the transitions.

[Comparison](../../proofs/Slices.lean) and [search](../../proofs/ByteScan.lean) proofs cover the mask identities and the shifted comparison window in the model. [Guarded tests](../../tests/slices.c) vary alignment and check later competing answers. Instruction execution, dispatch and compiler correctness remain outside these theorems.

## Two layouts

Prior Metal Lang is `a17590c`. The candidates use `56dce30` plus this runtime change. The historical image key `Kern` denotes Metal Lang. The first layout places the mismatch handler immediately before the fourth-vector case and falls through to it. The [shifted layout](history/retained/shifted.patch) moves the handler after the error return and jumps back for that case. Both layouts were measured against the same peers in separate runs. Counts do not establish a direct difference between layouts.

The [smaller search](history/retained/shared.patch) shares mask extraction with a prefix path. Its helper results appear below. Helper lengths come from the exact byte strings matched inside both field executables. File sizes include alignment, so their changes can differ from the sum of the two helper changes.

| Bytes | Prior | First | Shifted, selected | Smaller search |
| --- | ---: | ---: | ---: | ---: |
| Field comparison helper | 1,856 | 1,888 | 1,886 | 1,888 |
| Field search helper | 991 | 1,051 | 1,051 | 1,003 |
| Fields, whole program | 12,668 | 12,760 | 12,760 | 12,712 |
| Fields, prepared | 12,974 | 13,066 | 13,062 | 13,018 |
| Windows, prepared | 12,930 | 13,022 | 13,022 | Unmeasured |
| Loop control, whole program | 12,504 | 12,596 | 12,592 | Unmeasured |
| Loop control, prepared | 12,810 | 12,902 | 12,898 | Unmeasured |

## Program timings

The [field study](four_fields.md) returns three comparison signs and a search position in one word. Each candidate passed [128 additional inputs](field_checks.py) per implementation and mode, including independent signs and uneven splits. The new window study starts at byte 13 and advances 256 to 1,024 bytes at a time, with widths from 255 to 262,144 bytes. Overlap is intentional. It checks 32 to 1,024 separate results against Python byte ordering. Inputs include equal windows and opposing differences in consecutive bytes. The tests also check empty and invalid ranges.

Whole-program time covers launch, I/O and exit. Prepared time starts after input loading and includes synchronization. Both use the same packets and checked outputs across the five implementations. Each of two schedules has five warmups and 240 measured blocks per input, with each order occurring twice after warmup. The [analysis](two_fields.py) takes the outer bounds of simultaneous 95% bootstrap intervals over inputs, modes and peers within each study and schedule, using single blocks and groups of six. Both schedules and both order medians must agree. Open includes imprecise comparisons.

Each cell counts **faster / open / slower** for Metal Lang against the named peer. Each study has 16 inputs per mode.

| Task | Peer | First | Shifted, selected |
| --- | --- | ---: | ---: |
| Fields, whole program | Prior Slop | 0 / 16 / 0 | 0 / 16 / 0 |
| Fields, whole program | GCC C, Clang C and Rust | 48 / 0 / 0 | 48 / 0 / 0 |
| Fields, prepared | Prior Slop | 0 / 16 / 0 | 0 / 16 / 0 |
| Fields, prepared | GCC C and Clang C | 32 / 0 / 0 | 32 / 0 / 0 |
| Fields, prepared | Rust | 12 / 4 / 0 | 14 / 2 / 0 |
| Windows, prepared | Prior Slop | 0 / 16 / 0 | 0 / 16 / 0 |
| Windows, prepared | GCC C | 5 / 7 / 4 | 3 / 8 / 5 |
| Windows, prepared | Clang C | 5 / 5 / 6 | 5 / 7 / 4 |
| Windows, prepared | Rust | 5 / 7 / 4 | 3 / 10 / 3 |

The shifted layout's prepared four-field ratios at width 4,096 and position 128 were 0.992 [0.934, 1.054] and 1.016 [0.958, 1.097] against prior Metal Lang. Both layouts lost to all three external peers for 8,192, 65,536 and 131,071-byte windows at stride 512 and position 207. Against GCC on the 8,192-byte case the shifted ratios were 1.176 [1.126, 1.239] and 1.213 [1.135, 1.294]. A comparison loop can trigger feature detection after repeated equal prefixes.

[First fields](history/retained/fields.json) · [First windows](history/retained/windows.json) · [Shifted fields](history/retained/shifted/fields.json) · [Shifted windows](history/retained/shifted/windows.json)

## Isolated helpers

The [probe builder](mask_batches.py) matches emitted code and page offsets from both program modes. The [timer](prefix_batches.c) checks every call. Each run covers 106 length and position pairs for comparison (`c`), search (`s`) and two comparisons, a search and one more comparison (`ccsc`). A position equal to the length means equality or a miss. The libc adapters check ranges too.

* Fresh resets the feature byte before each sequence on warm data, including the reset in all timings. It repeats 4 to 64 times, capped at 12 for mixed or large inputs.
* Once measures a single sequence.
* Repeat uses the general helpers emitted for a [loop](repeated_search.py) and shares state over four sequences. The comparison and mixed sequences stress the same helpers separately from the loop program.
* Shared runs the smaller search variant under the fresh protocol. Both studies use the same alternative executable.

Each input has six warmups and 60 measured blocks per placement, balancing the six possible orders. The two offsets each run with original and swapped slot order and a duplicate control. [Paired intervals](copy_intervals.py) use 112,000 block resamples and Bonferroni tails for 106 inputs and two peers within each sequence type. Ratios are geometric means over the four placements. Bounds span their simultaneous 95% intervals. All placements must agree and both duplicate controls must remain open. No correction spans layouts, families or studies.

| Protocol | Prior Slop | libc | Directional controls |
| --- | ---: | ---: | ---: |
| [First, fresh](history/retained/fresh.csv) | 73 / 243 / 2 | 43 / 84 / 191 | 1 |
| [Shifted, fresh](history/retained/shifted/fresh.csv) | 64 / 254 / 0 | 41 / 104 / 173 | 0 |
| [First, once](history/retained/once.csv) | 0 / 318 / 0 | 8 / 210 / 100 | 19 |
| [Shifted, once](history/retained/shifted/once.csv) | 0 / 318 / 0 | 6 / 215 / 97 | 24 |
| [First, repeat](history/retained/repeat.csv) | 1 / 317 / 0 | 22 / 92 / 204 | 0 |
| [Shifted, repeat](history/retained/shifted/repeat.csv) | 1 / 317 / 0 | 24 / 88 / 206 | 0 |
| [First, shared](history/retained/shared.csv) | 68 / 250 / 0 | 42 / 80 / 196 | 1 |
| [Shifted, shared](history/retained/shifted/shared.csv) | 64 / 251 / 3 | 46 / 74 / 198 | 0 |

At 4,096 bytes and position 128, the selected comparison took 0.883 times prior Metal Lang time [0.772, 0.934]. The mixed sequence took 0.914 [0.859, 0.976] and search was open at 0.993 [0.937, 1.069]. Against libc those ratios were 1.155, 1.237 and 1.131. With four mixed sequences sharing state the selected layout took 9.16 times libc time [8.07, 9.93]. This is the case where later calls can pay for feature detection.

The first layout regressed on comparisons at length 8,192 and position 8,191, with ratio 1.040 [1.008, 1.068], and at length 20,133 and position 10,066, with ratio 1.056 [1.018, 1.081]. The shifted results were 1.022 [0.979, 1.103] and 1.029 [0.984, 1.089]. Both point estimates still favor prior Metal Lang. We selected the shifted layout because it retained gains on early answers without a resolved loss against prior Metal Lang. Its prepared field image was four bytes smaller than the first layout. The smaller search showed three regressions in its second run, including comparisons at the end of 8,192 bytes, so we kept the separate search resolver. The shared rows use a separate run of the same code in both studies, which illustrates the variation between runs.

## Limits and replay

These are exploratory Linux x86-64 measurements on logical CPU 10 of one Core i9-14900HX laptop, on AC in performance mode at low CPU and I/O priority. Verification and other workloads ran concurrently. All eight program captures flagged CPU pressure and an increase in the throttle counter. Two flagged I/O pressure and two observed GPU throttling. All 48 helper captures recorded a throttle counter increase, 23 flagged CPU pressure and six flagged I/O pressure. No observations were discarded for load. Three observations per helper capture cannot resolve all activity. The shifted layout followed an exploratory placement screen. A pilot with the observer on the timing CPU was kept separate and rerun with the observer off CPU 10. This work gives no acceptance score. Energy, memory, build time, other hardware and independent replication remain open.

Each archive contains 117,600 program trials and 1,511,136 helper timings including warmups. Four lines of program records precede little-endian unsigned 32-bit timing triples. Receipts pin schedules, binaries and samples. Process inventories stay local.

[First archive](history/retained/samples.xz) · [First receipts](history/retained/receipts.json) · [Shifted archive](history/retained/shifted/samples.xz) · [Shifted receipts](history/retained/shifted/receipts.json)

Replay both sets of outputs, intervals and verdicts from this revision with Python and NumPy.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B -m evaluation.micro.mask_replay
```

For a new run use Linux x86-64 with the offline build tools, choose an available logical CPU in `CPU`, and leave another CPU available to the observer. Use this revision for the measurement scripts. Rebuild the comparison trees in a fresh directory on disk.

```sh
set -eu
mkdir -p build
d=$(mktemp -d "$PWD/build/retained.XXXXXXXX")
mkdir "$d/prior" "$d/first" "$d/shifted" "$d/shared" "$d/tmp"
export TMPDIR="$d/tmp" OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
git archive a17590c | tar -xf - -C "$d/prior"
for layout in first shifted shared
do
    git archive 56dce30 | tar -xf - -C "$d/$layout"
    git archive HEAD native/task/runtime.s evaluation/micro | tar -xf - -C "$d/$layout"
done
h=evaluation/micro/history/retained
patch -R -p1 -d "$d/first" < "$h/shifted.patch"
patch -R -p1 -d "$d/shared" < "$h/shifted.patch"
patch -p1 -d "$d/shared" < "$h/shared.patch"
for tree in prior first shifted shared
do
    make -j1 -C "$d/$tree" slop-cross
done
for layout in first shifted
do
    (
        cd "$d/$layout"
        out="$PWD/build/run"
        prior="$d/prior/slop-cross"
        python3 -B -m evaluation.micro.four_fields "$out/fields" --prior "$prior" --collect "$CPU"
        python3 -B -m evaluation.micro.field_checks "$out/fields"
        python3 -B -m evaluation.micro.mask_batches "$out" --prior "$d/prior" --rejected "$d/shared" --collect "$CPU"
        python3 -B -m evaluation.micro.window_comparisons "$out/windows" --prior "$prior" --collect "$CPU"
        wc -c "$out"/fields/*/*/program "$out"/windows/prepared/*/program "$out"/repeat/*/*/program "$out"/shared/*/Kern/program
        python3 -B -m evaluation.micro.mask_replay --export "$out" "$d/prior" "$d/shared" "$out/export"
    )
done
```

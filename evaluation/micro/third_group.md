# When the fifth record matches before byte 192

With five 4,096-byte records and the first match at offset 128 in each, Metal Lang took **14.6% to 16.0% less prepared time** than the previous compiler. The full process comparison with prior Metal Lang remained unresolved. In isolation, the new search helper still took **17.2% to 19.5% more time than libc** for the same sequence of lengths and offsets.

This local x86-64 study leaves acceptance scores unchanged. The baseline is [26990e6](https://github.com/ParkerrDev/metal-lang/commit/26990e6c08d1801ea84aa76d4afc34e78e6b3bdb). The candidate adds the [search change](../../native/task/runtime.s) to that compiler. The historical name `Kern` identifies Metal Lang in the data. Both baseline binaries and all six GCC, Clang and Rust images match the corresponding images from the [previous study](scan_dispatch.md) byte for byte.

## What changed

The [programs](scan_records.py) read a count, search consecutive equal-width fields and return the first matching offset in each field, or its width on a miss. GCC and Clang call `memchr` at file offsets 0x1501 and 0x160b in their process binaries. The host libc reuses a resolved implementation. Rust's iterator compares one byte at a time at 0x1940a. Metal Lang had a different cost. A fifth qualifying search could pay for three CPUID queries and XGETBV even when one more group of SSE2 comparisons would have found the byte.

With four pending calls, Metal Lang now checks offsets 128 through 191 before querying the CPU. A match preserves the pending count, so later calls can take the same path. The helper tests the count at 0x27f7 and repeats the four-vector check at 0x27b0. A miss starts detection with the cursor still at 128. This can read the group twice, but keeps a full 128-byte wide load in bounds even in the shortest eligible field. The [ABI](../../native/task/abi.md) describes the shared state.

The aligned loop and the pending path now share the mask tests at 0x27d7. They check the four vectors in address order and add the preceding vector lengths only on a hit. The helper shrank from 1,035 to 1,005 bytes. The process and prepared executables each shrank by 28 bytes, to 12,932 and 13,238 bytes.

The [execution traces](history/third_group/trace.json) cover all 16 repeated inputs under QEMU with CPU model `max`. Both programs still execute one startup CPUID. At offset 128 the new helper skips the other three CPUIDs and XGETBV on five, eight and sixteen 4 KiB fields. Both helpers run all checks on five 8,191-byte misses. These counts describe executed instructions. The timing runs used native binaries.

## Whole programs

The [repeated inputs](history/third_group/programs.json) cover 16 cases from the previous study. The [varied inputs](history/third_group/varied.json) add ten cases including earlier matches, late misses, nonuniform offsets and a 311-byte stride. Each cell counts faster / unresolved / slower across both sets. Unresolved comparisons include uncertainty and conflicting order effects.

| Peer | Complete process | Prepared operation |
| --- | ---: | ---: |
| Prior Slop | 0 / 26 / 0 | 8 / 18 / 0 |
| GCC | 26 / 0 / 0 | 26 / 0 / 0 |
| Clang | 26 / 0 / 0 | 20 / 6 / 0 |
| Rust | 26 / 0 / 0 | 22 / 4 / 0 |

The [varied generator](third_group.py) holds the first four matches at 131, 144, 159 and 176 for the boundary test. Only the fifth offset changes. Ratios below divide prepared time by prior Metal Lang time. Brackets give simultaneous 95% intervals within each input set and schedule.

| Five fields | First schedule | Second schedule |
| --- | ---: | ---: |
| 256 bytes, fifth at 127 | 1.014 [0.967, 1.062] | 0.993 [0.955, 1.032] |
| 256 bytes, fifth at 128 | 0.848 [0.813, 0.884] | 0.840 [0.805, 0.877] |
| 256 bytes, fifth at 191 | 0.844 [0.806, 0.887] | 0.839 [0.795, 0.889] |
| 256 bytes, fifth at 192 | 1.003 [0.969, 1.036] | 1.003 [0.926, 1.095] |
| 4,096 bytes, all at 128 | 0.840 [0.776, 0.903] | 0.854 [0.814, 0.896] |

On the last row, ratios to Rust were 0.885 and 0.904. For four fields at the same offset the comparison with Rust stayed open. When a later field required detection, the `late`, `long` and `mixed` cases did not resolve against prior Metal Lang.

The [runner](two_fields.py) launched 127,400 processes across the two sets, two seeds per set, two modes and five programs. Each schedule used five warmup blocks and 240 measured blocks. Each of the 120 program orders occurred twice per input in measured blocks. The [timer](measure.py) checks exit status, stream lengths and the exact reply. Process time includes launch and exit. Prepared time includes the start and completion signals. Both schedules must agree, including both order-specific medians and bounds from resampling individual blocks and groups of six. The two sets have separate families of 128 and 80 comparisons.

## Isolated search costs

The [helper table](history/third_group/helpers.csv) retains all 300 conditions, including mixed searches and comparisons, missing cache storage and repeated misses. Against prior Metal Lang, 12 resolved faster, 288 stayed open and none resolved slower. All 12 gains were at offset 128 for 5, 8, 16 or 64 searches across widths 256, 4,096 and 8,192. At 2,048 searches none resolved against the previous helper. Against libc, Metal Lang won 13, lost 207 and left 80 open.

There were 48 conditions where all four point estimates favored prior Metal Lang. For four misses at width 256 the geometric mean of those estimates was 10.3% slower, with outer bounds of 0.916 to 1.374. The identical-code control resolved a difference in seven conditions, all kept open. Short pilot runs also found costs on long batches when changing the initial bounds check or the way the key was replicated. Those changes were dropped. The pilots informed the design and carry no score.

The [harness](prefix_batches.c) uses warm inputs at varying alignments. It times the loop, calls and return checks together. A sequence starts with a fresh Metal Lang feature byte except in the null-storage control. Libc can reuse its resolved routine. The [study](scan_dispatch.py) runs the exact helpers from both images in both slot orders and with two identical copies. Each run includes six warmup blocks and 60 measured blocks, balanced across all six target orders. It uses 112,000 paired bootstrap draws and simultaneous intervals within each batch label. The [receipts](history/third_group/receipts.json) pin the schedules and code.

## Host and replay

The Linux host used logical CPU 10 on an Intel Core i9-14900HX, AC power and the performance profile. All ten captures saw throttle counters increase. All four program captures flagged CPU pressure and two flagged I/O pressure. Median system CPU activity ranged from 11.75% to 15.71% across captures. The [host summaries](history/third_group/host.json) and the host section of the varied data record sampling gaps. Some processes and GPU activity were inaccessible, short-lived activity can escape sampling, and wall power and energy were unavailable. The schedules share a machine. Independent replication remains open.

Replay the [repeated samples](history/third_group/samples.xz) and [varied samples](history/third_group/varied.xz) with Python and NumPy.

```sh
python3 -m evaluation.micro.scan_dispatch --archive evaluation/micro/history/third_group
python3 -m evaluation.micro.third_group
python3 -m unittest evaluation.micro.test_third_group
```

For a fresh capture, use this milestone, extract the baseline to `$prior`, select an available logical CPU and choose new directories on disk for `$work` and `$out`. Keep the locked Cargo dependencies available offline.

```sh
make -C "$prior" -j1 slop-cross kern-cross
make -j1 slop-cross kern-cross
python3 -m evaluation.micro.scan_dispatch --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.third_group --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.scan_dispatch --export --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.scan_checks --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.third_group --export --prior "$prior" --work "$work" --archive "$out"
```

The [Lean proofs](../../proofs/ByteScan.lean) cover the extra group, the restart and mask selection. The [protected-page tests](../../tests/slices.c) check emitted instructions for every hit across the boundary. A proof connecting those instructions to the model remains open.

# When Metal Lang pays for CPU detection during byte search

Searching four 4,096-byte records with the first match at byte 128 took **13.8% to 16.2% less time** than prior Metal Lang inside the prepared operation. This held across two schedules, each run twice. Complete launch times against prior Metal Lang remained unresolved. The fifth qualifying search still pays for feature detection, and some longer helper batches slowed down.

This is a local x86-64 experiment. It does not update the acceptance scores. Historical data keys call Metal Lang `Kern`. The baseline is [f18a932](https://github.com/ParkerrDev/metal-lang/commit/f18a932e60916eba76e9451cdd0e38318934a410). The measured candidate adds the [runtime change](../../native/task/runtime.s) to that compiler. Before publishing, both versions were also rebuilt on [f9a723f](https://github.com/ParkerrDev/metal-lang/commit/f9a723f830f79bb86b01aa2f4408a4f5b8ca0984) with the later WebAssembly changes. All measured Metal Lang process and prepared images matched byte for byte. The receipts retain the original compiler hashes.

## What the binaries did

The [record programs](scan_records.py) scan a variable number of equal-width fields. The count is the first input byte. Each program returns every first-match index as a little-endian 64-bit word, using the field width for a miss. Each field has its own bytes. The checks include a second later match, matches just outside the range, keys 0 and 255, empty fields, invalid lengths and 255 distinct positions.

* GCC 16.2.1 and Clang 23.1.5 call `memchr` at 0x1501 and 0x160b respectively in the process images. On this glibc 2.44 build the selected routine starts at 0x175ec0 in libc. It broadcasts the key and compares 32-byte lanes with `vpcmpeqb`, extracting masks with `vpmovmskb`. The [glibc selection code](https://codebrowser.dev/glibc/glibc/sysdeps/x86_64/multiarch/ifunc-evex.h.html) and [AVX2 assembly](https://codebrowser.dev/glibc/glibc/sysdeps/x86_64/multiarch/memchr-avx2.S.html) illustrate how that decision can be reused. The offsets come from local disassembly.
* Rust 1.99.0 uses iterator position. Its loop compares one byte at 0x1940a, increments the pointer by one and branches back at 0x19417.
* Prior Metal Lang checks the feature byte after an initial 64-byte miss for lengths of at least 256. Pending decisions screen another 64 bytes. A byte of six after two qualifying searches took the branch at 0x2865. The next search paid for three CPUID instructions and XGETBV even for a match at 128.
* Metal Lang now checks four separately at 0x2823 and tests for twelve at 0x2828. A value of four still completes a partial comparison probe. Pending counts 0, 3, 6 and 9 can advance by three. Comparisons still request detection from six onward. On long searches a miss in the aligned prefix of about 2 KiB still triggers detection immediately. The [ABI](../../native/task/abi.md#forward-byte-search) covers shared writers, missing storage and statically bounded tasks.

Moving the hit handling next to its callers and letting the long miss fall through to detection shortened the jumps. The helper shrank from 1,051 to 1,035 bytes at the same file offset, 0x24d1. Process images shrank from 12,976 to 12,960 bytes and prepared images from 13,282 to 13,266. GNU size reported 16 fewer text bytes in each compiler. Compile speed and memory improvements remain unverified.

The [execution traces](history/scan_dispatch/trace.json) record file offsets for both process images under QEMU with CPU model `max`. Every case retained one startup CPUID. The new helper skipped its three additional queries and XGETBV on the three and four record cases at width 4,096 and position 128. Both helpers ran those checks on five such records and on four 8,192-byte misses. Emulation supplied no timings.

## Program results

Each row counts faster, unresolved and slower results for Metal Lang over 16 inputs. A result counts as faster or slower only if the [first run](history/scan_dispatch/initial/programs.json) and the [repeat](history/scan_dispatch/programs.json) agree. An unresolved result does not establish equal speed.

| Peer | Complete process | Prepared operation |
| --- | ---: | ---: |
| Prior Slop | 0 / 16 / 0 | 7 / 9 / 0 |
| GCC | 16 / 0 / 0 | 16 / 0 / 0 |
| Clang | 16 / 0 / 0 | 11 / 5 / 0 |
| Rust | 16 / 0 / 0 | 12 / 4 / 0 |

Five 4,096-byte records with hits at 128 exposed a cost against Rust. That prepared case was open in the first run. In the repeat Metal Lang took 9.1% and 8.2% longer, with both intervals above parity. This was the only change among the 128 program classifications.

After the first run Clippy flagged a redundant identity mapping in Rust. The repeat uses the same safe fallback as the base microbenchmark, `unwrap_or(width)`. The [source patch](history/scan_dispatch/initial/source.patch) restores the exact first generator. The Rust ELF hashes changed. GNU objcopy extracted byte-identical `.text` sections for each mode across runs. Every other program, helper probe and schedule matched between runs. Both runs are kept because host conditions changed.

The [timer](measure.py) measures spawn through exit or the parent handshake around work after input preparation. The handshake can dominate short operations. Allocation, copying and startup differ across implementations. The results apply to these programs. They do not rank language runtimes or isolate search throughput.

The [paired runner](two_fields.py) launched 78,400 processes per run across two seeds, two timing modes, 16 inputs and five programs. After five warmup blocks, each of 240 blocks included all inputs. Every order of the five programs occurred twice per input. Every exit status, output length and digest was checked. Each seed uses geometric mean time ratios and simultaneous 95% bootstrap intervals across 128 comparisons, taking the outer bounds from individual blocks and groups of six. Both intervals and both order-specific medians on each seed must agree. For four 4 KiB records matching at 128 the prepared ratios to prior Metal Lang were 0.862 [0.819, 0.948] and 0.861 [0.822, 0.916] initially. The repeat gave 0.843 [0.802, 0.908] and 0.838 [0.800, 0.880].

## Helper results and regressions

The [initial](history/scan_dispatch/initial/helpers.csv) and [repeat](history/scan_dispatch/helpers.csv) helper tables each contain 300 conditions. They cover 106 four-search conditions from the [retained-mask study](retained.md), five extra four-search cases, other counts, comparisons, alternating operations and calls without storage.

Counts below use faster / open / slower. Agreement requires both runs to resolve the same case in the same direction.

| Scope | Prior Slop | libc |
| --- | ---: | ---: |
| First 106 four-search cases, initial | 56 / 50 / 0 | 11 / 42 / 53 |
| Same 106, repeat | 56 / 49 / 1 | 8 / 46 / 52 |
| Same 106, agreement | 56 / 50 / 0 | 7 / 52 / 47 |
| All 300, initial | 70 / 222 / 8 | 15 / 84 / 201 |
| All 300, repeat | 70 / 220 / 10 | 10 / 91 / 199 |
| All 300, agreement | 69 / 227 / 4 | 9 / 100 / 191 |

For four calls at 4,096 bytes and hit 128, helper time ranged from 4.80% to 5.16% of prior Metal Lang across runs, placements and images. It still took 1.15 to 1.27 times libc time. At five calls it took 18.94 to 20.30 times libc time. Deferred detection helps when a task finishes before the probe. Repeating more narrow scans before a later probe costs time.

Every resolved regression against prior Metal Lang appears below. Percentages give the geometric mean increase across four image and placement combinations for that run. An open cell means the timing failed to resolve. In the mixed rows, C means comparison and S means search. Each sequence repeats four times. The CSV files include individual estimates, outer bounds and identical-code controls.

| Operations | Bytes | First match or miss | Initial | Repeat |
| --- | ---: | ---: | ---: | ---: |
| CCSC | 4096 | miss | open | 2.2% |
| CCSC | 8191 | miss | open | 2.0% |
| SC | 1319 | 479 | open | 2.1% |
| SC | 4096 | miss | open | 2.8% |
| 4 searches | 20133 | 10066 | open | 1.9% |
| 5 searches | 8192 | 2032 | 3.0% | open |
| 5 searches | 8192 | 2040 | 1.4% | open |
| 8 searches | 4096 | miss | 3.0% | 3.2% |
| 8 searches | 8192 | 2032 | 3.6% | open |
| 8 searches | 8192 | 2040 | 2.1% | 2.6% |
| 16 searches | 1319 | 479 | 1.8% | 1.4% |
| 16 searches | 8191 | miss | open | 3.8% |
| 16 searches | 8192 | 2032 | 2.9% | open |
| 16 searches | 131073 | 1551 | 2.7% | 2.0% |

Exploratory runs tried longer deferrals, a length-dependent limit, combining prefix masks and moving the cached AVX2 path earlier. Longer limits increased later costs. Prefix changes hurt some short searches. The selected four-call limit trades the listed losses for three- and four-call improvements. Selection used overlapping workloads on the same host. Independent replication remains open.

The [helper runner](scan_dispatch.py) extracts the exact private helpers from both program types. It checks their page offsets and uses original slots, swapped slots and two copies of the new code. Each schedule runs six warmup blocks and 60 measured blocks with all six target orders equally represented. Input alignment varies. The [C harness](prefix_batches.c) copies inputs before each timed region and checks every return against the injected answer. The libc adapters check ranges and use the same indirect calling convention. Dispatch state starts at zero for each timed sequence except the null-storage control. Libc can reuse its resolved function on warm data. The timer includes checks and loop overhead.

The [interval calculation](copy_intervals.py) uses 112,000 paired block resamples with simultaneous 95% bounds within each batch label and run. A direction must agree across both images and both placements. An identical-code direction across both images forces an open result. These are separate families, with no single error bound for the entire study.

## Host conditions and replay

An Intel Core i9-14900HX ran the tests on logical CPU 10 under Linux, on AC power with the performance profile. The [first host summaries](history/scan_dispatch/initial/host.json) and [repeat summaries](history/scan_dispatch/host.json) record increased throttle counters throughout. All four program captures flagged CPU pressure and one of them flagged I/O pressure. One repeat helper capture also flagged I/O pressure. Median whole-system busy time was 12.4% and 16.5% initially, then 7.8% and 11.5%. Sampling can miss short tasks. Process visibility and GPU coverage were partial, energy counters were unavailable or restricted and no wall meter was present. No samples were removed for load. The [first receipts](history/scan_dispatch/initial/receipts.json) and [repeat receipts](history/scan_dispatch/receipts.json) pin helper plans, binaries and timings. Both archives contain program and helper observations, with [initial samples](history/scan_dispatch/initial/samples.xz) and [repeat samples](history/scan_dispatch/samples.xz) kept separately.

From the repository root, replay the two published archives with Python and NumPy.

```sh
python3 -m evaluation.micro.scan_dispatch --archive evaluation/micro/history/scan_dispatch/initial
python3 -m evaluation.micro.scan_dispatch
python3 -m unittest evaluation.micro.test_scan_dispatch
```

For a fresh local run, set `prior` to an extracted f18a932 checkout, `work` and `out` to new directories on disk, and `cpu` to an available logical CPU. Use this milestone for the candidate. Build each compiler separately. Use an offline Cargo cache with the dependencies in the benchmark lockfile.

```sh
make -C "$prior" -j1 slop-cross
make -j1 slop-cross
python3 -m evaluation.micro.scan_dispatch --collect "$cpu" --prior "$prior" --work "$work"
python3 -m evaluation.micro.scan_dispatch --export --prior "$prior" --work "$work" --archive "$out"
python3 -m evaluation.micro.scan_checks --prior "$prior" --work "$work" --archive "$out"
```

The [trace checker](scan_checks.py) rebuilds both process images and checks each actual search entry under QEMU. The [Lean model](../../proofs/ByteScan.lean) verifies transitions of the feature byte assuming stable CPU and OS capabilities. The [protected-page tests](../../tests/slices.c) exercise emitted code. Machine-code refinement and independent evaluation remain open.

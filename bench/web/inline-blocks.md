# Counting up to 255 bytes in the caller

Metal Lang now counts variable fields up to 255 bytes inside eligible loops. On Node at exactly 128 bytes, a batch of 1,048,576 fields fell from 7.731 to 5.606 ms against bac82b8. The repeat fell from 7.373 to 5.431 ms. At 256 bytes the same change **increased** the median from 7.605 to 9.718 ms and from 7.750 to 10.090 ms. This is a tradeoff at the new call boundary.

For widths confined to 128 through 255, Metal Lang beat bac82b8 in 11 of 12 cases. The geometric mean of the time ratios was 0.7820 in the first run and 0.7918 in the repeat. At 256 bytes and above the ratios were 1.0581 and 1.0603. Below 128 they were 1.0260 and 1.0183. The 12 repeatable regressions against bac82b8 include six short cases on Node and six longer cases on Node and Chromium.

The workload mix changes the conclusion. Across the 72 cases from the [previous study](long-count.md), the geometric mean time ratios were 1.0063 and 1.0042. Seven leads and 12 losses against bac82b8 passed the checks below. The four new workloads cover lengths from 112 to 143, exactly 192, 240 to 271 and 0 to 255. They contributed 11 more leads and no repeatable losses. Across all 88 cases the ratios were 0.9770 and 0.9771.

Against the fastest of C, C++, Rust, AssemblyScript and Zig, Metal Lang led in 55 cases and trailed in three. The other 30 were tied or uncertain. AssemblyScript won at 16 bytes on Firefox, at 2 ms against Metal Lang's 3 ms in both runs. C or C++ led at 256 to 383 and 512 to 639 on WebKit. The two C drivers have identical bytes.

The [first run](history/inline-blocks/compiled/runs.json) and [repeat](history/inline-blocks/repeat/runs.json) both recorded CPU throttling and CPU and I/O pressure. The first also recorded memory pressure. These measurements describe one busy machine. The host monitor did not run acceptance tests.

## How Metal Lang selects the counter

The [previous study](long-count.md) found three losses against peers at exactly 128 bytes and a fourth for lengths from 128 to 255. That was the point where the [source loop](scan_rows.kn) first called its separate byte counter. The helper checked the slice and key, set up four vector accumulators and reduced them even for one group of 128 bytes.

The [new emitter](../../src/wasm_stream.s) keeps the count in the caller up to 255 bytes. This applies to variable lengths in a loop when both the length and key are simple local reads and the declared buffer supports full vectors. The compiler still evaluates the start expression once. A general call, such as a count outside the loop, can still use the full helper. Literal lengths keep their existing rules.

Metal Lang interprets `n - 16` as an unsigned 64-bit word. A result below 240 means the field contains 16 through 255 bytes. Otherwise the emitter tests whether `n` itself is at least 256 in unsigned order. Those calls go to the checked helper. The remaining fields are shorter than 16 bytes. A negative length looks large in unsigned order and traps before any load.

For a 128-byte field, the first load always fits after validation. Metal Lang loads seven more vectors as the tests for 32, 48 and so on through 128 pass. The test for 144 stops the sequence. At 255 bytes, fifteen full loads count bytes 0 through 239. One last load covers bytes 239 through 254. Shifting the comparison mask right by one bit drops byte 239.

When either the length mask or the buffer bounds every valid call below 256, Metal Lang can omit the call and prune any unreachable loads. A length above capacity still traps. For the dynamic path, a proven maximum start of 15 now needs at least 270 bytes of capacity to skip the start check on the vector branch. A buffer of 269 bytes needs the check. The separate tiny branch needs room for at most 15 bytes.

The [Lean model](../../proofs/WasmCount.lean) covers unsigned dispatch, capacity and mask bounds, the number of reachable vectors, narrowing, suffix overlap and the maximum count. The model does not establish correspondence to the emitted bytes. The [compiler tests](../../tests/wasm_fixed.mjs) cover the actual bytes, including a nested search that computes the start, starts and lengths with high bits set, invalid keys and both sides of each capacity check.

## Inspecting the same programs

The [diagnostic](block_diagnostics.py) checks the four non-code sections and the three function bodies in each Metal Lang driver. The helper is unchanged at 456 bytes. The wrapper is unchanged at 17 bytes. The caller grew from 585 to 802 bytes. The full stream program grew from 1,554 to 1,771 bytes and the driver from 1,146 to 1,363.

The [AssemblyScript caller](scan_rows.ts) uses a [16-byte loop](count.ts). Its optimized Node code contains four byte comparisons, four mask extractions and four population counts. The [Zig loop](count.zig) becomes two full vectors per iteration with another possible vector. Its Node caller has 13 byte comparisons and nine mask extractions. The [C and C++ callers](scan_rows.c) call a [separate function](count_matched.c) with four masks per 64-byte step from 64 through 255. Clang's assembly and the Wasm use `i8x16.eq`, `i8x16.bitmask` and `i32.popcnt` there. Node uses `vpcmpeqb`, `vpmovmskb` and `popcntl`. The [Rust version](scan_rows.rs) passes checked slices to a widening counter. Its optimized caller uses no mask extractions.

The [machine-code archive](history/inline-blocks/compiled/diagnostics.json) retains the normalized optimized callers for all six distinct drivers. Each process starts with 16 batches of either 64 bytes, 128 bytes or 256 to 383 bytes. At 64 bytes Metal Lang's optimized caller grew from 1,024 to 1,344 instruction bytes and from 11 to 19 population counts. The peer caller listings were identical across these three warmups for each peer.

At 128 bytes, Node inlined the helper into the old caller. The new caller handled the entire field itself and Node left the uncalled helper separate. At 256 to 383 bytes Node inlined the helper into both callers, producing 2,616 and 2,920 instruction bytes respectively. The inlined versions each contain 32 byte subtractions. Those instructions belong to the bulk loop in the helper.

We repeated the last two warmups in new processes and switched to the other workload for 16 more batches. The final optimized caller still matched the listing for the first workload. The helper matched the [previous listing](history/long-count/compiled/diagnostics.json) in all four cases. The diagnostic saves the inlining decision from a separate trace. Instruction counts cover all paths in a function. Calls can move substantial work outside that function. We did not capture optimized machine code from the browsers.

The [export checks](long_check.js) reuse the previous study's unmodified programs and inputs. The loop-only program keeps a specialized helper. Programs with a general call before or after the loop keep one general helper each. All three programs grew by 217 bytes. Every position at every length through 513 gets a turn as the sole matching byte in the field. Matching bytes just outside the field detect overcounts. The tests also include longer slices, the full 16,416-byte buffer and invalid requests on fresh instances.

## Alternatives

All three experiments change only the caller from bac82b8. In this program the start is at most 15, the buffer holds 327,600 bytes and the key is a byte. The probes retain the unsigned 64-bit range test before any narrowing and the checked helper for longer inputs. Prior and Copy use identical bytes.

1. [Inline length](block_probes.py). Eight, Twelve and Fifteen count up to that many complete vectors before a partial load. Their upper limits are 143, 207 and 255 bytes. Fork checks for 128 bytes up front and counts the first eight vectors together on the larger branch. Peel advances the pointer past those eight vectors and shares the tests for the remaining bytes. Bands uses separate groups of 128, 64, 32 and 16. Eight improved the Node median at 128 from 7.608 to 5.530 ms but regressed at 128 to 255 from 9.395 to 9.905 ms. Fifteen lowered those two medians to 5.514 and 8.366 ms.
2. [Final vector](block_tails.py). Narrow uses 32-bit comparisons after the range check. Always loads a final vector and shifts away every lane on a multiple of 16. Last reserves the last byte for that load. Jump and JumpLast use a branch table to enter a sequence of loads in descending address order. Both saved bytes against Fifteen but lost to Prior in 14 and 15 cases respectively. Fifteen had the lowest geometric mean time ratio in each of the first two experiments.
3. [Branch order](block_order.py). All candidates use the same full loads as Fifteen. High and Low test the upper or lower cutoff first. First takes the vector branch on a successful range check. Full tests the upper bound then the lower bound on the path to the vectors. Fifteen and Outside both test whether the length lies outside the vector range first. Fifteen checks for a tiny length next. Outside checks for a large one. We chose Outside. It had ten leads and one loss against Prior, and its geometric mean ratio of 0.9278 was close to Low at 0.9290 and Fifteen at 0.9300. That small difference is weak evidence for the exact branch order.

Each probe table reports the geometric mean of 24 ratios of pooled median time to Prior. A lead or loss needs agreement in both schedules and a margin above the absolute median difference between Prior and Copy. The six workloads used for selection cover 128 bytes, 128 to 255, 112 to 143, 0 to 127, 64 and 256 to 383. We report these separately from the sixteen additional workloads.

## Measurements

The [build](block_runs.py) checks the five peer programs and both forms of bac82b8 against the [previous manifest](history/long-count/compiled/builds.json). The [current manifest](history/inline-blocks/compiled/builds.json) records the tool versions and SHA-256 hashes. The common adapter keeps each compiled row loop and removes unrelated stream I/O. Metal Lang's helper call is relocated. The trial requires the generated driver to match Outside exactly. The repeat checks the hashes of the first run's eight drivers before using them.

The [harness](scan_rows.js) times one batch of 1,048,576 resident fields, including row arithmetic, counting and output stores. Every batch uses all 16 starting offsets and all 256 keys. The raw label `aligned` means 64 bytes at all offsets. Each length in a range occurs equally often. The new 0 to 255 workload shares one index bit between the length and the key, so a single batch does not cover their full Cartesian product. The harness checks every output against an independent histogram and verifies that input bytes stay unchanged. These checks and output resets are outside the timer. Metal Lang checks the arithmetic, key and slice. Rust uses checked slices. Other peers use raw memory. No startup or I/O times enter these tables.

Each of the three experiments has seven timed rounds per schedule. Each of the two compiled comparisons has 13, for a total of 4,576 compiled rounds. Each workload gets three warmups. All instances receive the same salt within each round. The second schedule reverses engine, workload and instance creation order. The seeded shuffle operates on the reversed list. We ran these comparisons on logical CPU 26 on one Intel Core i9-14900HX with Linux 7.3.6-17-omarchy and Python 3.14.10, nice level 18 and idle I/O priority.

The tables show median milliseconds per batch, pooled across both schedules unless stated otherwise. Lower is faster. **Both orders** compares Metal Lang to the fastest peer separately in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. **Copy gap** is the larger of the absolute differences between the medians of Metal Lang and Copy and of C and C++. Each pair uses identical driver bytes. **Within gap** flags margins no larger than that difference. Duplicate instances can share optimized code. These checks describe the samples and do not provide confidence intervals.

### Isolating the first workload

The [Node control](block_warmup.py) uses a fresh process per treatment and four pairs of processes. Within a pair we change only the initial workload. Each process first handles 16 batches at 128 bytes or at 256 to 383. Then it runs the same five measured workloads with the same warmups, salts, instance order and shuffles as its partner. The first workload appears as `intro` in the raw data. We retain those samples and exclude them from the comparison of the five workloads.

We use each schedule twice and balance which treatment goes first. Each process includes Metal Lang, bac82b8 and separate copies of both. The table shows the median of four process medians per treatment and how many pairs favored starting with 128 bytes. The largest copy gap is for that build and workload across the eight processes. The control tests the effect of the initial workload. JIT compilation, CPU state and other order effects can all contribute.

At 256 bytes, the new Metal Lang code took 10.295 ms after a 128-byte start and 9.462 ms after a 256 to 383 start. All four pairs favored the larger starting workload. That also happened for the ranges 256 to 383 and 384 to 511. The earlier compiler took 7.864 and 8.023 ms at 256. Warming the helper first reduced the new compiler's disadvantage there, but a gap remained. At 128 bytes, all four pairs favored starting with 128 for both compilers.

## Reproduce

Use the [web toolchain](README.md) and the versions in the build manifest. From this revision, set `TMPDIR` to an on-disk directory and `cpu` to an available logical CPU. Leave another CPU free for observation. The [checksums](history/inline-blocks/SHA256SUMS) cover eight JSON files.

```sh
(cd bench/web/history/inline-blocks && sha256sum -c SHA256SUMS)
python3 bench/web/block_report.py
python3 bench/web/test_block_runs.py
make -j1 slop wasm-proofs
KERN_WABT=1 node tests/wasm_fixed.mjs
out="$PWD/build/web-bench/inline-blocks"
mkdir -p "$out/src-bac82b8" "$out/probes"
git archive bac82b8 Makefile src native | tar -xf - -C "$out/src-bac82b8"
make -C "$out/src-bac82b8" -j1 slop
cp "$out/src-bac82b8/slop" "$out/bac82b8"
```

The timing run began on 64e73a5 plus the emitter change. The compiler with the intervening `findrun` work through e16135b rebuilt the same Wasm, driver and manifest. The compiler's debug information includes the build path. Two separate builds in different directories matched after removing debug sections. GNU Binutils 2.47 produced these SHA-256 hashes.

| Input | SHA-256 |
| --- | --- |
| bac82b8 compiler without debug sections | `0e4c7adc76461d4dc0613e5e8ee2d9c9edc987757ee0bcda72a7f16ff86e06ad` |
| Combined compiler without debug sections | `ae72f5f8e372661a2d895adcdeea371651652e132c9451f79be0b344a0aaa2c2` |
| Metal Lang CLI help including its final newline | `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a` |

```sh
objcopy --strip-debug "$out/bac82b8" "$out/prior-stripped"
objcopy --strip-debug metallang "$out/metallang-stripped"
./metallang --help >"$out/cli.txt" 2>&1 || test $? = 1
sha256sum "$out/prior-stripped" "$out/metallang-stripped" "$out/cli.txt"
```

To compare the binaries, probes and diagnostics with the archive without retiming, use the matching tools and hardware.

```sh
python3 bench/web/block_runs.py
python3 bench/web/block_diagnostics.py
python3 bench/web/block_report.py --rebuilt
node bench/web/test_spans.mjs inline-blocks
```

For new measurements after building both compilers, run the following. Each timing command includes both schedules. The last command reads the local files separately from the archive.

```sh
python3 bench/web/block_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/block_tails.py --cpu "$cpu"
python3 bench/web/block_order.py --cpu "$cpu"
python3 bench/web/block_runs.py --cpu "$cpu"
python3 bench/web/block_runs.py --cpu "$cpu" --repeat
python3 bench/web/block_warmup.py --cpu "$cpu"
python3 bench/web/block_diagnostics.py
python3 bench/web/block_report.py --input "$out" --rebuilt
```

Inspect the compiler assembly, Wasm, disassembly, Node listings and inlining traces in `build/web-bench/inline-blocks/compiled`. The `exports` subdirectory holds the small programs and their disassembly. The [web report](report.py) verifies the archive and regenerates the tables below.

<!-- inline-blocks results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

Both schedules must give the same direction in both runs. The margin between pooled medians must exceed the copy gap in each run. Other results include ties and small or inconsistent differences.

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| Below 128 | bac82b8 | 0 | 6 | 34 |
| Below 128 | Fastest peer | 25 | 1 | 14 |
| 128 to 255 only | bac82b8 | 11 | 0 | 1 |
| 128 to 255 only | Fastest peer | 8 | 0 | 4 |
| Across a boundary | bac82b8 | 7 | 0 | 5 |
| Across a boundary | Fastest peer | 10 | 0 | 2 |
| At least 256 | bac82b8 | 0 | 6 | 18 |
| At least 256 | Fastest peer | 12 | 2 | 10 |
| Previous workloads | bac82b8 | 7 | 12 | 53 |
| Previous workloads | Fastest peer | 43 | 3 | 26 |
| Four new workloads | bac82b8 | 11 | 0 | 5 |
| Four new workloads | Fastest peer | 12 | 0 | 4 |
| All probed lengths | bac82b8 | 9 | 2 | 13 |
| All probed lengths | Fastest peer | 15 | 1 | 8 |
| All other lengths | bac82b8 | 9 | 10 | 45 |
| All other lengths | Fastest peer | 40 | 2 | 22 |
| All | bac82b8 | 18 | 12 | 58 |
| All | Fastest peer | 55 | 3 | 30 |

The first four groups divide the inputs by length. The next two compare coverage with the earlier study. The last split separates the workloads used to choose the code from the other workloads. Each split covers the same 88 cases.

### Time ratios against bac82b8

Each case has equal weight in the geometric mean of Slop time divided by bac82b8 time. Values below one mean less time. Pooled columns use all rounds in that run. Normal and reversed columns use each schedule separately. No cases are excluded for noise.

| Fields | Cases | First pooled | Normal | Reversed | Repeat pooled | Normal | Reversed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Below 128 | 40 | 1.0260 | 1.0235 | 1.0040 | 1.0183 | 1.0084 | 1.0037 |
| 128 to 255 only | 12 | 0.7820 | 0.7872 | 0.7848 | 0.7918 | 0.7916 | 0.7870 |
| Across a boundary | 12 | 0.8842 | 0.8971 | 0.8834 | 0.8921 | 0.8897 | 0.8931 |
| At least 256 | 24 | 1.0581 | 1.0696 | 1.0223 | 1.0603 | 1.0850 | 1.0084 |
| Previous workloads | 72 | 1.0063 | 1.0098 | 0.9845 | 1.0042 | 1.0083 | 0.9795 |
| Four new workloads | 16 | 0.8554 | 0.8643 | 0.8510 | 0.8639 | 0.8549 | 0.8614 |
| All | 88 | 0.9770 | 0.9816 | 0.9587 | 0.9771 | 0.9785 | 0.9568 |

### Results by width

The first two result columns below count engines with a lower or higher median than bac82b8 in both runs. Only the peer columns here also require agreement across schedules and both copy checks.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 128 | 4 | 0 | 3 | 0 | 1 |
| 128 to 255 | 4 | 0 | 3 | 0 | 1 |
| 112 to 143 | 3 | 0 | 2 | 0 | 2 |
| 0 to 127 | 0 | 1 | 4 | 0 | 0 |
| 64 | 0 | 1 | 3 | 0 | 1 |
| 192 | 4 | 0 | 2 | 0 | 2 |
| 240 to 271 | 4 | 0 | 4 | 0 | 0 |
| 0 to 255 | 3 | 0 | 4 | 0 | 0 |
| 16 | 1 | 2 | 0 | 1 | 3 |
| 32 | 0 | 1 | 0 | 0 | 4 |
| 96 | 2 | 1 | 2 | 0 | 2 |
| 0 to 15 | 1 | 3 | 3 | 0 | 1 |
| 48 | 0 | 1 | 3 | 0 | 1 |
| 80 | 0 | 1 | 3 | 0 | 1 |
| 112 | 0 | 1 | 3 | 0 | 1 |
| 64 to 127 | 0 | 2 | 4 | 0 | 0 |
| 384 to 511 | 0 | 2 | 2 | 0 | 2 |
| 384 | 0 | 3 | 3 | 0 | 1 |
| 512 to 639 | 0 | 2 | 3 | 1 | 0 |
| 256 | 0 | 3 | 1 | 0 | 3 |
| 1024 to 1151 | 1 | 3 | 3 | 0 | 1 |
| 256 to 383 | 0 | 3 | 0 | 1 | 3 |
| Total | 27 | 30 | 55 | 3 | 30 |

### Order effects on fields that still call the helper

Each cell gives the Slop and bac82b8 medians, in that order, in milliseconds per batch. The normal schedule starts with 128 bytes. The reversed schedule starts with 256 to 383 bytes.

| Bytes | Engine | First normal | First reversed | Repeat normal | Repeat reversed |
| --- | --- | --- | --- | --- | --- |
| 256 to 383 | Node | 14.022 / 13.457 | 10.379 / 10.683 | 11.953 / 10.677 | 10.412 / 10.655 |
| 256 to 383 | Chromium | 12.300 / 10.800 | 10.900 / 10.800 | 12.400 / 11.300 | 10.800 / 10.900 |
| 256 to 383 | Firefox | 12.000 / 13.000 | 11.000 / 12.000 | 12.000 / 12.000 | 11.000 / 12.000 |
| 256 to 383 | WebKit | 15.000 / 14.000 | 14.000 / 15.000 | 13.000 / 12.000 | 13.000 / 13.000 |
| 384 to 511 | Node | 13.173 / 11.988 | 12.601 / 12.991 | 13.821 / 12.594 | 12.320 / 12.527 |
| 384 to 511 | Chromium | 18.200 / 16.300 | 12.200 / 12.400 | 14.600 / 12.500 | 13.100 / 13.400 |
| 384 to 511 | Firefox | 13.000 / 13.000 | 14.000 / 14.000 | 14.000 / 14.000 | 13.000 / 13.000 |
| 384 to 511 | WebKit | 15.000 / 14.000 | 15.000 / 14.000 | 14.000 / 14.000 | 14.000 / 14.000 |
| 384 | Node | 11.248 / 9.324 | 9.560 / 9.404 | 11.625 / 9.693 | 9.537 / 9.487 |
| 384 | Chromium | 15.100 / 12.300 | 10.200 / 9.900 | 12.300 / 10.600 | 10.500 / 10.400 |
| 384 | Firefox | 11.000 / 11.000 | 11.000 / 11.000 | 12.000 / 11.000 | 10.000 / 11.000 |
| 384 | WebKit | 14.000 / 13.000 | 12.000 / 11.000 | 12.000 / 10.000 | 11.000 / 10.000 |
| 512 to 639 | Node | 17.236 / 15.379 | 15.860 / 15.461 | 17.303 / 15.414 | 15.906 / 15.407 |
| 512 to 639 | Chromium | 23.500 / 20.200 | 16.300 / 15.500 | 17.900 / 17.900 | 16.500 / 16.500 |
| 512 to 639 | Firefox | 16.000 / 17.000 | 17.000 / 17.000 | 17.000 / 16.000 | 16.000 / 16.000 |
| 512 to 639 | WebKit | 24.000 / 26.000 | 21.000 / 19.000 | 18.000 / 20.000 | 20.000 / 19.000 |
| 256 | Node | 9.979 / 7.602 | 8.979 / 7.620 | 10.466 / 7.809 | 8.882 / 7.682 |
| 256 | Chromium | 12.600 / 10.200 | 9.200 / 8.600 | 10.900 / 8.700 | 9.800 / 9.100 |
| 256 | Firefox | 9.000 / 10.000 | 10.000 / 10.000 | 10.000 / 11.000 | 10.000 / 10.000 |
| 256 | WebKit | 12.000 / 11.000 | 10.000 / 9.000 | 11.000 / 9.000 | 9.000 / 9.000 |
| 1024 to 1151 | Node | 27.843 / 24.852 | 21.768 / 21.350 | 23.006 / 21.745 | 22.808 / 22.934 |
| 1024 to 1151 | Chromium | 24.500 / 22.500 | 22.600 / 22.100 | 23.800 / 22.100 | 22.000 / 21.800 |
| 1024 to 1151 | Firefox | 26.000 / 26.000 | 24.000 / 26.000 | 26.000 / 26.000 | 24.000 / 24.000 |
| 1024 to 1151 | WebKit | 26.000 / 28.000 | 28.000 / 26.000 | 25.000 / 25.000 | 26.000 / 25.000 |

### First comparison

Slop recorded **73/8/7** against the lowest peer median and **34/18/36** against bac82b8, in faster/equal/slower order. The peer result held in both schedules in 74 of 88 cases. In 19 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.606 | 7.731 | 7.130 | 7.134 | 27.835 | 7.433 | 7.301 | 5.526 |
| 128 | Chromium | 5.300 | 7.700 | 7.650 | 7.650 | 24.600 | 6.700 | 6.900 | 5.300 |
| 128 | Firefox | 6.000 | 9.000 | 7.000 | 7.000 | 26.000 | 7.000 | 8.000 | 6.000 |
| 128 | WebKit | 6.000 | 7.000 | 7.000 | 7.500 | 28.000 | 8.000 | 8.000 | 6.000 |
| 128 to 255 | Node | 8.558 | 9.821 | 10.816 | 11.109 | 39.050 | 14.457 | 13.685 | 8.531 |
| 128 to 255 | Chromium | 8.300 | 9.500 | 10.650 | 10.650 | 34.900 | 13.900 | 13.050 | 8.150 |
| 128 to 255 | Firefox | 9.000 | 11.000 | 10.000 | 10.000 | 40.000 | 14.000 | 13.500 | 9.000 |
| 128 to 255 | WebKit | 9.000 | 11.000 | 10.000 | 11.000 | 45.500 | 16.000 | 13.000 | 9.000 |
| 112 to 143 | Node | 6.001 | 6.962 | 9.413 | 9.371 | 28.121 | 11.696 | 10.613 | 5.990 |
| 112 to 143 | Chromium | 5.900 | 6.600 | 9.100 | 9.000 | 25.750 | 11.250 | 10.100 | 5.850 |
| 112 to 143 | Firefox | 6.000 | 8.000 | 8.000 | 8.000 | 30.000 | 13.000 | 11.500 | 7.000 |
| 112 to 143 | WebKit | 7.000 | 7.000 | 8.000 | 8.000 | 30.000 | 13.000 | 11.000 | 6.000 |
| 0 to 127 | Node | 4.253 | 4.193 | 7.816 | 7.823 | 16.627 | 9.102 | 8.912 | 4.229 |
| 0 to 127 | Chromium | 4.100 | 4.100 | 7.500 | 7.400 | 15.250 | 8.900 | 8.700 | 4.100 |
| 0 to 127 | Firefox | 4.500 | 5.000 | 6.500 | 6.000 | 17.000 | 10.000 | 9.000 | 5.000 |
| 0 to 127 | WebKit | 5.000 | 4.500 | 7.000 | 7.000 | 17.500 | 11.000 | 8.000 | 4.000 |
| 64 | Node | 3.655 | 3.411 | 6.223 | 6.225 | 14.382 | 3.906 | 4.978 | 3.642 |
| 64 | Chromium | 3.800 | 3.750 | 5.600 | 5.600 | 13.700 | 4.950 | 5.000 | 3.700 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 16.000 | 6.000 | 5.000 | 4.000 |
| 192 | Node | 7.351 | 8.687 | 8.287 | 8.278 | 35.566 | 8.909 | 8.996 | 7.344 |
| 192 | Chromium | 7.600 | 9.900 | 8.700 | 8.700 | 33.500 | 9.200 | 9.200 | 7.550 |
| 192 | Firefox | 8.000 | 10.500 | 8.500 | 9.000 | 34.500 | 9.000 | 10.000 | 8.000 |
| 192 | WebKit | 8.000 | 11.000 | 9.000 | 9.000 | 40.500 | 10.000 | 10.000 | 8.000 |
| 240 to 271 | Node | 9.902 | 10.128 | 11.115 | 11.107 | 46.395 | 15.911 | 14.355 | 10.042 |
| 240 to 271 | Chromium | 9.950 | 10.350 | 11.300 | 11.250 | 43.550 | 16.300 | 14.800 | 9.800 |
| 240 to 271 | Firefox | 10.000 | 12.000 | 11.000 | 11.000 | 52.000 | 17.000 | 15.000 | 10.000 |
| 240 to 271 | WebKit | 10.500 | 12.000 | 12.000 | 12.000 | 56.000 | 17.000 | 15.000 | 10.000 |
| 0 to 255 | Node | 6.177 | 7.001 | 9.070 | 9.122 | 27.412 | 11.515 | 11.031 | 6.175 |
| 0 to 255 | Chromium | 6.400 | 7.350 | 9.400 | 9.450 | 27.400 | 11.750 | 11.300 | 6.600 |
| 0 to 255 | Firefox | 6.000 | 8.000 | 8.000 | 8.000 | 29.000 | 12.000 | 11.000 | 7.000 |
| 0 to 255 | WebKit | 7.000 | 7.000 | 8.000 | 8.000 | 30.000 | 13.000 | 10.500 | 6.500 |
| 16 | Node | 2.491 | 2.465 | 4.643 | 4.644 | 5.871 | 2.591 | 3.865 | 2.531 |
| 16 | Chromium | 2.700 | 2.900 | 5.400 | 5.400 | 5.800 | 2.900 | 4.700 | 2.700 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 5.000 | 3.000 |
| 16 | WebKit | 3.000 | 2.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.879 | 2.659 | 5.878 | 5.918 | 9.930 | 2.737 | 4.206 | 2.878 |
| 32 | Chromium | 3.200 | 3.200 | 6.400 | 6.450 | 9.500 | 3.200 | 4.500 | 3.150 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 96 | Node | 4.563 | 4.523 | 8.129 | 8.075 | 21.440 | 5.352 | 6.119 | 4.554 |
| 96 | Chromium | 4.650 | 4.700 | 8.000 | 8.000 | 19.950 | 5.700 | 6.300 | 4.550 |
| 96 | Firefox | 4.000 | 5.000 | 7.000 | 6.500 | 21.000 | 5.000 | 7.000 | 5.000 |
| 96 | WebKit | 4.500 | 5.000 | 6.000 | 6.000 | 21.000 | 6.000 | 6.000 | 4.000 |
| 0 to 15 | Node | 3.494 | 3.307 | 8.235 | 8.168 | 5.327 | 7.247 | 6.586 | 3.451 |
| 0 to 15 | Chromium | 3.100 | 3.300 | 7.900 | 7.900 | 5.250 | 6.700 | 6.100 | 3.100 |
| 0 to 15 | Firefox | 3.500 | 3.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 3.500 |
| 0 to 15 | WebKit | 4.000 | 3.000 | 8.000 | 8.000 | 5.000 | 7.500 | 5.000 | 3.500 |
| 48 | Node | 3.270 | 3.062 | 5.946 | 5.871 | 13.020 | 3.452 | 5.046 | 3.186 |
| 48 | Chromium | 3.200 | 3.200 | 6.100 | 6.150 | 11.700 | 3.400 | 5.200 | 3.200 |
| 48 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 12.000 | 3.000 | 6.500 | 3.000 |
| 48 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 12.000 | 4.000 | 4.000 | 3.000 |
| 80 | Node | 3.997 | 3.907 | 8.044 | 8.091 | 18.496 | 4.888 | 6.124 | 4.008 |
| 80 | Chromium | 4.450 | 4.100 | 8.750 | 8.850 | 18.500 | 6.050 | 7.400 | 4.600 |
| 80 | Firefox | 4.500 | 4.000 | 6.000 | 6.000 | 19.000 | 5.000 | 7.000 | 4.000 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 18.000 | 6.000 | 5.500 | 4.000 |
| 112 | Node | 4.834 | 4.676 | 8.393 | 8.489 | 24.056 | 6.191 | 6.600 | 4.789 |
| 112 | Chromium | 5.600 | 5.700 | 9.400 | 9.450 | 25.400 | 7.050 | 7.550 | 6.000 |
| 112 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 6.000 | 6.000 | 7.500 | 7.000 | 25.500 | 7.000 | 7.500 | 5.500 |
| 64 to 127 | Node | 5.189 | 4.842 | 8.616 | 8.367 | 23.188 | 10.079 | 9.888 | 4.911 |
| 64 to 127 | Chromium | 5.400 | 5.250 | 9.000 | 9.000 | 23.850 | 11.150 | 11.250 | 5.500 |
| 64 to 127 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 23.000 | 10.500 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 6.000 | 6.000 | 8.000 | 8.000 | 28.000 | 14.000 | 11.000 | 6.000 |
| 384 to 511 | Node | 13.052 | 12.045 | 14.218 | 14.325 | 79.029 | 23.416 | 20.266 | 13.117 |
| 384 to 511 | Chromium | 14.150 | 13.500 | 16.000 | 15.350 | 81.950 | 26.400 | 24.050 | 15.950 |
| 384 to 511 | Firefox | 13.000 | 14.000 | 14.000 | 14.000 | 93.000 | 23.000 | 22.000 | 13.000 |
| 384 to 511 | WebKit | 15.000 | 14.000 | 15.000 | 15.000 | 99.000 | 25.000 | 23.000 | 15.000 |
| 384 | Node | 11.139 | 9.385 | 11.347 | 11.353 | 65.568 | 15.954 | 14.803 | 11.167 |
| 384 | Chromium | 13.100 | 11.400 | 13.800 | 13.750 | 68.900 | 18.450 | 18.000 | 12.700 |
| 384 | Firefox | 11.000 | 11.000 | 12.000 | 12.000 | 58.500 | 17.000 | 16.000 | 11.000 |
| 384 | WebKit | 13.000 | 12.000 | 18.000 | 17.000 | 100.000 | 19.000 | 21.000 | 13.000 |
| 512 to 639 | Node | 16.834 | 15.405 | 18.654 | 18.649 | 99.719 | 28.182 | 24.001 | 16.804 |
| 512 to 639 | Chromium | 18.550 | 17.100 | 20.850 | 21.850 | 101.700 | 33.850 | 29.200 | 18.650 |
| 512 to 639 | Firefox | 16.000 | 17.000 | 18.000 | 18.000 | 108.500 | 29.500 | 27.000 | 16.000 |
| 512 to 639 | WebKit | 23.500 | 22.500 | 20.500 | 19.500 | 159.000 | 34.500 | 33.000 | 21.000 |
| 256 | Node | 9.718 | 7.605 | 9.535 | 9.534 | 44.828 | 11.182 | 10.684 | 9.516 |
| 256 | Chromium | 10.850 | 9.450 | 10.200 | 11.500 | 49.050 | 11.700 | 12.000 | 11.500 |
| 256 | Firefox | 9.000 | 10.000 | 10.000 | 10.000 | 50.000 | 12.000 | 12.000 | 10.000 |
| 256 | WebKit | 11.000 | 9.500 | 13.000 | 13.000 | 58.500 | 13.000 | 13.000 | 10.500 |
| 1024 to 1151 | Node | 22.491 | 21.904 | 25.882 | 26.701 | 191.112 | 47.983 | 40.619 | 23.137 |
| 1024 to 1151 | Chromium | 23.000 | 22.350 | 27.200 | 26.750 | 173.150 | 50.650 | 42.250 | 23.000 |
| 1024 to 1151 | Firefox | 25.000 | 26.000 | 28.000 | 28.000 | 213.500 | 50.000 | 46.000 | 25.000 |
| 1024 to 1151 | WebKit | 28.000 | 27.000 | 26.500 | 27.500 | 241.000 | 54.000 | 52.000 | 28.000 |
| 256 to 383 | Node | 12.006 | 10.756 | 12.305 | 12.332 | 59.386 | 18.555 | 16.585 | 11.416 |
| 256 to 383 | Chromium | 12.100 | 10.800 | 12.250 | 12.300 | 52.300 | 18.500 | 17.050 | 11.950 |
| 256 to 383 | Firefox | 12.000 | 13.000 | 12.000 | 12.000 | 63.000 | 19.000 | 17.000 | 12.000 |
| 256 to 383 | WebKit | 15.000 | 14.000 | 14.000 | 13.000 | 80.000 | 22.000 | 20.000 | 15.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | -27.5% | C | lead | yes | 26/0/0 | 0.080 | no |
| 128 | Chromium | -31.2% | AssemblyScript | lead | yes | 25/0/1 | 0.000 | no |
| 128 | Firefox | -33.3% | C, C++, AssemblyScript | lead | no | 20/4/2 | 0.000 | no |
| 128 | WebKit | -14.3% | C | lead | yes | 22/3/1 | 0.500 | no |
| 128 to 255 | Node | -12.9% | C | lead | yes | 26/0/0 | 0.294 | no |
| 128 to 255 | Chromium | -12.6% | C, C++ | lead | yes | 26/0/0 | 0.150 | no |
| 128 to 255 | Firefox | -18.2% | C, C++ | lead | yes | 22/3/1 | 0.000 | no |
| 128 to 255 | WebKit | -18.2% | C | lead | yes | 25/1/0 | 1.000 | yes |
| 112 to 143 | Node | -13.8% | C++ | lead | yes | 26/0/0 | 0.042 | no |
| 112 to 143 | Chromium | -10.6% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 112 to 143 | Firefox | -25.0% | C, C++ | lead | yes | 25/0/1 | 1.000 | no |
| 112 to 143 | WebKit | tie | C, C++ | lead | yes | 22/4/0 | 1.000 | yes |
| 0 to 127 | Node | +1.4% | C | lead | yes | 26/0/0 | 0.024 | no |
| 0 to 127 | Chromium | tie | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 127 | Firefox | -10.0% | C++ | lead | yes | 24/1/1 | 0.500 | no |
| 0 to 127 | WebKit | +11.1% | C, C++ | lead | yes | 26/0/0 | 1.000 | no |
| 64 | Node | +7.2% | AssemblyScript | lead | yes | 26/0/0 | 0.014 | no |
| 64 | Chromium | +1.3% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 64 | Firefox | tie | AssemblyScript | tie | yes | 9/12/5 | 0.000 | yes |
| 64 | WebKit | tie | C, C++, Zig | lead | yes | 17/8/1 | 0.000 | no |
| 192 | Node | -15.4% | C++ | lead | yes | 26/0/0 | 0.009 | no |
| 192 | Chromium | -23.2% | C | lead | yes | 24/1/1 | 0.050 | no |
| 192 | Firefox | -23.8% | C | lead | yes | 17/5/4 | 0.500 | yes |
| 192 | WebKit | -27.3% | C, C++ | lead | no | 17/9/0 | 0.000 | no |
| 240 to 271 | Node | -2.2% | C++ | lead | yes | 26/0/0 | 0.139 | no |
| 240 to 271 | Chromium | -3.9% | C++ | lead | yes | 23/0/3 | 0.150 | no |
| 240 to 271 | Firefox | -16.7% | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 240 to 271 | WebKit | -12.5% | C, C++ | lead | yes | 25/1/0 | 0.500 | no |
| 0 to 255 | Node | -11.8% | C | lead | yes | 26/0/0 | 0.052 | no |
| 0 to 255 | Chromium | -12.9% | C | lead | yes | 26/0/0 | 0.200 | no |
| 0 to 255 | Firefox | -25.0% | C, C++ | lead | yes | 26/0/0 | 1.000 | no |
| 0 to 255 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 16 | Node | +1.0% | AssemblyScript | lead | no | 19/0/7 | 0.041 | no |
| 16 | Chromium | -6.9% | AssemblyScript | lead | no | 17/4/5 | 0.000 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 1/5/20 | 0.000 | no |
| 16 | WebKit | +50.0% | AssemblyScript, Zig | tie | no | 8/14/4 | 0.000 | yes |
| 32 | Node | +8.3% | AssemblyScript | loss | yes | 7/0/19 | 0.041 | no |
| 32 | Chromium | tie | AssemblyScript | tie | no | 11/3/12 | 0.050 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 10/13/3 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 2/23/1 | 0.000 | yes |
| 96 | Node | +0.9% | AssemblyScript | lead | yes | 26/0/0 | 0.054 | no |
| 96 | Chromium | -1.1% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 96 | Firefox | -20.0% | AssemblyScript | lead | no | 16/9/1 | 1.000 | yes |
| 96 | WebKit | -10.0% | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.500 | no |
| 0 to 15 | Node | +5.6% | Rust | lead | yes | 26/0/0 | 0.066 | no |
| 0 to 15 | Chromium | -6.1% | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Firefox | +16.7% | Rust, Zig | lead | yes | 21/5/0 | 0.000 | no |
| 0 to 15 | WebKit | +33.3% | Rust, Zig | lead | yes | 26/0/0 | 0.500 | no |
| 48 | Node | +6.8% | AssemblyScript | lead | yes | 25/0/1 | 0.084 | no |
| 48 | Chromium | tie | AssemblyScript | lead | yes | 20/2/4 | 0.050 | no |
| 48 | Firefox | tie | AssemblyScript | tie | yes | 6/10/10 | 0.000 | yes |
| 48 | WebKit | tie | AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 80 | Node | +2.3% | AssemblyScript | lead | yes | 25/0/1 | 0.047 | no |
| 80 | Chromium | +8.5% | AssemblyScript | lead | yes | 26/0/0 | 0.150 | no |
| 80 | Firefox | +12.5% | AssemblyScript | lead | yes | 15/9/2 | 0.500 | yes |
| 80 | WebKit | tie | Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | +3.4% | AssemblyScript | lead | yes | 26/0/0 | 0.096 | no |
| 112 | Chromium | -1.8% | AssemblyScript | lead | yes | 26/0/0 | 0.400 | no |
| 112 | Firefox | tie | AssemblyScript | lead | yes | 19/5/2 | 0.000 | no |
| 112 | WebKit | tie | C++, AssemblyScript | lead | yes | 23/2/1 | 0.500 | no |
| 64 to 127 | Node | +7.2% | C++ | lead | yes | 26/0/0 | 0.278 | no |
| 64 to 127 | Chromium | +2.9% | C, C++ | lead | yes | 26/0/0 | 0.100 | no |
| 64 to 127 | Firefox | tie | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 384 to 511 | Node | +8.4% | C | lead | yes | 24/0/2 | 0.107 | no |
| 384 to 511 | Chromium | +4.8% | C++ | lead | no | 21/0/5 | 1.800 | yes |
| 384 to 511 | Firefox | -7.1% | C, C++ | lead | yes | 19/6/1 | 0.000 | no |
| 384 to 511 | WebKit | +7.1% | C, C++ | tie | yes | 12/12/2 | 0.000 | yes |
| 384 | Node | +18.7% | C | lead | yes | 25/0/1 | 0.027 | no |
| 384 | Chromium | +14.9% | C++ | lead | no | 18/1/7 | 0.400 | no |
| 384 | Firefox | tie | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 384 | WebKit | +8.3% | C++ | lead | yes | 26/0/0 | 1.000 | no |
| 512 to 639 | Node | +9.3% | C++ | lead | yes | 26/0/0 | 0.030 | no |
| 512 to 639 | Chromium | +8.5% | C | lead | yes | 26/0/0 | 1.000 | no |
| 512 to 639 | Firefox | -5.9% | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 512 to 639 | WebKit | +4.4% | C++ | loss | yes | 1/0/25 | 2.500 | no |
| 256 | Node | +27.8% | C++ | loss | no | 13/0/13 | 0.201 | yes |
| 256 | Chromium | +14.8% | C | loss | no | 12/1/13 | 1.300 | yes |
| 256 | Firefox | -10.0% | C, C++ | lead | yes | 21/5/0 | 1.000 | yes |
| 256 | WebKit | +15.8% | C, C++, AssemblyScript, Zig | lead | yes | 25/0/1 | 0.500 | no |
| 1024 to 1151 | Node | +2.7% | C | lead | yes | 25/0/1 | 0.819 | no |
| 1024 to 1151 | Chromium | +2.9% | C++ | lead | yes | 25/0/1 | 0.450 | no |
| 1024 to 1151 | Firefox | -3.8% | C, C++ | lead | yes | 24/1/1 | 0.000 | no |
| 1024 to 1151 | WebKit | +3.7% | C | loss | no | 8/6/12 | 1.000 | no |
| 256 to 383 | Node | +11.6% | C | lead | yes | 20/0/6 | 0.590 | yes |
| 256 to 383 | Chromium | +12.0% | C | lead | no | 16/2/8 | 0.150 | yes |
| 256 to 383 | Firefox | -7.7% | C, C++ | tie | no | 11/12/3 | 0.000 | yes |
| 256 to 383 | WebKit | +7.1% | C++ | loss | yes | 3/4/19 | 1.000 | no |

### Same binaries in a second run

Slop recorded **74/8/6** against the lowest peer median and **33/22/33** against bac82b8, in faster/equal/slower order. The peer result held in both schedules in 76 of 88 cases. In 14 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.431 | 7.373 | 6.925 | 6.876 | 26.878 | 6.935 | 7.071 | 5.473 |
| 128 | Chromium | 5.500 | 7.600 | 7.600 | 7.600 | 24.750 | 6.600 | 7.000 | 5.500 |
| 128 | Firefox | 6.000 | 8.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 6.000 |
| 128 | WebKit | 6.000 | 7.000 | 7.000 | 7.000 | 29.000 | 8.000 | 8.000 | 6.000 |
| 128 to 255 | Node | 8.235 | 9.299 | 10.590 | 10.579 | 37.697 | 13.735 | 12.890 | 8.226 |
| 128 to 255 | Chromium | 8.700 | 9.800 | 10.800 | 10.900 | 36.100 | 14.250 | 13.450 | 8.650 |
| 128 to 255 | Firefox | 8.000 | 11.000 | 10.000 | 10.000 | 39.000 | 14.000 | 13.000 | 8.000 |
| 128 to 255 | WebKit | 9.000 | 11.000 | 10.500 | 11.000 | 45.500 | 16.000 | 13.000 | 9.000 |
| 112 to 143 | Node | 5.793 | 6.739 | 9.112 | 9.105 | 27.324 | 11.336 | 10.299 | 5.801 |
| 112 to 143 | Chromium | 6.000 | 6.750 | 9.200 | 9.250 | 26.350 | 11.400 | 10.400 | 6.050 |
| 112 to 143 | Firefox | 6.000 | 7.000 | 7.000 | 7.000 | 28.000 | 12.000 | 11.000 | 6.000 |
| 112 to 143 | WebKit | 6.000 | 7.000 | 8.000 | 8.000 | 30.000 | 13.000 | 10.000 | 6.000 |
| 0 to 127 | Node | 4.095 | 4.060 | 7.549 | 7.550 | 16.108 | 8.724 | 8.731 | 4.095 |
| 0 to 127 | Chromium | 4.350 | 4.200 | 7.750 | 7.700 | 15.850 | 9.200 | 9.000 | 4.350 |
| 0 to 127 | Firefox | 5.000 | 5.000 | 6.500 | 6.000 | 17.000 | 9.000 | 9.000 | 4.500 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 7.000 | 7.000 | 17.000 | 11.000 | 8.000 | 4.500 |
| 64 | Node | 3.592 | 3.407 | 6.234 | 6.327 | 14.550 | 3.965 | 5.003 | 3.649 |
| 64 | Chromium | 3.700 | 3.800 | 5.750 | 5.700 | 13.800 | 5.000 | 5.200 | 3.700 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.500 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 15.500 | 5.000 | 5.000 | 4.000 |
| 192 | Node | 7.452 | 8.834 | 8.368 | 8.405 | 36.123 | 9.045 | 9.157 | 7.400 |
| 192 | Chromium | 7.600 | 9.850 | 8.700 | 8.700 | 33.200 | 9.300 | 9.300 | 7.650 |
| 192 | Firefox | 8.000 | 10.000 | 8.000 | 8.000 | 33.000 | 9.000 | 10.000 | 7.000 |
| 192 | WebKit | 8.000 | 11.000 | 9.000 | 9.000 | 42.000 | 10.000 | 10.000 | 8.000 |
| 240 to 271 | Node | 9.994 | 10.154 | 11.206 | 11.121 | 46.586 | 16.017 | 14.467 | 9.926 |
| 240 to 271 | Chromium | 10.000 | 10.250 | 11.100 | 11.300 | 43.250 | 16.100 | 14.900 | 10.500 |
| 240 to 271 | Firefox | 10.000 | 11.000 | 11.000 | 11.000 | 50.000 | 16.000 | 15.000 | 10.000 |
| 240 to 271 | WebKit | 11.000 | 12.000 | 12.000 | 12.000 | 58.000 | 17.000 | 15.000 | 11.000 |
| 0 to 255 | Node | 6.278 | 7.029 | 9.220 | 9.424 | 27.906 | 11.855 | 11.386 | 6.345 |
| 0 to 255 | Chromium | 6.200 | 6.850 | 8.900 | 8.900 | 24.950 | 11.300 | 10.800 | 6.200 |
| 0 to 255 | Firefox | 6.000 | 8.000 | 8.000 | 8.000 | 28.000 | 11.000 | 11.000 | 6.000 |
| 0 to 255 | WebKit | 7.000 | 7.500 | 9.000 | 9.000 | 31.500 | 14.000 | 11.000 | 7.000 |
| 16 | Node | 2.568 | 2.522 | 4.862 | 4.800 | 6.086 | 2.687 | 4.056 | 2.602 |
| 16 | Chromium | 2.600 | 2.700 | 4.950 | 5.000 | 5.400 | 2.700 | 4.400 | 2.600 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 4.500 | 3.000 |
| 16 | WebKit | 3.000 | 2.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 2.000 |
| 32 | Node | 2.989 | 2.741 | 6.031 | 6.195 | 10.037 | 2.845 | 4.361 | 3.002 |
| 32 | Chromium | 2.900 | 3.000 | 6.100 | 6.100 | 9.300 | 2.950 | 4.200 | 3.100 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 96 | Node | 4.438 | 4.369 | 7.792 | 7.749 | 20.869 | 5.322 | 5.908 | 4.412 |
| 96 | Chromium | 4.300 | 4.400 | 7.650 | 7.600 | 18.700 | 5.300 | 6.000 | 4.300 |
| 96 | Firefox | 4.000 | 5.000 | 7.000 | 7.000 | 21.000 | 5.000 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 6.000 | 6.000 | 21.000 | 6.500 | 6.000 | 4.000 |
| 0 to 15 | Node | 3.449 | 3.330 | 8.230 | 8.207 | 5.289 | 7.184 | 6.644 | 3.468 |
| 0 to 15 | Chromium | 3.200 | 3.200 | 7.900 | 7.900 | 5.200 | 6.750 | 6.050 | 3.100 |
| 0 to 15 | Firefox | 3.500 | 3.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 3.000 | 9.000 | 8.000 | 5.000 | 8.000 | 6.000 | 4.000 |
| 48 | Node | 3.275 | 3.120 | 6.083 | 6.082 | 12.950 | 3.523 | 5.139 | 3.272 |
| 48 | Chromium | 3.600 | 3.500 | 6.450 | 6.350 | 12.800 | 3.800 | 5.650 | 3.500 |
| 48 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 12.000 | 3.000 | 7.000 | 3.500 |
| 48 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 12.000 | 5.000 | 4.000 | 3.000 |
| 80 | Node | 3.912 | 3.794 | 7.767 | 7.785 | 17.671 | 4.754 | 5.977 | 3.893 |
| 80 | Chromium | 4.000 | 4.200 | 8.550 | 8.100 | 17.600 | 5.250 | 6.800 | 4.250 |
| 80 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 7.000 | 4.000 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 18.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.730 | 4.603 | 8.184 | 8.285 | 23.379 | 6.027 | 6.458 | 4.753 |
| 112 | Chromium | 5.500 | 5.150 | 8.950 | 8.700 | 24.550 | 5.950 | 7.050 | 5.350 |
| 112 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 24.500 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.965 | 4.962 | 8.464 | 8.468 | 22.208 | 10.234 | 9.866 | 4.955 |
| 64 to 127 | Chromium | 4.900 | 4.900 | 8.200 | 8.600 | 20.550 | 10.350 | 9.600 | 4.950 |
| 64 to 127 | Firefox | 5.000 | 6.000 | 7.000 | 7.000 | 23.000 | 11.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 23.000 | 12.000 | 9.000 | 5.000 |
| 384 to 511 | Node | 13.063 | 12.560 | 14.493 | 14.747 | 81.839 | 24.309 | 20.976 | 13.066 |
| 384 to 511 | Chromium | 13.850 | 13.000 | 15.250 | 15.450 | 75.800 | 25.600 | 21.900 | 14.050 |
| 384 to 511 | Firefox | 13.000 | 13.000 | 14.500 | 15.000 | 93.000 | 24.000 | 22.000 | 13.000 |
| 384 to 511 | WebKit | 14.000 | 14.000 | 15.000 | 15.000 | 96.000 | 25.000 | 22.000 | 14.000 |
| 384 | Node | 10.651 | 9.627 | 11.550 | 11.430 | 67.253 | 16.117 | 15.122 | 11.358 |
| 384 | Chromium | 11.650 | 10.450 | 12.600 | 12.850 | 62.300 | 17.600 | 16.450 | 11.550 |
| 384 | Firefox | 11.000 | 11.000 | 12.000 | 12.000 | 59.500 | 17.000 | 16.000 | 11.000 |
| 384 | WebKit | 11.000 | 10.000 | 15.000 | 14.000 | 82.000 | 16.000 | 17.000 | 11.000 |
| 512 to 639 | Node | 16.997 | 15.410 | 18.720 | 18.704 | 100.085 | 28.320 | 24.119 | 17.196 |
| 512 to 639 | Chromium | 17.200 | 16.700 | 19.900 | 20.400 | 96.500 | 30.450 | 26.350 | 17.300 |
| 512 to 639 | Firefox | 16.000 | 16.000 | 18.000 | 18.000 | 106.500 | 28.500 | 27.000 | 16.000 |
| 512 to 639 | WebKit | 19.000 | 19.000 | 17.000 | 17.000 | 124.000 | 29.500 | 27.000 | 19.500 |
| 256 | Node | 10.090 | 7.750 | 9.616 | 9.625 | 45.438 | 11.346 | 10.855 | 10.063 |
| 256 | Chromium | 10.350 | 8.900 | 10.200 | 10.200 | 43.600 | 12.400 | 11.450 | 10.300 |
| 256 | Firefox | 10.000 | 10.000 | 11.000 | 11.000 | 52.000 | 12.000 | 12.000 | 10.000 |
| 256 | WebKit | 10.000 | 9.000 | 12.000 | 12.000 | 53.000 | 11.500 | 12.000 | 10.000 |
| 1024 to 1151 | Node | 22.908 | 22.137 | 26.220 | 26.109 | 186.080 | 49.359 | 41.641 | 22.923 |
| 1024 to 1151 | Chromium | 23.200 | 21.850 | 26.300 | 26.850 | 175.150 | 51.600 | 43.550 | 23.550 |
| 1024 to 1151 | Firefox | 24.000 | 25.000 | 27.000 | 28.000 | 204.500 | 49.000 | 46.000 | 24.000 |
| 1024 to 1151 | WebKit | 26.000 | 25.000 | 26.000 | 26.000 | 227.500 | 51.000 | 49.000 | 26.000 |
| 256 to 383 | Node | 11.896 | 10.666 | 12.272 | 12.249 | 57.483 | 18.447 | 16.309 | 11.875 |
| 256 to 383 | Chromium | 12.150 | 10.900 | 12.200 | 12.300 | 53.150 | 18.600 | 17.450 | 11.500 |
| 256 to 383 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 62.500 | 19.000 | 17.000 | 12.000 |
| 256 to 383 | WebKit | 13.000 | 12.500 | 12.000 | 12.000 | 69.000 | 20.000 | 17.000 | 13.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | -26.3% | C++ | lead | yes | 26/0/0 | 0.049 | no |
| 128 | Chromium | -27.6% | AssemblyScript | lead | yes | 25/0/1 | 0.000 | no |
| 128 | Firefox | -25.0% | C, C++, AssemblyScript, Zig | lead | yes | 16/9/1 | 0.000 | no |
| 128 | WebKit | -14.3% | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 128 to 255 | Node | -11.4% | C++ | lead | yes | 26/0/0 | 0.011 | no |
| 128 to 255 | Chromium | -11.2% | C | lead | yes | 25/0/1 | 0.100 | no |
| 128 to 255 | Firefox | -27.3% | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 128 to 255 | WebKit | -18.2% | C | lead | yes | 23/3/0 | 0.500 | no |
| 112 to 143 | Node | -14.0% | C++ | lead | yes | 26/0/0 | 0.007 | no |
| 112 to 143 | Chromium | -11.1% | C | lead | yes | 26/0/0 | 0.050 | no |
| 112 to 143 | Firefox | -14.3% | C, C++ | lead | no | 15/11/0 | 0.000 | no |
| 112 to 143 | WebKit | -14.3% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 127 | Node | +0.9% | C | lead | yes | 26/0/0 | 0.001 | no |
| 0 to 127 | Chromium | +3.6% | C++ | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 127 | Firefox | tie | C++ | lead | yes | 26/0/0 | 0.500 | no |
| 0 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 64 | Node | +5.4% | AssemblyScript | lead | yes | 26/0/0 | 0.093 | no |
| 64 | Chromium | -2.6% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 64 | Firefox | tie | AssemblyScript | tie | yes | 12/9/5 | 0.000 | yes |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 23/2/1 | 0.000 | no |
| 192 | Node | -15.6% | C | lead | yes | 26/0/0 | 0.051 | no |
| 192 | Chromium | -22.8% | C, C++ | lead | yes | 25/0/1 | 0.050 | no |
| 192 | Firefox | -20.0% | C, C++ | tie | yes | 13/11/2 | 1.000 | yes |
| 192 | WebKit | -27.3% | C, C++ | lead | yes | 20/4/2 | 0.000 | no |
| 240 to 271 | Node | -1.6% | C++ | lead | yes | 26/0/0 | 0.086 | no |
| 240 to 271 | Chromium | -2.4% | C | lead | yes | 24/1/1 | 0.500 | no |
| 240 to 271 | Firefox | -9.1% | C, C++ | lead | yes | 24/1/1 | 0.000 | no |
| 240 to 271 | WebKit | -8.3% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 255 | Node | -10.7% | C | lead | yes | 26/0/0 | 0.204 | no |
| 0 to 255 | Chromium | -9.5% | C | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 255 | Firefox | -25.0% | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 0 to 255 | WebKit | -6.7% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 16 | Node | +1.8% | AssemblyScript | lead | no | 13/0/13 | 0.062 | no |
| 16 | Chromium | -3.7% | AssemblyScript | lead | no | 16/6/4 | 0.050 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 3/7/16 | 0.000 | no |
| 16 | WebKit | +50.0% | AssemblyScript, Zig | tie | no | 9/17/0 | 1.000 | yes |
| 32 | Node | +9.0% | AssemblyScript | loss | yes | 4/0/22 | 0.164 | yes |
| 32 | Chromium | -3.3% | AssemblyScript | lead | no | 13/3/10 | 0.200 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 2/16/8 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 6/20/0 | 0.000 | yes |
| 96 | Node | +1.6% | AssemblyScript | lead | yes | 26/0/0 | 0.044 | no |
| 96 | Chromium | -2.3% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 96 | Firefox | -20.0% | AssemblyScript | lead | no | 14/10/2 | 1.000 | yes |
| 96 | WebKit | tie | C, C++, Zig | lead | yes | 26/0/0 | 1.000 | yes |
| 0 to 15 | Node | +3.6% | Rust | lead | yes | 26/0/0 | 0.023 | no |
| 0 to 15 | Chromium | under 0.05% lower | Rust | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 15 | Firefox | +16.7% | Rust, Zig | lead | yes | 20/5/1 | 0.500 | no |
| 0 to 15 | WebKit | +33.3% | Rust | lead | yes | 26/0/0 | 1.000 | yes |
| 48 | Node | +5.0% | AssemblyScript | lead | yes | 26/0/0 | 0.003 | no |
| 48 | Chromium | +2.9% | AssemblyScript | lead | yes | 21/1/4 | 0.100 | no |
| 48 | Firefox | tie | AssemblyScript | tie | yes | 5/15/6 | 0.500 | yes |
| 48 | WebKit | tie | Zig | lead | yes | 24/2/0 | 0.000 | no |
| 80 | Node | +3.1% | AssemblyScript | lead | yes | 26/0/0 | 0.019 | no |
| 80 | Chromium | -4.8% | AssemblyScript | lead | yes | 25/0/1 | 0.450 | no |
| 80 | Firefox | tie | C, C++, AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 80 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | +2.7% | AssemblyScript | lead | yes | 26/0/0 | 0.101 | no |
| 112 | Chromium | +6.8% | AssemblyScript | lead | yes | 18/2/6 | 0.250 | no |
| 112 | Firefox | tie | AssemblyScript | lead | no | 15/5/6 | 0.000 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 24/2/0 | 0.000 | no |
| 64 to 127 | Node | +0.1% | C | lead | yes | 26/0/0 | 0.010 | no |
| 64 to 127 | Chromium | under 0.05% higher | C | lead | yes | 26/0/0 | 0.400 | no |
| 64 to 127 | Firefox | -16.7% | C, C++ | lead | yes | 22/4/0 | 0.000 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 384 to 511 | Node | +4.0% | C | lead | yes | 26/0/0 | 0.254 | no |
| 384 to 511 | Chromium | +6.5% | C | lead | yes | 22/0/4 | 0.200 | no |
| 384 to 511 | Firefox | tie | C | lead | yes | 21/4/1 | 0.500 | no |
| 384 to 511 | WebKit | tie | C, C++ | lead | yes | 21/4/1 | 0.000 | no |
| 384 | Node | +10.6% | C++ | lead | yes | 22/0/4 | 0.706 | no |
| 384 | Chromium | +11.5% | C | lead | yes | 19/2/5 | 0.250 | no |
| 384 | Firefox | tie | C, C++ | lead | yes | 22/4/0 | 0.000 | no |
| 384 | WebKit | +10.0% | C++ | lead | yes | 26/0/0 | 1.000 | no |
| 512 to 639 | Node | +10.3% | C++ | lead | yes | 25/0/1 | 0.199 | no |
| 512 to 639 | Chromium | +3.0% | C | lead | yes | 23/0/3 | 0.500 | no |
| 512 to 639 | Firefox | tie | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 512 to 639 | WebKit | tie | C, C++ | loss | yes | 0/1/25 | 0.500 | no |
| 256 | Node | +30.2% | C | loss | no | 12/0/14 | 0.027 | no |
| 256 | Chromium | +16.3% | C | loss | no | 13/0/13 | 0.050 | no |
| 256 | Firefox | tie | C, C++ | lead | yes | 19/6/1 | 0.000 | no |
| 256 | WebKit | +11.1% | AssemblyScript | lead | yes | 25/1/0 | 0.000 | no |
| 1024 to 1151 | Node | +3.5% | C++ | lead | yes | 26/0/0 | 0.111 | no |
| 1024 to 1151 | Chromium | +6.2% | C | lead | yes | 26/0/0 | 0.550 | no |
| 1024 to 1151 | Firefox | -4.0% | C | lead | yes | 24/2/0 | 1.000 | no |
| 1024 to 1151 | WebKit | +4.0% | C, C++ | tie | no | 12/3/11 | 0.000 | yes |
| 256 to 383 | Node | +11.5% | C++ | lead | yes | 25/0/1 | 0.023 | no |
| 256 to 383 | Chromium | +11.5% | C | lead | no | 15/2/9 | 0.650 | yes |
| 256 to 383 | Firefox | tie | C, C++ | tie | no | 14/11/1 | 0.000 | yes |
| 256 to 383 | WebKit | +4.0% | C, C++ | loss | yes | 1/5/20 | 0.000 | no |

## Controlled warmup in Node

| Bytes | Build | 128 first | 256 to 383 first | 128 first faster in pairs | Largest copy gap |
| --- | --- | --- | --- | --- | --- |
| 128 | Slop | 5.273 | 5.579 | 4 | 0.208 |
| 128 | Prior | 7.417 | 7.563 | 4 | 0.165 |
| 128 to 255 | Slop | 8.433 | 8.543 | 2 | 0.118 |
| 128 to 255 | Prior | 9.708 | 9.688 | 2 | 0.092 |
| 256 | Slop | 10.295 | 9.462 | 0 | 0.385 |
| 256 | Prior | 7.864 | 8.023 | 4 | 0.275 |
| 256 to 383 | Slop | 12.482 | 10.764 | 0 | 0.278 |
| 256 to 383 | Prior | 11.160 | 11.125 | 2 | 0.221 |
| 384 to 511 | Slop | 13.567 | 12.146 | 0 | 0.066 |
| 384 to 511 | Prior | 12.383 | 12.550 | 3 | 0.105 |

The [eight processes](history/inline-blocks/warmup/runs.json) ran 3,221,225,472 checks on CPU 26. The monitor recorded 63 observations. Flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased.

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1771 | 1363 | 1344 | 19 | 19 | 19 |
| Prior | 1554 | 1146 | 1024 | 11 | 11 | 11 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1771 | 1363 | 1344 | 19 | 19 | 19 |

### Optimized callers in separate processes

| Build | First bytes | Code bytes | Compares | Masks | Population counts | Byte subtractions | Listing hash |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 64 | 1344 | 19 | 19 | 19 | 0 | bd6f7754f2cb |
| Slop | 128 | 1344 | 19 | 19 | 19 | 0 | bd6f7754f2cb |
| Slop | 256 to 383 | 2920 | 57 | 25 | 25 | 32 | dbd0a64eae58 |
| Prior | 64 | 1024 | 11 | 11 | 11 | 0 | 9323dbdbe36f |
| Prior | 128 | 2616 | 49 | 17 | 17 | 32 | 84b7969b205f |
| Prior | 256 to 383 | 2616 | 49 | 17 | 17 | 32 | 84b7969b205f |
| C | 64 | 352 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 128 | 352 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 256 to 383 | 352 | 0 | 0 | 0 | 0 | fffb39505b22 |
| AssemblyScript | 64 | 760 | 4 | 4 | 4 | 0 | 406cb4bf01db |
| AssemblyScript | 128 | 760 | 4 | 4 | 4 | 0 | 406cb4bf01db |
| AssemblyScript | 256 to 383 | 760 | 4 | 4 | 4 | 0 | 406cb4bf01db |
| Zig | 64 | 1796 | 13 | 9 | 9 | 0 | 95b6e8ced54a |
| Zig | 128 | 1796 | 13 | 9 | 9 | 0 | 95b6e8ced54a |
| Zig | 256 to 383 | 1796 | 13 | 9 | 9 | 0 | 95b6e8ced54a |
| Rust | 64 | 1048 | 4 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 128 | 1048 | 4 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 256 to 383 | 1048 | 4 | 0 | 0 | 0 | 8ee24cee9e83 |

### After switching to the other workload

| Build | First bytes | Caller hash | Helper hash | Inlined |
| --- | --- | --- | --- | --- |
| Slop | 128 | bd6f7754f2cb | 08d424814ab2 | no |
| Slop | 256 to 383 | dbd0a64eae58 | 08d424814ab2 | yes |
| Prior | 128 | 84b7969b205f | 08d424814ab2 | yes |
| Prior | 256 to 383 | 84b7969b205f | 08d424814ab2 | yes |

## Direct export checks

Each engine checked 1,362,270 valid results and 70 expected traps across six modules.

| Program | Prior bytes | Slop bytes |
| --- | --- | --- |
| only | 1199 | 1416 |
| before | 1578 | 1795 |
| after | 1578 | 1795 |

## Inline lengths

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1146 | 1.0000 | 0 | 0 | 24 |
| Eight | 1173 | 0.9198 | 7 | 2 | 15 |
| Twelve | 1281 | 0.9181 | 8 | 1 | 15 |
| Fifteen | 1362 | 0.9024 | 12 | 2 | 10 |
| Fork | 1496 | 0.9119 | 11 | 4 | 9 |
| Peel | 1361 | 0.9645 | 9 | 6 | 9 |
| Bands | 1322 | 0.9941 | 8 | 7 | 9 |
| Copy | 1146 | 0.9892 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Eight | Twelve | Fifteen | Fork | Peel | Bands | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 7.608 | 5.530 | 5.445 | 5.514 | 5.325 | 5.456 | 5.677 | 7.625 |
| 128 | Chromium | 7.750 | 5.200 | 5.300 | 5.300 | 5.100 | 5.400 | 5.700 | 7.750 |
| 128 | Firefox | 9.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 7.000 | 9.000 |
| 128 | WebKit | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.500 | 7.000 |
| 128 to 255 | Node | 9.395 | 9.905 | 8.988 | 8.366 | 8.139 | 8.237 | 8.503 | 9.379 |
| 128 to 255 | Chromium | 9.800 | 9.950 | 9.100 | 8.400 | 8.200 | 8.300 | 8.450 | 9.700 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 9.000 | 9.000 | 9.000 | 10.000 | 11.000 |
| 128 to 255 | WebKit | 10.500 | 10.000 | 9.000 | 9.000 | 9.000 | 10.000 | 10.000 | 10.000 |
| 112 to 143 | Node | 6.873 | 5.961 | 5.907 | 5.968 | 5.889 | 6.150 | 6.375 | 6.867 |
| 112 to 143 | Chromium | 6.700 | 5.900 | 6.000 | 5.900 | 5.850 | 6.100 | 6.150 | 6.550 |
| 112 to 143 | Firefox | 8.000 | 7.000 | 7.000 | 7.000 | 7.000 | 7.000 | 7.500 | 7.000 |
| 112 to 143 | WebKit | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 7.000 | 7.000 | 7.000 |
| 0 to 127 | Node | 4.141 | 4.162 | 4.167 | 4.192 | 4.384 | 4.817 | 5.022 | 4.117 |
| 0 to 127 | Chromium | 4.000 | 4.100 | 4.000 | 4.100 | 4.300 | 4.900 | 4.750 | 4.100 |
| 0 to 127 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 | 5.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 |
| 64 | Node | 3.452 | 3.714 | 3.453 | 3.598 | 3.615 | 4.270 | 4.529 | 3.428 |
| 64 | Chromium | 3.700 | 3.600 | 3.700 | 3.500 | 3.700 | 4.550 | 3.750 | 3.750 |
| 64 | Firefox | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 5.000 | 5.000 | 4.000 |
| 64 | WebKit | 4.000 | 3.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 |
| 256 to 383 | Node | 11.153 | 11.853 | 11.774 | 11.458 | 11.651 | 11.742 | 11.751 | 10.867 |
| 256 to 383 | Chromium | 11.000 | 11.900 | 11.900 | 11.700 | 11.900 | 11.900 | 11.800 | 10.950 |
| 256 to 383 | Firefox | 13.000 | 12.000 | 13.000 | 13.000 | 13.000 | 12.500 | 13.000 | 13.000 |
| 256 to 383 | WebKit | 13.000 | 12.500 | 13.000 | 13.000 | 12.500 | 12.500 | 13.000 | 12.500 |

## Final vectors

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1146 | 1.0000 | 0 | 0 | 24 |
| Fifteen | 1362 | 0.9043 | 10 | 3 | 11 |
| Narrow | 1376 | 0.9160 | 9 | 2 | 13 |
| Always | 1350 | 0.9470 | 10 | 3 | 11 |
| Last | 1360 | 0.9373 | 10 | 4 | 10 |
| Jump | 1324 | 1.1756 | 1 | 14 | 9 |
| JumpLast | 1315 | 1.1623 | 2 | 15 | 7 |
| Copy | 1146 | 0.9799 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Fifteen | Narrow | Always | Last | Jump | JumpLast | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 7.287 | 5.318 | 5.201 | 6.129 | 5.661 | 7.493 | 6.901 | 7.222 |
| 128 | Chromium | 7.500 | 5.100 | 5.300 | 6.000 | 5.600 | 7.300 | 7.100 | 7.500 |
| 128 | Firefox | 8.000 | 6.000 | 6.000 | 6.500 | 6.000 | 7.000 | 7.000 | 8.000 |
| 128 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 9.000 | 9.000 | 6.000 |
| 128 to 255 | Node | 9.389 | 8.229 | 8.138 | 8.365 | 8.121 | 9.840 | 9.647 | 9.390 |
| 128 to 255 | Chromium | 9.400 | 8.250 | 8.100 | 8.300 | 8.200 | 9.900 | 9.650 | 9.400 |
| 128 to 255 | Firefox | 10.000 | 8.000 | 8.000 | 8.000 | 8.000 | 10.000 | 10.000 | 10.500 |
| 128 to 255 | WebKit | 10.000 | 9.000 | 9.000 | 9.000 | 9.000 | 16.000 | 16.000 | 10.000 |
| 112 to 143 | Node | 6.888 | 5.932 | 5.927 | 5.924 | 5.967 | 7.282 | 7.138 | 6.723 |
| 112 to 143 | Chromium | 6.500 | 5.750 | 5.900 | 5.800 | 5.800 | 7.200 | 7.250 | 6.500 |
| 112 to 143 | Firefox | 7.000 | 6.000 | 6.500 | 6.000 | 6.000 | 7.000 | 8.000 | 7.000 |
| 112 to 143 | WebKit | 7.000 | 6.500 | 6.000 | 6.000 | 7.000 | 9.000 | 10.000 | 7.000 |
| 0 to 127 | Node | 4.051 | 4.120 | 4.179 | 4.213 | 4.287 | 4.986 | 4.934 | 4.068 |
| 0 to 127 | Chromium | 4.000 | 4.100 | 4.100 | 4.100 | 4.200 | 5.000 | 4.950 | 4.050 |
| 0 to 127 | Firefox | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 4.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 6.500 | 7.000 | 4.000 |
| 64 | Node | 3.384 | 3.624 | 3.493 | 4.234 | 4.226 | 5.168 | 4.413 | 3.392 |
| 64 | Chromium | 3.650 | 3.550 | 3.650 | 4.100 | 3.800 | 5.400 | 4.700 | 3.650 |
| 64 | Firefox | 4.000 | 3.500 | 4.000 | 4.500 | 4.000 | 5.000 | 5.000 | 4.000 |
| 64 | WebKit | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 6.000 | 6.000 | 3.000 |
| 256 to 383 | Node | 10.630 | 11.755 | 11.111 | 11.229 | 11.116 | 11.834 | 11.090 | 10.620 |
| 256 to 383 | Chromium | 10.800 | 11.800 | 11.400 | 11.300 | 11.600 | 11.750 | 11.350 | 10.700 |
| 256 to 383 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.500 | 13.000 | 12.000 |
| 256 to 383 | WebKit | 12.500 | 13.000 | 12.500 | 13.000 | 13.000 | 13.000 | 12.500 | 12.500 |

## Branch order

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1146 | 1.0000 | 0 | 0 | 24 |
| Fifteen | 1362 | 0.9300 | 9 | 5 | 10 |
| High | 1359 | 0.9382 | 10 | 4 | 10 |
| Low | 1359 | 0.9290 | 10 | 2 | 12 |
| First | 1362 | 0.9353 | 9 | 2 | 13 |
| Full | 1359 | 0.9730 | 10 | 5 | 9 |
| Outside | 1363 | 0.9278 | 10 | 1 | 13 |
| Copy | 1146 | 1.0006 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Fifteen | High | Low | First | Full | Outside | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 7.207 | 5.153 | 5.464 | 5.317 | 5.252 | 5.558 | 5.330 | 7.209 |
| 128 | Chromium | 7.600 | 5.200 | 5.600 | 5.300 | 5.450 | 5.650 | 5.350 | 7.700 |
| 128 | Firefox | 8.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 8.000 |
| 128 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 128 to 255 | Node | 9.261 | 8.138 | 8.426 | 8.372 | 8.108 | 8.216 | 8.128 | 9.259 |
| 128 to 255 | Chromium | 9.750 | 8.450 | 8.750 | 8.600 | 8.700 | 8.500 | 8.450 | 9.750 |
| 128 to 255 | Firefox | 10.500 | 8.000 | 8.500 | 8.500 | 8.000 | 8.500 | 8.000 | 11.000 |
| 128 to 255 | WebKit | 10.500 | 9.000 | 9.000 | 9.000 | 9.000 | 8.500 | 9.000 | 11.000 |
| 112 to 143 | Node | 6.710 | 5.792 | 5.968 | 6.010 | 5.996 | 5.940 | 5.781 | 6.713 |
| 112 to 143 | Chromium | 6.550 | 5.900 | 6.250 | 6.050 | 6.200 | 6.150 | 6.050 | 6.700 |
| 112 to 143 | Firefox | 7.000 | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 7.000 | 7.000 |
| 112 to 143 | WebKit | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 7.000 |
| 0 to 127 | Node | 4.045 | 4.112 | 4.312 | 4.301 | 4.113 | 4.571 | 4.082 | 4.035 |
| 0 to 127 | Chromium | 4.100 | 4.100 | 4.250 | 4.100 | 4.300 | 4.600 | 4.150 | 4.000 |
| 0 to 127 | Firefox | 5.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.500 | 4.000 | 5.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 |
| 64 | Node | 3.375 | 3.550 | 4.148 | 3.961 | 3.599 | 4.117 | 3.560 | 3.384 |
| 64 | Chromium | 3.650 | 3.800 | 3.700 | 3.650 | 3.700 | 4.200 | 3.650 | 3.700 |
| 64 | Firefox | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 |
| 64 | WebKit | 3.000 | 4.000 | 4.000 | 3.500 | 4.000 | 5.000 | 4.000 | 3.000 |
| 256 to 383 | Node | 10.627 | 11.756 | 10.829 | 11.048 | 11.135 | 11.718 | 11.471 | 10.624 |
| 256 to 383 | Chromium | 10.950 | 12.000 | 11.600 | 11.900 | 11.900 | 11.700 | 12.050 | 10.700 |
| 256 to 383 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 11.000 | 11.000 | 12.000 |
| 256 to 383 | WebKit | 13.000 | 13.000 | 12.000 | 13.000 | 12.000 | 12.500 | 13.000 | 12.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/inline-blocks/probes/runs.json) | 26 | 4,026,531,840 | 93 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [tails](history/inline-blocks/tails/runs.json) | 26 | 4,026,531,840 | 87 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [order](history/inline-blocks/order/runs.json) | 26 | 4,026,531,840 | 91 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/inline-blocks/compiled/runs.json) | 26 | 23,622,320,128 | 630 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [repeat](history/inline-blocks/repeat/runs.json) | 26 | 23,622,320,128 | 606 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

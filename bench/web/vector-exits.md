# Short vector exits and delayed alignment

Metal Lang now recognizes complete fields of one to four vectors in a checked `countbyte` loop. Its specialized long counter waits until 2,048 bytes to align the input. Across 30 workloads on Node, Chromium, Firefox and WebKit, the geometric mean time fell **2.1% and 2.2%** against [c9733e0](reduction.md). Metal Lang improved in 21 cases and regressed in six after checking both orders and the duplicate binaries. The other 93 results were tied or uncertain.

Against the fastest of C, C++, Rust, AssemblyScript and Zig, Metal Lang led in **95 of 120 cases** with no repeatable loss. There were **25 ties or uncertain results**. Two WebKit blocks had changes in host power settings. Excluding WebKit entirely leaves 74 leads and 16 unresolved results in 90 cases. Time fell 2.6% and 2.9% against c9733e0 on those three engines. Requiring the extra WebKit run to agree leaves **93 leads and 27 unresolved cases** overall. These findings cover one loop on one machine.

## What changed in the four previous losses?

- **Node, 16 bytes.** Metal Lang took 2.392 and 2.429 ms per batch. AssemblyScript took 2.615 and 2.730. The lead held in both orders of both runs.
- **Node, 32 bytes.** Metal Lang’s two pooled medians were faster, but its second margin of 0.190 ms was smaller than the 0.226 ms gap between duplicate drivers. The peer result remains uncertain.
- **Firefox, 16 bytes.** AssemblyScript won the first comparison, 2 ms to 3. The repeat tied at 2 ms. The one-millisecond timer steps leave little resolution at this scale.
- **WebKit, 512 to 639 bytes.** Metal Lang took 15.5 and 16 ms versus 17 and 18 for C and C++. The extra WebKit run measured 15 ms for Metal Lang, 19 for c9733e0 and 17 for C and C++.

The old 88 cases took 1.6% and 1.9% less time against c9733e0. The 32 new ones took 3.6% and 3.1% less. The probes included 52 of the final 120 cases. The other 68 took 1.5% and 0.7% less in the pooled comparison, but ran slightly slower in the normal order of both runs.

**Regressions matter for mixed lengths.** The workload stepping from 16 to 128 bytes in increments of 16 took 7.1% and 10.1% longer on Node, and about 10% longer on Chromium. The other four repeatable losses were 8 to 39 bytes on Node and 48, 128 and 0 to 127 on Chromium. For WebKit at 16 bytes the pooled medians rose from 2 to 3 ms in both runs, but the reversed order of the first run tied.

## Why check for whole vectors?

In the [previous comparison](reduction.md), AssemblyScript led at 16 and 32 bytes in Node and at 16 bytes in Firefox. Its [row loop](scan_rows.ts) calls a [counter](count.ts) that takes a mask and a population count for each complete vector. The Wasm uses 32-bit offsets. Node optimized the loop into four copies of the comparison sequence in a 760-byte caller. Metal Lang used the same vector operations, but a 16-byte result still went through a check for a second vector and a suffix test.

The [Metal Lang compiler](../../src/wasm_stream.s) checks the length, start and byte value before the first load. Where a loop can take either the short or long path, the short vector arm now tests `((length - 16) & ~48) == 0` on the original 64-bit length. That clears just bits 4 and 5 of the difference. The only accepted lengths are 16, 32, 48 and 64. Each vector contributes a 16-bit match mask. Its population count adds to a running total. After one, two or three vectors, an equality branch can return that total. The fourth vector always finishes the field.

All other lengths keep the previous paths. If a length mask or a small buffer rules out a long count, Metal Lang still emits just the bounded short code. The [Lean proofs](../../proofs/WasmCount.lean) check the selector, each load bound and the lack of a remainder. They model the arithmetic. The [compiler tests](../../tests/wasm_fixed.mjs) check the emitted instructions, results and traps, including high bits that would disappear in a 32-bit length test.

## Why wait to align?

The other earlier loss was to C and C++ on WebKit at 512 to 639 bytes. Clang compiled the [same C source](count_matched.c) in both languages. Its Wasm assembly and binary test for 512 before aligning. The counter handles leftover groups of 64 and 16 with masks. In Node, the 352-byte row caller calls a separate 2,968-byte function. That function contains a compare against 512, 24 packed byte subtractions and 27 population counts. The [diagnostic record](history/vector-exits/compiled/diagnostics.json) includes its normalized instructions alongside the callers.

Metal Lang’s [specialized counter](../../tools/wasm_ops.py) uses a different tail. Consider a 512-byte field starting one byte past a 16-byte boundary. Counting 15 bytes up front leaves 497 bytes. After three 128-byte steps, that leaves seven complete vectors and a one-byte suffix. Four unaligned steps would cover the entire field. Metal Lang now waits until 2,048 bytes before counting a prefix. At that point even a 15-byte prefix leaves at least 15 complete steps. The general helper retains its 512-byte threshold.

In the optimized Node caller, one 64-bit `testq` selects the new short cases using the existing difference from 16. The long path compares the checked length with `0x800`. The caller grew from 2,968 to 3,096 instruction bytes. The timed Wasm driver grew from 1,378 to 1,488 bytes. Of the 25 Wasm modules in the offline SDK, only `columns-chunks-vector.wasm` changed, from 2,240 to 2,350 bytes.

## How the code was chosen

Each probe kept the original row body apart from the count changes. It used an identical Prior and Copy, seven measured rounds per order and two opposite orders on each engine. A faster or slower result requires the same direction in both orders and a difference between pooled medians larger than the duplicate gap. The time ratios include every case.

1. [Early exits](exit_probes.py) branch past the suffix on an exact vector boundary. One, Pair, Four, Eight and Every add checks after the first 1, 2, 4, 8 or all 15 possible vectors. Narrow checks two with 32-bit lengths after the bounds check. Pair had seven gains and twelve losses.
2. [Whole vectors](exit_bands.py) tries a separate test before the range dispatch. Single handles 16. Separate and Reverse test 16 and 32 in opposite orders. Band2, Band4 and Band8 recognize the first two, four or eight vector lengths with one mask. These early probes rely on this source’s bounds for start and key. Band4 had eight gains and seven losses.
3. [Alignment](exit_align.py) tries 384, 640, 768, 1,024 and 2,048 bytes against the existing 512. Off omits the prefix. Off won 21 cases but lost seven. Twice, at 2,048, won 14, lost none and had the lowest time ratio in this group.
4. [Combined changes](exit_groups.py) keeps the later threshold. Early adds one exit. Outside and Inside test four vector widths before or after the range dispatch. LowBits recognizes 16, 32 and 48 without subtracting 16, and Wrap uses 32-bit tests inside the checked range. Inside had the lowest time ratio, 0.9524, with 13 gains and five losses. The [compiled comparison](exit_runs.py) requires Metal Lang to match Inside byte for byte.

The [driver test](test_spans.mjs) checked 60,337,536 results on 28 distinct drivers against a scalar count at all 16 offsets. This includes every short match pattern below 16 bytes, every length through 645, alignment thresholds, chunk boundaries, all-match data and an input ending at capacity. The [direct export checks](exit_diagnostics.py) also run six modules per engine, including mixed uses of the general helper.

## What the times include

The [harness](scan_rows.js) times 1,048,576 rows in resident memory. Each [row](scan_rows.kn) computes its start, length and key, counts matching bytes and stores a 32-bit result. These fields overlap. The time applies to repeatedly scanning resident data. Compilation, setup, input and output verification, I/O and worker transfer are outside the timer. Every invocation checks all results and checks that the input stayed unchanged.

All workloads use 16 start offsets and 256 keys. The raw label `aligned` means 64 bytes at all offsets. The 0 to 255 byte workload shares one bit between length and key. The new stepped workloads use the same mask arithmetic with strides of 16. For each schedule the harness shuffles the drivers with the same seed, runs three warmups and takes 13 measured rounds. The second schedule reverses engine, workload and creation order. The repeat reloads the same driver bytes. The original Wasm and the timed drivers for Prior and the five peers must match the [previous manifest](history/reduction/compiled/builds.json).

Times are median milliseconds per batch. For a lead or loss, each schedule and the pooled timings must agree in both runs. In each run the pooled difference must exceed the larger gap between identical drivers, Metal Lang versus Copy or C versus C++. The fastest peer can change by schedule. The paired column compares each round with the peer having the lowest pooled median. The column labeled **Both orders** checks agreement within a run. The [Node warmup control](exit_warmup.py) holds the measured order fixed in four pairs of fresh processes. Only the introductory workload changes within a pair.

These are observations on one x86-64 Linux host with other work running. The sample tables include host pressure and throttle flags. Browser timers sometimes round short batches to whole milliseconds. Duplicate gaps do not establish statistical significance. No host acceptance test ran. Other processors, browser releases, larger working sets and other language implementations remain untested here.

## Checking the profile change

During the first reversed WebKit block, the host reported a switch from performance to power saver at sample 668, then back at 680. During the normal WebKit block of the repeat, the profile switched at 479 and returned at 482. CPU policy and platform also changed both times. The [observation windows](history/vector-exits/review/windows.json) map samples to engine blocks. They cannot identify individual affected fields. The published two-run tables retain both entire blocks.

The [additional run](exit_review.py) uses the same binaries, workloads, salts, order and verification for both WebKit schedules in fresh processes. It was added after observing the change. The sensitivity table shows how many of the original WebKit leads and losses also pass the duplicate and order checks in this third run. It cannot turn an unresolved result into a lead. The timings and host flags are separate from the first two comparisons.

The additional run recorded no power profile change. It still flagged CPU and I/O pressure and a rising CPU throttle counter. Of 21 WebKit leads over the fastest peer in the two full runs, 19 held in the extra check. The margins at 128 and 2,032 to 2,063 bytes fell within the copy gap. The latter also changed direction or tied in one order.

## Reproduce

Use the [web toolchain](README.md) with the versions in the [build manifest](history/vector-exits/compiled/builds.json). To check the archived results, run these commands from the repository root at the revision that introduced this study. They do not retime any code.

```sh
(cd bench/web/history/vector-exits && sha256sum -c SHA256SUMS)
python3 bench/web/exit_report.py
python3 bench/web/test_exit_runs.py
make -j1 metallang wasm-proofs
python3 tools/wasm_ops.py --check
KERN_WABT=1 node tests/wasm_fixed.mjs
```

To rebuild the drivers on a matching host, set `TMPDIR` to a directory on disk. The reference compiler comes from c9733e0. GNU Binutils 2.47 embeds paths in debug sections, so these compiler hashes omit debug information. The timed compiler used dd7c940 plus the Wasm changes. The combined build through 0178c56 reproduced the entire manifest.

| Input | SHA-256 |
| --- | --- |
| c9733e0 compiler | `01c61d51888b709cd80b200a3fb3ef83bf482a4db60ca07ff196d6509da693b2` |
| Timed compiler | `90b71cd3160c2914e5a5ca01902762fe1f572f08153e2812693c9b1c8b7f1a92` |
| Combined compiler | `5101a822772ca2a95230b5a20baa0e70e9038b7b0dcb9756cbcb4918d0028210` |
| Metal Lang CLI help with final newline | `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a` |
| Metal Lang Web SDK | `2b3418892d8e3f44d741c420f6f657028286ceddfb73ead319b119135ec625a5` |

```sh
out="$PWD/build/web-bench/vector-exits"
mkdir -p "$out/src-c9733e0" "$out/probes"
git archive c9733e0 Makefile src native | tar -xf - -C "$out/src-c9733e0"
make -j1 -C "$out/src-c9733e0" slop
cp "$out/src-c9733e0/slop" "$out/c9733e0"
objcopy --strip-debug "$out/c9733e0" "$out/prior-stripped"
objcopy --strip-debug slop "$out/slop-stripped"
./slop --help >"$out/cli.txt" 2>&1 || test $? = 1
sha256sum "$out/prior-stripped" "$out/slop-stripped" "$out/cli.txt" docs/downloads/slop-web.zip
python3 tools/web_sdk.py --check
python3 bench/web/exit_runs.py
python3 bench/web/exit_diagnostics.py
python3 bench/web/exit_report.py --rebuilt
node bench/web/test_spans.mjs vector-exits
```

To collect independent samples, set `cpu` to an available logical CPU and leave another available for observations. The last command reads the local samples and checks that the inputs, driver identities and diagnostic records match. It does not require identical times.

```sh
python3 bench/web/exit_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/exit_bands.py --cpu "$cpu"
python3 bench/web/exit_align.py --cpu "$cpu"
python3 bench/web/exit_groups.py --cpu "$cpu"
python3 bench/web/exit_runs.py --cpu "$cpu"
python3 bench/web/exit_runs.py --cpu "$cpu" --repeat
python3 bench/web/exit_warmup.py --cpu "$cpu"
python3 bench/web/exit_review.py --cpu "$cpu"
python3 bench/web/exit_diagnostics.py
python3 bench/web/exit_report.py --input "$out" --rebuilt
```

The compiled directory contains the peer assembly, Wasm, disassemblies and Node listings. The [web report](report.py) checks the [checksums](history/vector-exits/SHA256SUMS) and regenerates every table below from the archived files.

<!-- vector-exits results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

Both schedules must agree in both runs. In each run the difference between pooled medians must exceed the copy gap. Other results include ties and small or inconsistent differences.

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| Below 128 | c9733e0 | 7 | 2 | 31 |
| Below 128 | Fastest peer | 27 | 0 | 13 |
| 128 to 255 only | c9733e0 | 1 | 1 | 10 |
| 128 to 255 only | Fastest peer | 7 | 0 | 5 |
| Across a boundary | c9733e0 | 0 | 0 | 12 |
| Across a boundary | Fastest peer | 11 | 0 | 1 |
| At least 256 | c9733e0 | 5 | 0 | 19 |
| At least 256 | Fastest peer | 23 | 0 | 1 |
| New short mixes | c9733e0 | 3 | 3 | 10 |
| New short mixes | Fastest peer | 12 | 0 | 4 |
| New long fields | c9733e0 | 5 | 0 | 11 |
| New long fields | Fastest peer | 15 | 0 | 1 |
| Previous workloads | c9733e0 | 13 | 3 | 72 |
| Previous workloads | Fastest peer | 68 | 0 | 20 |
| All new workloads | c9733e0 | 8 | 3 | 21 |
| All new workloads | Fastest peer | 27 | 0 | 5 |
| Probed lengths | c9733e0 | 15 | 3 | 34 |
| Probed lengths | Fastest peer | 39 | 0 | 13 |
| Other lengths | c9733e0 | 6 | 3 | 59 |
| Other lengths | Fastest peer | 56 | 0 | 12 |
| All | c9733e0 | 21 | 6 | 93 |
| All | Fastest peer | 95 | 0 | 25 |

The first six groups partition all 120 cases. The next two compare the original 88 cases and the 32 added here. The last split groups lengths by whether a probe timed them.

### Repeatable losses in milliseconds per batch

| Against | Bytes | Engine | First Slop | First best | Build | Repeat Slop | Repeat best | Build |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| c9733e0 | 128 | Chromium | 5.900 | 5.450 | Prior | 5.750 | 5.500 | Prior |
| c9733e0 | 0 to 127 | Chromium | 4.300 | 4.200 | Prior | 4.600 | 4.400 | Prior |
| c9733e0 | 48 | Chromium | 3.400 | 3.200 | Prior | 3.500 | 3.300 | Prior |
| c9733e0 | 16 to 128 by 16 | Node | 4.137 | 3.864 | Prior | 4.498 | 4.084 | Prior |
| c9733e0 | 16 to 128 by 16 | Chromium | 4.300 | 3.900 | Prior | 4.400 | 4.000 | Prior |
| c9733e0 | 8 to 39 | Node | 3.262 | 3.155 | Prior | 3.392 | 3.232 | Prior |

### Time ratios against c9733e0

Each case contributes equally to the geometric mean of Slop time divided by prior time. Below one means less time. Pooled columns use all rounds in that run. Normal and reversed columns use each order separately. All cases are included.

| Fields | Cases | First pooled | Normal | Reversed | Repeat pooled | Normal | Reversed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Below 128 | 40 | 0.9833 | 0.9718 | 0.9776 | 0.9749 | 0.9799 | 0.9572 |
| 128 to 255 only | 12 | 1.0082 | 1.0271 | 1.0086 | 1.0015 | 1.0084 | 0.9867 |
| Across a boundary | 12 | 1.0112 | 1.0078 | 1.0033 | 1.0027 | 1.0218 | 1.0030 |
| At least 256 | 24 | 0.9615 | 0.9698 | 0.9694 | 0.9706 | 0.9683 | 0.9724 |
| New short mixes | 16 | 0.9520 | 0.9752 | 0.9749 | 0.9640 | 1.0130 | 0.9607 |
| New long fields | 16 | 0.9763 | 0.9793 | 0.9760 | 0.9750 | 0.9730 | 0.9683 |
| Previous workloads | 88 | 0.9844 | 0.9835 | 0.9830 | 0.9811 | 0.9861 | 0.9715 |
| All new workloads | 32 | 0.9641 | 0.9773 | 0.9755 | 0.9695 | 0.9928 | 0.9645 |
| Probed lengths | 52 | 0.9716 | 0.9566 | 0.9623 | 0.9581 | 0.9629 | 0.9419 |
| Other lengths | 68 | 0.9846 | 1.0015 | 0.9955 | 0.9934 | 1.0075 | 0.9914 |
| All | 120 | 0.9789 | 0.9818 | 0.9810 | 0.9780 | 0.9879 | 0.9696 |

### Results by width

The first two counts use just the pooled medians against c9733e0 in the two runs. The peer columns also require both schedules and both copy checks.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 128 | 0 | 2 | 3 | 0 | 1 |
| 128 to 255 | 0 | 0 | 2 | 0 | 2 |
| 112 to 143 | 0 | 1 | 4 | 0 | 0 |
| 0 to 127 | 0 | 2 | 4 | 0 | 0 |
| 64 | 2 | 0 | 3 | 0 | 1 |
| 192 | 1 | 1 | 2 | 0 | 2 |
| 240 to 271 | 0 | 2 | 4 | 0 | 0 |
| 0 to 255 | 0 | 0 | 3 | 0 | 1 |
| 16 | 2 | 1 | 2 | 0 | 2 |
| 32 | 2 | 0 | 0 | 0 | 4 |
| 96 | 0 | 1 | 3 | 0 | 1 |
| 0 to 15 | 0 | 1 | 3 | 0 | 1 |
| 48 | 2 | 1 | 2 | 0 | 2 |
| 80 | 1 | 1 | 4 | 0 | 0 |
| 112 | 1 | 1 | 2 | 0 | 2 |
| 64 to 127 | 0 | 2 | 4 | 0 | 0 |
| 384 to 511 | 1 | 0 | 4 | 0 | 0 |
| 384 | 1 | 0 | 4 | 0 | 0 |
| 512 to 639 | 4 | 0 | 4 | 0 | 0 |
| 256 | 0 | 0 | 4 | 0 | 0 |
| 1024 to 1151 | 2 | 1 | 4 | 0 | 0 |
| 16 or 32 | 3 | 0 | 2 | 0 | 2 |
| 16 to 64 by 16 | 2 | 0 | 3 | 0 | 1 |
| 16 to 128 by 16 | 0 | 2 | 3 | 0 | 1 |
| 8 to 39 | 0 | 2 | 4 | 0 | 0 |
| 768 to 895 | 4 | 0 | 4 | 0 | 0 |
| 2032 to 2063 | 2 | 1 | 4 | 0 | 0 |
| 2048 | 2 | 2 | 3 | 0 | 1 |
| 2048 to 2175 | 3 | 1 | 4 | 0 | 0 |
| 256 to 383 | 1 | 0 | 3 | 0 | 1 |
| Total | 36 | 25 | 95 | 0 | 25 |

### Order effects on the six previous long workloads

Each cell gives the Slop and c9733e0 medians in milliseconds per batch. The normal schedule starts at 128 bytes and the reversed schedule starts at 256 to 383 bytes.

| Bytes | Engine | First normal | First reversed | Repeat normal | Repeat reversed |
| --- | --- | --- | --- | --- | --- |
| 256 to 383 | Node | 10.415 / 10.414 | 11.557 / 11.524 | 11.079 / 10.969 | 10.453 / 10.463 |
| 256 to 383 | Chromium | 11.000 / 11.100 | 11.300 / 11.200 | 12.000 / 11.800 | 11.500 / 11.400 |
| 256 to 383 | Firefox | 11.000 / 11.000 | 11.000 / 11.000 | 11.000 / 11.000 | 11.000 / 10.000 |
| 256 to 383 | WebKit | 12.000 / 12.000 | 12.000 / 11.000 | 12.000 / 12.000 | 13.000 / 12.000 |
| 384 to 511 | Node | 11.660 / 11.670 | 11.975 / 11.953 | 12.262 / 12.015 | 12.341 / 12.424 |
| 384 to 511 | Chromium | 12.300 / 12.400 | 12.600 / 12.700 | 12.500 / 12.700 | 13.400 / 13.000 |
| 384 to 511 | Firefox | 12.000 / 12.000 | 12.000 / 13.000 | 12.000 / 12.000 | 12.000 / 12.000 |
| 384 to 511 | WebKit | 14.000 / 13.000 | 15.000 / 15.000 | 14.000 / 15.000 | 15.000 / 14.000 |
| 384 | Node | 9.228 / 9.231 | 9.562 / 9.454 | 10.812 / 10.363 | 9.583 / 10.280 |
| 384 | Chromium | 9.600 / 9.700 | 9.900 / 9.900 | 9.600 / 9.700 | 10.400 / 10.200 |
| 384 | Firefox | 9.000 / 10.000 | 10.000 / 11.000 | 10.000 / 10.000 | 10.000 / 10.000 |
| 384 | WebKit | 10.000 / 10.000 | 11.000 / 10.000 | 10.000 / 10.000 | 11.000 / 10.000 |
| 512 to 639 | Node | 13.241 / 16.071 | 13.519 / 16.472 | 13.662 / 16.255 | 13.632 / 16.387 |
| 512 to 639 | Chromium | 13.900 / 15.500 | 14.500 / 15.700 | 14.100 / 15.700 | 14.600 / 16.700 |
| 512 to 639 | Firefox | 13.000 / 14.000 | 16.000 / 16.000 | 14.000 / 15.000 | 14.000 / 15.000 |
| 512 to 639 | WebKit | 15.000 / 19.000 | 16.000 / 20.000 | 16.000 / 20.000 | 16.000 / 20.000 |
| 256 | Node | 7.796 / 7.807 | 8.005 / 7.989 | 8.143 / 8.188 | 7.992 / 8.044 |
| 256 | Chromium | 8.400 / 8.400 | 8.800 / 8.800 | 8.400 / 8.300 | 9.100 / 9.200 |
| 256 | Firefox | 8.000 / 8.000 | 9.000 / 9.000 | 8.000 / 8.000 | 8.000 / 9.000 |
| 256 | WebKit | 9.000 / 8.000 | 9.000 / 10.000 | 9.000 / 9.000 | 9.000 / 9.000 |
| 1024 to 1151 | Node | 20.276 / 22.181 | 20.736 / 22.759 | 20.728 / 22.943 | 21.086 / 24.306 |
| 1024 to 1151 | Chromium | 22.200 / 22.100 | 22.400 / 22.200 | 22.200 / 22.400 | 22.900 / 23.400 |
| 1024 to 1151 | Firefox | 20.000 / 22.000 | 23.000 / 25.000 | 21.000 / 23.000 | 23.000 / 24.000 |
| 1024 to 1151 | WebKit | 24.000 / 24.000 | 24.000 / 24.000 | 25.000 / 25.000 | 24.000 / 25.000 |

### First comparison

Slop recorded **111/8/1** against the lowest peer median and **47/39/34** against c9733e0, in faster/equal/slower order. The peer result held in both schedules in 111 of 120 cases. In 16 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.362 | 5.340 | 7.235 | 7.032 | 27.679 | 7.106 | 7.325 | 5.671 |
| 128 | Chromium | 5.900 | 5.450 | 8.050 | 7.850 | 25.150 | 6.850 | 7.100 | 5.850 |
| 128 | Firefox | 6.000 | 6.000 | 7.000 | 6.500 | 25.000 | 7.000 | 8.000 | 6.000 |
| 128 | WebKit | 6.500 | 7.000 | 7.500 | 7.500 | 31.000 | 8.000 | 8.000 | 7.000 |
| 128 to 255 | Node | 8.371 | 8.333 | 12.042 | 10.985 | 39.206 | 14.421 | 13.883 | 8.557 |
| 128 to 255 | Chromium | 8.800 | 9.000 | 11.150 | 11.200 | 36.500 | 14.050 | 13.650 | 9.000 |
| 128 to 255 | Firefox | 9.000 | 8.000 | 10.000 | 10.000 | 39.000 | 14.000 | 13.000 | 8.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 11.000 | 11.000 | 48.500 | 16.500 | 14.500 | 9.000 |
| 112 to 143 | Node | 5.935 | 5.749 | 9.372 | 9.260 | 27.844 | 11.495 | 10.447 | 5.880 |
| 112 to 143 | Chromium | 6.150 | 6.400 | 9.250 | 9.350 | 27.200 | 11.200 | 10.700 | 6.250 |
| 112 to 143 | Firefox | 6.000 | 6.000 | 7.000 | 7.000 | 28.000 | 12.000 | 11.000 | 6.000 |
| 112 to 143 | WebKit | 7.000 | 6.500 | 8.000 | 8.000 | 30.000 | 13.000 | 11.000 | 7.000 |
| 0 to 127 | Node | 4.144 | 4.034 | 7.566 | 7.573 | 16.006 | 8.742 | 8.813 | 4.164 |
| 0 to 127 | Chromium | 4.300 | 4.200 | 7.500 | 7.500 | 15.300 | 8.800 | 8.700 | 4.300 |
| 0 to 127 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 17.000 | 9.000 | 9.000 | 4.500 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 7.000 | 7.000 | 17.000 | 10.000 | 8.000 | 5.000 |
| 64 | Node | 3.308 | 3.714 | 6.340 | 6.364 | 14.850 | 4.062 | 5.089 | 3.273 |
| 64 | Chromium | 3.400 | 3.700 | 5.550 | 5.600 | 13.400 | 4.900 | 5.000 | 3.400 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 4.000 | 6.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 16.000 | 6.000 | 5.000 | 3.500 |
| 192 | Node | 7.360 | 7.540 | 8.349 | 8.396 | 36.409 | 8.970 | 9.128 | 7.341 |
| 192 | Chromium | 7.600 | 7.500 | 8.700 | 8.600 | 32.800 | 9.300 | 9.100 | 7.500 |
| 192 | Firefox | 8.000 | 8.000 | 8.000 | 8.000 | 33.000 | 9.000 | 10.000 | 8.000 |
| 192 | WebKit | 8.000 | 8.000 | 9.000 | 9.000 | 43.000 | 10.000 | 10.000 | 8.000 |
| 240 to 271 | Node | 9.325 | 9.259 | 11.294 | 11.299 | 47.880 | 16.248 | 14.672 | 9.467 |
| 240 to 271 | Chromium | 9.850 | 9.600 | 11.150 | 11.100 | 43.850 | 16.100 | 14.900 | 9.850 |
| 240 to 271 | Firefox | 9.000 | 9.000 | 11.000 | 11.000 | 50.000 | 16.000 | 15.000 | 9.000 |
| 240 to 271 | WebKit | 10.000 | 10.000 | 13.000 | 13.000 | 59.000 | 18.000 | 16.000 | 10.000 |
| 0 to 255 | Node | 6.117 | 6.049 | 9.080 | 9.078 | 27.435 | 11.449 | 11.096 | 6.137 |
| 0 to 255 | Chromium | 6.350 | 6.200 | 9.000 | 9.000 | 25.000 | 11.400 | 11.000 | 6.350 |
| 0 to 255 | Firefox | 6.000 | 6.000 | 8.000 | 8.000 | 28.000 | 12.000 | 11.000 | 6.000 |
| 0 to 255 | WebKit | 7.000 | 7.000 | 9.000 | 9.000 | 31.000 | 14.000 | 11.000 | 7.000 |
| 16 | Node | 2.392 | 2.667 | 4.697 | 4.715 | 5.896 | 2.615 | 3.957 | 2.407 |
| 16 | Chromium | 2.400 | 2.600 | 4.950 | 4.900 | 5.400 | 2.700 | 4.400 | 2.300 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 4.000 | 3.000 |
| 16 | WebKit | 3.000 | 2.000 | 5.000 | 5.000 | 7.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.658 | 3.207 | 5.944 | 5.929 | 9.769 | 2.754 | 4.244 | 2.668 |
| 32 | Chromium | 2.900 | 2.900 | 6.000 | 6.050 | 9.050 | 2.900 | 4.200 | 2.900 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 6.000 | 5.000 | 9.500 | 4.000 | 5.000 | 3.000 |
| 96 | Node | 4.396 | 4.306 | 7.641 | 7.625 | 20.455 | 5.317 | 5.826 | 4.369 |
| 96 | Chromium | 4.400 | 4.400 | 7.600 | 7.600 | 18.700 | 5.500 | 6.000 | 4.400 |
| 96 | Firefox | 4.000 | 5.000 | 7.000 | 7.000 | 20.000 | 5.000 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 6.000 | 8.000 | 7.000 | 24.500 | 8.000 | 7.000 | 6.000 |
| 0 to 15 | Node | 3.217 | 3.085 | 8.011 | 8.006 | 5.248 | 7.012 | 6.487 | 3.192 |
| 0 to 15 | Chromium | 3.100 | 3.100 | 7.800 | 7.800 | 5.100 | 6.700 | 6.000 | 3.150 |
| 0 to 15 | Firefox | 3.000 | 3.000 | 7.000 | 7.000 | 4.500 | 7.000 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 9.000 | 9.000 | 5.500 | 8.000 | 6.000 | 4.000 |
| 48 | Node | 3.110 | 3.165 | 5.716 | 5.717 | 12.520 | 3.390 | 4.934 | 3.127 |
| 48 | Chromium | 3.400 | 3.200 | 6.200 | 6.100 | 11.600 | 3.400 | 5.200 | 3.400 |
| 48 | Firefox | 3.000 | 4.000 | 5.000 | 6.000 | 12.000 | 3.000 | 7.000 | 3.000 |
| 48 | WebKit | 3.000 | 3.000 | 6.000 | 6.000 | 13.000 | 5.000 | 5.000 | 3.000 |
| 80 | Node | 3.931 | 3.941 | 7.790 | 7.782 | 17.685 | 4.703 | 5.980 | 3.935 |
| 80 | Chromium | 4.000 | 3.950 | 7.900 | 8.000 | 17.000 | 5.100 | 6.300 | 4.000 |
| 80 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 7.000 | 5.000 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 6.000 | 5.000 |
| 112 | Node | 4.744 | 4.903 | 8.121 | 8.139 | 23.039 | 6.007 | 6.331 | 4.768 |
| 112 | Chromium | 5.200 | 5.050 | 8.400 | 8.400 | 22.100 | 5.800 | 6.400 | 5.200 |
| 112 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 6.000 | 7.000 | 6.000 |
| 112 | WebKit | 6.000 | 6.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 6.000 |
| 64 to 127 | Node | 4.878 | 4.796 | 8.346 | 8.310 | 21.929 | 9.986 | 9.699 | 4.867 |
| 64 to 127 | Chromium | 5.050 | 5.000 | 8.200 | 8.200 | 20.650 | 10.100 | 9.600 | 5.000 |
| 64 to 127 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 22.000 | 11.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 12.000 | 9.000 | 5.000 |
| 384 to 511 | Node | 11.763 | 11.703 | 14.176 | 14.265 | 79.039 | 23.348 | 20.158 | 11.707 |
| 384 to 511 | Chromium | 12.400 | 12.500 | 14.150 | 14.150 | 71.000 | 23.550 | 21.000 | 12.400 |
| 384 to 511 | Firefox | 12.000 | 13.000 | 15.000 | 15.000 | 95.000 | 24.000 | 22.500 | 12.000 |
| 384 to 511 | WebKit | 14.000 | 14.000 | 15.500 | 16.000 | 102.500 | 25.500 | 23.500 | 14.000 |
| 384 | Node | 9.261 | 9.329 | 11.429 | 11.490 | 66.138 | 16.065 | 14.935 | 9.265 |
| 384 | Chromium | 9.700 | 9.900 | 11.850 | 11.800 | 59.100 | 16.200 | 15.150 | 9.800 |
| 384 | Firefox | 10.000 | 10.000 | 13.000 | 13.000 | 60.500 | 17.000 | 16.000 | 9.000 |
| 384 | WebKit | 10.000 | 10.000 | 14.000 | 14.000 | 83.000 | 16.000 | 17.000 | 10.000 |
| 512 to 639 | Node | 13.352 | 16.143 | 18.802 | 18.805 | 101.763 | 28.334 | 24.242 | 13.380 |
| 512 to 639 | Chromium | 14.100 | 15.550 | 18.900 | 18.900 | 91.100 | 28.750 | 24.600 | 14.000 |
| 512 to 639 | Firefox | 14.000 | 15.000 | 18.500 | 18.000 | 109.000 | 29.500 | 27.500 | 14.500 |
| 512 to 639 | WebKit | 15.500 | 19.000 | 17.000 | 17.000 | 126.000 | 29.000 | 27.000 | 15.500 |
| 256 | Node | 7.974 | 7.897 | 9.592 | 9.614 | 45.637 | 11.286 | 10.768 | 7.840 |
| 256 | Chromium | 8.700 | 8.450 | 9.950 | 9.900 | 41.600 | 11.500 | 11.000 | 8.600 |
| 256 | Firefox | 8.000 | 9.000 | 11.000 | 11.000 | 52.500 | 12.000 | 12.000 | 8.000 |
| 256 | WebKit | 9.000 | 9.000 | 12.000 | 13.000 | 53.000 | 12.000 | 12.000 | 9.000 |
| 1024 to 1151 | Node | 20.371 | 22.343 | 25.800 | 25.918 | 185.069 | 48.365 | 40.516 | 20.335 |
| 1024 to 1151 | Chromium | 22.200 | 22.150 | 25.700 | 25.800 | 165.950 | 48.300 | 40.800 | 22.250 |
| 1024 to 1151 | Firefox | 21.000 | 23.000 | 28.000 | 28.000 | 209.000 | 48.500 | 45.000 | 21.000 |
| 1024 to 1151 | WebKit | 24.000 | 24.000 | 25.000 | 25.000 | 221.000 | 50.000 | 48.000 | 24.000 |
| 16 or 32 | Node | 2.567 | 2.939 | 5.368 | 5.450 | 7.834 | 2.690 | 4.086 | 2.570 |
| 16 or 32 | Chromium | 2.700 | 2.800 | 5.600 | 5.600 | 7.200 | 2.850 | 4.300 | 2.700 |
| 16 or 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 3.000 | 5.000 | 3.000 |
| 16 or 32 | WebKit | 2.000 | 2.500 | 5.000 | 5.000 | 7.000 | 3.000 | 4.000 | 2.000 |
| 16 to 64 by 16 | Node | 2.920 | 3.161 | 5.792 | 5.799 | 10.642 | 3.197 | 4.580 | 2.891 |
| 16 to 64 by 16 | Chromium | 3.000 | 3.100 | 5.600 | 5.650 | 9.800 | 3.500 | 4.700 | 3.000 |
| 16 to 64 by 16 | Firefox | 3.000 | 4.000 | 5.000 | 5.000 | 11.000 | 4.000 | 5.000 | 3.500 |
| 16 to 64 by 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 4.000 | 4.000 | 3.000 |
| 16 to 128 by 16 | Node | 4.137 | 3.864 | 6.694 | 6.708 | 16.272 | 4.442 | 5.441 | 4.132 |
| 16 to 128 by 16 | Chromium | 4.300 | 3.900 | 6.700 | 6.800 | 15.100 | 4.600 | 5.500 | 4.300 |
| 16 to 128 by 16 | Firefox | 4.000 | 5.000 | 6.000 | 6.000 | 18.000 | 5.000 | 6.000 | 4.000 |
| 16 to 128 by 16 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 17.000 | 5.000 | 5.000 | 4.000 |
| 8 to 39 | Node | 3.262 | 3.155 | 6.718 | 6.686 | 8.847 | 7.046 | 7.651 | 3.250 |
| 8 to 39 | Chromium | 3.200 | 3.100 | 6.500 | 6.500 | 8.600 | 7.000 | 7.350 | 3.200 |
| 8 to 39 | Firefox | 3.000 | 3.000 | 6.000 | 6.000 | 9.000 | 7.500 | 7.000 | 3.000 |
| 8 to 39 | WebKit | 3.000 | 3.000 | 6.500 | 7.000 | 9.000 | 8.000 | 7.000 | 4.000 |
| 768 to 895 | Node | 18.318 | 19.988 | 22.017 | 22.003 | 144.891 | 38.247 | 32.605 | 18.259 |
| 768 to 895 | Chromium | 18.650 | 20.250 | 22.000 | 22.000 | 128.250 | 38.300 | 32.750 | 18.950 |
| 768 to 895 | Firefox | 18.000 | 20.000 | 24.000 | 24.000 | 154.000 | 39.000 | 36.000 | 19.000 |
| 768 to 895 | WebKit | 20.000 | 21.000 | 22.000 | 22.000 | 176.000 | 41.000 | 37.000 | 20.000 |
| 2032 to 2063 | Node | 32.602 | 33.668 | 39.718 | 39.539 | 345.762 | 85.046 | 71.286 | 32.548 |
| 2032 to 2063 | Chromium | 33.300 | 34.200 | 40.000 | 39.950 | 320.800 | 86.950 | 71.500 | 33.400 |
| 2032 to 2063 | Firefox | 36.000 | 36.000 | 42.500 | 43.000 | 392.500 | 87.500 | 81.000 | 36.000 |
| 2032 to 2063 | WebKit | 41.000 | 39.500 | 42.000 | 42.000 | 421.000 | 92.000 | 82.500 | 40.500 |
| 2048 | Node | 33.771 | 33.907 | 39.478 | 39.547 | 341.226 | 77.639 | 68.105 | 33.628 |
| 2048 | Chromium | 35.200 | 35.250 | 40.250 | 40.600 | 328.150 | 85.400 | 70.250 | 35.200 |
| 2048 | Firefox | 36.000 | 35.000 | 44.000 | 42.500 | 318.000 | 86.000 | 80.000 | 36.000 |
| 2048 | WebKit | 40.000 | 39.000 | 41.000 | 41.000 | 408.500 | 85.000 | 77.000 | 39.000 |
| 2048 to 2175 | Node | 33.888 | 33.702 | 40.787 | 40.791 | 356.443 | 87.498 | 73.525 | 34.192 |
| 2048 to 2175 | Chromium | 34.300 | 34.800 | 40.950 | 41.350 | 332.550 | 91.100 | 74.650 | 34.150 |
| 2048 to 2175 | Firefox | 36.000 | 37.500 | 47.000 | 45.000 | 416.000 | 94.000 | 91.000 | 35.000 |
| 2048 to 2175 | WebKit | 40.000 | 41.500 | 43.000 | 44.000 | 436.500 | 94.500 | 88.000 | 40.000 |
| 256 to 383 | Node | 10.999 | 11.012 | 13.415 | 12.802 | 59.721 | 19.116 | 17.132 | 11.245 |
| 256 to 383 | Chromium | 11.100 | 11.200 | 12.200 | 12.300 | 52.200 | 18.600 | 17.150 | 11.100 |
| 256 to 383 | Firefox | 11.000 | 11.000 | 13.000 | 13.500 | 69.000 | 20.000 | 18.500 | 11.000 |
| 256 to 383 | WebKit | 12.000 | 12.000 | 12.000 | 12.000 | 69.000 | 19.500 | 17.000 | 12.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | +0.4% | C++ | lead | yes | 26/0/0 | 0.309 | no |
| 128 | Chromium | +8.3% | AssemblyScript | lead | yes | 25/1/0 | 0.200 | no |
| 128 | Firefox | tie | C++ | lead | no | 16/9/1 | 0.500 | yes |
| 128 | WebKit | -7.1% | C, C++ | lead | yes | 17/6/3 | 0.500 | no |
| 128 to 255 | Node | +0.5% | C++ | lead | yes | 26/0/0 | 1.057 | no |
| 128 to 255 | Chromium | -2.2% | C | lead | yes | 25/0/1 | 0.200 | no |
| 128 to 255 | Firefox | +12.5% | C, C++ | lead | yes | 23/3/0 | 1.000 | yes |
| 128 to 255 | WebKit | tie | C, C++ | lead | yes | 21/3/2 | 1.000 | yes |
| 112 to 143 | Node | +3.2% | C++ | lead | yes | 26/0/0 | 0.111 | no |
| 112 to 143 | Chromium | -3.9% | C | lead | yes | 26/0/0 | 0.100 | no |
| 112 to 143 | Firefox | tie | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 112 to 143 | WebKit | +7.7% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 127 | Node | +2.7% | C | lead | yes | 26/0/0 | 0.019 | no |
| 0 to 127 | Chromium | +2.4% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Firefox | tie | C, C++ | lead | yes | 24/2/0 | 0.500 | no |
| 0 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 1.000 | no |
| 64 | Node | -10.9% | AssemblyScript | lead | yes | 26/0/0 | 0.035 | no |
| 64 | Chromium | -8.1% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 64 | Firefox | tie | AssemblyScript | tie | yes | 7/13/6 | 0.000 | yes |
| 64 | WebKit | tie | C, C++, Zig | lead | yes | 24/1/1 | 0.500 | no |
| 192 | Node | -2.4% | C | lead | yes | 26/0/0 | 0.046 | no |
| 192 | Chromium | +1.3% | C++ | lead | yes | 25/0/1 | 0.100 | no |
| 192 | Firefox | tie | C, C++ | tie | yes | 12/11/3 | 0.000 | yes |
| 192 | WebKit | tie | C, C++ | lead | no | 11/11/4 | 0.000 | no |
| 240 to 271 | Node | +0.7% | C | lead | yes | 26/0/0 | 0.142 | no |
| 240 to 271 | Chromium | +2.6% | C++ | lead | yes | 22/0/4 | 0.050 | no |
| 240 to 271 | Firefox | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 240 to 271 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 255 | Node | +1.1% | C++ | lead | yes | 26/0/0 | 0.020 | no |
| 0 to 255 | Chromium | +2.4% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 255 | Firefox | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 255 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 16 | Node | -10.3% | AssemblyScript | lead | yes | 26/0/0 | 0.018 | no |
| 16 | Chromium | -7.7% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 16 | Firefox | tie | AssemblyScript | loss | no | 1/14/11 | 0.000 | no |
| 16 | WebKit | +50.0% | AssemblyScript, Zig | tie | yes | 2/15/9 | 0.000 | yes |
| 32 | Node | -17.1% | AssemblyScript | lead | yes | 25/0/1 | 0.015 | no |
| 32 | Chromium | under 0.05% lower | AssemblyScript | lead | no | 14/5/7 | 0.050 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 12/12/2 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | lead | yes | 22/4/0 | 1.000 | yes |
| 96 | Node | +2.1% | AssemblyScript | lead | yes | 25/0/1 | 0.027 | no |
| 96 | Chromium | under 0.05% higher | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 96 | Firefox | -20.0% | AssemblyScript | lead | no | 18/6/2 | 1.000 | yes |
| 96 | WebKit | -16.7% | C++, Zig | lead | yes | 25/1/0 | 1.000 | no |
| 0 to 15 | Node | +4.3% | Rust | lead | yes | 26/0/0 | 0.025 | no |
| 0 to 15 | Chromium | tie | Rust | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 15 | Firefox | tie | Rust | lead | no | 19/4/3 | 1.000 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 25/1/0 | 0.000 | no |
| 48 | Node | -1.7% | AssemblyScript | lead | yes | 26/0/0 | 0.017 | no |
| 48 | Chromium | +6.3% | AssemblyScript | tie | yes | 7/7/12 | 0.100 | yes |
| 48 | Firefox | -25.0% | AssemblyScript | tie | yes | 7/11/8 | 1.000 | yes |
| 48 | WebKit | tie | AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 80 | Node | -0.3% | AssemblyScript | lead | yes | 26/0/0 | 0.008 | no |
| 80 | Chromium | +1.3% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 80 | Firefox | tie | C, C++, AssemblyScript | lead | yes | 25/1/0 | 1.000 | no |
| 80 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 1.000 | no |
| 112 | Node | -3.2% | AssemblyScript | lead | yes | 26/0/0 | 0.024 | no |
| 112 | Chromium | +3.0% | AssemblyScript | lead | yes | 25/0/1 | 0.000 | no |
| 112 | Firefox | tie | AssemblyScript | lead | no | 13/9/4 | 1.000 | yes |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 24/2/0 | 0.000 | no |
| 64 to 127 | Node | +1.7% | C++ | lead | yes | 26/0/0 | 0.037 | no |
| 64 to 127 | Chromium | +1.0% | C++ | lead | yes | 26/0/0 | 0.050 | no |
| 64 to 127 | Firefox | tie | C, C++ | lead | yes | 24/1/1 | 0.000 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 384 to 511 | Node | +0.5% | C | lead | yes | 26/0/0 | 0.089 | no |
| 384 to 511 | Chromium | -0.8% | C | lead | yes | 26/0/0 | 0.000 | no |
| 384 to 511 | Firefox | -7.7% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 384 to 511 | WebKit | tie | C | lead | yes | 23/3/0 | 0.500 | no |
| 384 | Node | -0.7% | C | lead | yes | 26/0/0 | 0.061 | no |
| 384 | Chromium | -2.0% | C++ | lead | yes | 24/0/2 | 0.100 | no |
| 384 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 1.000 | no |
| 384 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 512 to 639 | Node | -17.3% | C | lead | yes | 25/0/1 | 0.028 | no |
| 512 to 639 | Chromium | -9.3% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 512 to 639 | Firefox | -6.7% | C++ | lead | yes | 26/0/0 | 0.500 | no |
| 512 to 639 | WebKit | -18.4% | C, C++ | lead | yes | 22/2/2 | 0.000 | no |
| 256 | Node | +1.0% | C | lead | yes | 26/0/0 | 0.134 | no |
| 256 | Chromium | +3.0% | C++ | lead | yes | 25/0/1 | 0.100 | no |
| 256 | Firefox | -11.1% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 256 | WebKit | tie | C, AssemblyScript, Zig | lead | yes | 26/0/0 | 1.000 | no |
| 1024 to 1151 | Node | -8.8% | C | lead | yes | 26/0/0 | 0.118 | no |
| 1024 to 1151 | Chromium | +0.2% | C | lead | yes | 26/0/0 | 0.100 | no |
| 1024 to 1151 | Firefox | -8.7% | C, C++ | lead | yes | 25/0/1 | 0.000 | no |
| 1024 to 1151 | WebKit | tie | C, C++ | lead | yes | 24/1/1 | 0.000 | no |
| 16 or 32 | Node | -12.7% | AssemblyScript | lead | yes | 24/0/2 | 0.082 | no |
| 16 or 32 | Chromium | -3.6% | AssemblyScript | lead | yes | 25/1/0 | 0.000 | no |
| 16 or 32 | Firefox | tie | AssemblyScript | tie | yes | 5/18/3 | 0.000 | yes |
| 16 or 32 | WebKit | -20.0% | AssemblyScript | lead | yes | 17/9/0 | 0.000 | no |
| 16 to 64 by 16 | Node | -7.6% | AssemblyScript | lead | yes | 25/0/1 | 0.028 | no |
| 16 to 64 by 16 | Chromium | -3.2% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 16 to 64 by 16 | Firefox | -25.0% | AssemblyScript | lead | no | 11/9/6 | 0.500 | no |
| 16 to 64 by 16 | WebKit | tie | AssemblyScript, Zig | lead | yes | 23/3/0 | 0.000 | no |
| 16 to 128 by 16 | Node | +7.1% | AssemblyScript | lead | yes | 26/0/0 | 0.014 | no |
| 16 to 128 by 16 | Chromium | +10.3% | AssemblyScript | lead | yes | 25/0/1 | 0.100 | no |
| 16 to 128 by 16 | Firefox | -20.0% | AssemblyScript | lead | no | 15/10/1 | 0.000 | no |
| 16 to 128 by 16 | WebKit | tie | AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 8 to 39 | Node | +3.4% | C++ | lead | yes | 26/0/0 | 0.032 | no |
| 8 to 39 | Chromium | +3.2% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 8 to 39 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 8 to 39 | WebKit | tie | C | lead | yes | 26/0/0 | 1.000 | no |
| 768 to 895 | Node | -8.4% | C++ | lead | yes | 25/0/1 | 0.059 | no |
| 768 to 895 | Chromium | -7.9% | C, C++ | lead | yes | 26/0/0 | 0.300 | no |
| 768 to 895 | Firefox | -10.0% | C, C++ | lead | yes | 26/0/0 | 1.000 | no |
| 768 to 895 | WebKit | -4.8% | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 2032 to 2063 | Node | -3.2% | C++ | lead | yes | 25/0/1 | 0.178 | no |
| 2032 to 2063 | Chromium | -2.6% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 2032 to 2063 | Firefox | tie | C | lead | yes | 25/1/0 | 0.500 | no |
| 2032 to 2063 | WebKit | +3.8% | C, C++ | lead | yes | 19/4/3 | 0.500 | no |
| 2048 | Node | -0.4% | C | lead | yes | 26/0/0 | 0.142 | no |
| 2048 | Chromium | -0.1% | C | lead | yes | 24/0/2 | 0.350 | no |
| 2048 | Firefox | +2.9% | C++ | lead | yes | 23/1/2 | 1.500 | no |
| 2048 | WebKit | +2.6% | C, C++ | lead | yes | 19/6/1 | 1.000 | yes |
| 2048 to 2175 | Node | +0.6% | C | lead | yes | 26/0/0 | 0.305 | no |
| 2048 to 2175 | Chromium | -1.4% | C | lead | yes | 24/0/2 | 0.400 | no |
| 2048 to 2175 | Firefox | -4.0% | C++ | lead | yes | 25/0/1 | 2.000 | no |
| 2048 to 2175 | WebKit | -3.6% | C | lead | yes | 26/0/0 | 1.000 | no |
| 256 to 383 | Node | -0.1% | C++ | lead | yes | 26/0/0 | 0.614 | no |
| 256 to 383 | Chromium | -0.9% | C | lead | yes | 25/0/1 | 0.100 | no |
| 256 to 383 | Firefox | tie | C | lead | yes | 18/5/3 | 0.500 | no |
| 256 to 383 | WebKit | tie | C, C++ | tie | yes | 1/16/9 | 0.000 | yes |

### Same binaries in a second run

Slop recorded **111/9/0** against the lowest peer median and **50/35/35** against c9733e0, in faster/equal/slower order. The peer result held in both schedules in 111 of 120 cases. In 16 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.683 | 5.541 | 7.673 | 7.361 | 28.720 | 7.274 | 7.782 | 5.690 |
| 128 | Chromium | 5.750 | 5.500 | 7.900 | 7.850 | 25.100 | 7.000 | 7.100 | 5.900 |
| 128 | Firefox | 6.000 | 6.000 | 7.000 | 7.000 | 26.000 | 7.000 | 8.000 | 6.000 |
| 128 | WebKit | 6.000 | 6.000 | 7.000 | 7.000 | 28.000 | 7.000 | 8.000 | 6.000 |
| 128 to 255 | Node | 9.265 | 9.305 | 12.125 | 12.154 | 42.952 | 15.961 | 14.935 | 9.445 |
| 128 to 255 | Chromium | 8.650 | 8.550 | 10.800 | 10.800 | 35.450 | 14.250 | 13.150 | 8.850 |
| 128 to 255 | Firefox | 9.000 | 9.000 | 10.000 | 10.000 | 41.000 | 14.000 | 14.000 | 9.000 |
| 128 to 255 | WebKit | 9.000 | 9.000 | 11.000 | 11.000 | 46.000 | 16.000 | 14.000 | 9.000 |
| 112 to 143 | Node | 6.010 | 5.966 | 9.437 | 9.545 | 28.984 | 11.552 | 10.697 | 5.890 |
| 112 to 143 | Chromium | 6.600 | 6.500 | 9.800 | 9.750 | 27.450 | 12.200 | 11.000 | 6.500 |
| 112 to 143 | Firefox | 6.000 | 6.500 | 8.000 | 8.000 | 30.000 | 13.000 | 11.000 | 6.000 |
| 112 to 143 | WebKit | 7.000 | 7.000 | 8.000 | 8.000 | 31.000 | 13.500 | 11.000 | 7.000 |
| 0 to 127 | Node | 4.365 | 4.197 | 7.747 | 7.979 | 16.997 | 9.306 | 9.263 | 4.326 |
| 0 to 127 | Chromium | 4.600 | 4.400 | 7.900 | 8.000 | 16.500 | 9.400 | 9.200 | 4.500 |
| 0 to 127 | Firefox | 4.500 | 4.000 | 6.500 | 6.000 | 17.000 | 9.500 | 9.000 | 4.500 |
| 0 to 127 | WebKit | 5.000 | 4.000 | 7.000 | 7.000 | 17.000 | 10.000 | 8.000 | 4.000 |
| 64 | Node | 3.556 | 4.313 | 7.050 | 7.150 | 16.471 | 4.233 | 5.643 | 3.565 |
| 64 | Chromium | 3.650 | 4.000 | 5.800 | 5.900 | 14.400 | 5.100 | 5.300 | 3.600 |
| 64 | Firefox | 4.000 | 5.000 | 5.000 | 5.500 | 16.000 | 4.000 | 5.000 | 4.000 |
| 64 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 3.500 |
| 192 | Node | 8.043 | 8.637 | 9.114 | 9.495 | 41.996 | 10.214 | 10.420 | 8.359 |
| 192 | Chromium | 8.300 | 8.200 | 9.400 | 9.350 | 36.000 | 10.100 | 10.000 | 8.250 |
| 192 | Firefox | 8.000 | 8.000 | 8.000 | 9.000 | 34.000 | 9.500 | 10.000 | 8.500 |
| 192 | WebKit | 8.000 | 8.000 | 9.000 | 9.000 | 41.000 | 10.000 | 10.000 | 8.000 |
| 240 to 271 | Node | 10.304 | 10.077 | 12.531 | 12.596 | 51.626 | 17.953 | 15.747 | 10.235 |
| 240 to 271 | Chromium | 10.200 | 10.150 | 11.700 | 11.550 | 45.250 | 17.050 | 15.450 | 10.100 |
| 240 to 271 | Firefox | 10.000 | 10.000 | 11.000 | 11.000 | 52.000 | 16.000 | 15.000 | 10.000 |
| 240 to 271 | WebKit | 10.000 | 10.000 | 12.000 | 12.000 | 57.000 | 17.000 | 15.000 | 10.000 |
| 0 to 255 | Node | 6.470 | 6.581 | 9.526 | 9.579 | 29.316 | 12.774 | 12.022 | 6.884 |
| 0 to 255 | Chromium | 6.750 | 6.750 | 9.700 | 9.300 | 26.300 | 11.900 | 11.500 | 6.600 |
| 0 to 255 | Firefox | 6.500 | 6.000 | 8.000 | 8.000 | 28.500 | 12.000 | 11.000 | 6.000 |
| 0 to 255 | WebKit | 7.000 | 7.000 | 9.000 | 8.000 | 31.000 | 13.000 | 11.000 | 7.000 |
| 16 | Node | 2.429 | 2.938 | 5.185 | 4.926 | 6.120 | 2.730 | 4.291 | 2.467 |
| 16 | Chromium | 2.500 | 2.850 | 5.300 | 5.350 | 5.650 | 2.900 | 4.850 | 2.450 |
| 16 | Firefox | 2.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 5.000 | 2.000 |
| 16 | WebKit | 3.000 | 2.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.781 | 3.575 | 6.554 | 6.780 | 10.136 | 2.971 | 4.544 | 2.739 |
| 32 | Chromium | 3.000 | 3.100 | 6.400 | 6.450 | 9.700 | 3.100 | 4.500 | 3.000 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 5.000 | 3.000 |
| 96 | Node | 4.620 | 4.803 | 7.863 | 8.230 | 22.358 | 5.462 | 6.031 | 4.395 |
| 96 | Chromium | 4.600 | 4.500 | 7.900 | 7.800 | 19.200 | 5.500 | 6.200 | 4.500 |
| 96 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 21.000 | 6.000 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 6.000 | 6.000 | 22.000 | 6.000 | 6.500 | 5.000 |
| 0 to 15 | Node | 3.425 | 3.291 | 8.445 | 8.372 | 5.419 | 7.452 | 6.874 | 3.347 |
| 0 to 15 | Chromium | 3.100 | 3.150 | 8.350 | 8.000 | 5.350 | 6.750 | 6.250 | 3.200 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 9.000 | 9.000 | 5.000 | 8.000 | 6.000 | 4.000 |
| 48 | Node | 3.244 | 3.282 | 5.949 | 5.934 | 13.001 | 3.473 | 5.092 | 3.243 |
| 48 | Chromium | 3.500 | 3.300 | 6.300 | 6.400 | 12.050 | 3.500 | 5.400 | 3.500 |
| 48 | Firefox | 3.000 | 4.000 | 5.000 | 6.000 | 13.000 | 4.000 | 7.000 | 3.000 |
| 48 | WebKit | 3.000 | 3.000 | 6.000 | 5.000 | 13.000 | 5.000 | 4.500 | 3.000 |
| 80 | Node | 4.425 | 4.448 | 8.633 | 8.240 | 19.801 | 5.179 | 6.726 | 4.151 |
| 80 | Chromium | 4.100 | 4.000 | 7.800 | 7.900 | 16.950 | 5.200 | 6.300 | 4.000 |
| 80 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 7.000 | 4.000 |
| 80 | WebKit | 5.000 | 4.000 | 7.000 | 7.000 | 20.000 | 6.000 | 6.000 | 4.500 |
| 112 | Node | 5.227 | 5.394 | 8.951 | 8.998 | 25.785 | 6.592 | 7.116 | 5.225 |
| 112 | Chromium | 5.250 | 5.200 | 8.600 | 8.650 | 22.500 | 5.950 | 6.650 | 5.300 |
| 112 | Firefox | 5.000 | 6.000 | 7.000 | 7.000 | 25.000 | 6.000 | 7.000 | 6.000 |
| 112 | WebKit | 6.000 | 6.000 | 8.000 | 7.000 | 26.000 | 7.000 | 7.000 | 6.000 |
| 64 to 127 | Node | 5.465 | 5.242 | 9.128 | 9.109 | 23.962 | 11.134 | 10.634 | 5.340 |
| 64 to 127 | Chromium | 5.500 | 5.400 | 8.750 | 8.650 | 22.000 | 10.700 | 10.350 | 5.500 |
| 64 to 127 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 22.500 | 10.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.500 | 5.000 | 7.000 | 7.000 | 25.000 | 13.000 | 10.000 | 6.000 |
| 384 to 511 | Node | 12.297 | 12.325 | 14.954 | 14.849 | 84.133 | 24.567 | 22.252 | 12.659 |
| 384 to 511 | Chromium | 12.900 | 12.950 | 14.850 | 14.550 | 74.650 | 24.650 | 21.800 | 13.100 |
| 384 to 511 | Firefox | 12.000 | 12.000 | 15.000 | 15.000 | 97.000 | 24.000 | 22.000 | 12.000 |
| 384 to 511 | WebKit | 14.500 | 14.000 | 16.000 | 16.000 | 105.000 | 27.000 | 24.000 | 14.000 |
| 384 | Node | 10.358 | 10.322 | 12.127 | 12.156 | 70.145 | 17.052 | 15.656 | 9.493 |
| 384 | Chromium | 9.800 | 9.900 | 11.950 | 11.800 | 59.250 | 16.450 | 15.300 | 9.800 |
| 384 | Firefox | 10.000 | 10.000 | 13.000 | 13.000 | 60.500 | 17.000 | 16.000 | 10.000 |
| 384 | WebKit | 10.000 | 10.000 | 15.000 | 15.000 | 84.500 | 16.000 | 17.000 | 10.000 |
| 512 to 639 | Node | 13.647 | 16.362 | 20.197 | 19.187 | 107.020 | 29.253 | 24.878 | 13.662 |
| 512 to 639 | Chromium | 14.450 | 16.100 | 19.400 | 19.500 | 92.450 | 29.500 | 25.300 | 14.400 |
| 512 to 639 | Firefox | 14.000 | 15.000 | 18.000 | 18.000 | 109.500 | 29.000 | 27.000 | 14.000 |
| 512 to 639 | WebKit | 16.000 | 20.000 | 18.000 | 18.000 | 127.000 | 30.000 | 28.000 | 16.000 |
| 256 | Node | 8.070 | 8.093 | 9.814 | 9.850 | 46.943 | 11.756 | 10.978 | 8.041 |
| 256 | Chromium | 8.500 | 8.550 | 9.800 | 9.800 | 41.550 | 11.700 | 10.900 | 8.700 |
| 256 | Firefox | 8.000 | 8.000 | 11.000 | 11.000 | 51.000 | 12.000 | 12.000 | 8.000 |
| 256 | WebKit | 9.000 | 9.000 | 13.000 | 13.000 | 55.000 | 12.000 | 12.000 | 9.000 |
| 1024 to 1151 | Node | 20.950 | 23.446 | 26.583 | 26.853 | 193.901 | 49.549 | 41.649 | 20.839 |
| 1024 to 1151 | Chromium | 22.550 | 22.450 | 26.400 | 26.000 | 170.850 | 50.100 | 42.150 | 22.600 |
| 1024 to 1151 | Firefox | 22.000 | 23.000 | 28.000 | 28.000 | 202.500 | 50.000 | 45.000 | 22.000 |
| 1024 to 1151 | WebKit | 24.500 | 25.000 | 26.000 | 26.000 | 228.000 | 51.500 | 50.000 | 25.000 |
| 16 or 32 | Node | 2.669 | 3.079 | 5.610 | 5.744 | 8.068 | 2.810 | 4.292 | 2.657 |
| 16 or 32 | Chromium | 2.600 | 2.800 | 5.700 | 5.700 | 7.300 | 2.900 | 4.400 | 2.700 |
| 16 or 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 3.000 | 5.000 | 3.000 |
| 16 or 32 | WebKit | 2.000 | 3.000 | 5.000 | 5.000 | 8.000 | 3.000 | 4.000 | 2.000 |
| 16 to 64 by 16 | Node | 2.976 | 3.267 | 5.857 | 5.876 | 10.939 | 3.275 | 4.738 | 2.993 |
| 16 to 64 by 16 | Chromium | 3.100 | 3.200 | 5.800 | 5.900 | 10.000 | 3.500 | 4.800 | 3.100 |
| 16 to 64 by 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 11.000 | 3.000 | 5.000 | 3.000 |
| 16 to 64 by 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 11.000 | 4.000 | 4.000 | 3.000 |
| 16 to 128 by 16 | Node | 4.498 | 4.084 | 7.166 | 7.332 | 17.988 | 4.831 | 5.988 | 4.337 |
| 16 to 128 by 16 | Chromium | 4.400 | 4.000 | 6.900 | 6.900 | 15.500 | 4.700 | 5.600 | 4.400 |
| 16 to 128 by 16 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 17.000 | 5.000 | 6.000 | 4.000 |
| 16 to 128 by 16 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 18.000 | 5.000 | 6.000 | 4.000 |
| 8 to 39 | Node | 3.392 | 3.232 | 6.967 | 6.954 | 9.241 | 7.827 | 7.817 | 3.381 |
| 8 to 39 | Chromium | 3.450 | 3.200 | 7.000 | 6.900 | 9.250 | 7.600 | 7.950 | 3.450 |
| 8 to 39 | Firefox | 3.000 | 3.500 | 6.000 | 6.000 | 9.000 | 7.000 | 7.000 | 3.000 |
| 8 to 39 | WebKit | 3.000 | 3.000 | 7.000 | 7.000 | 9.000 | 8.500 | 7.000 | 3.000 |
| 768 to 895 | Node | 18.642 | 20.378 | 22.796 | 22.856 | 148.747 | 39.354 | 33.648 | 19.080 |
| 768 to 895 | Chromium | 19.600 | 21.250 | 22.900 | 23.550 | 140.650 | 40.700 | 34.800 | 19.700 |
| 768 to 895 | Firefox | 18.000 | 19.000 | 23.000 | 23.000 | 149.500 | 38.000 | 35.000 | 18.000 |
| 768 to 895 | WebKit | 20.000 | 21.000 | 22.000 | 22.000 | 182.000 | 42.000 | 38.000 | 20.000 |
| 2032 to 2063 | Node | 34.269 | 35.929 | 41.197 | 40.782 | 365.194 | 89.599 | 73.841 | 34.218 |
| 2032 to 2063 | Chromium | 35.300 | 35.800 | 41.650 | 41.700 | 333.300 | 91.500 | 74.550 | 34.800 |
| 2032 to 2063 | Firefox | 36.000 | 36.000 | 45.000 | 44.000 | 403.500 | 90.000 | 84.000 | 36.000 |
| 2032 to 2063 | WebKit | 43.000 | 42.000 | 44.000 | 44.000 | 436.000 | 97.000 | 85.500 | 43.000 |
| 2048 | Node | 34.869 | 35.720 | 40.484 | 41.050 | 353.906 | 80.288 | 70.117 | 34.859 |
| 2048 | Chromium | 35.950 | 36.300 | 42.050 | 41.800 | 324.600 | 84.150 | 72.950 | 36.400 |
| 2048 | Firefox | 36.500 | 35.500 | 43.500 | 42.000 | 323.000 | 86.000 | 80.000 | 36.000 |
| 2048 | WebKit | 41.000 | 40.000 | 41.500 | 42.000 | 413.500 | 87.500 | 80.000 | 40.000 |
| 2048 to 2175 | Node | 35.597 | 34.775 | 42.486 | 43.384 | 381.359 | 92.224 | 78.424 | 35.585 |
| 2048 to 2175 | Chromium | 34.850 | 36.550 | 42.550 | 42.400 | 338.750 | 92.600 | 76.850 | 35.300 |
| 2048 to 2175 | Firefox | 34.000 | 35.000 | 43.500 | 43.000 | 399.000 | 89.000 | 82.500 | 33.500 |
| 2048 to 2175 | WebKit | 40.000 | 42.500 | 45.000 | 43.000 | 440.500 | 95.500 | 89.500 | 41.500 |
| 256 to 383 | Node | 10.557 | 10.577 | 12.515 | 12.867 | 59.847 | 18.980 | 16.787 | 10.866 |
| 256 to 383 | Chromium | 11.850 | 11.550 | 12.750 | 12.700 | 54.050 | 19.300 | 17.750 | 11.350 |
| 256 to 383 | Firefox | 11.000 | 11.000 | 12.000 | 12.000 | 64.500 | 19.000 | 17.000 | 11.000 |
| 256 to 383 | WebKit | 12.000 | 12.000 | 13.000 | 12.500 | 73.500 | 21.000 | 18.000 | 13.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | +2.6% | AssemblyScript | lead | yes | 26/0/0 | 0.312 | no |
| 128 | Chromium | +4.5% | AssemblyScript | lead | yes | 26/0/0 | 0.150 | no |
| 128 | Firefox | tie | C, C++, AssemblyScript | lead | yes | 18/6/2 | 0.000 | no |
| 128 | WebKit | tie | C, C++, AssemblyScript | lead | yes | 21/3/2 | 0.000 | no |
| 128 to 255 | Node | -0.4% | C | lead | yes | 26/0/0 | 0.180 | no |
| 128 to 255 | Chromium | +1.2% | C | lead | yes | 25/0/1 | 0.200 | no |
| 128 to 255 | Firefox | tie | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 128 to 255 | WebKit | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 112 to 143 | Node | +0.7% | C | lead | yes | 26/0/0 | 0.120 | no |
| 112 to 143 | Chromium | +1.5% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 112 to 143 | Firefox | -7.7% | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 112 to 143 | WebKit | tie | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 0 to 127 | Node | +4.0% | C | lead | yes | 26/0/0 | 0.232 | no |
| 0 to 127 | Chromium | +4.5% | C | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 127 | Firefox | +12.5% | C++ | lead | yes | 24/2/0 | 0.500 | no |
| 0 to 127 | WebKit | +25.0% | C, C++ | lead | yes | 24/2/0 | 1.000 | no |
| 64 | Node | -17.6% | AssemblyScript | lead | yes | 25/0/1 | 0.100 | no |
| 64 | Chromium | -8.8% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 64 | Firefox | -20.0% | AssemblyScript | tie | yes | 8/12/6 | 0.500 | yes |
| 64 | WebKit | -25.0% | C, C++, AssemblyScript, Zig | lead | yes | 24/1/1 | 0.500 | no |
| 192 | Node | -6.9% | C | lead | yes | 25/0/1 | 0.382 | no |
| 192 | Chromium | +1.2% | C++ | lead | yes | 25/0/1 | 0.050 | no |
| 192 | Firefox | tie | C | tie | yes | 8/11/7 | 1.000 | yes |
| 192 | WebKit | tie | C, C++ | lead | yes | 13/12/1 | 0.000 | no |
| 240 to 271 | Node | +2.3% | C | lead | yes | 26/0/0 | 0.069 | no |
| 240 to 271 | Chromium | +0.5% | C++ | lead | yes | 26/0/0 | 0.150 | no |
| 240 to 271 | Firefox | tie | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 240 to 271 | WebKit | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 255 | Node | -1.7% | C | lead | yes | 26/0/0 | 0.414 | no |
| 0 to 255 | Chromium | tie | C++ | lead | yes | 26/0/0 | 0.400 | no |
| 0 to 255 | Firefox | +8.3% | C, C++ | lead | yes | 23/3/0 | 0.500 | no |
| 0 to 255 | WebKit | tie | C++ | lead | yes | 24/1/1 | 1.000 | yes |
| 16 | Node | -17.3% | AssemblyScript | lead | yes | 20/0/6 | 0.258 | no |
| 16 | Chromium | -12.3% | AssemblyScript | lead | yes | 24/2/0 | 0.050 | no |
| 16 | Firefox | -33.3% | AssemblyScript | tie | yes | 5/8/13 | 0.000 | yes |
| 16 | WebKit | +50.0% | AssemblyScript, Zig | tie | yes | 2/21/3 | 0.000 | yes |
| 32 | Node | -22.2% | AssemblyScript | lead | yes | 22/0/4 | 0.226 | yes |
| 32 | Chromium | -3.2% | AssemblyScript | lead | no | 10/9/7 | 0.050 | no |
| 32 | Firefox | tie | AssemblyScript | tie | no | 12/14/0 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | no | 15/11/0 | 0.000 | yes |
| 96 | Node | -3.8% | AssemblyScript | lead | yes | 22/0/4 | 0.367 | no |
| 96 | Chromium | +2.2% | AssemblyScript | lead | yes | 24/2/0 | 0.100 | no |
| 96 | Firefox | tie | AssemblyScript | lead | no | 16/8/2 | 0.000 | no |
| 96 | WebKit | tie | C, C++, AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Node | +4.1% | Rust | lead | yes | 26/0/0 | 0.078 | no |
| 0 to 15 | Chromium | -1.6% | Rust | lead | yes | 26/0/0 | 0.350 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | lead | yes | 18/7/1 | 0.000 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 25/1/0 | 0.000 | no |
| 48 | Node | -1.2% | AssemblyScript | lead | yes | 23/0/3 | 0.016 | no |
| 48 | Chromium | +6.1% | AssemblyScript | tie | no | 14/3/9 | 0.100 | yes |
| 48 | Firefox | -25.0% | AssemblyScript | lead | no | 10/12/4 | 1.000 | yes |
| 48 | WebKit | tie | Zig | lead | yes | 25/1/0 | 1.000 | no |
| 80 | Node | -0.5% | AssemblyScript | lead | yes | 25/0/1 | 0.393 | no |
| 80 | Chromium | +2.5% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 80 | Firefox | tie | C, C++, AssemblyScript | lead | yes | 23/3/0 | 0.000 | no |
| 80 | WebKit | +25.0% | AssemblyScript, Zig | lead | yes | 26/0/0 | 0.500 | no |
| 112 | Node | -3.1% | AssemblyScript | lead | yes | 26/0/0 | 0.046 | no |
| 112 | Chromium | +1.0% | AssemblyScript | lead | yes | 25/0/1 | 0.050 | no |
| 112 | Firefox | -16.7% | AssemblyScript | lead | yes | 14/11/1 | 1.000 | yes |
| 112 | WebKit | tie | C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 1.000 | yes |
| 64 to 127 | Node | +4.3% | C++ | lead | yes | 26/0/0 | 0.125 | no |
| 64 to 127 | Chromium | +1.9% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 64 to 127 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | WebKit | +10.0% | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 384 to 511 | Node | -0.2% | C++ | lead | yes | 22/0/4 | 0.362 | no |
| 384 to 511 | Chromium | -0.4% | C++ | lead | yes | 25/0/1 | 0.300 | no |
| 384 to 511 | Firefox | tie | C, C++ | lead | yes | 25/0/1 | 0.000 | no |
| 384 to 511 | WebKit | +3.6% | C, C++ | lead | yes | 23/1/2 | 0.500 | no |
| 384 | Node | +0.4% | C | lead | yes | 25/0/1 | 0.864 | no |
| 384 | Chromium | -1.0% | C++ | lead | yes | 25/0/1 | 0.150 | no |
| 384 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 384 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 512 to 639 | Node | -16.6% | C++ | lead | yes | 26/0/0 | 1.009 | no |
| 512 to 639 | Chromium | -10.2% | C | lead | yes | 26/0/0 | 0.100 | no |
| 512 to 639 | Firefox | -6.7% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 512 to 639 | WebKit | -20.0% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 256 | Node | -0.3% | C | lead | yes | 26/0/0 | 0.035 | no |
| 256 | Chromium | -0.6% | C | lead | yes | 25/0/1 | 0.200 | no |
| 256 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 256 | WebKit | tie | AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | Node | -10.6% | C | lead | yes | 26/0/0 | 0.270 | no |
| 1024 to 1151 | Chromium | +0.4% | C++ | lead | yes | 24/0/2 | 0.400 | no |
| 1024 to 1151 | Firefox | -4.3% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | WebKit | -2.0% | C, C++ | lead | yes | 25/1/0 | 0.500 | no |
| 16 or 32 | Node | -13.3% | AssemblyScript | lead | yes | 24/0/2 | 0.135 | no |
| 16 or 32 | Chromium | -7.1% | AssemblyScript | lead | yes | 23/1/2 | 0.100 | no |
| 16 or 32 | Firefox | tie | AssemblyScript | tie | yes | 5/14/7 | 0.000 | yes |
| 16 or 32 | WebKit | -33.3% | AssemblyScript | lead | no | 15/11/0 | 0.000 | no |
| 16 to 64 by 16 | Node | -8.9% | AssemblyScript | lead | yes | 22/0/4 | 0.018 | no |
| 16 to 64 by 16 | Chromium | -3.1% | AssemblyScript | lead | yes | 25/0/1 | 0.100 | no |
| 16 to 64 by 16 | Firefox | tie | AssemblyScript | tie | yes | 7/10/9 | 0.000 | yes |
| 16 to 64 by 16 | WebKit | tie | AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 16 to 128 by 16 | Node | +10.1% | AssemblyScript | lead | yes | 24/0/2 | 0.166 | no |
| 16 to 128 by 16 | Chromium | +10.0% | AssemblyScript | lead | yes | 22/1/3 | 0.000 | no |
| 16 to 128 by 16 | Firefox | tie | AssemblyScript | lead | yes | 13/10/3 | 0.000 | no |
| 16 to 128 by 16 | WebKit | tie | AssemblyScript | lead | yes | 24/2/0 | 0.000 | no |
| 8 to 39 | Node | +4.9% | C++ | lead | yes | 26/0/0 | 0.014 | no |
| 8 to 39 | Chromium | +7.8% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 8 to 39 | Firefox | -14.3% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 8 to 39 | WebKit | tie | C, C++, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 768 to 895 | Node | -8.5% | C | lead | yes | 26/0/0 | 0.438 | no |
| 768 to 895 | Chromium | -7.8% | C | lead | yes | 25/0/1 | 0.650 | no |
| 768 to 895 | Firefox | -5.3% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 768 to 895 | WebKit | -4.8% | C, C++ | lead | yes | 24/1/1 | 0.000 | no |
| 2032 to 2063 | Node | -4.6% | C++ | lead | yes | 25/0/1 | 0.415 | no |
| 2032 to 2063 | Chromium | -1.4% | C | lead | yes | 25/0/1 | 0.500 | no |
| 2032 to 2063 | Firefox | tie | C++ | lead | yes | 26/0/0 | 1.000 | no |
| 2032 to 2063 | WebKit | +2.4% | C, C++ | lead | yes | 19/6/1 | 0.000 | no |
| 2048 | Node | -2.4% | C | lead | yes | 25/0/1 | 0.566 | no |
| 2048 | Chromium | -1.0% | C++ | lead | yes | 26/0/0 | 0.450 | no |
| 2048 | Firefox | +2.8% | C++ | lead | yes | 22/2/2 | 1.500 | no |
| 2048 | WebKit | +2.5% | C | lead | no | 16/3/7 | 1.000 | yes |
| 2048 to 2175 | Node | +2.4% | C | lead | yes | 26/0/0 | 0.898 | no |
| 2048 to 2175 | Chromium | -4.7% | C++ | lead | yes | 26/0/0 | 0.450 | no |
| 2048 to 2175 | Firefox | -2.9% | C++ | lead | yes | 26/0/0 | 0.500 | no |
| 2048 to 2175 | WebKit | -5.9% | C++ | lead | yes | 22/3/1 | 2.000 | no |
| 256 to 383 | Node | -0.2% | C | lead | yes | 25/0/1 | 0.352 | no |
| 256 to 383 | Chromium | +2.6% | C++ | lead | yes | 23/0/3 | 0.500 | no |
| 256 to 383 | Firefox | tie | C, C++ | lead | yes | 21/4/1 | 0.000 | no |
| 256 to 383 | WebKit | tie | C++ | lead | no | 8/10/8 | 1.000 | yes |

### Excluding WebKit from both full runs

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| All except WebKit | c9733e0 | 20 | 6 | 64 |
| All except WebKit | Fastest peer | 74 | 0 | 16 |

| Fields | Cases | First pooled | Normal | Reversed | Repeat pooled | Normal | Reversed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| All except WebKit | 90 | 0.9745 | 0.9757 | 0.9861 | 0.9709 | 0.9784 | 0.9588 |

### Sensitivity to the additional WebKit run

| Engine | Against | Leads in both | Losses in both | Leads in all three | Losses in all three | Other after three |
| --- | --- | --- | --- | --- | --- | --- |
| WebKit | c9733e0 | 1 | 0 | 1 | 0 | 29 |
| WebKit | Fastest peer | 21 | 0 | 19 | 0 | 11 |

The first pair of counts covers both full runs. The next pair requires all three. The medians below come from the additional run alone. The last two columns use only the repeat and the additional run, excluding the first run entirely.

| Engine | Bytes | Slop | Prior | Fastest | Peer | Copy gap | vs prior | vs peers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WebKit | 128 | 6.000 | 6.000 | 7.000 | C | 1.000 | other | other |
| WebKit | 128 to 255 | 9.000 | 9.000 | 10.000 | C | 1.000 | other | other |
| WebKit | 112 to 143 | 7.000 | 6.500 | 8.000 | C, C++ | 0.000 | other | lead |
| WebKit | 0 to 127 | 4.000 | 4.000 | 7.000 | C, C++ | 1.000 | other | lead |
| WebKit | 64 | 3.000 | 3.000 | 5.000 | C, C++, AssemblyScript, Zig | 0.000 | other | lead |
| WebKit | 192 | 8.000 | 8.000 | 8.500 | C++ | 0.500 | other | other |
| WebKit | 240 to 271 | 10.000 | 10.000 | 12.000 | C, C++ | 0.000 | other | lead |
| WebKit | 0 to 255 | 6.500 | 7.000 | 8.000 | C | 1.000 | other | other |
| WebKit | 16 | 3.000 | 2.000 | 3.000 | AssemblyScript, Zig | 0.000 | loss | other |
| WebKit | 32 | 2.000 | 3.000 | 3.000 | AssemblyScript | 0.000 | other | other |
| WebKit | 96 | 5.000 | 5.000 | 6.000 | C, C++, AssemblyScript, Zig | 0.000 | other | lead |
| WebKit | 0 to 15 | 3.500 | 3.000 | 5.000 | Rust | 0.500 | other | lead |
| WebKit | 48 | 3.000 | 3.000 | 5.000 | C, C++, AssemblyScript, Zig | 0.000 | other | lead |
| WebKit | 80 | 4.000 | 4.000 | 6.000 | C, AssemblyScript, Zig | 1.000 | other | lead |
| WebKit | 112 | 5.000 | 5.000 | 7.000 | C, C++, AssemblyScript, Zig | 0.000 | other | other |
| WebKit | 64 to 127 | 5.000 | 5.000 | 7.000 | C, C++ | 0.000 | other | lead |
| WebKit | 384 to 511 | 13.000 | 13.000 | 15.000 | C, C++ | 0.000 | other | lead |
| WebKit | 384 | 10.000 | 10.000 | 14.000 | C, C++ | 0.000 | other | lead |
| WebKit | 512 to 639 | 15.000 | 19.000 | 17.000 | C, C++ | 0.000 | lead | lead |
| WebKit | 256 | 9.000 | 9.000 | 12.000 | AssemblyScript | 0.000 | other | lead |
| WebKit | 1024 to 1151 | 23.000 | 24.000 | 25.000 | C++ | 1.000 | other | lead |
| WebKit | 16 or 32 | 2.000 | 3.000 | 3.000 | AssemblyScript | 1.000 | other | other |
| WebKit | 16 to 64 by 16 | 3.000 | 3.000 | 4.000 | AssemblyScript, Zig | 0.000 | other | lead |
| WebKit | 16 to 128 by 16 | 4.000 | 4.000 | 5.000 | AssemblyScript | 0.000 | other | lead |
| WebKit | 8 to 39 | 3.000 | 3.000 | 7.000 | C, C++, Zig | 0.000 | other | lead |
| WebKit | 768 to 895 | 20.000 | 21.000 | 22.000 | C, C++ | 1.000 | other | lead |
| WebKit | 2032 to 2063 | 43.000 | 42.000 | 43.500 | C | 0.500 | other | other |
| WebKit | 2048 | 42.000 | 41.000 | 42.500 | C, C++ | 0.500 | other | other |
| WebKit | 2048 to 2175 | 41.000 | 42.000 | 43.000 | C, C++ | 1.000 | other | lead |
| WebKit | 256 to 383 | 12.000 | 12.000 | 13.000 | C, C++ | 0.500 | other | other |

## Controlled warmup in Node

| Bytes | Build | 128 first | 256 to 383 first | 128 first faster in pairs | Largest copy gap |
| --- | --- | --- | --- | --- | --- |
| 16 | Slop | 2.371 | 2.425 | 4 | 0.025 |
| 16 | Prior | 2.641 | 2.706 | 4 | 0.058 |
| 32 | Slop | 2.742 | 2.709 | 3 | 0.186 |
| 32 | Prior | 3.309 | 3.318 | 2 | 0.160 |
| 64 | Slop | 3.315 | 3.272 | 2 | 0.137 |
| 64 | Prior | 3.798 | 3.739 | 1 | 0.106 |
| 512 to 639 | Slop | 13.416 | 13.360 | 3 | 0.298 |
| 512 to 639 | Prior | 16.371 | 16.137 | 3 | 0.114 |
| 1024 to 1151 | Slop | 20.787 | 21.249 | 4 | 0.540 |
| 1024 to 1151 | Prior | 22.912 | 23.272 | 3 | 0.848 |
| 2032 to 2063 | Slop | 33.912 | 33.319 | 2 | 0.896 |
| 2032 to 2063 | Prior | 35.327 | 34.534 | 2 | 1.319 |
| 2048 | Slop | 34.933 | 35.794 | 2 | 1.883 |
| 2048 | Prior | 35.358 | 35.541 | 2 | 1.732 |

The [eight processes](history/vector-exits/warmup/runs.json) ran 4,294,967,296 checks on CPU 26. The monitor recorded 110 observations. Flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased.

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1905 | 1488 | 3096 | 61 | 29 | 29 |
| Prior | 1795 | 1378 | 2968 | 57 | 25 | 25 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1905 | 1488 | 3096 | 61 | 29 | 29 |

### Optimized callers and the separate Clang counter

| Build | First bytes | Code bytes | Compares | Masks | Popcounts | Byte subtractions | vpextrd | vpextrq | Listing hash |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 16 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Slop | 32 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Slop | 64 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Slop | 128 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Slop | 256 to 383 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Slop | 512 to 639 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Slop | 2048 | 3096 | 61 | 29 | 29 | 32 | 0 | 2 | 8e88b4fbb7c7 |
| Prior | 16 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 32 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 64 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 128 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 256 to 383 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 512 to 639 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 2048 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| C | 16 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 32 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 64 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 128 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 256 to 383 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 512 to 639 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 2048 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| AssemblyScript | 16 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 32 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 64 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 128 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 256 to 383 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 512 to 639 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 2048 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| Zig | 16 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 32 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 64 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 128 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 256 to 383 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 512 to 639 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 2048 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Rust | 16 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 32 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 64 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 128 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 256 to 383 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 512 to 639 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 2048 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| C and C++ counter | 64 | 2968 | 55 | 27 | 27 | 24 | 3 | 0 | 54d061bb01a0 |

## Direct export checks

Each engine checked 1,413,630 valid results and 70 expected traps across six modules.

| Program | Prior bytes | Slop bytes |
| --- | --- | --- |
| only | 1431 | 1541 |
| before | 1795 | 1905 |
| after | 1795 | 1905 |

## Early exits

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1378 | 1.0000 | 0 | 0 | 32 |
| One | 1385 | 0.9711 | 6 | 4 | 22 |
| Pair | 1392 | 1.0101 | 7 | 12 | 13 |
| Four | 1407 | 0.9776 | 6 | 7 | 19 |
| Eight | 1439 | 0.9948 | 6 | 8 | 18 |
| Every | 1495 | 0.9827 | 7 | 8 | 17 |
| Narrow | 1394 | 1.0029 | 5 | 9 | 18 |
| Copy | 1378 | 0.9968 | 0 | 0 | 32 |

| Bytes | Engine | Prior | One | Pair | Four | Eight | Every | Narrow | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.659 | 2.185 | 2.395 | 2.176 | 2.386 | 2.168 | 2.377 | 2.647 |
| 16 | Chromium | 2.900 | 2.500 | 2.400 | 2.500 | 2.400 | 2.500 | 2.650 | 2.950 |
| 16 | Firefox | 3.500 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 16 | WebKit | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 3.317 | 3.186 | 2.729 | 2.736 | 2.780 | 2.857 | 2.910 | 3.309 |
| 32 | Chromium | 3.200 | 3.150 | 3.000 | 3.000 | 3.050 | 3.000 | 3.200 | 3.200 |
| 32 | Firefox | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| 32 | WebKit | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 48 | Node | 3.423 | 3.346 | 3.940 | 3.339 | 3.583 | 3.352 | 3.904 | 3.218 |
| 48 | Chromium | 3.450 | 3.600 | 4.000 | 3.600 | 3.600 | 3.650 | 3.750 | 3.550 |
| 48 | Firefox | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 |
| 48 | WebKit | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.500 |
| 64 | Node | 3.972 | 4.021 | 4.321 | 3.996 | 4.037 | 3.867 | 4.266 | 3.928 |
| 64 | Chromium | 4.250 | 4.100 | 4.350 | 4.550 | 4.350 | 4.400 | 4.150 | 4.150 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 0 to 127 | Node | 4.479 | 4.530 | 4.648 | 4.714 | 4.811 | 4.796 | 4.622 | 4.448 |
| 0 to 127 | Chromium | 4.700 | 4.700 | 4.800 | 4.900 | 5.050 | 4.900 | 4.800 | 4.700 |
| 0 to 127 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 5.000 |
| 0 to 127 | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 128 to 255 | Node | 8.834 | 8.986 | 9.013 | 9.078 | 9.081 | 9.212 | 8.968 | 8.822 |
| 128 to 255 | Chromium | 9.050 | 9.000 | 9.300 | 9.350 | 9.450 | 9.700 | 9.300 | 9.150 |
| 128 to 255 | Firefox | 10.000 | 9.000 | 9.500 | 10.000 | 11.000 | 12.500 | 10.000 | 9.500 |
| 128 to 255 | WebKit | 10.000 | 9.500 | 10.000 | 9.500 | 10.000 | 10.000 | 10.000 | 10.000 |
| 512 to 639 | Node | 18.187 | 17.963 | 17.869 | 17.794 | 18.141 | 17.643 | 18.130 | 17.905 |
| 512 to 639 | Chromium | 17.050 | 16.850 | 16.750 | 17.050 | 16.900 | 17.050 | 17.150 | 17.200 |
| 512 to 639 | Firefox | 16.500 | 17.000 | 17.000 | 16.500 | 16.500 | 16.500 | 16.000 | 17.000 |
| 512 to 639 | WebKit | 21.000 | 21.500 | 23.000 | 21.500 | 23.000 | 21.000 | 23.000 | 21.000 |
| 256 to 383 | Node | 11.510 | 12.174 | 11.921 | 11.958 | 11.838 | 12.187 | 11.806 | 11.721 |
| 256 to 383 | Chromium | 12.550 | 12.000 | 12.250 | 12.200 | 12.450 | 11.950 | 12.300 | 12.700 |
| 256 to 383 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 11.000 |
| 256 to 383 | WebKit | 13.000 | 13.000 | 15.000 | 13.000 | 15.000 | 13.000 | 15.000 | 12.000 |

## Whole vectors

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1378 | 1.0000 | 0 | 0 | 32 |
| Single | 1405 | 0.9952 | 3 | 4 | 25 |
| Separate | 1450 | 1.0357 | 2 | 12 | 18 |
| Reverse | 1450 | 0.9967 | 5 | 12 | 15 |
| Band2 | 1437 | 0.9872 | 5 | 6 | 21 |
| Band4 | 1488 | 0.9747 | 8 | 7 | 17 |
| Band8 | 1597 | 0.9948 | 6 | 7 | 19 |
| Copy | 1378 | 0.9958 | 0 | 0 | 32 |

| Bytes | Engine | Prior | Single | Separate | Reverse | Band2 | Band4 | Band8 | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.964 | 2.779 | 2.929 | 2.746 | 2.834 | 2.587 | 2.775 | 2.959 |
| 16 | Chromium | 2.950 | 2.900 | 2.900 | 3.250 | 2.500 | 2.500 | 2.500 | 3.000 |
| 16 | Firefox | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| 16 | WebKit | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 2.000 |
| 32 | Node | 3.201 | 3.081 | 2.824 | 2.710 | 2.717 | 2.837 | 3.037 | 3.139 |
| 32 | Chromium | 3.500 | 3.300 | 3.550 | 2.900 | 3.400 | 2.950 | 3.100 | 3.400 |
| 32 | Firefox | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 |
| 48 | Node | 3.437 | 3.797 | 4.316 | 4.113 | 3.497 | 3.213 | 3.551 | 3.496 |
| 48 | Chromium | 3.600 | 3.600 | 4.100 | 4.050 | 3.650 | 3.500 | 3.600 | 3.550 |
| 48 | Firefox | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 |
| 48 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 64 | Node | 3.973 | 3.974 | 4.246 | 4.250 | 3.780 | 3.358 | 3.900 | 3.965 |
| 64 | Chromium | 4.000 | 4.000 | 4.400 | 4.350 | 4.000 | 3.600 | 4.300 | 4.100 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| 0 to 127 | Node | 4.372 | 4.442 | 4.625 | 4.675 | 4.452 | 4.484 | 4.558 | 4.413 |
| 0 to 127 | Chromium | 4.700 | 4.700 | 4.900 | 4.850 | 4.700 | 4.700 | 4.800 | 4.600 |
| 0 to 127 | Firefox | 4.500 | 5.000 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 0 to 127 | WebKit | 4.500 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 128 to 255 | Node | 8.686 | 8.756 | 8.934 | 8.940 | 8.760 | 8.750 | 8.871 | 8.620 |
| 128 to 255 | Chromium | 9.200 | 9.300 | 9.600 | 9.600 | 9.300 | 9.400 | 9.300 | 9.100 |
| 128 to 255 | Firefox | 9.500 | 9.000 | 9.000 | 9.000 | 10.000 | 10.000 | 10.000 | 9.000 |
| 128 to 255 | WebKit | 9.000 | 9.000 | 9.000 | 8.500 | 9.000 | 9.000 | 9.000 | 9.000 |
| 512 to 639 | Node | 17.954 | 18.011 | 17.823 | 18.178 | 18.143 | 18.188 | 18.108 | 17.955 |
| 512 to 639 | Chromium | 16.900 | 16.800 | 16.700 | 16.850 | 16.750 | 16.850 | 16.750 | 17.150 |
| 512 to 639 | Firefox | 15.500 | 16.000 | 17.000 | 17.000 | 16.000 | 16.000 | 17.000 | 16.000 |
| 512 to 639 | WebKit | 19.000 | 19.000 | 20.000 | 20.000 | 19.000 | 21.000 | 21.000 | 19.000 |
| 256 to 383 | Node | 11.455 | 11.952 | 12.008 | 11.961 | 12.064 | 11.891 | 12.188 | 11.731 |
| 256 to 383 | Chromium | 12.400 | 11.800 | 12.500 | 12.500 | 11.900 | 11.900 | 11.950 | 12.250 |
| 256 to 383 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 11.000 | 12.000 | 12.000 | 11.000 |
| 256 to 383 | WebKit | 12.000 | 12.000 | 13.000 | 12.000 | 12.000 | 13.000 | 14.000 | 12.000 |

## Alignment

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1378 | 1.0000 | 0 | 0 | 32 |
| Low | 1378 | 1.0251 | 0 | 5 | 27 |
| Later | 1378 | 0.9836 | 4 | 0 | 28 |
| At768 | 1378 | 0.9743 | 7 | 1 | 24 |
| Kilo | 1378 | 0.9633 | 12 | 1 | 19 |
| Twice | 1378 | 0.9580 | 14 | 0 | 18 |
| Off | 1318 | 0.9627 | 21 | 7 | 4 |
| Copy | 1378 | 1.0116 | 0 | 0 | 32 |

| Bytes | Engine | Prior | Low | Later | At768 | Kilo | Twice | Off | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.509 | 5.697 | 5.427 | 5.805 | 5.752 | 5.817 | 6.299 | 5.847 |
| 128 | Chromium | 5.400 | 5.300 | 5.400 | 5.400 | 5.300 | 5.300 | 5.200 | 5.550 |
| 128 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 5.000 | 6.000 |
| 128 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 384 to 511 | Node | 12.076 | 14.709 | 11.979 | 11.977 | 11.789 | 11.958 | 12.593 | 11.966 |
| 384 to 511 | Chromium | 12.850 | 14.300 | 12.900 | 12.550 | 12.600 | 12.550 | 12.200 | 12.500 |
| 384 to 511 | Firefox | 12.000 | 13.500 | 12.000 | 12.000 | 12.500 | 12.000 | 12.000 | 13.000 |
| 384 to 511 | WebKit | 13.000 | 17.000 | 13.000 | 13.000 | 13.000 | 13.000 | 16.000 | 13.000 |
| 512 to 639 | Node | 16.668 | 16.934 | 14.003 | 13.448 | 13.845 | 13.495 | 14.514 | 16.470 |
| 512 to 639 | Chromium | 16.850 | 17.300 | 15.300 | 16.350 | 15.350 | 15.850 | 14.800 | 16.850 |
| 512 to 639 | Firefox | 14.000 | 14.500 | 14.000 | 14.000 | 14.000 | 14.000 | 14.000 | 15.000 |
| 512 to 639 | WebKit | 19.000 | 19.000 | 15.000 | 15.000 | 15.000 | 15.000 | 18.000 | 19.000 |
| 640 to 767 | Node | 19.178 | 19.293 | 19.257 | 17.286 | 16.608 | 16.851 | 17.395 | 19.475 |
| 640 to 767 | Chromium | 19.500 | 19.550 | 19.550 | 17.400 | 17.300 | 17.300 | 15.550 | 19.450 |
| 640 to 767 | Firefox | 18.000 | 18.000 | 18.000 | 17.000 | 16.500 | 16.500 | 16.000 | 18.000 |
| 640 to 767 | WebKit | 20.000 | 20.000 | 20.000 | 17.000 | 17.000 | 17.000 | 19.000 | 20.000 |
| 768 to 895 | Node | 20.442 | 20.197 | 19.991 | 20.587 | 19.017 | 19.547 | 19.285 | 21.469 |
| 768 to 895 | Chromium | 20.700 | 20.550 | 20.700 | 20.600 | 19.550 | 19.700 | 17.450 | 20.600 |
| 768 to 895 | Firefox | 19.000 | 19.000 | 19.000 | 19.000 | 18.000 | 18.000 | 18.000 | 19.000 |
| 768 to 895 | WebKit | 20.000 | 20.000 | 20.000 | 20.000 | 19.000 | 19.000 | 21.000 | 20.000 |
| 1024 to 1151 | Node | 23.351 | 23.329 | 23.260 | 23.496 | 23.800 | 21.041 | 20.874 | 23.535 |
| 1024 to 1151 | Chromium | 22.900 | 22.550 | 22.550 | 23.100 | 22.900 | 22.050 | 20.300 | 23.500 |
| 1024 to 1151 | Firefox | 22.000 | 22.000 | 22.000 | 22.000 | 23.000 | 21.000 | 20.000 | 23.000 |
| 1024 to 1151 | WebKit | 24.000 | 24.000 | 24.000 | 24.000 | 24.000 | 23.000 | 26.000 | 24.000 |
| 2048 to 2175 | Node | 34.969 | 35.398 | 34.440 | 35.163 | 34.991 | 34.872 | 33.254 | 34.900 |
| 2048 to 2175 | Chromium | 34.650 | 34.950 | 34.500 | 35.150 | 34.250 | 34.400 | 31.100 | 34.800 |
| 2048 to 2175 | Firefox | 33.500 | 34.000 | 33.000 | 33.000 | 34.000 | 34.000 | 31.000 | 34.000 |
| 2048 to 2175 | WebKit | 40.000 | 40.000 | 40.000 | 40.000 | 40.000 | 40.000 | 39.000 | 40.500 |
| 256 to 383 | Node | 10.743 | 10.827 | 10.969 | 10.784 | 10.658 | 10.828 | 11.276 | 10.799 |
| 256 to 383 | Chromium | 11.550 | 11.500 | 11.550 | 11.500 | 11.400 | 11.600 | 10.900 | 11.700 |
| 256 to 383 | Firefox | 11.000 | 11.000 | 11.500 | 11.500 | 11.000 | 11.500 | 11.000 | 11.000 |
| 256 to 383 | WebKit | 11.000 | 11.000 | 11.000 | 11.000 | 11.000 | 11.000 | 14.000 | 11.000 |

## Combined changes

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1378 | 1.0000 | 0 | 0 | 32 |
| Twice | 1378 | 0.9934 | 5 | 2 | 25 |
| Early | 1385 | 0.9724 | 9 | 5 | 18 |
| Outside | 1488 | 0.9908 | 11 | 6 | 15 |
| Inside | 1488 | 0.9524 | 13 | 5 | 14 |
| LowBits | 1459 | 0.9878 | 10 | 7 | 15 |
| Wrap | 1462 | 0.9785 | 8 | 5 | 19 |
| Copy | 1378 | 0.9934 | 0 | 0 | 32 |

| Bytes | Engine | Prior | Twice | Early | Outside | Inside | LowBits | Wrap | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 2.624 | 2.648 | 2.165 | 2.381 | 2.368 | 2.365 | 2.372 | 2.638 |
| 16 | Chromium | 2.650 | 2.600 | 2.200 | 2.300 | 2.400 | 2.300 | 2.400 | 2.700 |
| 16 | Firefox | 3.000 | 3.000 | 2.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 |
| 16 | WebKit | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 |
| 32 | Node | 2.906 | 3.257 | 2.892 | 2.738 | 2.681 | 2.652 | 2.872 | 3.021 |
| 32 | Chromium | 2.950 | 3.000 | 2.900 | 2.600 | 2.850 | 3.050 | 3.000 | 2.900 |
| 32 | Firefox | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.000 | 3.000 |
| 48 | Node | 3.144 | 3.168 | 3.152 | 3.001 | 3.141 | 2.855 | 2.967 | 3.143 |
| 48 | Chromium | 3.200 | 3.200 | 3.300 | 3.200 | 3.400 | 3.100 | 3.000 | 3.200 |
| 48 | Firefox | 3.000 | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| 48 | WebKit | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| 64 | Node | 3.667 | 3.655 | 3.676 | 3.142 | 3.225 | 3.518 | 3.666 | 3.661 |
| 64 | Chromium | 3.700 | 3.700 | 3.700 | 3.300 | 3.300 | 3.800 | 3.950 | 3.700 |
| 64 | Firefox | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 4.000 | 4.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 4.000 | 4.000 | 3.000 |
| 0 to 127 | Node | 4.038 | 4.028 | 4.101 | 4.136 | 4.140 | 4.095 | 4.482 | 4.022 |
| 0 to 127 | Chromium | 4.250 | 4.200 | 4.250 | 4.300 | 4.300 | 4.200 | 4.500 | 4.200 |
| 0 to 127 | Firefox | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 5.000 | 4.000 | 4.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 128 to 255 | Node | 8.007 | 7.983 | 8.146 | 8.072 | 8.096 | 8.073 | 8.216 | 7.999 |
| 128 to 255 | Chromium | 8.300 | 8.300 | 8.400 | 8.400 | 8.450 | 8.450 | 8.300 | 8.300 |
| 128 to 255 | Firefox | 8.000 | 9.000 | 8.500 | 9.000 | 8.000 | 8.000 | 8.000 | 8.000 |
| 128 to 255 | WebKit | 9.000 | 9.000 | 9.000 | 9.000 | 9.000 | 9.000 | 9.000 | 9.000 |
| 512 to 639 | Node | 16.031 | 13.210 | 13.456 | 13.596 | 13.216 | 13.326 | 13.186 | 16.008 |
| 512 to 639 | Chromium | 15.700 | 14.200 | 13.700 | 13.800 | 14.150 | 14.550 | 14.300 | 15.800 |
| 512 to 639 | Firefox | 14.000 | 14.000 | 13.000 | 14.000 | 14.000 | 14.000 | 13.000 | 14.000 |
| 512 to 639 | WebKit | 19.000 | 15.000 | 15.000 | 16.000 | 15.000 | 16.000 | 16.000 | 19.000 |
| 256 to 383 | Node | 10.423 | 10.430 | 10.720 | 10.811 | 10.440 | 10.571 | 10.459 | 10.491 |
| 256 to 383 | Chromium | 11.250 | 11.300 | 10.700 | 10.850 | 11.100 | 11.500 | 11.400 | 11.200 |
| 256 to 383 | Firefox | 11.000 | 11.000 | 11.000 | 11.000 | 11.000 | 10.000 | 11.000 | 10.500 |
| 256 to 383 | WebKit | 11.500 | 11.000 | 12.000 | 13.000 | 12.000 | 12.000 | 12.000 | 11.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/vector-exits/probes/runs.json) | 26 | 5,368,709,120 | 123 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct, memory_pressure_over_5pct |
| [bands](history/vector-exits/bands/runs.json) | 26 | 5,368,709,120 | 117 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct |
| [align](history/vector-exits/align/runs.json) | 26 | 5,368,709,120 | 174 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct |
| [groups](history/vector-exits/groups/runs.json) | 26 | 5,368,709,120 | 102 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct |
| [compiled](history/vector-exits/compiled/runs.json) | 26 | 32,212,254,720 | 1095 | cpu_policy_changed, cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct, platform_changed, profile_changed |
| [repeat](history/vector-exits/repeat/runs.json) | 26 | 32,212,254,720 | 1107 | cpu_policy_changed, cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct, memory_pressure_over_5pct, platform_changed, profile_changed |
| [review](history/vector-exits/review/runs.json) | 26 | 8,053,063,680 | 400 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

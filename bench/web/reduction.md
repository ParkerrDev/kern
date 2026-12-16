# Counting long fields in the caller

Metal Lang now puts a checked SIMD counter for fields of 256 bytes or more directly into an eligible loop. On Node at 256 bytes, a batch of 1,048,576 fields went from 9.915 to 8.090 ms against 1bcd636. The repeat went from 10.120 to 7.783 ms. On the same engine at 32 bytes the new version took **9.4% and 16.0% longer**.

Across 24 cases at 256 bytes and above, the geometric mean of the new time divided by the old time was 0.9101 in the first run and 0.9170 in the repeat. Nine leads and no losses passed the checks for order and duplicate builds. Below 128 bytes the ratios were 1.0272 and 1.0121. All seven repeatable regressions against 1bcd636 were on Node or Chromium at widths below 256.

The 24 cases used to select the change improved more than the full suite. Their time ratios were 0.9188 and 0.9275. The other 64 cases took slightly longer in aggregate, with ratios of 1.0132 and 1.0044. Across all 88 cases the ratios were 0.9865 and 0.9828. Metal Lang beat 1bcd636 in 16 cases and trailed in seven. The other 65 were tied or uncertain.

Against the fastest of C, C++, Rust, AssemblyScript and Zig, Metal Lang led in **65 cases**, trailed in **four** and had **19 tied or uncertain results**. AssemblyScript led at 16 and 32 bytes on Node and 16 bytes on Firefox. C and C++ led at 512 to 639 bytes on WebKit. Both runs tied C and C++ at 12 ms for 256 to 383 bytes on WebKit.

The [first run](history/reduction/compiled/runs.json) and [repeat](history/reduction/repeat/runs.json) both recorded throttling and CPU and I/O pressure. These are local observations. The monitor did not run host acceptance tests.

## Why change where the loop runs?

In the [previous comparison](inline-blocks.md), Metal Lang handled lengths from 16 through 255 in the caller. On Node the optimized code depended on which length it saw first. At 128 bytes the caller never reached the long counter. Node left that counter separate even after the workload changed. When the first fields were 256 to 383 bytes, Node inlined the counter. The 256-byte regression against bac82b8 was visible in both orders.

The [row loop](scan_rows.kn) has a single call site for that helper. In this case the [linker](../../src/wasm_stream.s) can put the loop into the caller and omit the helper from the module. The full stream program grows from 1,771 to 1,795 bytes. Removing the unrelated stream I/O leaves a driver that grows from 1,363 to 1,378 bytes. Its 1,285-byte caller replaces an 802-byte caller and a 456-byte helper. The 17-byte wrapper stays identical. The type and function sections shrink when the call disappears.

Metal Lang makes this decision after seeing every procedure. The caller must have at most 112 combined parameters and locals, counting compiler temporaries. The loop needs 16 fresh slots, so its last local index is at most 127. If several sites need a long counter, or the caller is too large, Metal Lang keeps one separate counter. If any site needs a general count, all calls use the general helper. Earlier fixed and short inline cases still apply.

The [generator](../../tools/wasm_ops.py) assembles the same named locals at positions 0 and 112. It checks that only the one-byte local operands change and records their offsets. During linking Metal Lang copies the five operands into fresh locals in reverse stack order and clears the scalar and vector totals on **every** visit. A regular function call gets fresh zeroes automatically. A loop inside the caller must provide them itself. All 64-bit start, length and key checks still precede the first load.

### Summing four lanes

After at most 63 steps of 128 bytes each, the specialized counter widens its byte counts. As before, it accumulates four 32-bit counts across chunks. To sum them at the end, Metal Lang now reads the vector as two 64-bit words. If the counts are `a, b, c, d`, adding those words gives `(a + c) + (b + d) * 2^32`. A shift right by 32 gives `b + d`. Adding it to the packed sum and taking the low 32 bits gives the full vector count.

The four counts and any alignment prefix together cannot exceed 512 MiB, so no carry crosses between the two sums. [Lean](../../proofs/WasmCount.lean) checks this arithmetic and the new local index bound. These proofs assume the model's count and capacity limits. They do not prove that the compiler emits the intended bytes.

Running the generator with `--check` also compares the relocated fragment against a fresh assembly at each intermediate local base.

The [compiler checks](../../tests/wasm_fixed.mjs) exercise 112 and 113 occupied slots, multiple calls in a procedure and across procedures, changes of key, invalid slices, traps and reuse of a faulted instance. The [export test](long_check.js) compares the single site and two programs with a general call before or after it. Both mixed programs retain their original binaries. The [driver tests](test_spans.mjs) run 47,135,616 queries across 22 distinct drivers. They check every match pattern below 16 bytes and include fully matching inputs across chunk boundaries up to 327,585 bytes.

## Candidate selection

Each experiment uses six workloads, two schedules, four engines, seven measured rounds per schedule and identical copies of 1bcd636 as controls. The probes start with a disassembly of the same checked module. All variants keep the range and key checks. The tables show the geometric mean of the 24 ratios of pooled median time to Prior. A lead or loss requires the same direction in each schedule and a pooled margin above the Prior to Copy gap.

1. [Reduction](reduce_probes.py). Words sums two 64-bit halves. Join combines the four byte counts before widening. At 31 groups of eight vectors the combined value per byte is at most 248, so Join reduces every 3,968 bytes. Both combines those changes. Half uses two live counters. Product multiplies the packed 16-bit counts by `0x0001000100010001` and extracts the top word. Direct sums two 64-bit halves after every chunk. Product was faster in ten cases but slower in one. At 384 bytes on WebKit its first schedule took 15 ms against 12 ms for Prior.
2. [Loop controls](reduce_steps.py). Step64 and Step32 count down in smaller steps, with chunk limits of 4,032 and 4,064 bytes. Down counts down in 128-byte steps. Range combines two continuation tests and Stop exits on a short remainder first. All use Product's final sum. Step32 shrank the driver to 1,276 bytes but lost in 20 cases.
3. [Call placement](reduce_inline.py). Inline embeds the previous helper. The other variants embed the named reductions. Plain Inline reduced the geometric mean time ratio to 0.9376. InWords reached 0.9213. InBoth, InProduct and InDirect reached 0.9124, 0.9164 and 0.9189. We selected **InWords** to keep the full 8,064-byte chunk and avoid extra reductions on long inputs. The timed fields stop at 1,151 bytes, so these samples cannot resolve that tradeoff on large inputs. The tests above check correctness there.

The [compiled comparison](reduce_runs.py) requires the emitted Metal Lang driver to match InWords byte for byte. Both the original programs and their resident drivers for the five peers and Prior must match the [previous manifest](history/inline-blocks/compiled/builds.json). The repeat checks every driver hash before timing the same binaries again.

## What the engines ran

The [AssemblyScript row function](scan_rows.ts) uses [a 16-byte loop](count.ts). Its Wasm takes a comparison mask and population count for each full vector. The optimized Node caller contains four copies of that sequence, using `vpcmpeqb`, `vpmovmskb` and `popcntl`. At 16 bytes this small loop competes with Metal Lang's longer chain of length tests.

The [C and C++ code](count_matched.c) aligns fields of at least 512 bytes before counting complete 128-byte groups. It combines matching bytes in pairs, then handles complete groups of 64 and 16 with masks. Clang's Wasm assembly and the disassembled binary both contain `i8x16.eq` and `i8x16.sub` in the bulk loop. This work happens in a callee. A short optimized caller alone cannot tell us how much work a peer does.

For Metal Lang, the [Node diagnostic](reduce_diagnostics.py) records the optimized caller after 16 batches at each of three starting lengths. It also performs 16 more batches at the opposite starting length in separate switch tests. The [archive](history/reduction/compiled/diagnostics.json) contains normalized listings, body sizes and the resulting caller hashes. The [build manifest](history/reduction/compiled/builds.json) identifies each original module and timed driver.

On Node, all three Metal Lang warmups produced the same 2,968 instruction bytes after normalization. The code contains 32 byte subtractions, two `vpextrq` instructions and a right shift by 32 for the packed sum. The prior caller had 1,344 bytes after a 64- or 128-byte start and 2,920 after a 256 to 383 byte start. Switching lengths preserved the initial optimized listing for each build. Node's separate inlining trace reports no callee for the new caller. These observations cover Node on x86-64. We did not capture optimized browser machine code.

The [paired warmup test](reduce_warmup.py) ran eight separate Node processes. Each pair held the binaries, measured workloads, salts and shuffle order constant. One process began with 16 batches at 128 bytes. The other began with 16 batches at 256 to 383. We balanced which went first and used each schedule twice. The table gives medians of four process medians per treatment, with identical copies of both builds. It excludes the initial batches, which remain in the raw samples as `intro`.

At 256 bytes, 1bcd636 took 10.183 ms after the short start and 8.909 ms after the long one. All four pairs favored the long start. Metal Lang took 7.795 and 7.810 ms, with two pairs favoring each start. At 256 to 383 bytes both builds took about 10.4 ms after the long start. The advantage was concentrated in the short start. CPU conditions and other order effects may also affect these timings.

## Measurement limits

The [harness](scan_rows.js) times the entire row loop over 1,048,576 fields in resident memory. It includes row arithmetic and output stores. Startup, I/O, output resets, reference histogram checks and the input integrity check are outside the timer. All engines run the same batches. The Metal Lang driver retains checked arithmetic and byte ranges. Rust uses checked slices. The other peers use raw memory. C and C++ have identical drivers.

One batch uses all 16 offsets and all 256 keys. Within each range the lengths occur equally often. The raw label `aligned` means 64 bytes at all offsets. The workload covering 0 to 255 bytes shares a bit between length and key. A single batch there does not cover every combination.

Each workload gets three warmups and the same salt across implementations within a round. The reversed schedule reverses engine, workload and instance creation order. The seeded shuffle then operates on that reversed list. Two compiled runs of 13 timed rounds per workload and order give 4,576 rounds. The three exploratory experiments add 1,008 rounds. All ran on logical CPU 26 of one Intel Core i9-14900HX, Linux 7.3.6-17-omarchy, at nice level 18 with idle I/O priority.

Times are median milliseconds per batch. **Both orders** compares Metal Lang with the fastest peer separately in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. **Copy gap** is the larger absolute difference between pooled medians of Metal Lang and Copy or of C and C++. **Within gap** includes margins no larger than this difference. Equal medians may reflect timer resolution. Identical instances can share compiled code. These checks do not provide confidence intervals.

## Reproduce

Use the [web toolchain](README.md) and the tool versions in the [manifest](history/reduction/compiled/builds.json). Set `TMPDIR` to a directory on disk and `cpu` to an available logical CPU. Leave another CPU available for host observations.

```sh
(cd bench/web/history/reduction && sha256sum -c SHA256SUMS)
python3 bench/web/reduce_report.py
python3 bench/web/test_reduce_runs.py
make -j1 slop wasm-proofs
python3 tools/wasm_ops.py --check
KERN_WABT=1 node tests/wasm_fixed.mjs
out="$PWD/build/web-bench/reduction"
mkdir -p "$out/src-1bcd636" "$out/probes"
git archive 1bcd636 Makefile src native | tar -xf - -C "$out/src-1bcd636"
make -C "$out/src-1bcd636" -j1 slop
cp "$out/src-1bcd636/slop" "$out/1bcd636"
objcopy --strip-debug "$out/1bcd636" "$out/prior-stripped"
objcopy --strip-debug slop "$out/slop-stripped"
./slop --help >"$out/cli.txt" 2>&1 || test $? = 1
sha256sum "$out/prior-stripped" "$out/slop-stripped" "$out/cli.txt"
```

GNU Binutils 2.47 includes the build path in debug information. The following hashes exclude those sections. Timing began on 85ce9b3 plus the counter change. The combined build through 42e5639 reproduced the driver manifest, including the same peer and Metal Lang binaries.

| Input | SHA-256 |
| --- | --- |
| 1bcd636 compiler | `ae72f5f8e372661a2d895adcdeea371651652e132c9451f79be0b344a0aaa2c2` |
| Timed compiler | `01c61d51888b709cd80b200a3fb3ef83bf482a4db60ca07ff196d6509da693b2` |
| Combined compiler | `01c61d51888b709cd80b200a3fb3ef83bf482a4db60ca07ff196d6509da693b2` |
| Metal Lang CLI help including its final newline | `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a` |

Rebuild the drivers and optimized code without retiming on a matching host.

```sh
python3 bench/web/reduce_runs.py
python3 bench/web/reduce_diagnostics.py
python3 bench/web/reduce_report.py --rebuilt
node bench/web/test_spans.mjs reduction
```

To measure new samples, use the same two compiler builds. The final command reads your local files separately from the [pinned samples](history/reduction).

```sh
python3 bench/web/reduce_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/reduce_steps.py --cpu "$cpu"
python3 bench/web/reduce_inline.py --cpu "$cpu"
python3 bench/web/reduce_runs.py --cpu "$cpu"
python3 bench/web/reduce_runs.py --cpu "$cpu" --repeat
python3 bench/web/reduce_warmup.py --cpu "$cpu"
python3 bench/web/reduce_diagnostics.py
python3 bench/web/reduce_report.py --input "$out" --rebuilt
```

The compiled directory contains Clang and Rust assembly, Wasm, disassemblies, Node listings and traces. The [web report](report.py) checks the archive and regenerates the tables below.

<!-- reduction results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

Both schedules must agree in both runs. In each run the difference between pooled medians must exceed the copy gap. Other results include ties and small or inconsistent differences.

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| Below 128 | 1bcd636 | 2 | 6 | 32 |
| Below 128 | Fastest peer | 24 | 3 | 13 |
| 128 to 255 only | 1bcd636 | 2 | 1 | 9 |
| 128 to 255 only | Fastest peer | 8 | 0 | 4 |
| Across a boundary | 1bcd636 | 3 | 0 | 9 |
| Across a boundary | Fastest peer | 12 | 0 | 0 |
| At least 256 | 1bcd636 | 9 | 0 | 15 |
| At least 256 | Fastest peer | 21 | 1 | 2 |
| Probed lengths | 1bcd636 | 10 | 0 | 14 |
| Probed lengths | Fastest peer | 20 | 1 | 3 |
| Other lengths | 1bcd636 | 6 | 7 | 51 |
| Other lengths | Fastest peer | 45 | 3 | 16 |
| All | 1bcd636 | 16 | 7 | 65 |
| All | Fastest peer | 65 | 4 | 19 |

The first four groups separate the inputs by field length. The next two split the same 88 cases into the 24 used during selection and the other 64.

### Repeatable losses in milliseconds per batch

| Against | Bytes | Engine | First Slop | First best | Build | Repeat Slop | Repeat best | Build |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1bcd636 | 64 | Node | 3.642 | 3.561 | Prior | 3.651 | 3.608 | Prior |
| 1bcd636 | 192 | Node | 7.443 | 7.347 | Prior | 7.481 | 7.363 | Prior |
| 1bcd636 | 32 | Node | 3.055 | 2.793 | Prior | 3.390 | 2.923 | Prior |
| 1bcd636 | 80 | Node | 3.899 | 3.869 | Prior | 3.904 | 3.889 | Prior |
| 1bcd636 | 112 | Node | 4.846 | 4.739 | Prior | 4.860 | 4.680 | Prior |
| 1bcd636 | 112 | Chromium | 5.000 | 4.800 | Prior | 5.000 | 4.850 | Prior |
| 1bcd636 | 64 to 127 | Chromium | 5.000 | 4.900 | Prior | 5.000 | 4.800 | Prior |
| Fastest peer | 16 | Node | 2.615 | 2.586 | AssemblyScript | 2.623 | 2.593 | AssemblyScript |
| Fastest peer | 16 | Firefox | 3.000 | 2.000 | AssemblyScript | 3.000 | 2.000 | AssemblyScript |
| Fastest peer | 32 | Node | 3.055 | 2.713 | AssemblyScript | 3.390 | 2.731 | AssemblyScript |
| Fastest peer | 512 to 639 | WebKit | 21.000 | 19.000 | C, C++ | 19.000 | 17.000 | C, C++ |

### Time ratios against 1bcd636

Each case contributes equally to the geometric mean of Slop time divided by prior time. Below one means less time. Pooled columns use all rounds in that run. Normal and reversed columns use each order separately. All cases are included.

| Fields | Cases | First pooled | Normal | Reversed | Repeat pooled | Normal | Reversed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Below 128 | 40 | 1.0272 | 1.0138 | 1.0302 | 1.0121 | 1.0068 | 0.9908 |
| 128 to 255 only | 12 | 1.0118 | 1.0040 | 1.0167 | 1.0111 | 1.0182 | 0.9996 |
| Across a boundary | 12 | 0.9878 | 0.9952 | 0.9925 | 0.9949 | 0.9815 | 0.9792 |
| At least 256 | 24 | 0.9101 | 0.8877 | 0.9504 | 0.9170 | 0.8890 | 0.9600 |
| Probed lengths | 24 | 0.9188 | 0.8986 | 0.9527 | 0.9275 | 0.9048 | 0.9645 |
| Other lengths | 64 | 1.0132 | 1.0038 | 1.0196 | 1.0044 | 0.9975 | 0.9885 |
| All | 88 | 0.9865 | 0.9740 | 1.0009 | 0.9828 | 0.9713 | 0.9819 |

### Results by width

The first two counts use just the pooled medians against 1bcd636 in the two runs. The peer columns also require both schedules and both copy checks.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 128 | 2 | 0 | 3 | 0 | 1 |
| 128 to 255 | 1 | 1 | 3 | 0 | 1 |
| 112 to 143 | 1 | 1 | 4 | 0 | 0 |
| 0 to 127 | 1 | 1 | 3 | 0 | 1 |
| 64 | 0 | 2 | 3 | 0 | 1 |
| 192 | 0 | 2 | 2 | 0 | 2 |
| 240 to 271 | 3 | 0 | 4 | 0 | 0 |
| 0 to 255 | 1 | 0 | 4 | 0 | 0 |
| 16 | 0 | 2 | 0 | 2 | 2 |
| 32 | 1 | 1 | 0 | 1 | 3 |
| 96 | 1 | 0 | 2 | 0 | 2 |
| 0 to 15 | 1 | 0 | 3 | 0 | 1 |
| 48 | 1 | 2 | 3 | 0 | 1 |
| 80 | 0 | 3 | 3 | 0 | 1 |
| 112 | 0 | 2 | 4 | 0 | 0 |
| 64 to 127 | 1 | 1 | 3 | 0 | 1 |
| 384 to 511 | 4 | 0 | 4 | 0 | 0 |
| 384 | 4 | 0 | 4 | 0 | 0 |
| 512 to 639 | 3 | 1 | 3 | 1 | 0 |
| 256 | 4 | 0 | 4 | 0 | 0 |
| 1024 to 1151 | 4 | 0 | 3 | 0 | 1 |
| 256 to 383 | 4 | 0 | 3 | 0 | 1 |
| Total | 37 | 19 | 65 | 4 | 19 |

### Order effects at 256 bytes and above

Each cell gives the Slop and 1bcd636 medians in milliseconds per batch. The normal schedule starts at 128 bytes and the reversed schedule starts at 256 to 383 bytes.

| Bytes | Engine | First normal | First reversed | Repeat normal | Repeat reversed |
| --- | --- | --- | --- | --- | --- |
| 256 to 383 | Node | 10.687 / 12.189 | 11.306 / 11.360 | 10.690 / 12.488 | 10.364 / 10.339 |
| 256 to 383 | Chromium | 11.500 / 12.300 | 11.900 / 11.600 | 11.200 / 12.200 | 11.100 / 10.700 |
| 256 to 383 | Firefox | 11.000 / 12.000 | 10.000 / 12.000 | 11.000 / 12.000 | 10.000 / 11.000 |
| 256 to 383 | WebKit | 12.000 / 13.000 | 12.000 / 13.000 | 12.000 / 14.000 | 12.000 / 13.000 |
| 384 to 511 | Node | 11.587 / 13.150 | 11.627 / 11.577 | 11.615 / 13.140 | 11.591 / 11.582 |
| 384 to 511 | Chromium | 12.300 / 13.400 | 12.700 / 12.300 | 12.400 / 13.500 | 12.500 / 12.000 |
| 384 to 511 | Firefox | 12.000 / 13.000 | 12.000 / 13.000 | 12.000 / 13.000 | 12.000 / 13.000 |
| 384 to 511 | WebKit | 13.000 / 14.000 | 13.000 / 14.000 | 13.000 / 14.000 | 13.000 / 14.000 |
| 384 | Node | 9.191 / 11.198 | 9.519 / 9.649 | 9.180 / 11.215 | 9.197 / 9.586 |
| 384 | Chromium | 9.800 / 11.400 | 10.000 / 10.300 | 9.700 / 11.500 | 9.700 / 9.800 |
| 384 | Firefox | 9.000 / 11.000 | 9.000 / 10.000 | 9.000 / 11.000 | 10.000 / 10.000 |
| 384 | WebKit | 10.000 / 13.000 | 10.000 / 11.000 | 10.000 / 12.000 | 10.000 / 11.000 |
| 512 to 639 | Node | 15.876 / 17.159 | 16.159 / 15.871 | 16.164 / 17.275 | 15.931 / 15.791 |
| 512 to 639 | Chromium | 15.500 / 17.300 | 16.000 / 16.300 | 18.900 / 20.900 | 15.500 / 15.600 |
| 512 to 639 | Firefox | 14.000 / 16.000 | 14.000 / 16.000 | 14.000 / 16.000 | 14.000 / 15.000 |
| 512 to 639 | WebKit | 21.000 / 20.000 | 20.000 / 20.000 | 19.000 / 18.000 | 19.000 / 20.000 |
| 256 | Node | 7.765 / 9.992 | 8.242 / 9.420 | 8.102 / 10.595 | 7.765 / 8.923 |
| 256 | Chromium | 8.300 / 10.200 | 8.600 / 9.300 | 9.100 / 11.100 | 8.400 / 9.100 |
| 256 | Firefox | 8.000 / 10.000 | 8.000 / 9.000 | 8.000 / 10.000 | 8.000 / 9.000 |
| 256 | WebKit | 9.000 / 11.000 | 9.000 / 10.000 | 9.000 / 10.000 | 9.000 / 9.000 |
| 1024 to 1151 | Node | 22.163 / 22.928 | 23.968 / 23.291 | 23.593 / 23.967 | 22.136 / 21.695 |
| 1024 to 1151 | Chromium | 22.300 / 23.200 | 23.700 / 23.700 | 22.100 / 23.000 | 22.000 / 21.700 |
| 1024 to 1151 | Firefox | 22.000 / 24.000 | 23.000 / 23.000 | 22.000 / 25.000 | 22.000 / 23.000 |
| 1024 to 1151 | WebKit | 26.000 / 26.000 | 25.000 / 27.000 | 24.000 / 24.000 | 24.000 / 27.000 |

### First comparison

Slop recorded **75/8/5** against the lowest peer median and **40/25/23** against 1bcd636, in faster/equal/slower order. The peer result held in both schedules in 81 of 88 cases. In 16 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.035 | 5.220 | 6.791 | 6.755 | 26.079 | 6.727 | 6.814 | 5.053 |
| 128 | Chromium | 5.250 | 5.450 | 7.500 | 7.550 | 23.800 | 6.500 | 6.700 | 5.300 |
| 128 | Firefox | 6.000 | 6.000 | 7.000 | 7.000 | 26.000 | 7.000 | 8.000 | 6.000 |
| 128 | WebKit | 6.000 | 6.000 | 7.000 | 7.000 | 28.000 | 7.500 | 8.000 | 6.000 |
| 128 to 255 | Node | 7.957 | 8.133 | 10.522 | 10.533 | 37.148 | 13.726 | 12.775 | 7.966 |
| 128 to 255 | Chromium | 8.400 | 8.700 | 10.700 | 10.800 | 35.400 | 14.100 | 13.250 | 8.450 |
| 128 to 255 | Firefox | 9.000 | 8.000 | 10.000 | 10.000 | 39.000 | 14.000 | 13.000 | 8.000 |
| 128 to 255 | WebKit | 9.000 | 9.000 | 10.500 | 10.500 | 45.000 | 16.000 | 13.000 | 9.000 |
| 112 to 143 | Node | 5.683 | 5.785 | 9.082 | 9.085 | 27.227 | 11.438 | 10.296 | 5.682 |
| 112 to 143 | Chromium | 6.150 | 6.000 | 9.200 | 9.200 | 25.850 | 11.300 | 10.350 | 6.150 |
| 112 to 143 | Firefox | 6.000 | 6.000 | 7.000 | 7.000 | 28.000 | 12.000 | 11.000 | 6.000 |
| 112 to 143 | WebKit | 7.000 | 6.000 | 8.000 | 8.000 | 31.500 | 14.000 | 11.000 | 7.000 |
| 0 to 127 | Node | 4.004 | 4.073 | 7.492 | 7.497 | 15.871 | 8.705 | 8.659 | 4.003 |
| 0 to 127 | Chromium | 4.200 | 4.100 | 7.500 | 7.500 | 15.300 | 8.850 | 8.700 | 4.200 |
| 0 to 127 | Firefox | 5.000 | 4.000 | 6.000 | 6.000 | 16.500 | 9.000 | 9.000 | 4.000 |
| 0 to 127 | WebKit | 4.000 | 4.500 | 7.000 | 7.000 | 17.000 | 11.000 | 8.000 | 4.000 |
| 64 | Node | 3.642 | 3.561 | 6.191 | 6.192 | 14.254 | 3.885 | 4.932 | 3.640 |
| 64 | Chromium | 3.700 | 3.650 | 5.600 | 5.600 | 13.400 | 4.800 | 4.950 | 3.700 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 192 | Node | 7.443 | 7.347 | 8.256 | 8.253 | 35.549 | 8.894 | 8.977 | 7.430 |
| 192 | Chromium | 7.500 | 7.450 | 8.600 | 8.600 | 32.800 | 9.250 | 9.100 | 7.500 |
| 192 | Firefox | 8.000 | 7.000 | 8.000 | 8.000 | 33.000 | 9.000 | 9.000 | 8.000 |
| 192 | WebKit | 8.000 | 8.000 | 9.000 | 9.000 | 41.000 | 10.000 | 10.000 | 8.000 |
| 240 to 271 | Node | 8.933 | 9.805 | 11.086 | 11.084 | 46.400 | 15.853 | 14.291 | 8.928 |
| 240 to 271 | Chromium | 9.600 | 10.050 | 11.100 | 11.100 | 43.100 | 16.100 | 14.900 | 9.700 |
| 240 to 271 | Firefox | 9.000 | 10.000 | 11.000 | 11.000 | 50.000 | 16.000 | 15.000 | 9.000 |
| 240 to 271 | WebKit | 10.000 | 10.500 | 12.000 | 12.000 | 56.500 | 17.000 | 15.000 | 10.000 |
| 0 to 255 | Node | 5.980 | 6.073 | 9.015 | 9.026 | 26.936 | 11.306 | 10.865 | 5.975 |
| 0 to 255 | Chromium | 6.200 | 6.200 | 8.900 | 8.900 | 24.900 | 11.300 | 10.700 | 6.200 |
| 0 to 255 | Firefox | 6.000 | 6.000 | 8.000 | 8.000 | 28.000 | 11.500 | 11.000 | 6.000 |
| 0 to 255 | WebKit | 7.000 | 7.000 | 9.000 | 9.000 | 31.000 | 14.000 | 11.000 | 7.000 |
| 16 | Node | 2.615 | 2.498 | 4.780 | 4.783 | 5.853 | 2.586 | 3.877 | 2.607 |
| 16 | Chromium | 2.600 | 2.500 | 4.900 | 4.800 | 5.400 | 2.700 | 4.400 | 2.600 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 4.000 | 3.000 |
| 16 | WebKit | 2.500 | 2.500 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 2.000 |
| 32 | Node | 3.055 | 2.793 | 5.602 | 5.599 | 9.710 | 2.713 | 4.155 | 3.068 |
| 32 | Chromium | 2.900 | 2.950 | 6.000 | 6.000 | 8.900 | 2.900 | 4.200 | 2.900 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 96 | Node | 4.253 | 4.270 | 7.616 | 7.671 | 20.042 | 5.183 | 5.714 | 4.235 |
| 96 | Chromium | 4.300 | 4.300 | 7.600 | 7.600 | 18.600 | 5.300 | 6.000 | 4.300 |
| 96 | Firefox | 5.000 | 5.000 | 6.000 | 7.000 | 20.000 | 5.000 | 6.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 6.000 | 6.000 | 22.000 | 6.000 | 6.000 | 4.000 |
| 0 to 15 | Node | 3.018 | 3.393 | 7.918 | 7.951 | 5.110 | 6.888 | 6.424 | 3.049 |
| 0 to 15 | Chromium | 3.000 | 3.000 | 7.800 | 7.800 | 5.100 | 6.600 | 6.000 | 3.000 |
| 0 to 15 | Firefox | 4.000 | 3.000 | 7.000 | 7.000 | 4.000 | 7.000 | 5.000 | 3.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 8.000 | 8.500 | 5.000 | 8.000 | 5.000 | 4.000 |
| 48 | Node | 3.121 | 3.112 | 5.671 | 5.678 | 12.366 | 3.355 | 4.905 | 3.125 |
| 48 | Chromium | 3.200 | 3.200 | 6.000 | 6.000 | 11.500 | 3.300 | 5.200 | 3.100 |
| 48 | Firefox | 4.000 | 3.000 | 5.000 | 5.000 | 11.000 | 3.000 | 7.000 | 3.000 |
| 48 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 12.000 | 5.000 | 5.000 | 3.000 |
| 80 | Node | 3.899 | 3.869 | 7.730 | 7.738 | 17.529 | 4.664 | 5.939 | 3.919 |
| 80 | Chromium | 3.950 | 3.900 | 7.750 | 7.800 | 16.600 | 5.000 | 6.200 | 3.950 |
| 80 | Firefox | 5.000 | 4.000 | 6.000 | 6.000 | 18.000 | 5.500 | 7.000 | 4.500 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 18.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.846 | 4.739 | 8.085 | 8.074 | 22.867 | 5.945 | 6.209 | 4.848 |
| 112 | Chromium | 5.000 | 4.800 | 8.200 | 8.200 | 21.900 | 5.700 | 6.400 | 5.000 |
| 112 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.734 | 4.824 | 8.244 | 8.244 | 21.551 | 9.953 | 9.613 | 4.742 |
| 64 to 127 | Chromium | 5.000 | 4.900 | 8.100 | 8.100 | 20.350 | 10.000 | 9.500 | 5.000 |
| 64 to 127 | Firefox | 5.000 | 5.000 | 7.000 | 6.000 | 22.000 | 10.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 23.000 | 12.000 | 9.000 | 5.000 |
| 384 to 511 | Node | 11.601 | 12.514 | 14.062 | 14.065 | 77.925 | 23.176 | 19.845 | 11.620 |
| 384 to 511 | Chromium | 12.400 | 13.300 | 14.100 | 14.000 | 69.950 | 23.300 | 20.900 | 12.300 |
| 384 to 511 | Firefox | 12.000 | 13.000 | 14.000 | 14.000 | 90.500 | 23.000 | 21.000 | 12.000 |
| 384 to 511 | WebKit | 13.000 | 14.000 | 15.000 | 15.000 | 99.000 | 25.000 | 23.000 | 14.000 |
| 384 | Node | 9.242 | 10.768 | 11.344 | 11.342 | 65.523 | 15.914 | 14.820 | 9.253 |
| 384 | Chromium | 9.850 | 11.300 | 11.800 | 11.700 | 58.500 | 16.000 | 15.200 | 9.900 |
| 384 | Firefox | 9.000 | 11.000 | 12.000 | 12.000 | 58.000 | 16.000 | 15.500 | 9.000 |
| 384 | WebKit | 10.000 | 12.000 | 15.000 | 15.000 | 85.000 | 16.000 | 17.000 | 10.000 |
| 512 to 639 | Node | 15.938 | 17.129 | 18.649 | 18.649 | 99.540 | 28.205 | 24.055 | 15.876 |
| 512 to 639 | Chromium | 15.600 | 17.150 | 19.000 | 18.750 | 92.700 | 28.550 | 24.550 | 15.750 |
| 512 to 639 | Firefox | 14.000 | 16.000 | 18.000 | 18.000 | 104.000 | 28.000 | 26.000 | 14.500 |
| 512 to 639 | WebKit | 21.000 | 20.000 | 19.000 | 19.000 | 134.500 | 30.500 | 30.000 | 21.000 |
| 256 | Node | 8.090 | 9.915 | 9.803 | 9.793 | 46.451 | 11.513 | 10.982 | 8.089 |
| 256 | Chromium | 8.350 | 9.800 | 9.700 | 9.750 | 40.900 | 11.400 | 10.700 | 8.350 |
| 256 | Firefox | 8.000 | 9.000 | 10.000 | 10.000 | 49.000 | 11.500 | 12.000 | 8.000 |
| 256 | WebKit | 9.000 | 10.000 | 13.000 | 13.000 | 56.500 | 12.500 | 13.000 | 9.000 |
| 1024 to 1151 | Node | 23.130 | 23.229 | 26.956 | 26.751 | 192.190 | 48.177 | 42.369 | 23.479 |
| 1024 to 1151 | Chromium | 22.950 | 23.450 | 26.600 | 26.850 | 172.550 | 50.500 | 42.950 | 23.150 |
| 1024 to 1151 | Firefox | 22.000 | 24.000 | 27.000 | 27.000 | 199.000 | 47.000 | 44.000 | 22.000 |
| 1024 to 1151 | WebKit | 26.000 | 27.000 | 27.000 | 27.000 | 244.000 | 53.500 | 51.000 | 25.000 |
| 256 to 383 | Node | 11.209 | 11.742 | 13.188 | 13.084 | 60.537 | 19.510 | 17.585 | 11.086 |
| 256 to 383 | Chromium | 11.650 | 12.100 | 12.900 | 12.750 | 55.800 | 19.150 | 18.250 | 11.900 |
| 256 to 383 | Firefox | 10.500 | 12.000 | 12.000 | 12.000 | 62.000 | 18.000 | 17.000 | 11.000 |
| 256 to 383 | WebKit | 12.000 | 13.000 | 12.000 | 12.000 | 71.000 | 20.000 | 17.000 | 12.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | -3.5% | AssemblyScript | lead | yes | 26/0/0 | 0.036 | no |
| 128 | Chromium | -3.7% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 128 | Firefox | tie | C, C++, AssemblyScript | lead | yes | 15/9/2 | 0.000 | no |
| 128 | WebKit | tie | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 128 to 255 | Node | -2.2% | C | lead | yes | 26/0/0 | 0.011 | no |
| 128 to 255 | Chromium | -3.4% | C | lead | yes | 26/0/0 | 0.100 | no |
| 128 to 255 | Firefox | +12.5% | C, C++ | lead | yes | 21/5/0 | 1.000 | yes |
| 128 to 255 | WebKit | tie | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 112 to 143 | Node | -1.8% | C | lead | yes | 26/0/0 | 0.004 | no |
| 112 to 143 | Chromium | +2.5% | C | lead | yes | 26/0/0 | 0.000 | no |
| 112 to 143 | Firefox | tie | C, C++ | lead | yes | 21/5/0 | 0.000 | no |
| 112 to 143 | WebKit | +16.7% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 127 | Node | -1.7% | C | lead | yes | 26/0/0 | 0.004 | no |
| 0 to 127 | Chromium | +2.4% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Firefox | +25.0% | C, C++ | lead | yes | 26/0/0 | 1.000 | yes |
| 0 to 127 | WebKit | -11.1% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 64 | Node | +2.3% | AssemblyScript | lead | yes | 23/0/3 | 0.003 | no |
| 64 | Chromium | +1.4% | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 64 | Firefox | tie | AssemblyScript | tie | yes | 5/12/9 | 0.000 | yes |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 17/9/0 | 0.000 | no |
| 192 | Node | +1.3% | C++ | lead | yes | 26/0/0 | 0.013 | no |
| 192 | Chromium | +0.7% | C | lead | yes | 26/0/0 | 0.000 | no |
| 192 | Firefox | +14.3% | C, C++ | tie | no | 17/8/1 | 0.000 | yes |
| 192 | WebKit | tie | C, C++ | lead | no | 11/10/5 | 0.000 | no |
| 240 to 271 | Node | -8.9% | C++ | lead | yes | 26/0/0 | 0.005 | no |
| 240 to 271 | Chromium | -4.5% | C, C++ | lead | yes | 26/0/0 | 0.100 | no |
| 240 to 271 | Firefox | -10.0% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 240 to 271 | WebKit | -4.8% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 255 | Node | -1.5% | C | lead | yes | 26/0/0 | 0.011 | no |
| 0 to 255 | Chromium | tie | C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 255 | Firefox | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 255 | WebKit | tie | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 16 | Node | +4.7% | AssemblyScript | loss | yes | 4/0/22 | 0.008 | no |
| 16 | Chromium | +4.0% | AssemblyScript | lead | yes | 17/4/5 | 0.100 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 0/9/17 | 0.000 | no |
| 16 | WebKit | tie | AssemblyScript, Zig | lead | no | 14/12/0 | 0.500 | yes |
| 32 | Node | +9.4% | AssemblyScript | loss | yes | 0/0/26 | 0.013 | no |
| 32 | Chromium | -1.7% | AssemblyScript | tie | no | 10/6/10 | 0.000 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 8/12/6 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 11/15/0 | 0.000 | yes |
| 96 | Node | -0.4% | AssemblyScript | lead | yes | 26/0/0 | 0.056 | no |
| 96 | Chromium | tie | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 96 | Firefox | tie | AssemblyScript | tie | yes | 8/17/1 | 1.000 | yes |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 1.000 | yes |
| 0 to 15 | Node | -11.1% | Rust | lead | yes | 26/0/0 | 0.033 | no |
| 0 to 15 | Chromium | tie | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Firefox | +33.3% | Rust | tie | no | 14/10/2 | 1.000 | yes |
| 0 to 15 | WebKit | tie | Rust, Zig | lead | yes | 25/1/0 | 0.500 | no |
| 48 | Node | +0.3% | AssemblyScript | lead | yes | 26/0/0 | 0.007 | no |
| 48 | Chromium | under 0.05% lower | AssemblyScript | lead | yes | 24/2/0 | 0.100 | no |
| 48 | Firefox | +33.3% | AssemblyScript | loss | no | 5/11/10 | 1.000 | yes |
| 48 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 80 | Node | +0.8% | AssemblyScript | lead | yes | 26/0/0 | 0.020 | no |
| 80 | Chromium | +1.3% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 80 | Firefox | +25.0% | AssemblyScript | lead | no | 15/11/0 | 0.500 | yes |
| 80 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | +2.3% | AssemblyScript | lead | yes | 26/0/0 | 0.011 | no |
| 112 | Chromium | +4.2% | AssemblyScript | lead | yes | 24/0/2 | 0.000 | no |
| 112 | Firefox | tie | AssemblyScript | lead | yes | 17/7/2 | 0.000 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 64 to 127 | Node | -1.9% | C | lead | yes | 26/0/0 | 0.008 | no |
| 64 to 127 | Chromium | +2.0% | C | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Firefox | tie | C++ | lead | yes | 24/2/0 | 1.000 | yes |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 384 to 511 | Node | -7.3% | C | lead | yes | 26/0/0 | 0.019 | no |
| 384 to 511 | Chromium | -6.8% | C++ | lead | yes | 25/0/1 | 0.100 | no |
| 384 to 511 | Firefox | -7.7% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 384 to 511 | WebKit | -7.1% | C, C++ | lead | yes | 25/0/1 | 1.000 | no |
| 384 | Node | -14.2% | C++ | lead | yes | 26/0/0 | 0.012 | no |
| 384 | Chromium | -12.8% | C++ | lead | yes | 26/0/0 | 0.100 | no |
| 384 | Firefox | -18.2% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 384 | WebKit | -16.7% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 512 to 639 | Node | -7.0% | C++ | lead | yes | 26/0/0 | 0.062 | no |
| 512 to 639 | Chromium | -9.0% | C++ | lead | yes | 25/0/1 | 0.250 | no |
| 512 to 639 | Firefox | -12.5% | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 512 to 639 | WebKit | +5.0% | C, C++ | loss | yes | 3/3/20 | 0.000 | no |
| 256 | Node | -18.4% | C++ | lead | yes | 26/0/0 | 0.011 | no |
| 256 | Chromium | -14.8% | C | lead | yes | 26/0/0 | 0.050 | no |
| 256 | Firefox | -11.1% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 256 | WebKit | -10.0% | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | Node | -0.4% | C++ | lead | yes | 26/0/0 | 0.349 | no |
| 1024 to 1151 | Chromium | -2.1% | C | lead | yes | 26/0/0 | 0.250 | no |
| 1024 to 1151 | Firefox | -8.3% | C, C++ | lead | yes | 24/0/2 | 0.000 | no |
| 1024 to 1151 | WebKit | -3.7% | C, C++ | lead | yes | 17/3/6 | 1.000 | yes |
| 256 to 383 | Node | -4.5% | C++ | lead | yes | 25/0/1 | 0.123 | no |
| 256 to 383 | Chromium | -3.7% | C++ | lead | yes | 23/0/3 | 0.250 | no |
| 256 to 383 | Firefox | -12.5% | C, C++ | lead | yes | 21/3/2 | 0.500 | no |
| 256 to 383 | WebKit | -7.7% | C, C++ | tie | yes | 15/9/2 | 0.000 | yes |

### Same binaries in a second run

Slop recorded **75/8/5** against the lowest peer median and **42/21/25** against 1bcd636, in faster/equal/slower order. The peer result held in both schedules in 83 of 88 cases. In 9 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.081 | 5.352 | 6.753 | 6.720 | 26.326 | 6.756 | 6.992 | 5.034 |
| 128 | Chromium | 5.300 | 5.400 | 7.600 | 7.600 | 24.200 | 6.600 | 6.700 | 5.300 |
| 128 | Firefox | 5.500 | 5.000 | 6.000 | 7.000 | 25.000 | 7.000 | 7.000 | 5.000 |
| 128 | WebKit | 6.000 | 6.000 | 7.000 | 7.000 | 28.000 | 8.000 | 8.000 | 6.000 |
| 128 to 255 | Node | 7.972 | 8.235 | 10.546 | 10.560 | 37.168 | 13.730 | 12.792 | 7.987 |
| 128 to 255 | Chromium | 8.400 | 8.350 | 10.500 | 10.500 | 34.750 | 13.700 | 13.000 | 8.400 |
| 128 to 255 | Firefox | 9.000 | 8.000 | 10.000 | 10.000 | 38.000 | 14.000 | 13.000 | 9.000 |
| 128 to 255 | WebKit | 9.000 | 9.000 | 10.000 | 10.000 | 44.000 | 16.000 | 13.000 | 9.000 |
| 112 to 143 | Node | 5.700 | 5.853 | 9.226 | 9.112 | 27.434 | 11.388 | 10.355 | 5.685 |
| 112 to 143 | Chromium | 6.000 | 5.900 | 9.000 | 9.100 | 25.600 | 11.200 | 10.200 | 6.100 |
| 112 to 143 | Firefox | 6.000 | 6.000 | 7.000 | 7.000 | 28.000 | 12.000 | 11.000 | 6.000 |
| 112 to 143 | WebKit | 6.000 | 6.000 | 8.000 | 8.000 | 29.000 | 13.000 | 10.000 | 6.000 |
| 0 to 127 | Node | 4.005 | 4.100 | 7.538 | 7.519 | 15.972 | 8.739 | 8.706 | 4.018 |
| 0 to 127 | Chromium | 4.250 | 4.200 | 7.700 | 7.650 | 15.700 | 9.150 | 8.900 | 4.250 |
| 0 to 127 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 16.000 | 9.000 | 8.000 | 4.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 7.000 | 7.000 | 17.000 | 10.000 | 8.000 | 4.000 |
| 64 | Node | 3.651 | 3.608 | 6.206 | 6.197 | 14.214 | 3.895 | 4.945 | 3.649 |
| 64 | Chromium | 3.900 | 3.700 | 5.600 | 5.600 | 13.950 | 5.000 | 5.150 | 3.750 |
| 64 | Firefox | 4.000 | 3.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 4.000 |
| 64 | WebKit | 3.500 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 192 | Node | 7.481 | 7.363 | 8.270 | 8.261 | 35.558 | 8.909 | 8.975 | 7.457 |
| 192 | Chromium | 7.600 | 7.600 | 8.650 | 8.750 | 33.100 | 9.450 | 9.350 | 7.700 |
| 192 | Firefox | 8.000 | 8.000 | 8.000 | 8.000 | 33.000 | 9.000 | 9.000 | 8.000 |
| 192 | WebKit | 8.000 | 8.000 | 8.000 | 8.000 | 40.000 | 9.000 | 10.000 | 8.000 |
| 240 to 271 | Node | 8.939 | 9.666 | 11.095 | 11.089 | 46.345 | 15.849 | 14.306 | 8.924 |
| 240 to 271 | Chromium | 9.850 | 9.900 | 11.250 | 11.350 | 43.650 | 16.200 | 15.250 | 9.750 |
| 240 to 271 | Firefox | 9.000 | 10.000 | 11.000 | 11.000 | 50.000 | 16.000 | 15.000 | 9.000 |
| 240 to 271 | WebKit | 10.000 | 10.000 | 12.000 | 12.000 | 56.000 | 17.000 | 15.000 | 10.000 |
| 0 to 255 | Node | 5.992 | 6.145 | 9.035 | 9.044 | 27.162 | 11.446 | 10.922 | 5.991 |
| 0 to 255 | Chromium | 6.400 | 6.350 | 9.000 | 9.150 | 25.400 | 11.600 | 11.050 | 6.300 |
| 0 to 255 | Firefox | 6.000 | 6.000 | 8.000 | 8.000 | 28.000 | 12.000 | 11.000 | 6.000 |
| 0 to 255 | WebKit | 7.000 | 6.000 | 8.000 | 8.000 | 30.000 | 13.000 | 10.000 | 6.500 |
| 16 | Node | 2.623 | 2.535 | 4.661 | 4.665 | 5.853 | 2.593 | 3.884 | 2.618 |
| 16 | Chromium | 2.700 | 2.600 | 4.900 | 4.900 | 5.550 | 2.700 | 4.550 | 2.700 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 5.000 | 3.000 |
| 16 | WebKit | 2.000 | 2.500 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 2.000 |
| 32 | Node | 3.390 | 2.923 | 5.870 | 5.893 | 9.691 | 2.731 | 4.187 | 3.153 |
| 32 | Chromium | 2.950 | 3.000 | 6.100 | 6.150 | 9.300 | 2.950 | 4.300 | 3.000 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 96 | Node | 4.284 | 4.305 | 7.694 | 7.613 | 20.140 | 5.213 | 5.739 | 4.269 |
| 96 | Chromium | 4.300 | 4.400 | 7.600 | 7.650 | 18.950 | 5.300 | 6.000 | 4.300 |
| 96 | Firefox | 5.000 | 4.000 | 6.000 | 6.000 | 20.000 | 5.500 | 7.000 | 5.000 |
| 96 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 21.000 | 6.000 | 6.000 | 4.000 |
| 0 to 15 | Node | 3.064 | 3.461 | 7.947 | 7.921 | 5.193 | 6.881 | 6.545 | 3.091 |
| 0 to 15 | Chromium | 3.100 | 3.100 | 7.850 | 7.800 | 5.200 | 6.650 | 6.000 | 3.100 |
| 0 to 15 | Firefox | 3.000 | 3.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 3.000 |
| 0 to 15 | WebKit | 3.000 | 4.000 | 8.000 | 8.000 | 5.000 | 7.000 | 5.000 | 4.000 |
| 48 | Node | 3.204 | 3.164 | 5.739 | 5.761 | 12.534 | 3.384 | 4.978 | 3.142 |
| 48 | Chromium | 3.250 | 3.300 | 6.200 | 6.200 | 11.900 | 3.500 | 5.300 | 3.200 |
| 48 | Firefox | 4.000 | 3.000 | 5.000 | 5.000 | 12.000 | 3.000 | 6.000 | 4.000 |
| 48 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 12.000 | 5.000 | 5.000 | 3.000 |
| 80 | Node | 3.904 | 3.889 | 7.743 | 7.740 | 17.564 | 4.666 | 5.946 | 3.911 |
| 80 | Chromium | 4.000 | 3.950 | 7.800 | 7.800 | 16.700 | 5.150 | 6.200 | 3.900 |
| 80 | Firefox | 4.500 | 4.000 | 6.000 | 6.000 | 18.000 | 5.500 | 7.000 | 4.000 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 18.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.860 | 4.680 | 8.053 | 8.077 | 22.825 | 5.956 | 6.314 | 4.863 |
| 112 | Chromium | 5.000 | 4.850 | 8.250 | 8.200 | 21.700 | 5.700 | 6.300 | 5.000 |
| 112 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 24.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.741 | 4.828 | 8.270 | 8.261 | 21.619 | 9.930 | 9.622 | 4.743 |
| 64 to 127 | Chromium | 5.000 | 4.800 | 8.100 | 8.100 | 20.300 | 10.000 | 9.500 | 5.000 |
| 64 to 127 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 23.000 | 10.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 23.000 | 12.000 | 9.000 | 5.000 |
| 384 to 511 | Node | 11.607 | 12.388 | 14.066 | 14.077 | 77.935 | 23.156 | 19.869 | 11.592 |
| 384 to 511 | Chromium | 12.400 | 12.750 | 14.050 | 14.100 | 69.800 | 23.300 | 20.800 | 12.300 |
| 384 to 511 | Firefox | 12.000 | 13.000 | 14.000 | 15.000 | 90.000 | 23.000 | 21.000 | 12.000 |
| 384 to 511 | WebKit | 13.000 | 14.000 | 15.000 | 15.000 | 96.500 | 25.000 | 22.000 | 13.000 |
| 384 | Node | 9.196 | 10.972 | 11.375 | 11.359 | 65.469 | 15.960 | 14.840 | 9.182 |
| 384 | Chromium | 9.700 | 10.600 | 11.600 | 11.700 | 57.500 | 15.950 | 15.000 | 9.700 |
| 384 | Firefox | 9.000 | 11.000 | 12.000 | 12.500 | 58.000 | 16.000 | 16.000 | 9.000 |
| 384 | WebKit | 10.000 | 11.000 | 15.000 | 15.000 | 83.500 | 16.000 | 17.000 | 10.000 |
| 512 to 639 | Node | 15.979 | 16.489 | 18.704 | 18.656 | 99.904 | 28.230 | 24.129 | 15.967 |
| 512 to 639 | Chromium | 15.600 | 16.350 | 18.850 | 18.900 | 90.100 | 28.400 | 24.500 | 15.600 |
| 512 to 639 | Firefox | 14.000 | 16.000 | 18.000 | 18.000 | 104.000 | 28.000 | 26.000 | 14.000 |
| 512 to 639 | WebKit | 19.000 | 18.000 | 17.000 | 17.000 | 121.000 | 29.000 | 27.000 | 19.000 |
| 256 | Node | 7.783 | 10.120 | 9.576 | 9.550 | 45.286 | 11.227 | 10.731 | 7.817 |
| 256 | Chromium | 8.650 | 10.100 | 9.700 | 9.900 | 41.000 | 11.400 | 10.700 | 8.500 |
| 256 | Firefox | 8.000 | 9.000 | 11.000 | 10.000 | 49.000 | 12.000 | 11.000 | 8.000 |
| 256 | WebKit | 9.000 | 10.000 | 12.000 | 12.000 | 53.000 | 11.000 | 12.000 | 9.000 |
| 1024 to 1151 | Node | 22.274 | 22.448 | 25.596 | 25.595 | 185.907 | 47.727 | 40.510 | 22.239 |
| 1024 to 1151 | Chromium | 22.000 | 22.750 | 25.600 | 25.600 | 164.750 | 48.200 | 40.700 | 22.000 |
| 1024 to 1151 | Firefox | 22.000 | 24.000 | 27.000 | 27.000 | 197.500 | 47.000 | 43.500 | 22.000 |
| 1024 to 1151 | WebKit | 24.000 | 26.000 | 25.000 | 25.000 | 221.000 | 50.000 | 48.000 | 24.000 |
| 256 to 383 | Node | 10.399 | 11.146 | 12.256 | 12.260 | 57.825 | 18.534 | 16.565 | 10.416 |
| 256 to 383 | Chromium | 11.100 | 11.400 | 12.100 | 12.150 | 51.700 | 18.600 | 17.100 | 11.100 |
| 256 to 383 | Firefox | 11.000 | 12.000 | 12.000 | 12.000 | 62.000 | 19.000 | 17.000 | 11.000 |
| 256 to 383 | WebKit | 12.000 | 13.000 | 12.000 | 12.000 | 72.000 | 20.000 | 18.000 | 12.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | -5.0% | C++ | lead | yes | 26/0/0 | 0.047 | no |
| 128 | Chromium | -1.9% | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 128 | Firefox | +10.0% | C | lead | no | 17/8/1 | 1.000 | yes |
| 128 | WebKit | tie | C, C++ | lead | yes | 21/5/0 | 0.000 | no |
| 128 to 255 | Node | -3.2% | C | lead | yes | 26/0/0 | 0.015 | no |
| 128 to 255 | Chromium | +0.6% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 128 to 255 | Firefox | +12.5% | C, C++ | lead | yes | 22/3/1 | 0.000 | no |
| 128 to 255 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 112 to 143 | Node | -2.6% | C++ | lead | yes | 26/0/0 | 0.114 | no |
| 112 to 143 | Chromium | +1.7% | C | lead | yes | 26/0/0 | 0.100 | no |
| 112 to 143 | Firefox | tie | C, C++ | lead | yes | 22/3/1 | 0.000 | no |
| 112 to 143 | WebKit | tie | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 0 to 127 | Node | -2.3% | C++ | lead | yes | 26/0/0 | 0.019 | no |
| 0 to 127 | Chromium | +1.2% | C++ | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 127 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 64 | Node | +1.2% | AssemblyScript | lead | yes | 26/0/0 | 0.010 | no |
| 64 | Chromium | +5.4% | AssemblyScript | lead | yes | 26/0/0 | 0.150 | no |
| 64 | Firefox | +33.3% | AssemblyScript | tie | yes | 7/13/6 | 0.000 | yes |
| 64 | WebKit | -12.5% | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 0.500 | no |
| 192 | Node | +1.6% | C++ | lead | yes | 26/0/0 | 0.024 | no |
| 192 | Chromium | under 0.05% higher | C | lead | yes | 26/0/0 | 0.100 | no |
| 192 | Firefox | tie | C, C++ | tie | yes | 7/13/6 | 0.000 | yes |
| 192 | WebKit | tie | C, C++ | tie | yes | 8/18/0 | 0.000 | yes |
| 240 to 271 | Node | -7.5% | C++ | lead | yes | 26/0/0 | 0.014 | no |
| 240 to 271 | Chromium | -0.5% | C | lead | yes | 25/0/1 | 0.100 | no |
| 240 to 271 | Firefox | -10.0% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 240 to 271 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 255 | Node | -2.5% | C | lead | yes | 26/0/0 | 0.010 | no |
| 0 to 255 | Chromium | +0.8% | C | lead | yes | 26/0/0 | 0.150 | no |
| 0 to 255 | Firefox | tie | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 255 | WebKit | +16.7% | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 16 | Node | +3.5% | AssemblyScript | loss | yes | 7/0/19 | 0.005 | no |
| 16 | Chromium | +3.8% | AssemblyScript | tie | no | 11/3/12 | 0.000 | yes |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 0/6/20 | 0.000 | no |
| 16 | WebKit | -20.0% | AssemblyScript, Zig | lead | yes | 21/5/0 | 0.000 | no |
| 32 | Node | +16.0% | AssemblyScript | loss | yes | 0/0/26 | 0.237 | no |
| 32 | Chromium | -1.7% | AssemblyScript | tie | no | 11/3/12 | 0.050 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | yes | 1/16/9 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | no | 13/13/0 | 0.000 | yes |
| 96 | Node | -0.5% | AssemblyScript | lead | yes | 26/0/0 | 0.081 | no |
| 96 | Chromium | -2.3% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 96 | Firefox | +25.0% | AssemblyScript | lead | no | 15/8/3 | 0.000 | no |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Node | -11.5% | Rust | lead | yes | 26/0/0 | 0.026 | no |
| 0 to 15 | Chromium | under 0.05% lower | Rust | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | lead | yes | 21/5/0 | 0.000 | no |
| 0 to 15 | WebKit | -25.0% | Rust, Zig | lead | yes | 26/0/0 | 1.000 | no |
| 48 | Node | +1.3% | AssemblyScript | lead | yes | 23/0/3 | 0.062 | no |
| 48 | Chromium | -1.5% | AssemblyScript | lead | yes | 24/1/1 | 0.050 | no |
| 48 | Firefox | +33.3% | AssemblyScript | loss | yes | 2/8/16 | 0.000 | no |
| 48 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 80 | Node | +0.4% | AssemblyScript | lead | yes | 26/0/0 | 0.007 | no |
| 80 | Chromium | +1.3% | AssemblyScript | lead | yes | 23/1/2 | 0.100 | no |
| 80 | Firefox | +12.5% | AssemblyScript | lead | yes | 19/7/0 | 0.500 | no |
| 80 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | +3.9% | AssemblyScript | lead | yes | 26/0/0 | 0.024 | no |
| 112 | Chromium | +3.1% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 112 | Firefox | tie | AssemblyScript | lead | yes | 17/6/3 | 0.000 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 21/5/0 | 0.000 | no |
| 64 to 127 | Node | -1.8% | C++ | lead | yes | 26/0/0 | 0.008 | no |
| 64 to 127 | Chromium | +4.2% | C++ | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Firefox | tie | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 384 to 511 | Node | -6.3% | C | lead | yes | 26/0/0 | 0.015 | no |
| 384 to 511 | Chromium | -2.7% | C | lead | yes | 26/0/0 | 0.100 | no |
| 384 to 511 | Firefox | -7.7% | C | lead | yes | 26/0/0 | 1.000 | no |
| 384 to 511 | WebKit | -7.1% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 384 | Node | -16.2% | C++ | lead | yes | 26/0/0 | 0.016 | no |
| 384 | Chromium | -8.5% | C | lead | yes | 25/0/1 | 0.100 | no |
| 384 | Firefox | -18.2% | C | lead | yes | 26/0/0 | 0.500 | no |
| 384 | WebKit | -9.1% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 512 to 639 | Node | -3.1% | C++ | lead | yes | 26/0/0 | 0.048 | no |
| 512 to 639 | Chromium | -4.6% | C | lead | yes | 26/0/0 | 0.050 | no |
| 512 to 639 | Firefox | -12.5% | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 512 to 639 | WebKit | +5.6% | C, C++ | loss | yes | 0/0/26 | 0.000 | no |
| 256 | Node | -23.1% | C++ | lead | yes | 26/0/0 | 0.035 | no |
| 256 | Chromium | -14.4% | C | lead | yes | 25/0/1 | 0.200 | no |
| 256 | Firefox | -11.1% | C++ | lead | yes | 26/0/0 | 1.000 | no |
| 256 | WebKit | -10.0% | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | Node | -0.8% | C++ | lead | yes | 26/0/0 | 0.035 | no |
| 1024 to 1151 | Chromium | -3.3% | C | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | Firefox | -8.3% | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | WebKit | -7.7% | C, C++ | lead | yes | 24/2/0 | 0.000 | no |
| 256 to 383 | Node | -6.7% | C | lead | yes | 24/0/2 | 0.017 | no |
| 256 to 383 | Chromium | -2.6% | C | lead | yes | 20/0/6 | 0.050 | no |
| 256 to 383 | Firefox | -8.3% | C, C++ | lead | yes | 23/2/1 | 0.000 | no |
| 256 to 383 | WebKit | -7.7% | C, C++ | tie | yes | 13/10/3 | 0.000 | yes |

## Controlled warmup in Node

| Bytes | Build | 128 first | 256 to 383 first | 128 first faster in pairs | Largest copy gap |
| --- | --- | --- | --- | --- | --- |
| 128 | Slop | 5.043 | 5.043 | 2 | 0.062 |
| 128 | Prior | 5.129 | 5.368 | 3 | 0.252 |
| 128 to 255 | Slop | 7.968 | 7.971 | 2 | 0.132 |
| 128 to 255 | Prior | 8.046 | 8.253 | 3 | 0.184 |
| 256 | Slop | 7.795 | 7.810 | 2 | 0.503 |
| 256 | Prior | 10.183 | 8.909 | 0 | 0.572 |
| 256 to 383 | Slop | 10.377 | 10.446 | 3 | 0.140 |
| 256 to 383 | Prior | 12.016 | 10.377 | 0 | 0.156 |
| 384 to 511 | Slop | 11.691 | 11.637 | 2 | 0.508 |
| 384 to 511 | Prior | 13.159 | 11.620 | 0 | 0.805 |

The [eight processes](history/reduction/warmup/runs.json) ran 3,221,225,472 checks on CPU 26. The monitor recorded 61 observations. Flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct.

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1795 | 1378 | 2968 | 57 | 25 | 25 |
| Prior | 1771 | 1363 | 1344 | 19 | 19 | 19 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1795 | 1378 | 2968 | 57 | 25 | 25 |

### Optimized callers in separate processes

| Build | First bytes | Code bytes | Compares | Masks | Popcounts | Byte subtractions | vpextrd | vpextrq | Listing hash |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 64 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Slop | 128 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Slop | 256 to 383 | 2968 | 57 | 25 | 25 | 32 | 0 | 2 | d52acfb5fc80 |
| Prior | 64 | 1344 | 19 | 19 | 19 | 0 | 0 | 0 | bd6f7754f2cb |
| Prior | 128 | 1344 | 19 | 19 | 19 | 0 | 0 | 0 | bd6f7754f2cb |
| Prior | 256 to 383 | 2920 | 57 | 25 | 25 | 32 | 3 | 0 | dbd0a64eae58 |
| C | 64 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 128 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| C | 256 to 383 | 352 | 0 | 0 | 0 | 0 | 0 | 0 | fffb39505b22 |
| AssemblyScript | 64 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 128 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| AssemblyScript | 256 to 383 | 760 | 4 | 4 | 4 | 0 | 0 | 0 | 406cb4bf01db |
| Zig | 64 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 128 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Zig | 256 to 383 | 1796 | 13 | 9 | 9 | 0 | 0 | 0 | 95b6e8ced54a |
| Rust | 64 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 128 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |
| Rust | 256 to 383 | 1048 | 4 | 0 | 0 | 0 | 0 | 0 | 8ee24cee9e83 |

### After switching to the other workload

| Build | First bytes | Caller hash | Counter |
| --- | --- | --- | --- |
| Slop | 128 | d52acfb5fc80 | No call |
| Slop | 256 to 383 | d52acfb5fc80 | No call |
| Prior | 128 | bd6f7754f2cb | Separate |
| Prior | 256 to 383 | dbd0a64eae58 | Inlined |

## Direct export checks

Each engine checked 1,362,270 valid results and 70 expected traps across six modules.

| Program | Prior bytes | Slop bytes |
| --- | --- | --- |
| only | 1416 | 1431 |
| before | 1795 | 1795 |
| after | 1795 | 1795 |

## Reduction

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1363 | 1.0000 | 0 | 0 | 24 |
| Words | 1360 | 0.9943 | 2 | 0 | 22 |
| Join | 1360 | 1.0009 | 5 | 2 | 17 |
| Both | 1357 | 0.9885 | 2 | 3 | 19 |
| Half | 1360 | 0.9951 | 6 | 4 | 14 |
| Product | 1353 | 0.9837 | 10 | 1 | 13 |
| Direct | 1352 | 0.9729 | 5 | 1 | 18 |
| Copy | 1363 | 0.9975 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Words | Join | Both | Half | Product | Direct | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.236 | 5.281 | 5.350 | 5.301 | 5.326 | 5.348 | 5.314 | 5.297 |
| 128 | Chromium | 5.600 | 5.600 | 5.600 | 5.500 | 5.500 | 5.600 | 5.600 | 5.500 |
| 128 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 128 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 256 | Node | 9.913 | 9.286 | 10.063 | 9.175 | 10.087 | 9.433 | 9.682 | 9.794 |
| 256 | Chromium | 10.200 | 9.750 | 10.100 | 9.800 | 9.950 | 9.700 | 9.900 | 10.200 |
| 256 | Firefox | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 9.000 | 9.000 | 10.000 |
| 256 | WebKit | 11.000 | 11.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.500 |
| 384 | Node | 10.983 | 10.576 | 11.157 | 10.703 | 11.041 | 10.310 | 10.567 | 10.797 |
| 384 | Chromium | 11.050 | 11.150 | 10.950 | 11.050 | 10.950 | 10.650 | 11.000 | 11.000 |
| 384 | Firefox | 11.000 | 11.000 | 11.500 | 11.000 | 11.000 | 11.000 | 10.000 | 11.000 |
| 384 | WebKit | 12.000 | 11.000 | 11.000 | 11.000 | 11.000 | 12.000 | 11.000 | 12.000 |
| 512 to 639 | Node | 17.360 | 17.249 | 17.084 | 17.162 | 17.116 | 17.048 | 17.132 | 17.242 |
| 512 to 639 | Chromium | 17.150 | 17.150 | 16.900 | 16.900 | 16.850 | 16.850 | 17.000 | 17.250 |
| 512 to 639 | Firefox | 16.000 | 16.000 | 16.500 | 16.000 | 16.000 | 16.000 | 16.000 | 16.500 |
| 512 to 639 | WebKit | 20.000 | 20.500 | 22.000 | 21.500 | 21.000 | 21.500 | 19.500 | 20.000 |
| 1024 to 1151 | Node | 22.392 | 22.887 | 22.730 | 22.727 | 22.213 | 22.478 | 22.681 | 22.488 |
| 1024 to 1151 | Chromium | 22.950 | 22.900 | 23.000 | 22.800 | 22.700 | 22.600 | 23.050 | 23.000 |
| 1024 to 1151 | Firefox | 25.000 | 25.000 | 24.500 | 25.000 | 25.000 | 23.000 | 23.000 | 25.000 |
| 1024 to 1151 | WebKit | 26.500 | 27.000 | 28.000 | 27.000 | 27.500 | 27.500 | 27.000 | 26.500 |
| 256 to 383 | Node | 11.876 | 11.785 | 11.818 | 11.387 | 11.727 | 11.438 | 11.423 | 11.870 |
| 256 to 383 | Chromium | 12.050 | 12.000 | 11.450 | 11.500 | 11.400 | 11.300 | 11.350 | 11.950 |
| 256 to 383 | Firefox | 12.000 | 12.000 | 12.000 | 12.000 | 12.500 | 11.000 | 12.000 | 12.000 |
| 256 to 383 | WebKit | 14.000 | 14.500 | 14.500 | 15.000 | 15.000 | 17.000 | 14.000 | 14.000 |

## Loop steps

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1363 | 1.0000 | 0 | 0 | 24 |
| Product | 1353 | 0.9879 | 9 | 0 | 15 |
| Step64 | 1311 | 1.0170 | 2 | 6 | 16 |
| Step32 | 1276 | 1.1939 | 0 | 20 | 4 |
| Down | 1360 | 0.9879 | 8 | 3 | 13 |
| Range | 1351 | 1.0511 | 1 | 13 | 10 |
| Stop | 1352 | 1.0050 | 7 | 6 | 11 |
| Copy | 1363 | 0.9925 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Product | Step64 | Step32 | Down | Range | Stop | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.211 | 5.163 | 5.389 | 5.236 | 5.273 | 5.227 | 5.273 | 5.286 |
| 128 | Chromium | 5.300 | 5.400 | 5.300 | 5.300 | 5.350 | 5.350 | 5.300 | 5.500 |
| 128 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 128 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 5.500 | 6.000 | 6.000 |
| 256 | Node | 9.910 | 9.328 | 9.265 | 11.662 | 9.033 | 9.768 | 8.965 | 9.423 |
| 256 | Chromium | 9.850 | 9.400 | 9.200 | 11.550 | 8.850 | 9.300 | 8.950 | 9.850 |
| 256 | Firefox | 9.500 | 9.000 | 10.000 | 13.000 | 9.000 | 12.000 | 11.000 | 9.000 |
| 256 | WebKit | 10.000 | 10.000 | 10.000 | 12.000 | 10.000 | 10.000 | 9.000 | 10.000 |
| 384 | Node | 11.151 | 10.309 | 11.752 | 14.080 | 10.556 | 11.549 | 10.550 | 11.302 |
| 384 | Chromium | 10.650 | 10.050 | 11.700 | 13.700 | 10.450 | 11.400 | 10.200 | 10.600 |
| 384 | Firefox | 11.000 | 10.000 | 12.000 | 15.000 | 11.000 | 14.000 | 13.000 | 10.000 |
| 384 | WebKit | 11.000 | 11.500 | 12.000 | 15.000 | 11.500 | 11.500 | 11.000 | 11.000 |
| 512 to 639 | Node | 17.128 | 16.249 | 17.583 | 20.410 | 15.735 | 17.953 | 16.844 | 16.486 |
| 512 to 639 | Chromium | 16.700 | 16.900 | 18.000 | 19.900 | 16.400 | 18.300 | 16.750 | 16.400 |
| 512 to 639 | Firefox | 16.000 | 15.000 | 17.000 | 20.500 | 16.000 | 17.000 | 18.000 | 16.000 |
| 512 to 639 | WebKit | 18.000 | 21.000 | 17.500 | 22.000 | 20.000 | 18.500 | 18.000 | 19.000 |
| 1024 to 1151 | Node | 22.674 | 22.475 | 26.585 | 28.495 | 22.028 | 25.166 | 23.534 | 22.657 |
| 1024 to 1151 | Chromium | 22.900 | 22.650 | 26.300 | 29.500 | 22.500 | 25.300 | 23.550 | 22.900 |
| 1024 to 1151 | Firefox | 23.000 | 22.000 | 23.000 | 30.000 | 25.000 | 27.000 | 25.000 | 23.500 |
| 1024 to 1151 | WebKit | 25.000 | 25.500 | 25.500 | 35.000 | 26.500 | 25.500 | 24.000 | 25.000 |
| 256 to 383 | Node | 11.866 | 11.448 | 11.528 | 13.275 | 11.525 | 12.134 | 11.564 | 11.880 |
| 256 to 383 | Chromium | 12.050 | 11.550 | 11.650 | 13.350 | 11.050 | 11.700 | 11.200 | 11.350 |
| 256 to 383 | Firefox | 12.000 | 11.000 | 11.000 | 14.000 | 11.000 | 13.000 | 13.000 | 12.000 |
| 256 to 383 | WebKit | 13.000 | 16.000 | 11.000 | 14.000 | 14.000 | 13.500 | 13.000 | 13.000 |

## Inlining

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1363 | 1.0000 | 0 | 0 | 24 |
| Inline | 1381 | 0.9376 | 10 | 0 | 14 |
| InJoin | 1378 | 0.9233 | 12 | 0 | 12 |
| InWords | 1378 | 0.9213 | 10 | 0 | 14 |
| InBoth | 1375 | 0.9124 | 12 | 0 | 12 |
| InProduct | 1371 | 0.9164 | 15 | 0 | 9 |
| InDirect | 1370 | 0.9189 | 16 | 0 | 8 |
| Copy | 1363 | 1.0008 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Inline | InJoin | InWords | InBoth | InProduct | InDirect | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 | Node | 5.230 | 5.028 | 5.027 | 5.037 | 5.047 | 5.027 | 5.030 | 5.288 |
| 128 | Chromium | 5.250 | 5.200 | 5.150 | 5.200 | 5.200 | 5.200 | 5.350 | 5.300 |
| 128 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 5.500 | 6.000 |
| 128 | WebKit | 6.000 | 6.000 | 6.000 | 5.500 | 6.000 | 6.000 | 6.000 | 6.000 |
| 256 | Node | 9.470 | 7.760 | 7.754 | 7.758 | 7.747 | 7.474 | 7.732 | 9.378 |
| 256 | Chromium | 9.300 | 9.200 | 9.050 | 8.300 | 8.300 | 8.800 | 8.800 | 9.750 |
| 256 | Firefox | 9.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 9.000 |
| 256 | WebKit | 10.000 | 9.000 | 8.000 | 9.000 | 8.000 | 8.000 | 8.000 | 10.000 |
| 384 | Node | 10.330 | 9.163 | 9.170 | 9.133 | 9.171 | 9.009 | 8.860 | 10.327 |
| 384 | Chromium | 10.600 | 10.300 | 10.100 | 9.600 | 9.700 | 9.300 | 9.600 | 10.550 |
| 384 | Firefox | 10.000 | 9.000 | 8.500 | 9.000 | 9.000 | 9.000 | 9.000 | 11.000 |
| 384 | WebKit | 11.000 | 10.000 | 9.500 | 10.000 | 9.000 | 10.000 | 10.000 | 11.000 |
| 512 to 639 | Node | 16.448 | 15.939 | 15.853 | 15.888 | 15.878 | 15.599 | 15.951 | 16.447 |
| 512 to 639 | Chromium | 16.650 | 15.500 | 15.450 | 15.450 | 15.400 | 15.300 | 15.200 | 16.450 |
| 512 to 639 | Firefox | 15.500 | 14.000 | 15.000 | 14.500 | 14.000 | 14.000 | 14.000 | 16.000 |
| 512 to 639 | WebKit | 19.000 | 20.000 | 19.000 | 19.000 | 19.000 | 19.500 | 20.000 | 18.500 |
| 1024 to 1151 | Node | 22.613 | 22.054 | 22.084 | 22.071 | 22.114 | 21.626 | 21.907 | 22.424 |
| 1024 to 1151 | Chromium | 22.700 | 21.900 | 21.850 | 21.900 | 21.950 | 21.700 | 21.500 | 22.450 |
| 1024 to 1151 | Firefox | 23.500 | 22.000 | 22.000 | 22.000 | 21.500 | 22.000 | 22.000 | 24.000 |
| 1024 to 1151 | WebKit | 25.000 | 24.000 | 24.000 | 24.000 | 24.000 | 25.000 | 25.000 | 25.000 |
| 256 to 383 | Node | 11.855 | 10.406 | 10.353 | 10.365 | 10.250 | 10.175 | 10.330 | 11.511 |
| 256 to 383 | Chromium | 12.050 | 10.950 | 10.900 | 11.000 | 11.000 | 10.250 | 10.400 | 11.450 |
| 256 to 383 | Firefox | 12.000 | 11.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 11.500 |
| 256 to 383 | WebKit | 13.000 | 12.000 | 12.000 | 11.500 | 11.000 | 12.000 | 12.000 | 13.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/reduction/probes/runs.json) | 26 | 4,026,531,840 | 120 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [steps](history/reduction/steps/runs.json) | 26 | 4,026,531,840 | 104 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [inline](history/reduction/inline/runs.json) | 26 | 4,026,531,840 | 105 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/reduction/compiled/runs.json) | 26 | 23,622,320,128 | 605 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/reduction/repeat/runs.json) | 26 | 23,622,320,128 | 599 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

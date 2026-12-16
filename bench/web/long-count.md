# Counting bytes in long fields

Metal Lang now emits a smaller checked SIMD counter when the caller already handles fields shorter than 128 bytes. That removes 338 bytes from the [row scan](scan_rows.kn). The largest time savings were on WebKit at exactly 256 and 384 bytes. The main remaining losses were at 128 bytes.

At 384 bytes, WebKit took 11 ms against 16 ms for 1744eaf in the first run and 12 ms against 18.5 ms in the repeat. The fastest peer took 15 and 16 ms. With lengths varying from 128 to 255, WebKit took 11 and 13 ms against 10 and 11 ms for 1744eaf. At exactly 128 bytes, Chromium took 7.95 and 8.10 ms against 7.40 ms both times. AssemblyScript led there at 6.55 and 6.60 ms.

Across 32 long cases, Metal Lang beat 1744eaf in 12, trailed in two and had 18 ties or uncertain results. Against the fastest of C, C++, Rust, Zig and AssemblyScript, Metal Lang led in 14 and trailed in four. The other 14 include ties and small or inconsistent differences. The losses were at 128 bytes on Node, Chromium and Firefox and at 128 to 255 on WebKit. We count a lead or loss only when all four schedules agree and the margin in each run exceeds the difference between identical builds.

The [first run](history/long-count/compiled/runs.json) and [repeat](history/long-count/repeat/runs.json) also include 40 short cases. Even though the changed helper never runs on these inputs, one lead and one loss against 1744eaf passed the same test. Both runs recorded CPU throttling and CPU and I/O pressure. The repeat also recorded GPU throttling and memory pressure. Treat these as measurements on one busy machine.

## Which calls reach the helper

The [previous compiler](placement.md) already counted fields below 128 bytes in the [row loop](scan_rows.kn). The only call it made to the SIMD count helper was in the branch for longer lengths. The old helper still included short paths, a scalar loop and a second test for 128 bytes. A call outside the loop, a compound length or a buffer too small for the inline code can still need those paths.

The [linker](../../src/wasm_stream.s) now records whether any general `countbyte` call survives in the module. After reading all procedures it chooses a single implementation. A module that needs the general helper keeps the previous implementation, even if a later procedure only counts long fields. When all helper calls come from the long branch the linker can select the smaller [SIMD template](../../tools/wasm_ops.py). If no call survives, neither helper goes into the module.

The caller branches on the unsigned 64-bit length. The helper checks the start against capacity, the length against capacity minus start and the key against 255. These tests precede the first load. A negative length enters the long branch as a large unsigned value and traps before narrowing. The compiler can prove the length is at least 128 bytes here. It still has to prove the whole field fits.

For a 175-byte field the new counter consumes 128 bytes in eight vector loads. As in the previous bulk loop, subtracting an all-ones comparison mask adds one per match. The same loop handles up to 63 groups before widening its byte counters. Four accumulators take two vectors each per group, so adding two accumulators gives at most 252 per byte. Fields of at least 512 bytes keep the alignment step.

Of the 47 bytes left in the example, the loop consumes two vectors and leaves 15 bytes. The final vector covers bytes 159 through 174. Shifting its mask by one excludes byte 159, which the previous load already counted. A field of exactly 160 bytes ends after two full vectors with no final load. At most seven full vectors remain after the bulk loop.

[Lean](../../proofs/WasmCount.lean) checks entry to the long branch, the 64-bit capacity condition before narrowing, progress of the last loop and the bounds and masks of the final load. The [compiler tests](../../tests/wasm_fixed.mjs) cover both procedure orders, invalid operands and lengths around the 8,064-byte and 16,128-byte boundaries. The model does not prove that the linker marks every call correctly.

## Checking the actual exports

The [export test](long_check.js) runs programs from both compilers directly in Node, Chromium, Firefox and WebKit. In the results, `only` exports the loop and a byte setter. The other two programs add a procedure that calls `countbyte` outside the loop, either before or after the loop procedure. They must keep a single general helper. The program with only the loop shrank by 338 bytes. Both mixed programs matched their previous binaries byte for byte.

Each field has a matching byte immediately before and after it. The test moves a third match through every position at every length from 0 through 513. It also checks positions near both ends and at 128-byte intervals for longer fields, the full buffer and seven invalid requests per exported counting procedure. Each invalid request gets a fresh instance. A separate [driver check](test_spans.mjs) enumerates every mask below 16 bytes. It also checks all 16 starts at lengths from 0 through 645 and at selected lengths up to 327,585, where the last field reaches the end of the input. No diagnostic time contributes to any comparison.

## Inspecting the programs

The [diagnostic](long_diagnostics.py) checks the Wasm sections and length-prefixed function bodies of both timed Metal Lang drivers. The caller is 585 bytes and the wrapper 17 bytes in both. The helper shrank from 794 to 456 bytes. The type, import, function and export sections match. Including the section headers and length fields, the driver fell from 1,484 to 1,146 bytes. The complete stream program fell from 1,892 to 1,554 bytes.

In the [C and C++ programs](scan_rows.c), a separate [counter](count_matched.c) processes a 128-byte field in two 64-byte steps. Each step counts four masks. At 256 bytes it switches to four accumulators. Clang emits `i8x16.sub` and Node emits `vpsubb` for the byte counts. Metal Lang now starts that loop at 128 when it can use the specialized helper. The difference between the two thresholds matters most at lengths from 128 to 255.

[AssemblyScript](scan_rows.ts) advances by [one vector](count.ts) at a time. The optimized caller has four byte comparisons, four mask extractions and four population counts. [Zig](scan_rows.zig) also starts with a [single-vector loop](count.zig). Its Wasm has two full vectors in the main loop plus a possible single vector. The Node caller contains 13 byte comparisons but only nine mask extractions. [Rust](scan_rows.rs) uses a checked slice and widens the byte counts. Its optimized caller has no mask extractions.

The 64-byte warmup leaves the Metal Lang helper cold. The Metal Lang caller still occupies 1,024 instruction bytes in Node, with the same normalized listing in both builds. Separate processes run 16 batches each at 128 and 384 bytes to compile the helper. The [machine-code records](history/long-count/compiled/diagnostics.json) keep one copy of each distinct normalized listing and a digest for each warmup. The normalizer preserves instruction offsets and local branch targets, removing absolute branch and call addresses and two constant addresses used by vector multiply-add instructions. We compare the C and previous Metal Lang listings with the [previous archive](history/placement/compiled/diagnostics.json).

The two warmup lengths gave the same normalized code for each helper. Metal Lang's helper fell from 1,952 to 1,448 instruction bytes. It still contains 32 byte subtractions. Mask extractions and population counts both fell from 17 to six. C's 2,968 bytes contain 24 byte subtractions, 27 mask extractions and 27 population counts.

The counts describe static instructions across all paths. A caller that invokes a separate function can do substantial work outside the reported caller size. We captured optimized code in Node. These listings do not explain browser register allocation or instruction costs.

## Choosing the change

Each experiment starts from the 1744eaf driver. Prior and Copy instantiate the same bytes separately. The scripts preserve the original caller and the checks before any narrowing. Timings include all the alternatives, even ones the compiler does not use.

1. [Counter structure](long_probes.py). Trim removes the unreachable branches but keeps both the eight-mask path for 128 to 255 and the grouped tail. Rise checks each remaining full vector in order, then masks a partial vector when needed. End always reads the last vector, shifting its entire mask away for exact multiples of 16. Bulk also uses vector accumulators starting at 128. Loop tries 64-byte and 16-byte loops after the bulk path, and Four uses these smaller loops at every length. Four had the smallest driver at 922 bytes, but took 15.965 ms against 12.976 ms on Node for 384 to 511.
2. [Byte addition and tail](long_pairs.py). Full skips Bulk’s last load on exact multiples of 16. Pairs and PairsEnd add two comparison masks before subtracting from each accumulator, with and without that exit. Compact replaces the seven tests with a 16-byte loop. This helped at 384 bytes but cost time at 128 on Node.
3. [Loop exits](long_tail.py). Guard skips the final load when the small loop leaves no bytes. Short and Stop restore the eight-mask path below 256, with an unconditional or a guarded final load. Exact gives 128 bytes a separate return. Thin exits as soon as the bulk loop consumes the entire field. Exact lowered the Node median at 128 from 7.351 to 6.128 ms but raised it from 9.369 to 10.468 ms when lengths varied from 128 to 255.
4. [Final comparison](long_exits.py). Direct and Return omit the redundant mask on the remainder after the 16-byte loop. Direct branches out of the block with the running count. Return leaves the function immediately. We compared these with Rise, Compact, Guard and Thin in the same run. Direct had the lowest geometric mean time ratio in this group and a smaller driver than Guard. We selected Direct. The small difference between their ratios gives little evidence of an advantage over Guard.

The probe tables report the geometric mean of the 24 ratios of pooled median time to Prior, weighting each engine and workload equally. Lower is faster. A faster or slower count requires the same direction in both schedules and a pooled difference larger than the gap between Prior and Copy. Each experiment has its own controls. Choosing a variant on these cases can bias the results.

## Measurement

The [build](long_runs.py) checks the originals and timed drivers of 1744eaf and five peers against the [previous manifest](history/placement/compiled/builds.json). The [new manifest](history/long-count/compiled/builds.json) identifies the sources, tools, modules, drivers and optimized Node callers. The common adapter retains the row loops, discards unrelated I/O and relocates Metal Lang's call to the counter. We require the compiler and Direct to produce identical drivers. The repeated comparison checks the hashes of the first run's binaries before using them.

The [harness](scan_rows.js) measures one batch of 1,048,576 fields at a time, including arithmetic, counting and output stores. It covers all 16 starting offsets and 256 keys, with equal frequencies for each length in a range. The raw label `aligned` denotes 64-byte fields with all starting offsets. Outside the timer the harness resets the output, checks every answer against independent histograms and verifies that the input stayed unchanged. Metal Lang validates arithmetic, slices and keys. Rust uses checked slices. Other peers use raw memory. This measures valid calls on resident input. Startup and sustained streaming remain untested here.

The compiled comparison separates the six lengths or ranges used in the probes, two further long workloads (256 and 1,024 through 1,151 bytes) and ten short workloads from the [previous study](placement.md). The short workloads never call the changed helper. Variation there gives another indication of noise or layout effects.

Each schedule uses three warmups per workload followed by seven rounds for probes or 13 for compiled programs. Each round gives the same salt to every program. The second schedule reverses engine, workload and instance creation order, then applies the same seeded shuffle to the reversed list. The two compiled comparisons together cover 3,744 rounds, each with eight instances. We used logical CPU 26 on one Intel Core i9-14900HX with Linux 7.3.6-17-omarchy and Python 3.14.10 at nice level 18 and idle I/O priority.

Tables show median milliseconds per batch pooled across both schedules, rounded for display. Lower is faster. **Both orders** compares Metal Lang with the fastest peer in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. Copy uses identical Metal Lang code. C and C++ also produced identical drivers. **Copy gap** is the larger of the absolute median differences between the two identical pairs. **Within gap** flags a margin no greater than that difference. These are descriptive checks. Coarse timers, concurrent load and selection of the fastest peer on one host limit the conclusions. The [raw samples](history/long-count) include the measured times, host observation counts, flags and gaps. The host monitor did not run acceptance tests.

## Reproduce

Use the [web toolchain](README.md) and versions in the build manifest. From this revision, set `TMPDIR` to an on-disk directory and `cpu` to an available logical CPU, leaving another CPU available for observation. The [checksums](history/long-count/SHA256SUMS) cover all eight JSON files.

```sh
(cd bench/web/history/long-count && sha256sum -c SHA256SUMS)
python3 bench/web/long_report.py
python3 bench/web/test_long_runs.py
python3 tools/wasm_ops.py --check
make -j1 slop wasm-proofs
KERN_WABT=1 node tests/wasm_fixed.mjs
out="$PWD/build/web-bench/long-count"
mkdir -p "$out/src-1744eaf" "$out/probes"
git archive 1744eaf Makefile src native | tar -xf - -C "$out/src-1744eaf"
make -C "$out/src-1744eaf" -j1 slop
cp "$out/src-1744eaf/slop" "$out/1744eaf"
```

To verify the programs, diagnostics and probes against the archive on matching hardware, continue with these commands. They take no new timing samples.

```sh
python3 bench/web/long_runs.py
python3 bench/web/long_diagnostics.py
python3 bench/web/long_report.py --rebuilt
node bench/web/test_spans.mjs long-count
```

To collect new samples, use the following commands after building the two compilers. Keep the local run files separate from the archive.

```sh
python3 bench/web/long_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/long_pairs.py --cpu "$cpu"
python3 bench/web/long_tail.py --cpu "$cpu"
python3 bench/web/long_exits.py --cpu "$cpu"
python3 bench/web/long_runs.py --cpu "$cpu"
python3 bench/web/long_runs.py --cpu "$cpu" --repeat
python3 bench/web/long_diagnostics.py
python3 bench/web/long_report.py --input "$out" --rebuilt
```

Inspect the compiler assembly, Wasm programs, driver disassembly, Node listings and inlining traces in `build/web-bench/long-count/compiled`. The `exports` directory there holds the small programs, Wasm and disassembly. The [web report](report.py) checks the archived hashes and the tables below.

<!-- long-count results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

Each lead or loss must hold in all four schedules. Both pooled margins must exceed the respective copy gaps. Other results include ties, changes of order and small differences.

| Fields | Reference | Slop faster | Slop slower | Other |
| --- | --- | --- | --- | --- |
| Probed lengths | 1744eaf | 7 | 2 | 15 |
| Probed lengths | Fastest peer | 9 | 4 | 11 |
| Other long fields | 1744eaf | 5 | 0 | 3 |
| Other long fields | Fastest peer | 5 | 0 | 3 |
| All long fields | 1744eaf | 12 | 2 | 18 |
| All long fields | Fastest peer | 14 | 4 | 14 |
| Short fields | 1744eaf | 1 | 1 | 38 |
| Short fields | Fastest peer | 25 | 0 | 15 |
| All | 1744eaf | 13 | 3 | 56 |
| All | Fastest peer | 39 | 4 | 29 |

The next table breaks down results by width. The first two columns compare only the two pooled medians with 1744eaf. The peer columns also require agreement across schedules and margins larger than the copy gaps.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 128 to 255 | 0 | 2 | 0 | 1 | 3 |
| 384 to 511 | 4 | 0 | 2 | 0 | 2 |
| 128 | 2 | 1 | 0 | 3 | 1 |
| 384 | 4 | 0 | 3 | 0 | 1 |
| 256 to 383 | 2 | 0 | 1 | 0 | 3 |
| 512 to 639 | 4 | 0 | 3 | 0 | 1 |
| 256 | 4 | 0 | 2 | 0 | 2 |
| 1024 to 1151 | 4 | 0 | 3 | 0 | 1 |
| 16 | 0 | 1 | 2 | 0 | 2 |
| 32 | 0 | 1 | 0 | 0 | 4 |
| 64 | 1 | 1 | 3 | 0 | 1 |
| 96 | 1 | 1 | 3 | 0 | 1 |
| 0 to 127 | 1 | 0 | 4 | 0 | 0 |
| 0 to 15 | 0 | 1 | 3 | 0 | 1 |
| 48 | 2 | 1 | 1 | 0 | 3 |
| 80 | 0 | 0 | 3 | 0 | 1 |
| 112 | 2 | 0 | 3 | 0 | 1 |
| 64 to 127 | 0 | 1 | 3 | 0 | 1 |
| Total | 31 | 10 | 39 | 4 | 29 |

### First comparison

Slop recorded **54/9/9** against the lowest peer median and **38/17/17** against 1744eaf, in faster/equal/slower order. The peer result held in both schedules in 58 of 72 cases. In 19 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | 10.715 | 10.200 | 11.617 | 11.537 | 40.434 | 15.065 | 14.056 | 11.105 |
| 128 to 255 | Chromium | 10.050 | 9.400 | 10.400 | 10.400 | 34.200 | 13.600 | 12.800 | 10.500 |
| 128 to 255 | Firefox | 11.000 | 11.000 | 10.000 | 10.000 | 41.000 | 14.000 | 14.000 | 11.000 |
| 128 to 255 | WebKit | 11.000 | 10.000 | 10.500 | 10.000 | 45.000 | 16.000 | 13.000 | 11.000 |
| 384 to 511 | Node | 13.445 | 14.110 | 15.652 | 15.218 | 88.274 | 25.539 | 22.072 | 13.412 |
| 384 to 511 | Chromium | 13.050 | 13.300 | 14.200 | 14.100 | 70.350 | 23.500 | 20.950 | 13.250 |
| 384 to 511 | Firefox | 14.000 | 15.000 | 15.000 | 15.000 | 94.000 | 24.000 | 22.000 | 14.000 |
| 384 to 511 | WebKit | 14.500 | 17.000 | 15.000 | 15.000 | 99.000 | 25.000 | 22.500 | 14.000 |
| 128 | Node | 8.198 | 8.403 | 7.626 | 7.654 | 29.592 | 7.724 | 7.622 | 8.354 |
| 128 | Chromium | 7.950 | 7.400 | 7.600 | 7.600 | 24.050 | 6.550 | 6.750 | 8.000 |
| 128 | Firefox | 8.000 | 10.000 | 6.500 | 7.000 | 26.000 | 7.000 | 8.000 | 8.000 |
| 128 | WebKit | 7.000 | 8.000 | 7.000 | 7.000 | 27.500 | 7.000 | 8.000 | 7.000 |
| 384 | Node | 10.732 | 12.546 | 12.236 | 12.495 | 72.199 | 17.263 | 16.162 | 10.608 |
| 384 | Chromium | 10.600 | 11.600 | 11.750 | 11.800 | 58.250 | 16.100 | 15.200 | 10.550 |
| 384 | Firefox | 11.500 | 13.000 | 12.000 | 12.000 | 59.000 | 16.000 | 16.000 | 11.000 |
| 384 | WebKit | 11.000 | 16.000 | 15.000 | 15.000 | 84.000 | 16.000 | 17.000 | 10.500 |
| 256 to 383 | Node | 12.000 | 12.458 | 13.132 | 13.184 | 61.750 | 19.728 | 17.593 | 12.377 |
| 256 to 383 | Chromium | 11.850 | 11.800 | 12.300 | 12.200 | 51.650 | 18.500 | 17.200 | 11.650 |
| 256 to 383 | Firefox | 13.000 | 13.000 | 12.000 | 12.000 | 63.000 | 19.000 | 17.000 | 12.000 |
| 256 to 383 | WebKit | 13.000 | 15.000 | 12.000 | 12.000 | 72.000 | 21.000 | 17.500 | 14.000 |
| 512 to 639 | Node | 17.198 | 17.716 | 19.601 | 19.412 | 105.986 | 29.193 | 25.273 | 17.390 |
| 512 to 639 | Chromium | 16.050 | 16.500 | 18.700 | 18.700 | 90.000 | 28.400 | 24.450 | 16.250 |
| 512 to 639 | Firefox | 16.000 | 17.000 | 18.000 | 17.500 | 105.000 | 29.000 | 26.000 | 16.000 |
| 512 to 639 | WebKit | 19.000 | 21.500 | 18.000 | 18.500 | 136.000 | 30.000 | 28.000 | 20.000 |
| 256 | Node | 9.533 | 10.295 | 10.033 | 10.073 | 48.657 | 11.596 | 11.201 | 9.283 |
| 256 | Chromium | 9.150 | 9.900 | 9.600 | 9.700 | 40.800 | 11.300 | 10.700 | 9.100 |
| 256 | Firefox | 10.000 | 12.000 | 10.000 | 10.000 | 49.000 | 11.000 | 12.000 | 10.000 |
| 256 | WebKit | 9.500 | 14.000 | 12.500 | 12.000 | 54.500 | 12.000 | 12.000 | 9.500 |
| 1024 to 1151 | Node | 23.148 | 23.542 | 26.076 | 26.630 | 191.694 | 51.533 | 41.242 | 23.634 |
| 1024 to 1151 | Chromium | 22.100 | 22.200 | 25.700 | 25.800 | 165.100 | 48.300 | 40.750 | 22.250 |
| 1024 to 1151 | Firefox | 24.000 | 26.000 | 27.000 | 27.000 | 200.000 | 48.000 | 44.000 | 24.000 |
| 1024 to 1151 | WebKit | 26.000 | 27.000 | 26.000 | 26.000 | 232.000 | 52.500 | 50.500 | 25.000 |
| 16 | Node | 2.553 | 2.627 | 4.701 | 4.697 | 6.003 | 2.607 | 3.925 | 2.511 |
| 16 | Chromium | 2.600 | 2.500 | 5.150 | 5.300 | 5.600 | 2.800 | 4.600 | 2.600 |
| 16 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 5.000 | 2.000 | 5.000 | 3.000 |
| 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.705 | 2.724 | 5.988 | 6.123 | 9.752 | 2.719 | 4.168 | 2.689 |
| 32 | Chromium | 2.900 | 2.800 | 6.100 | 6.100 | 9.100 | 2.900 | 4.200 | 2.900 |
| 32 | Firefox | 3.000 | 3.000 | 5.000 | 5.000 | 10.000 | 3.000 | 5.000 | 3.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 3.439 | 3.458 | 6.205 | 6.198 | 14.370 | 3.932 | 4.952 | 3.440 |
| 64 | Chromium | 3.600 | 3.400 | 5.600 | 5.500 | 13.350 | 4.700 | 5.000 | 3.600 |
| 64 | Firefox | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 3.500 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 96 | Node | 4.254 | 4.214 | 7.569 | 7.599 | 20.092 | 5.157 | 5.711 | 4.273 |
| 96 | Chromium | 4.400 | 4.400 | 7.750 | 7.750 | 19.050 | 5.500 | 6.100 | 4.400 |
| 96 | Firefox | 5.000 | 5.000 | 6.000 | 7.000 | 20.000 | 5.000 | 7.000 | 5.000 |
| 96 | WebKit | 5.000 | 5.000 | 6.000 | 6.000 | 21.000 | 6.000 | 6.000 | 5.000 |
| 0 to 127 | Node | 4.092 | 4.117 | 7.492 | 7.502 | 15.891 | 8.763 | 8.702 | 4.073 |
| 0 to 127 | Chromium | 4.050 | 4.050 | 7.500 | 7.450 | 15.250 | 8.800 | 8.750 | 4.100 |
| 0 to 127 | Firefox | 5.000 | 5.000 | 6.000 | 6.000 | 17.000 | 9.000 | 9.000 | 5.000 |
| 0 to 127 | WebKit | 5.000 | 4.000 | 7.000 | 7.000 | 17.500 | 11.000 | 8.000 | 4.500 |
| 0 to 15 | Node | 3.213 | 3.208 | 7.903 | 7.954 | 5.261 | 6.950 | 6.452 | 3.192 |
| 0 to 15 | Chromium | 3.150 | 3.100 | 7.900 | 7.900 | 5.200 | 6.800 | 6.050 | 3.100 |
| 0 to 15 | Firefox | 3.000 | 3.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 3.000 |
| 0 to 15 | WebKit | 4.000 | 4.000 | 9.000 | 9.000 | 5.000 | 8.000 | 6.000 | 3.000 |
| 48 | Node | 3.125 | 3.134 | 5.830 | 5.766 | 12.679 | 3.386 | 4.997 | 3.114 |
| 48 | Chromium | 3.300 | 3.250 | 6.350 | 6.500 | 12.250 | 3.600 | 5.450 | 3.300 |
| 48 | Firefox | 3.000 | 3.500 | 5.000 | 5.500 | 11.500 | 3.000 | 7.000 | 3.000 |
| 48 | WebKit | 3.000 | 4.000 | 5.500 | 5.000 | 12.000 | 5.000 | 5.000 | 4.000 |
| 80 | Node | 4.005 | 4.013 | 8.103 | 8.119 | 18.627 | 4.918 | 6.160 | 4.002 |
| 80 | Chromium | 4.050 | 4.000 | 8.100 | 8.200 | 17.400 | 5.200 | 6.500 | 4.050 |
| 80 | Firefox | 4.000 | 4.500 | 6.000 | 6.000 | 18.000 | 5.000 | 7.000 | 4.000 |
| 80 | WebKit | 5.000 | 4.000 | 6.000 | 6.000 | 19.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.819 | 4.870 | 8.134 | 8.239 | 23.913 | 6.209 | 6.352 | 4.783 |
| 112 | Chromium | 5.300 | 5.800 | 8.600 | 8.700 | 22.600 | 5.900 | 6.500 | 5.100 |
| 112 | Firefox | 5.000 | 6.000 | 7.000 | 7.000 | 24.000 | 6.000 | 7.000 | 5.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 25.000 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.978 | 4.943 | 8.288 | 8.418 | 22.465 | 10.226 | 10.226 | 4.922 |
| 64 to 127 | Chromium | 5.150 | 5.100 | 8.500 | 8.300 | 21.450 | 10.650 | 10.100 | 5.000 |
| 64 to 127 | Firefox | 5.500 | 5.500 | 7.000 | 7.000 | 23.000 | 10.000 | 10.000 | 5.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 23.000 | 12.000 | 9.500 | 5.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | +5.0% | C++ | lead | no | 19/0/7 | 0.390 | no |
| 128 to 255 | Chromium | +6.9% | C, C++ | lead | no | 16/0/10 | 0.450 | yes |
| 128 to 255 | Firefox | tie | C, C++ | loss | no | 5/8/13 | 0.000 | no |
| 128 to 255 | WebKit | +10.0% | C++ | loss | yes | 3/8/15 | 0.500 | no |
| 384 to 511 | Node | -4.7% | C++ | lead | yes | 26/0/0 | 0.434 | no |
| 384 to 511 | Chromium | -1.9% | C++ | lead | yes | 26/0/0 | 0.200 | no |
| 384 to 511 | Firefox | -6.7% | C, C++ | lead | no | 20/3/3 | 0.000 | no |
| 384 to 511 | WebKit | -14.7% | C, C++ | lead | no | 16/7/3 | 0.500 | yes |
| 128 | Node | -2.4% | Zig | loss | yes | 2/0/24 | 0.157 | no |
| 128 | Chromium | +7.4% | AssemblyScript | loss | yes | 2/0/24 | 0.050 | no |
| 128 | Firefox | -20.0% | C | loss | yes | 0/0/26 | 0.500 | no |
| 128 | WebKit | -12.5% | C, C++, AssemblyScript | tie | no | 7/7/12 | 0.000 | yes |
| 384 | Node | -14.5% | C | lead | yes | 22/0/4 | 0.259 | no |
| 384 | Chromium | -8.6% | C | lead | yes | 26/0/0 | 0.050 | no |
| 384 | Firefox | -11.5% | C, C++ | lead | no | 19/6/1 | 0.500 | yes |
| 384 | WebKit | -31.2% | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 256 to 383 | Node | -3.7% | C | lead | yes | 23/0/3 | 0.377 | no |
| 256 to 383 | Chromium | +0.4% | C++ | lead | yes | 22/2/2 | 0.200 | no |
| 256 to 383 | Firefox | tie | C, C++ | loss | no | 7/8/11 | 1.000 | yes |
| 256 to 383 | WebKit | -13.3% | C, C++ | loss | yes | 0/6/20 | 1.000 | yes |
| 512 to 639 | Node | -2.9% | C++ | lead | yes | 22/0/4 | 0.192 | no |
| 512 to 639 | Chromium | -2.7% | C | lead | yes | 24/0/2 | 0.200 | no |
| 512 to 639 | Firefox | -5.9% | C++ | lead | yes | 23/2/1 | 0.500 | no |
| 512 to 639 | WebKit | -11.6% | C | loss | yes | 5/6/15 | 1.000 | yes |
| 256 | Node | -7.4% | C | lead | yes | 20/0/6 | 0.250 | no |
| 256 | Chromium | -7.6% | C | lead | yes | 26/0/0 | 0.100 | no |
| 256 | Firefox | -16.7% | C, C++ | tie | no | 12/7/7 | 0.000 | yes |
| 256 | WebKit | -32.1% | C++, AssemblyScript, Zig | lead | yes | 22/3/1 | 0.500 | no |
| 1024 to 1151 | Node | -1.7% | C | lead | yes | 23/0/3 | 0.554 | no |
| 1024 to 1151 | Chromium | -0.5% | C | lead | yes | 26/0/0 | 0.150 | no |
| 1024 to 1151 | Firefox | -7.7% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 1024 to 1151 | WebKit | -3.7% | C, C++ | tie | yes | 14/6/6 | 1.000 | yes |
| 16 | Node | -2.8% | AssemblyScript | lead | yes | 25/0/1 | 0.042 | no |
| 16 | Chromium | +4.0% | AssemblyScript | lead | yes | 19/2/5 | 0.150 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 1/9/16 | 0.000 | no |
| 16 | WebKit | tie | AssemblyScript, Zig | tie | no | 12/12/2 | 0.000 | yes |
| 32 | Node | -0.7% | AssemblyScript | lead | yes | 18/0/8 | 0.135 | yes |
| 32 | Chromium | +3.6% | AssemblyScript | lead | no | 15/1/10 | 0.000 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | no | 15/9/2 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 2/22/2 | 0.000 | yes |
| 64 | Node | -0.5% | AssemblyScript | lead | yes | 24/0/2 | 0.007 | no |
| 64 | Chromium | +5.9% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 64 | Firefox | tie | AssemblyScript | tie | no | 5/13/8 | 0.500 | yes |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 20/6/0 | 0.000 | no |
| 96 | Node | +1.0% | AssemblyScript | lead | yes | 26/0/0 | 0.030 | no |
| 96 | Chromium | under 0.05% lower | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 96 | Firefox | tie | AssemblyScript | tie | yes | 11/11/4 | 1.000 | yes |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Node | -0.6% | C | lead | yes | 26/0/0 | 0.019 | no |
| 0 to 127 | Chromium | tie | C++ | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 127 | Firefox | tie | C, C++ | lead | yes | 23/3/0 | 0.000 | no |
| 0 to 127 | WebKit | +25.0% | C, C++ | lead | yes | 26/0/0 | 0.500 | no |
| 0 to 15 | Node | +0.1% | Rust | lead | yes | 26/0/0 | 0.051 | no |
| 0 to 15 | Chromium | +1.6% | Rust | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | lead | yes | 19/7/0 | 0.000 | no |
| 0 to 15 | WebKit | tie | Rust | lead | yes | 26/0/0 | 1.000 | yes |
| 48 | Node | -0.3% | AssemblyScript | lead | yes | 26/0/0 | 0.064 | no |
| 48 | Chromium | +1.5% | AssemblyScript | lead | yes | 25/1/0 | 0.150 | no |
| 48 | Firefox | -14.3% | AssemblyScript | tie | yes | 7/12/7 | 0.500 | yes |
| 48 | WebKit | -25.0% | C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 1.000 | no |
| 80 | Node | -0.2% | AssemblyScript | lead | yes | 25/0/1 | 0.016 | no |
| 80 | Chromium | +1.2% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 80 | Firefox | -11.1% | AssemblyScript | lead | yes | 20/5/1 | 0.000 | no |
| 80 | WebKit | +25.0% | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 1.000 | yes |
| 112 | Node | -1.0% | AssemblyScript | lead | yes | 26/0/0 | 0.105 | no |
| 112 | Chromium | -8.6% | AssemblyScript | lead | yes | 20/2/4 | 0.200 | no |
| 112 | Firefox | -16.7% | AssemblyScript | lead | no | 18/6/2 | 0.000 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Node | +0.7% | C | lead | yes | 26/0/0 | 0.130 | no |
| 64 to 127 | Chromium | +1.0% | C++ | lead | yes | 25/0/1 | 0.200 | no |
| 64 to 127 | Firefox | tie | C, C++ | lead | yes | 24/2/0 | 0.500 | no |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 24/2/0 | 0.000 | no |

### Same binaries in a second run

Slop recorded **55/7/10** against the lowest peer median and **39/15/18** against 1744eaf, in faster/equal/slower order. The peer result held in both schedules in 58 of 72 cases. In 18 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | 10.704 | 10.938 | 11.636 | 11.980 | 41.476 | 15.514 | 14.617 | 11.381 |
| 128 to 255 | Chromium | 10.450 | 9.400 | 10.400 | 10.500 | 34.250 | 13.700 | 12.900 | 10.500 |
| 128 to 255 | Firefox | 12.000 | 12.000 | 10.500 | 12.000 | 45.000 | 16.000 | 14.500 | 13.000 |
| 128 to 255 | WebKit | 13.000 | 11.000 | 12.000 | 12.000 | 52.000 | 18.000 | 15.000 | 13.000 |
| 384 to 511 | Node | 12.670 | 13.276 | 14.326 | 14.177 | 78.768 | 23.818 | 20.163 | 13.036 |
| 384 to 511 | Chromium | 12.950 | 13.500 | 14.050 | 14.200 | 71.000 | 23.550 | 21.400 | 13.300 |
| 384 to 511 | Firefox | 14.000 | 16.000 | 16.000 | 16.000 | 99.500 | 26.000 | 24.000 | 14.500 |
| 384 to 511 | WebKit | 17.000 | 20.000 | 18.000 | 18.000 | 115.000 | 29.000 | 26.000 | 17.000 |
| 128 | Node | 7.594 | 7.377 | 7.133 | 6.923 | 26.796 | 6.898 | 7.084 | 7.680 |
| 128 | Chromium | 8.100 | 7.400 | 7.600 | 7.600 | 24.200 | 6.600 | 6.700 | 7.950 |
| 128 | Firefox | 10.000 | 11.000 | 7.000 | 7.000 | 28.500 | 8.000 | 9.500 | 9.000 |
| 128 | WebKit | 9.000 | 10.000 | 8.000 | 9.000 | 34.000 | 9.000 | 9.000 | 9.000 |
| 384 | Node | 10.686 | 11.617 | 11.575 | 11.697 | 67.000 | 16.275 | 15.252 | 10.240 |
| 384 | Chromium | 10.400 | 11.600 | 11.750 | 11.650 | 57.900 | 16.000 | 15.050 | 10.750 |
| 384 | Firefox | 13.000 | 14.000 | 13.500 | 14.000 | 62.500 | 17.000 | 17.000 | 12.000 |
| 384 | WebKit | 12.000 | 18.500 | 16.000 | 17.000 | 95.000 | 18.000 | 19.000 | 12.000 |
| 256 to 383 | Node | 11.930 | 12.106 | 12.850 | 12.914 | 59.920 | 19.238 | 17.066 | 12.392 |
| 256 to 383 | Chromium | 12.600 | 12.700 | 13.950 | 12.950 | 55.450 | 20.250 | 18.600 | 12.450 |
| 256 to 383 | Firefox | 13.000 | 14.000 | 13.000 | 13.000 | 67.000 | 19.000 | 18.000 | 13.000 |
| 256 to 383 | WebKit | 15.000 | 17.000 | 13.000 | 13.000 | 78.000 | 22.500 | 19.000 | 14.000 |
| 512 to 639 | Node | 16.090 | 16.878 | 18.822 | 18.780 | 100.324 | 28.360 | 24.247 | 16.211 |
| 512 to 639 | Chromium | 16.850 | 17.600 | 19.250 | 19.600 | 98.900 | 30.000 | 26.000 | 16.850 |
| 512 to 639 | Firefox | 17.000 | 18.000 | 18.000 | 18.500 | 107.500 | 29.000 | 27.000 | 16.500 |
| 512 to 639 | WebKit | 21.000 | 23.000 | 19.000 | 20.000 | 138.000 | 33.500 | 30.000 | 21.000 |
| 256 | Node | 8.724 | 10.034 | 9.720 | 9.649 | 45.427 | 11.345 | 10.792 | 8.692 |
| 256 | Chromium | 9.350 | 10.000 | 9.800 | 9.800 | 42.050 | 11.500 | 10.950 | 9.050 |
| 256 | Firefox | 10.500 | 12.000 | 11.000 | 11.000 | 51.000 | 12.000 | 12.000 | 10.000 |
| 256 | WebKit | 10.500 | 15.000 | 13.000 | 13.000 | 57.000 | 12.500 | 13.000 | 10.500 |
| 1024 to 1151 | Node | 22.299 | 22.907 | 26.008 | 25.953 | 185.662 | 48.130 | 40.755 | 22.253 |
| 1024 to 1151 | Chromium | 24.000 | 24.200 | 28.100 | 27.950 | 181.550 | 52.500 | 45.300 | 24.150 |
| 1024 to 1151 | Firefox | 27.000 | 29.500 | 30.500 | 29.000 | 213.500 | 50.000 | 48.000 | 25.500 |
| 1024 to 1151 | WebKit | 25.000 | 26.000 | 25.500 | 25.500 | 221.000 | 50.000 | 48.000 | 24.500 |
| 16 | Node | 2.457 | 2.431 | 4.649 | 4.658 | 5.859 | 2.587 | 3.890 | 2.449 |
| 16 | Chromium | 2.600 | 2.400 | 5.000 | 4.950 | 5.400 | 2.700 | 4.400 | 2.600 |
| 16 | Firefox | 3.000 | 4.000 | 6.000 | 5.500 | 6.000 | 3.000 | 5.000 | 4.000 |
| 16 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 2.746 | 2.738 | 6.103 | 6.108 | 9.699 | 2.732 | 4.241 | 2.698 |
| 32 | Chromium | 3.200 | 3.050 | 6.350 | 6.750 | 9.900 | 3.250 | 4.650 | 3.200 |
| 32 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 12.000 | 4.000 | 6.000 | 4.000 |
| 32 | WebKit | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 3.412 | 3.447 | 6.193 | 6.187 | 14.205 | 3.886 | 4.928 | 3.434 |
| 64 | Chromium | 3.700 | 3.550 | 5.700 | 5.750 | 13.800 | 4.900 | 5.150 | 3.700 |
| 64 | Firefox | 5.000 | 4.500 | 6.000 | 6.000 | 20.500 | 5.000 | 7.000 | 4.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 96 | Node | 4.282 | 4.200 | 7.699 | 7.707 | 20.319 | 5.288 | 5.825 | 4.259 |
| 96 | Chromium | 4.550 | 4.700 | 8.200 | 8.100 | 19.850 | 5.700 | 6.400 | 4.700 |
| 96 | Firefox | 6.000 | 6.000 | 8.000 | 8.000 | 25.000 | 7.000 | 9.000 | 6.000 |
| 96 | WebKit | 5.000 | 4.000 | 6.000 | 6.000 | 22.000 | 6.000 | 6.000 | 5.000 |
| 0 to 127 | Node | 4.112 | 4.132 | 7.555 | 7.536 | 16.112 | 8.775 | 8.727 | 4.103 |
| 0 to 127 | Chromium | 4.500 | 4.450 | 8.150 | 8.350 | 16.650 | 9.350 | 9.600 | 4.600 |
| 0 to 127 | Firefox | 5.000 | 5.000 | 8.000 | 8.000 | 19.500 | 11.000 | 11.000 | 5.000 |
| 0 to 127 | WebKit | 4.000 | 4.000 | 7.000 | 7.000 | 17.000 | 10.000 | 8.000 | 4.000 |
| 0 to 15 | Node | 3.209 | 3.239 | 7.976 | 8.075 | 5.240 | 7.030 | 6.495 | 3.233 |
| 0 to 15 | Chromium | 3.200 | 3.150 | 7.900 | 7.800 | 5.200 | 6.650 | 6.050 | 3.300 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 9.000 | 9.000 | 6.000 | 8.000 | 6.000 | 4.000 |
| 0 to 15 | WebKit | 3.000 | 4.000 | 8.000 | 8.000 | 5.000 | 8.000 | 6.000 | 3.000 |
| 48 | Node | 3.087 | 3.101 | 5.697 | 5.710 | 12.388 | 3.360 | 4.913 | 3.042 |
| 48 | Chromium | 3.450 | 3.300 | 6.600 | 6.400 | 12.450 | 3.600 | 5.550 | 3.400 |
| 48 | Firefox | 4.000 | 4.000 | 6.000 | 6.000 | 14.000 | 4.000 | 8.000 | 4.000 |
| 48 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 12.000 | 5.000 | 4.000 | 3.000 |
| 80 | Node | 3.969 | 3.935 | 8.000 | 8.014 | 18.129 | 4.807 | 6.079 | 3.913 |
| 80 | Chromium | 4.300 | 4.350 | 8.750 | 8.400 | 18.600 | 5.550 | 6.850 | 4.300 |
| 80 | Firefox | 5.000 | 5.000 | 7.000 | 7.000 | 22.000 | 6.000 | 8.000 | 5.000 |
| 80 | WebKit | 4.000 | 4.000 | 6.000 | 6.000 | 18.000 | 6.000 | 6.000 | 4.000 |
| 112 | Node | 4.739 | 4.890 | 8.310 | 8.281 | 23.507 | 6.104 | 6.459 | 4.692 |
| 112 | Chromium | 5.950 | 6.600 | 9.750 | 9.650 | 25.000 | 6.600 | 7.300 | 5.950 |
| 112 | Firefox | 6.000 | 6.000 | 8.000 | 8.000 | 27.000 | 7.000 | 8.000 | 6.000 |
| 112 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 24.500 | 7.000 | 7.000 | 5.000 |
| 64 to 127 | Node | 4.808 | 4.840 | 8.325 | 8.327 | 21.818 | 10.204 | 9.722 | 4.835 |
| 64 to 127 | Chromium | 5.500 | 5.400 | 8.900 | 9.050 | 22.100 | 11.150 | 10.600 | 5.400 |
| 64 to 127 | Firefox | 7.000 | 6.000 | 8.000 | 8.000 | 27.500 | 13.000 | 12.000 | 6.000 |
| 64 to 127 | WebKit | 5.000 | 5.000 | 7.000 | 7.000 | 23.500 | 12.000 | 9.000 | 5.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | -2.1% | C | lead | yes | 19/0/7 | 0.677 | no |
| 128 to 255 | Chromium | +11.2% | C | loss | no | 14/0/12 | 0.100 | yes |
| 128 to 255 | Firefox | tie | C | loss | yes | 3/2/21 | 1.500 | yes |
| 128 to 255 | WebKit | +18.2% | C, C++ | loss | yes | 2/14/10 | 0.000 | no |
| 384 to 511 | Node | -4.6% | C++ | lead | yes | 25/0/1 | 0.366 | no |
| 384 to 511 | Chromium | -4.1% | C | lead | yes | 23/0/3 | 0.350 | no |
| 384 to 511 | Firefox | -12.5% | C, C++ | lead | yes | 22/3/1 | 0.500 | no |
| 384 to 511 | WebKit | -15.0% | C, C++ | lead | no | 19/6/1 | 0.000 | no |
| 128 | Node | +2.9% | AssemblyScript | loss | yes | 0/0/26 | 0.210 | no |
| 128 | Chromium | +9.5% | AssemblyScript | loss | yes | 0/0/26 | 0.150 | no |
| 128 | Firefox | -9.1% | C, C++ | loss | yes | 0/1/25 | 1.000 | no |
| 128 | WebKit | -10.0% | C | loss | no | 8/6/12 | 1.000 | yes |
| 384 | Node | -8.0% | C | lead | yes | 26/0/0 | 0.446 | no |
| 384 | Chromium | -10.3% | C++ | lead | yes | 24/0/2 | 0.350 | no |
| 384 | Firefox | -7.1% | C | lead | yes | 18/5/3 | 1.000 | yes |
| 384 | WebKit | -35.1% | C | lead | yes | 26/0/0 | 1.000 | no |
| 256 to 383 | Node | -1.5% | C | lead | yes | 26/0/0 | 0.463 | no |
| 256 to 383 | Chromium | -0.8% | C++ | lead | no | 21/0/5 | 1.000 | yes |
| 256 to 383 | Firefox | -7.1% | C, C++ | tie | yes | 13/8/5 | 0.000 | yes |
| 256 to 383 | WebKit | -11.8% | C, C++ | loss | yes | 2/3/21 | 1.000 | no |
| 512 to 639 | Node | -4.7% | C++ | lead | yes | 26/0/0 | 0.121 | no |
| 512 to 639 | Chromium | -4.3% | C | lead | yes | 24/0/2 | 0.350 | no |
| 512 to 639 | Firefox | -5.6% | C | lead | yes | 21/4/1 | 0.500 | no |
| 512 to 639 | WebKit | -8.7% | C | loss | yes | 0/6/20 | 1.000 | no |
| 256 | Node | -13.1% | C++ | lead | yes | 24/0/2 | 0.070 | no |
| 256 | Chromium | -6.5% | C, C++ | lead | no | 22/0/4 | 0.300 | no |
| 256 | Firefox | -12.5% | C, C++ | lead | no | 16/4/6 | 0.500 | yes |
| 256 | WebKit | -30.0% | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 1024 to 1151 | Node | -2.7% | C++ | lead | yes | 26/0/0 | 0.055 | no |
| 1024 to 1151 | Chromium | -0.8% | C++ | lead | yes | 26/0/0 | 0.150 | no |
| 1024 to 1151 | Firefox | -8.5% | C++ | lead | yes | 19/2/5 | 1.500 | no |
| 1024 to 1151 | WebKit | -3.8% | C, C++ | lead | yes | 20/4/2 | 0.500 | yes |
| 16 | Node | +1.1% | AssemblyScript | lead | yes | 25/0/1 | 0.009 | no |
| 16 | Chromium | +8.3% | AssemblyScript | lead | yes | 19/3/4 | 0.050 | no |
| 16 | Firefox | -25.0% | AssemblyScript | tie | no | 1/7/18 | 1.000 | yes |
| 16 | WebKit | tie | AssemblyScript, Zig | tie | no | 9/13/4 | 0.000 | yes |
| 32 | Node | +0.3% | AssemblyScript | loss | no | 20/0/6 | 0.048 | yes |
| 32 | Chromium | +4.9% | AssemblyScript | lead | no | 13/3/10 | 0.400 | yes |
| 32 | Firefox | tie | AssemblyScript | tie | no | 7/16/3 | 0.000 | yes |
| 32 | WebKit | tie | AssemblyScript | tie | yes | 4/21/1 | 0.000 | yes |
| 64 | Node | -1.0% | AssemblyScript | lead | yes | 26/0/0 | 0.021 | no |
| 64 | Chromium | +4.2% | AssemblyScript | lead | yes | 25/0/1 | 0.050 | no |
| 64 | Firefox | +11.1% | AssemblyScript | tie | yes | 9/12/5 | 1.000 | yes |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 22/3/1 | 0.000 | no |
| 96 | Node | +2.0% | AssemblyScript | lead | yes | 26/0/0 | 0.023 | no |
| 96 | Chromium | -3.2% | AssemblyScript | lead | yes | 26/0/0 | 0.150 | no |
| 96 | Firefox | tie | AssemblyScript | lead | no | 14/6/6 | 0.000 | no |
| 96 | WebKit | +25.0% | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | Node | -0.5% | C++ | lead | yes | 26/0/0 | 0.020 | no |
| 0 to 127 | Chromium | +1.1% | C | lead | yes | 26/0/0 | 0.200 | no |
| 0 to 127 | Firefox | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Node | -0.9% | Rust | lead | yes | 26/0/0 | 0.099 | no |
| 0 to 15 | Chromium | +1.6% | Rust | lead | yes | 26/0/0 | 0.100 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | lead | yes | 22/3/1 | 0.000 | no |
| 0 to 15 | WebKit | -25.0% | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 48 | Node | -0.4% | AssemblyScript | lead | yes | 25/0/1 | 0.046 | no |
| 48 | Chromium | +4.5% | AssemblyScript | lead | yes | 21/0/5 | 0.200 | yes |
| 48 | Firefox | tie | AssemblyScript | tie | no | 4/11/11 | 0.000 | yes |
| 48 | WebKit | -25.0% | Zig | lead | no | 22/4/0 | 0.000 | no |
| 80 | Node | +0.9% | AssemblyScript | lead | yes | 26/0/0 | 0.056 | no |
| 80 | Chromium | -1.1% | AssemblyScript | lead | yes | 26/0/0 | 0.350 | no |
| 80 | Firefox | tie | AssemblyScript | lead | yes | 23/3/0 | 0.000 | no |
| 80 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 112 | Node | -3.1% | AssemblyScript | lead | yes | 26/0/0 | 0.048 | no |
| 112 | Chromium | -9.8% | AssemblyScript | lead | yes | 21/0/5 | 0.100 | no |
| 112 | Firefox | tie | AssemblyScript | lead | yes | 19/6/1 | 0.000 | no |
| 112 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 26/0/0 | 0.000 | no |
| 64 to 127 | Node | -0.7% | C | lead | yes | 26/0/0 | 0.027 | no |
| 64 to 127 | Chromium | +1.9% | C | lead | yes | 26/0/0 | 0.150 | no |
| 64 to 127 | Firefox | +16.7% | C, C++ | lead | yes | 22/3/1 | 1.000 | yes |
| 64 to 127 | WebKit | tie | C, C++ | lead | yes | 26/0/0 | 0.000 | no |

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1554 | 1146 | 1024 | 11 | 11 | 11 |
| Prior | 1892 | 1484 | 1024 | 11 | 11 | 11 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1554 | 1146 | 1024 | 11 | 11 | 11 |

### Separate helpers after two warmup lengths

| Build | Warmup bytes | Code bytes | Compares | Masks | Byte subtractions | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 128 | 1448 | 38 | 6 | 32 | 6 |
| Slop | 384 | 1448 | 38 | 6 | 32 | 6 |
| Prior | 128 | 1952 | 49 | 17 | 32 | 17 |
| Prior | 384 | 1952 | 49 | 17 | 32 | 17 |
| C | 128 | 2968 | 55 | 27 | 24 | 27 |
| C | 384 | 2968 | 55 | 27 | 24 | 27 |

## Direct export checks

Each engine checked 1,362,270 valid results and 70 expected traps across six modules.

| General procedure | Prior bytes | Slop bytes | Identical modules |
| --- | --- | --- | --- |
| only | 1537 | 1199 | no |
| before | 1578 | 1578 | yes |
| after | 1578 | 1578 | yes |

## Counter structure

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1484 | 1.0000 | 0 | 0 | 24 |
| Trim | 1422 | 0.9593 | 16 | 1 | 7 |
| Rise | 1401 | 0.9211 | 22 | 1 | 1 |
| End | 1390 | 0.9262 | 19 | 2 | 3 |
| Bulk | 1248 | 0.9247 | 17 | 4 | 3 |
| Loop | 1242 | 0.9859 | 11 | 6 | 7 |
| Four | 922 | 1.0802 | 4 | 13 | 7 |
| Copy | 1484 | 1.0014 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Trim | Rise | End | Bulk | Loop | Four | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | 9.364 | 9.413 | 9.458 | 9.458 | 9.576 | 9.775 | 9.248 | 9.367 |
| 128 to 255 | Chromium | 9.500 | 9.400 | 9.450 | 9.600 | 9.800 | 10.000 | 9.300 | 9.600 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 9.000 | 9.000 | 9.000 | 10.000 | 11.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 9.000 | 9.000 | 9.000 | 10.500 | 11.000 | 10.000 |
| 384 to 511 | Node | 12.976 | 12.612 | 12.757 | 12.499 | 12.314 | 12.860 | 15.965 | 12.959 |
| 384 to 511 | Chromium | 13.200 | 12.950 | 12.850 | 12.600 | 12.600 | 12.900 | 15.800 | 13.100 |
| 384 to 511 | Firefox | 14.000 | 13.500 | 13.000 | 12.000 | 12.000 | 13.000 | 17.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 16.000 | 15.500 | 15.000 | 13.000 | 16.000 | 18.000 | 17.000 |
| 128 | Node | 7.266 | 7.002 | 6.740 | 7.554 | 8.259 | 8.250 | 6.544 | 7.260 |
| 128 | Chromium | 7.300 | 7.000 | 6.750 | 7.300 | 8.600 | 8.000 | 6.450 | 7.300 |
| 128 | Firefox | 9.000 | 8.000 | 7.000 | 7.000 | 8.000 | 9.000 | 9.000 | 9.000 |
| 128 | WebKit | 8.000 | 7.000 | 7.000 | 7.000 | 8.000 | 8.000 | 8.000 | 8.000 |
| 384 | Node | 11.314 | 10.857 | 10.568 | 11.081 | 11.084 | 11.342 | 13.994 | 11.325 |
| 384 | Chromium | 11.400 | 11.200 | 10.900 | 11.400 | 11.400 | 11.400 | 13.600 | 11.400 |
| 384 | Firefox | 13.000 | 12.000 | 11.000 | 11.000 | 11.000 | 12.000 | 16.000 | 13.000 |
| 384 | WebKit | 16.000 | 15.000 | 14.000 | 14.500 | 12.000 | 14.000 | 16.000 | 16.000 |
| 256 to 383 | Node | 11.531 | 11.259 | 11.265 | 11.191 | 10.992 | 11.555 | 12.562 | 11.530 |
| 256 to 383 | Chromium | 11.700 | 11.400 | 11.500 | 11.300 | 11.200 | 11.600 | 12.550 | 11.700 |
| 256 to 383 | Firefox | 13.000 | 12.000 | 11.000 | 11.000 | 11.000 | 11.500 | 14.000 | 13.000 |
| 256 to 383 | WebKit | 14.500 | 14.000 | 13.000 | 13.000 | 12.000 | 14.000 | 14.000 | 15.000 |
| 512 to 639 | Node | 16.678 | 16.067 | 16.010 | 15.847 | 15.991 | 16.035 | 19.252 | 16.654 |
| 512 to 639 | Chromium | 16.400 | 16.350 | 16.050 | 15.800 | 15.700 | 16.200 | 19.300 | 16.400 |
| 512 to 639 | Firefox | 17.000 | 16.000 | 15.000 | 15.000 | 15.000 | 16.000 | 20.000 | 17.000 |
| 512 to 639 | WebKit | 21.000 | 20.000 | 19.000 | 19.000 | 16.500 | 20.000 | 21.500 | 21.000 |

## Byte addition and tail

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1484 | 1.0000 | 0 | 0 | 24 |
| Rise | 1401 | 0.9162 | 20 | 1 | 3 |
| Bulk | 1248 | 0.9419 | 15 | 4 | 5 |
| Full | 1259 | 0.9191 | 17 | 3 | 4 |
| Pairs | 1259 | 0.9271 | 17 | 3 | 4 |
| PairsEnd | 1248 | 0.9318 | 15 | 3 | 6 |
| Compact | 1141 | 0.9324 | 15 | 2 | 7 |
| Copy | 1484 | 1.0087 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Rise | Bulk | Full | Pairs | PairsEnd | Compact | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | 9.393 | 9.557 | 9.704 | 9.816 | 9.791 | 9.615 | 9.408 | 9.444 |
| 128 to 255 | Chromium | 9.550 | 9.400 | 9.950 | 10.050 | 10.050 | 9.900 | 9.800 | 9.900 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 10.000 | 9.000 | 9.500 | 9.000 | 11.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 9.000 | 10.000 | 10.500 | 10.000 | 10.000 | 11.500 | 10.000 |
| 384 to 511 | Node | 13.026 | 12.856 | 12.530 | 12.495 | 12.593 | 12.433 | 11.728 | 13.063 |
| 384 to 511 | Chromium | 13.150 | 12.800 | 12.650 | 12.800 | 12.800 | 12.700 | 11.900 | 13.100 |
| 384 to 511 | Firefox | 14.500 | 12.000 | 13.000 | 12.000 | 12.000 | 13.000 | 14.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 16.000 | 14.000 | 14.000 | 14.000 | 13.000 | 14.500 | 17.000 |
| 128 | Node | 7.350 | 6.773 | 8.356 | 7.741 | 7.826 | 8.389 | 8.430 | 7.413 |
| 128 | Chromium | 7.550 | 6.800 | 8.600 | 8.000 | 8.050 | 8.550 | 7.300 | 7.300 |
| 128 | Firefox | 9.000 | 7.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 9.500 |
| 128 | WebKit | 8.000 | 7.000 | 9.000 | 8.500 | 9.000 | 9.000 | 8.000 | 8.500 |
| 384 | Node | 11.508 | 10.844 | 11.362 | 10.853 | 10.753 | 11.330 | 10.673 | 11.591 |
| 384 | Chromium | 11.450 | 10.850 | 11.450 | 10.850 | 10.900 | 11.300 | 9.900 | 11.500 |
| 384 | Firefox | 13.000 | 11.000 | 12.000 | 11.000 | 11.000 | 11.000 | 11.500 | 14.000 |
| 384 | WebKit | 16.000 | 14.000 | 12.000 | 12.000 | 12.000 | 12.000 | 11.000 | 16.000 |
| 256 to 383 | Node | 11.841 | 11.583 | 11.289 | 11.522 | 11.550 | 11.283 | 10.590 | 11.730 |
| 256 to 383 | Chromium | 11.700 | 11.400 | 11.300 | 11.300 | 11.300 | 11.200 | 10.700 | 11.700 |
| 256 to 383 | Firefox | 14.500 | 11.000 | 12.000 | 10.500 | 11.000 | 12.000 | 13.000 | 15.500 |
| 256 to 383 | WebKit | 15.500 | 14.000 | 12.500 | 12.000 | 13.000 | 13.000 | 13.500 | 15.000 |
| 512 to 639 | Node | 16.776 | 16.123 | 16.010 | 16.071 | 16.066 | 15.968 | 15.090 | 16.775 |
| 512 to 639 | Chromium | 16.450 | 16.150 | 16.050 | 16.100 | 16.100 | 15.850 | 14.900 | 16.400 |
| 512 to 639 | Firefox | 17.000 | 15.000 | 15.000 | 15.000 | 15.000 | 15.000 | 15.500 | 17.000 |
| 512 to 639 | WebKit | 23.500 | 21.000 | 17.000 | 18.000 | 18.000 | 17.500 | 22.000 | 21.500 |

## Loop exits

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1484 | 1.0000 | 0 | 0 | 24 |
| Compact | 1141 | 0.9181 | 17 | 2 | 5 |
| Guard | 1149 | 0.9069 | 17 | 1 | 6 |
| Short | 1283 | 0.9697 | 8 | 7 | 9 |
| Stop | 1291 | 0.9618 | 11 | 8 | 5 |
| Exact | 1274 | 0.9552 | 13 | 10 | 1 |
| Thin | 1151 | 0.8993 | 17 | 3 | 4 |
| Copy | 1484 | 0.9982 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Compact | Guard | Short | Stop | Exact | Thin | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | 9.369 | 9.268 | 9.307 | 9.751 | 9.904 | 10.468 | 9.481 | 9.389 |
| 128 to 255 | Chromium | 9.300 | 9.200 | 9.350 | 10.000 | 10.100 | 10.750 | 9.500 | 9.450 |
| 128 to 255 | Firefox | 11.000 | 10.000 | 11.000 | 10.000 | 9.000 | 10.500 | 11.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 11.000 | 10.000 | 10.000 | 10.000 | 11.000 | 11.000 | 10.000 |
| 384 to 511 | Node | 12.987 | 11.615 | 11.966 | 13.022 | 13.345 | 13.339 | 12.176 | 12.950 |
| 384 to 511 | Chromium | 13.200 | 11.900 | 12.200 | 13.200 | 13.550 | 13.400 | 11.950 | 13.250 |
| 384 to 511 | Firefox | 14.000 | 13.000 | 13.500 | 13.000 | 13.000 | 13.000 | 14.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 14.000 | 14.000 | 17.000 | 17.000 | 18.000 | 14.000 | 17.000 |
| 128 | Node | 7.351 | 8.257 | 7.228 | 7.525 | 6.739 | 6.128 | 6.590 | 7.376 |
| 128 | Chromium | 7.300 | 7.300 | 7.500 | 7.300 | 6.800 | 6.300 | 7.250 | 7.300 |
| 128 | Firefox | 9.000 | 8.000 | 9.000 | 7.000 | 7.000 | 6.000 | 8.000 | 9.000 |
| 128 | WebKit | 8.000 | 7.000 | 6.000 | 7.000 | 7.000 | 6.000 | 6.000 | 8.000 |
| 384 | Node | 11.259 | 10.317 | 9.336 | 11.598 | 10.835 | 10.843 | 9.281 | 11.239 |
| 384 | Chromium | 11.450 | 9.950 | 9.600 | 11.650 | 10.950 | 10.900 | 9.400 | 11.500 |
| 384 | Firefox | 13.000 | 11.000 | 11.000 | 11.000 | 11.000 | 11.000 | 10.500 | 13.000 |
| 384 | WebKit | 16.000 | 11.000 | 10.000 | 14.000 | 14.000 | 14.000 | 10.000 | 16.000 |
| 256 to 383 | Node | 11.562 | 10.311 | 10.648 | 11.754 | 12.015 | 11.938 | 10.751 | 11.569 |
| 256 to 383 | Chromium | 11.800 | 10.600 | 10.800 | 11.750 | 12.350 | 12.200 | 10.550 | 11.700 |
| 256 to 383 | Firefox | 13.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 12.000 | 13.000 |
| 256 to 383 | WebKit | 14.000 | 13.000 | 12.000 | 15.000 | 15.000 | 16.000 | 13.000 | 15.000 |
| 512 to 639 | Node | 16.920 | 15.584 | 15.653 | 16.438 | 16.716 | 16.594 | 15.313 | 16.740 |
| 512 to 639 | Chromium | 16.400 | 14.950 | 15.200 | 16.400 | 16.800 | 16.750 | 15.000 | 16.500 |
| 512 to 639 | Firefox | 17.500 | 16.000 | 16.000 | 16.000 | 16.500 | 16.000 | 16.000 | 17.000 |
| 512 to 639 | WebKit | 20.000 | 20.000 | 19.500 | 21.000 | 21.000 | 19.000 | 18.000 | 20.000 |

## Final comparison of probes

| Variant | Driver bytes | Time ratio | Faster | Slower | Other |
| --- | --- | --- | --- | --- | --- |
| Prior | 1484 | 1.0000 | 0 | 0 | 24 |
| Rise | 1401 | 0.9235 | 16 | 1 | 7 |
| Compact | 1141 | 0.9168 | 18 | 2 | 4 |
| Guard | 1149 | 0.9040 | 16 | 1 | 7 |
| Thin | 1151 | 0.9057 | 17 | 1 | 6 |
| Direct | 1146 | 0.9019 | 16 | 1 | 7 |
| Return | 1148 | 0.9127 | 15 | 1 | 8 |
| Copy | 1484 | 1.0036 | 0 | 0 | 24 |

| Bytes | Engine | Prior | Rise | Compact | Guard | Thin | Direct | Return | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 128 to 255 | Node | 9.455 | 9.691 | 9.361 | 9.364 | 9.595 | 9.445 | 9.449 | 9.560 |
| 128 to 255 | Chromium | 9.700 | 9.500 | 9.200 | 9.400 | 9.550 | 9.450 | 9.550 | 9.550 |
| 128 to 255 | Firefox | 10.000 | 9.000 | 10.500 | 10.500 | 11.000 | 10.000 | 11.000 | 10.500 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 11.000 | 10.500 | 11.000 | 10.500 | 11.000 | 10.000 |
| 384 to 511 | Node | 13.199 | 12.927 | 11.821 | 12.128 | 12.447 | 12.069 | 12.131 | 13.286 |
| 384 to 511 | Chromium | 13.200 | 12.950 | 11.900 | 12.200 | 12.200 | 12.150 | 12.200 | 13.450 |
| 384 to 511 | Firefox | 14.000 | 12.000 | 13.000 | 13.000 | 14.000 | 13.000 | 14.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 16.000 | 14.000 | 14.000 | 14.000 | 14.000 | 14.000 | 17.000 |
| 128 | Node | 7.269 | 6.778 | 8.299 | 7.216 | 6.862 | 7.214 | 7.229 | 7.349 |
| 128 | Chromium | 7.300 | 6.700 | 7.200 | 7.500 | 7.300 | 7.500 | 7.450 | 7.200 |
| 128 | Firefox | 9.000 | 7.000 | 8.000 | 8.000 | 8.000 | 8.000 | 8.000 | 9.000 |
| 128 | WebKit | 8.000 | 7.000 | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 8.000 |
| 384 | Node | 11.497 | 11.026 | 10.343 | 9.620 | 9.676 | 9.701 | 9.717 | 11.717 |
| 384 | Chromium | 11.900 | 10.950 | 10.100 | 9.650 | 9.500 | 10.300 | 9.900 | 11.600 |
| 384 | Firefox | 13.000 | 11.000 | 11.000 | 11.500 | 11.000 | 11.000 | 11.000 | 13.000 |
| 384 | WebKit | 16.000 | 14.000 | 11.000 | 10.000 | 10.000 | 10.000 | 10.000 | 16.000 |
| 256 to 383 | Node | 11.649 | 11.536 | 10.553 | 10.861 | 11.059 | 11.035 | 10.742 | 11.687 |
| 256 to 383 | Chromium | 11.900 | 11.550 | 10.700 | 10.900 | 10.800 | 11.250 | 11.050 | 11.950 |
| 256 to 383 | Firefox | 13.000 | 11.000 | 12.000 | 12.000 | 12.000 | 11.000 | 12.500 | 13.000 |
| 256 to 383 | WebKit | 15.000 | 13.000 | 13.000 | 13.000 | 13.000 | 13.000 | 13.000 | 15.000 |
| 512 to 639 | Node | 16.696 | 16.052 | 15.009 | 15.400 | 15.337 | 15.442 | 15.406 | 16.657 |
| 512 to 639 | Chromium | 16.500 | 16.100 | 15.000 | 15.200 | 15.100 | 15.150 | 15.300 | 16.450 |
| 512 to 639 | Firefox | 17.000 | 15.000 | 16.000 | 16.000 | 16.000 | 16.000 | 16.000 | 17.000 |
| 512 to 639 | WebKit | 20.500 | 19.500 | 19.500 | 19.000 | 18.000 | 19.000 | 19.000 | 21.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/long-count/probes/runs.json) | 26 | 4,026,531,840 | 104 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [pairs](history/long-count/pairs/runs.json) | 26 | 4,026,531,840 | 106 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [tail](history/long-count/tail/runs.json) | 26 | 4,026,531,840 | 97 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [exits](history/long-count/exits/runs.json) | 26 | 4,026,531,840 | 104 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/long-count/compiled/runs.json) | 26 | 19,327,352,832 | 501 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/long-count/repeat/runs.json) | 26 | 19,327,352,832 | 519 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, gpu_throttle_observed, io_pressure_over_5pct, memory_pressure_over_5pct |

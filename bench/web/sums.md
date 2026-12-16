# Checking signed sums in a Wasm loop

On Node, counting fields from zero to 15 bytes took **26.1% less time** than d6b8c9c in the first run and **24.2% less** in the repeat. Metal Lang beat the fastest peer, Rust, in all 52 paired rounds on Node and all 52 on Chromium for this range.

At 64 bytes Metal Lang took 4.230 and 4.754 ms per 1,048,576 fields in Node. Those medians improved by 6.9% and 4.6% against d6b8c9c. AssemblyScript still led at 3.969 and 4.432 ms. It also led all four engines at 16 bytes. Firefox took 8 ms at 96 bytes against 7 ms for the prior Metal Lang compiler in both runs. At 64 bytes on Firefox, Metal Lang tied its earlier build once and trailed it once.

Across 32 engine and width combinations, Metal Lang had a lower median than the previous build twice in 19 cases and a higher median twice in one. Against the fastest of five peer builds, Metal Lang led in 15 cases, tied in three and trailed in 14. The repeat gave 11 leads, eight ties and 13 losses. Only **seven leads and 11 losses** held in all four schedules with gaps larger than the duplicate builds in both runs. The other 14 results include ties and uncertain differences.

## How the compiler checks a sum

The [row loop](scan_rows.kn) computes two sums for every field.

```
let size=width+bit(ushr(i,4),mask);
let key=bit(ushr(i,11)+salt,255);
```

In the first sum, shifting `i` right by four with zero fill clears its sign bit. The mask can only remove bits, so the second addend is nonnegative even when the mask is negative. In the second sum the first addend is nonnegative. In either case an overflow can only wrap the result below the other operand. Metal Lang evaluates both expressions in source order and traps on that signed comparison. A mask on the final result cannot hide an overflow.

The [Wasm emitter](../../src/wasm_task.s) accepts a whole logical shift by a literal from 1 to 63, a direct unsigned 32-bit load or a byte count as evidence. A bitwise AND preserves a clear sign bit on either operand. A shift by zero can keep the sign bit. A subtraction can reintroduce it. The compiler tracks these facts only for complete expressions. It still checks shift counts, addresses, keys and slice bounds. A clear sign bit alone does not prove a value fits `store32`.

[Lean](../../proofs/WasmSigned.lean) verifies the sign and overflow rules on 64-bit words. The [compiler tests](../../tests/wasm.mjs) inspect the emitted instructions and check results and faults against integer arithmetic. They cover the most negative and positive words, negative masks, shifts by zero, invalid shifts, nested expressions, side effects and the distinction between a clear sign bit and a 32-bit bound.

## SDK size

The scalar and SIMD versions of `count` and `linecount-chunks` each lost 11 bytes. The other 19 Wasm modules are byte-identical. The [new sizes](README.md#sdk-module-sizes) cover the published Metal Lang SDK. The [earlier sizes](history/d6b8c9c/footprint.json) and [Node instruction counts](history/d6b8c9c/sdk-v8.json) preserve the earlier build. The four modules together use 44 fewer Wasm bytes, 29 fewer bytes compressed individually with gzip and 88 fewer instruction bytes in the Node diagnostic with inlining. These size measurements do not retime the SDK examples.

## Where the time goes

The [AssemblyScript loop](scan_rows.ts) computes sizes and offsets with 32-bit arithmetic. Its [counter](count.ts) compares 16 bytes at a time, extracts a mask and counts its set bits. The driver disassembly contains one such comparison in the inner loop. Node's optimized code has four copies of the comparison, mask extraction and population count. The [Metal Lang loop](scan_rows.kn) also executes four of these groups for 64 bytes, with more paths for shorter and partial fields. The 64-byte workload selects its width at runtime.

In the previous Metal Lang caller, each checked sum used two XORs, an AND and a sign test after the addition. In the new Node listing the two additions use `leaq` and `addq`, each followed by `cmpq` and a branch to the trap. The program shrank from 2,054 to 2,028 Wasm bytes and the optimized caller shrank from 1,292 to 1,236 instruction bytes. Both callers contain 11 vector byte comparisons across all paths. The AssemblyScript caller occupies 760 instruction bytes.

The [C and C++ loop](scan_rows.c) calls a [counter](count_matched.c) with vector subtraction in the Clang assembly and `vpsubb` in the optimized helper. Node's inlining trace left the 959-byte helper out of the caller. The [Rust loop](scan_rows.rs) uses checked slices. Its assembly widens bytes to 16 and 32 bits, with `vpmovzxbw`, `vpmovzxwd` and `vpaddd` in the optimized code. The diagnostic warms the 64-byte batch in separate Node processes. Metal Lang's 794-byte helper stays cold in that workload. The table counts static operations only in each optimized caller. We did not collect browser machine code.

## What was measured

The [compiler comparison](sum_runs.py) checks the old Metal Lang build and all five peers against the [previous manifest](history/spans/compiled/builds.json). The new [manifest](history/sums/compiled/builds.json) records compiler versions, input hashes, original programs, timed modules and Node code sizes. The harness keeps the compiled row loops, removes unused Metal Lang I/O, relocates the helper call, verifies the bodies and adds a common adapter. The compiled **Copy** uses identical Metal Lang bytes in another instance. C and C++ also produced identical drivers.

The [harness](scan_rows.js) times one batch of 1,048,576 fields including arithmetic and output stores. Each batch cycles across 16 starting offsets and 256 keys. For a range, every length appears equally often. The raw name `aligned` means width 64, with all 16 offsets. The driver fills the output with a sentinel before each batch, then checks every result against independent histograms and checks that the input is unchanged after timing. These are valid requests on a small resident input. Metal Lang keeps checked arithmetic and bounds, Rust uses slices and the remaining builds use raw memory. The timings do not cover application startup or sustained file streaming.

Each comparison uses two schedules in fresh processes. The second reverses engine, workload and instance creation order and applies the same seeded shuffle to the reversed list. Each round uses one salt across all programs. Each schedule has three warmups per workload and 13 timed rounds for compiled programs or seven for probes. The second comparison reuses the exact timed modules in fresh processes. The machine was an Intel Core i9-14900HX running Linux 7.3.6-17-omarchy, with Python 3.14.10, CPU 26, nice level 18 and idle I/O priority.

Times are pooled median milliseconds per batch. Lower is faster. The tables round only for display. **Both orders** checks the result against the best peer in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. **Copy gap** takes the larger of the two absolute median differences between identical builds. **Within gap** marks a margin at most that large. This diagnostic gives no confidence interval. Coarse timers can produce ties. Selecting the best peer and choosing changes on one machine can bias the results. The observer recorded CPU pressure, throttling and I/O pressure. The repeat also recorded memory pressure. All samples are included, with flags and observation gaps in the raw files. Acceptance was not run.

The original baseline executable predated the native change in 206ca56. Its code and data sections match a build of d6b8c9c with `src/task_repeat.s` from the parent of 206ca56. A clean build of d6b8c9c reproduced the baseline program and all timed probe hashes exactly. Rebuilding the Metal Lang compiler after integrating the native JSON updates also reproduced the full [build manifest](history/sums/compiled/builds.json). The native compiler itself was outside the timed region.

## Exploratory changes

The [probes](sum_probes.py) edit the compiled loop from d6b8c9c. **Prior** and **Copy** both use the earlier compiler here. **Right** changes the size check, **Left** changes the key check and **Both** changes both. **Literal** removes the range checks for the two known shift counts. **Together** combines that change with Both.

On Node with fields below 16 bytes, Both took 4.139 ms against 5.480 and 5.379 ms for the controls. Literal took 5.488 ms and Together took 4.233 ms. At 64 bytes on Chromium, Both trailed Prior by 0.1 ms. On Firefox, Right and Left each took 5 ms there, but Both took 6 ms. Metal Lang uses Both, which simplifies the two additions while retaining the shift checks. The compiled driver must match that probe byte for byte.

## Reproduce

Use the [web toolchain](README.md) at the versions in the manifest. From the repository root set `cpu` to an available logical CPU, leave another available for observation and use an on-disk `TMPDIR`. Use a separate output directory for each study. At the revision of this report run the following commands.

```sh
make -j1 slop
out="$PWD/build/web-bench/sums"
mkdir -p "$out/src-d6b8c9c" "$out/probes"
git archive d6b8c9c Makefile src native | tar -xf - -C "$out/src-d6b8c9c"
make -C "$out/src-d6b8c9c" -j1 slop
cp "$out/src-d6b8c9c/slop" "$out/d6b8c9c"
python3 bench/web/sum_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/sum_runs.py --cpu "$cpu"
python3 bench/web/sum_runs.py --cpu "$cpu" --repeat
python3 bench/web/sum_report.py --input "$out" --rebuilt
```

To check the archive without timing, stop after copying the old compiler. Then run these commands on matching hardware and tool versions.

```sh
python3 bench/web/sum_runs.py
python3 bench/web/sum_report.py --rebuilt
node bench/web/test_spans.mjs sums
python3 bench/web/test_sum_runs.py
KERN_WABT=1 node tests/wasm.mjs
make -j1 wasm-proofs
```

Look in `build/web-bench/sums/compiled` for the assembly, Wasm text, driver disassembly, Node listings and inlining traces. [The driver checks](test_spans.mjs) exercise every match pattern below 16 bytes with keys zero and 255, all starting offsets and selected lengths through the end of the buffer. [The report](sum_report.py) regenerates the tables from [the archive](history/sums). The [web check](report.py) compares them with this page.

<!-- sum results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

The first two columns count engines where both Slop medians beat or trailed d6b8c9c. The peer columns require the same result against the fastest peer in each of four schedules and a margin larger than the copy gap in both runs. Other results include ties, changes of order and small differences.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 16 | 3 | 0 | 0 | 4 | 0 |
| 64 | 1 | 0 | 0 | 2 | 2 |
| 0 to 127 | 1 | 0 | 2 | 0 | 2 |
| 0 to 15 | 2 | 0 | 2 | 0 | 2 |
| 128 to 255 | 3 | 0 | 2 | 0 | 2 |
| 32 | 4 | 0 | 0 | 3 | 1 |
| 96 | 2 | 1 | 0 | 1 | 3 |
| 384 to 511 | 3 | 0 | 1 | 1 | 2 |
| Total | 19 | 1 | 7 | 11 | 14 |

### First comparison

Slop recorded **15/3/14** against the lowest peer median and **22/8/2** against d6b8c9c, in faster/equal/slower order. The peer result held in both schedules in 26 of 32 cases. In 8 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 4.203 | 5.528 | 4.825 | 4.849 | 6.021 | 2.649 | 3.958 | 4.305 |
| 16 | Chromium | 4.750 | 4.850 | 5.550 | 5.300 | 6.000 | 3.000 | 4.950 | 4.700 |
| 16 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 | 2.500 | 5.000 | 5.000 |
| 16 | WebKit | 4.000 | 5.000 | 6.000 | 6.000 | 7.000 | 3.000 | 4.000 | 4.000 |
| 64 | Node | 4.230 | 4.544 | 6.356 | 6.318 | 14.879 | 3.969 | 5.148 | 4.331 |
| 64 | Chromium | 5.200 | 5.200 | 6.150 | 6.100 | 15.000 | 5.300 | 5.550 | 5.300 |
| 64 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 16.000 | 4.000 | 6.000 | 6.000 |
| 64 | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 16.000 | 5.500 | 5.000 | 5.000 |
| 0 to 127 | Node | 5.993 | 6.496 | 7.628 | 7.653 | 16.417 | 9.003 | 8.822 | 5.918 |
| 0 to 127 | Chromium | 6.250 | 6.550 | 8.450 | 8.150 | 16.450 | 9.600 | 9.100 | 5.950 |
| 0 to 127 | Firefox | 8.000 | 8.000 | 7.000 | 7.000 | 18.000 | 10.000 | 9.500 | 7.000 |
| 0 to 127 | WebKit | 7.000 | 7.000 | 8.000 | 8.000 | 20.000 | 12.500 | 10.000 | 7.000 |
| 0 to 15 | Node | 4.161 | 5.632 | 8.189 | 8.210 | 5.532 | 7.271 | 6.843 | 4.090 |
| 0 to 15 | Chromium | 4.550 | 4.750 | 8.550 | 8.350 | 5.550 | 7.350 | 6.750 | 4.400 |
| 0 to 15 | Firefox | 4.000 | 5.000 | 7.000 | 7.000 | 5.000 | 7.500 | 5.000 | 4.000 |
| 0 to 15 | WebKit | 5.000 | 5.000 | 9.000 | 9.000 | 5.000 | 8.000 | 6.000 | 5.000 |
| 128 to 255 | Node | 9.779 | 10.045 | 10.565 | 10.714 | 37.919 | 14.117 | 12.867 | 9.759 |
| 128 to 255 | Chromium | 11.400 | 11.300 | 12.050 | 12.200 | 39.900 | 15.800 | 14.800 | 11.200 |
| 128 to 255 | Firefox | 11.000 | 12.000 | 10.000 | 10.000 | 40.500 | 15.000 | 14.000 | 11.000 |
| 128 to 255 | WebKit | 11.000 | 12.000 | 11.000 | 11.000 | 49.000 | 17.000 | 14.000 | 11.000 |
| 32 | Node | 4.307 | 4.310 | 6.316 | 6.630 | 9.880 | 2.788 | 4.368 | 4.249 |
| 32 | Chromium | 4.500 | 4.800 | 6.800 | 6.800 | 10.250 | 3.300 | 4.800 | 4.500 |
| 32 | Firefox | 5.000 | 6.000 | 6.000 | 6.000 | 11.500 | 4.000 | 5.000 | 5.000 |
| 32 | WebKit | 4.000 | 5.000 | 5.000 | 5.000 | 10.000 | 3.500 | 4.000 | 4.000 |
| 96 | Node | 5.501 | 5.875 | 8.096 | 8.039 | 21.734 | 5.525 | 6.113 | 5.424 |
| 96 | Chromium | 6.100 | 6.600 | 8.900 | 9.000 | 22.050 | 6.150 | 6.950 | 6.100 |
| 96 | Firefox | 8.000 | 7.000 | 7.000 | 7.500 | 23.000 | 6.000 | 8.000 | 8.000 |
| 96 | WebKit | 6.000 | 6.000 | 7.000 | 7.000 | 23.000 | 7.000 | 7.000 | 6.000 |
| 384 to 511 | Node | 14.083 | 14.276 | 14.931 | 15.056 | 82.741 | 24.839 | 21.241 | 14.032 |
| 384 to 511 | Chromium | 15.150 | 15.250 | 15.750 | 15.550 | 78.100 | 25.900 | 23.250 | 14.700 |
| 384 to 511 | Firefox | 16.000 | 17.000 | 16.500 | 17.000 | 105.000 | 27.000 | 24.500 | 16.500 |
| 384 to 511 | WebKit | 20.000 | 20.500 | 17.000 | 17.000 | 110.000 | 27.000 | 25.500 | 20.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -24.0% | AssemblyScript | loss | yes | 0/0/26 | 0.102 | no |
| 16 | Chromium | -2.1% | AssemblyScript | loss | yes | 0/0/26 | 0.250 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 0/0/26 | 0.000 | no |
| 16 | WebKit | -20.0% | AssemblyScript | loss | yes | 0/2/24 | 0.000 | no |
| 64 | Node | -6.9% | AssemblyScript | loss | yes | 4/0/22 | 0.100 | no |
| 64 | Chromium | tie | AssemblyScript | lead | yes | 18/4/4 | 0.100 | no |
| 64 | Firefox | tie | AssemblyScript | loss | yes | 0/1/25 | 0.000 | no |
| 64 | WebKit | tie | C, C++, Zig | tie | no | 11/10/5 | 0.000 | yes |
| 0 to 127 | Node | -7.7% | C | lead | yes | 26/0/0 | 0.075 | no |
| 0 to 127 | Chromium | -4.6% | C++ | lead | yes | 26/0/0 | 0.300 | no |
| 0 to 127 | Firefox | tie | C, C++ | loss | yes | 1/8/17 | 1.000 | yes |
| 0 to 127 | WebKit | tie | C, C++ | lead | no | 20/4/2 | 0.000 | no |
| 0 to 15 | Node | -26.1% | Rust | lead | yes | 26/0/0 | 0.071 | no |
| 0 to 15 | Chromium | -4.2% | Rust | lead | yes | 26/0/0 | 0.200 | no |
| 0 to 15 | Firefox | -20.0% | Rust, Zig | lead | yes | 15/6/5 | 0.000 | no |
| 0 to 15 | WebKit | tie | Rust | tie | yes | 9/14/3 | 0.000 | yes |
| 128 to 255 | Node | -2.7% | C | lead | yes | 23/0/3 | 0.149 | no |
| 128 to 255 | Chromium | +0.9% | C | lead | yes | 22/1/3 | 0.200 | no |
| 128 to 255 | Firefox | -8.3% | C, C++ | loss | yes | 1/8/17 | 0.000 | no |
| 128 to 255 | WebKit | -8.3% | C, C++ | tie | yes | 7/16/3 | 0.000 | yes |
| 32 | Node | -0.1% | AssemblyScript | loss | yes | 0/0/26 | 0.314 | no |
| 32 | Chromium | -6.2% | AssemblyScript | loss | yes | 0/0/26 | 0.000 | no |
| 32 | Firefox | -16.7% | AssemblyScript | loss | yes | 1/4/21 | 0.000 | no |
| 32 | WebKit | -20.0% | AssemblyScript | loss | no | 0/10/16 | 0.000 | no |
| 96 | Node | -6.4% | AssemblyScript | lead | yes | 13/0/13 | 0.077 | yes |
| 96 | Chromium | -7.6% | AssemblyScript | lead | no | 10/5/11 | 0.100 | yes |
| 96 | Firefox | +14.3% | AssemblyScript | loss | yes | 0/1/25 | 0.500 | no |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | no | 15/9/2 | 0.000 | no |
| 384 to 511 | Node | -1.4% | C | lead | yes | 21/0/5 | 0.125 | no |
| 384 to 511 | Chromium | -0.7% | C++ | lead | yes | 17/1/8 | 0.450 | yes |
| 384 to 511 | Firefox | -5.9% | C | lead | no | 10/5/11 | 0.500 | yes |
| 384 to 511 | WebKit | -2.4% | C, C++ | loss | yes | 3/1/22 | 0.000 | no |

### Same binaries in a second run

Slop recorded **11/8/13** against the lowest peer median and **21/8/3** against d6b8c9c, in faster/equal/slower order. The peer result held in both schedules in 25 of 32 cases. In 9 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 4.538 | 5.838 | 5.141 | 5.105 | 6.126 | 2.616 | 3.991 | 4.436 |
| 16 | Chromium | 4.850 | 5.000 | 5.400 | 5.450 | 6.150 | 3.100 | 5.050 | 5.000 |
| 16 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 | 2.000 | 5.000 | 5.000 |
| 16 | WebKit | 4.000 | 5.000 | 6.000 | 6.000 | 7.000 | 3.000 | 4.000 | 4.500 |
| 64 | Node | 4.754 | 4.985 | 7.054 | 7.085 | 16.446 | 4.432 | 5.668 | 4.792 |
| 64 | Chromium | 5.600 | 5.550 | 6.600 | 6.450 | 15.650 | 5.600 | 5.850 | 5.500 |
| 64 | Firefox | 6.000 | 5.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.500 | 6.000 |
| 64 | WebKit | 5.000 | 5.000 | 5.000 | 5.000 | 16.500 | 6.000 | 5.000 | 5.000 |
| 0 to 127 | Node | 6.628 | 7.254 | 8.654 | 8.390 | 18.277 | 9.875 | 9.894 | 6.527 |
| 0 to 127 | Chromium | 6.800 | 6.800 | 8.550 | 8.450 | 17.750 | 9.850 | 9.700 | 6.450 |
| 0 to 127 | Firefox | 7.000 | 8.000 | 7.000 | 7.000 | 19.000 | 10.000 | 10.000 | 7.000 |
| 0 to 127 | WebKit | 7.000 | 7.000 | 7.000 | 7.000 | 18.500 | 11.000 | 9.500 | 7.000 |
| 0 to 15 | Node | 4.566 | 6.024 | 9.106 | 9.057 | 5.826 | 7.852 | 7.232 | 4.574 |
| 0 to 15 | Chromium | 4.550 | 4.750 | 8.650 | 8.650 | 5.800 | 7.500 | 6.600 | 4.600 |
| 0 to 15 | Firefox | 5.000 | 5.000 | 8.000 | 8.000 | 5.000 | 8.000 | 5.000 | 4.500 |
| 0 to 15 | WebKit | 5.000 | 5.000 | 9.000 | 9.000 | 6.000 | 8.000 | 6.000 | 5.000 |
| 128 to 255 | Node | 10.186 | 10.825 | 11.354 | 11.203 | 41.085 | 15.015 | 13.793 | 10.517 |
| 128 to 255 | Chromium | 11.900 | 12.100 | 12.550 | 12.900 | 40.650 | 16.700 | 15.550 | 11.700 |
| 128 to 255 | Firefox | 11.000 | 12.000 | 11.000 | 11.000 | 43.000 | 15.000 | 14.000 | 12.000 |
| 128 to 255 | WebKit | 11.000 | 12.000 | 11.000 | 11.000 | 48.000 | 17.000 | 14.000 | 11.000 |
| 32 | Node | 4.529 | 4.628 | 6.231 | 6.698 | 10.609 | 3.021 | 4.653 | 4.417 |
| 32 | Chromium | 4.200 | 4.500 | 6.400 | 6.500 | 9.550 | 3.100 | 4.500 | 4.300 |
| 32 | Firefox | 5.000 | 6.000 | 5.500 | 5.000 | 11.000 | 3.500 | 5.000 | 5.000 |
| 32 | WebKit | 4.000 | 5.000 | 6.000 | 6.000 | 10.000 | 3.000 | 4.500 | 4.000 |
| 96 | Node | 5.845 | 6.143 | 8.229 | 8.628 | 22.654 | 5.587 | 6.280 | 5.884 |
| 96 | Chromium | 6.000 | 6.600 | 8.900 | 8.850 | 22.100 | 6.200 | 7.050 | 6.100 |
| 96 | Firefox | 8.000 | 7.000 | 7.000 | 7.000 | 22.000 | 6.000 | 7.000 | 8.000 |
| 96 | WebKit | 6.000 | 6.000 | 7.000 | 7.000 | 24.000 | 7.000 | 7.000 | 6.000 |
| 384 to 511 | Node | 14.721 | 15.562 | 15.540 | 16.153 | 87.818 | 25.615 | 22.528 | 14.879 |
| 384 to 511 | Chromium | 14.300 | 14.850 | 15.050 | 15.450 | 75.800 | 24.700 | 22.700 | 14.700 |
| 384 to 511 | Firefox | 15.500 | 15.500 | 15.500 | 16.000 | 98.000 | 25.500 | 23.500 | 16.000 |
| 384 to 511 | WebKit | 19.000 | 20.000 | 16.000 | 16.000 | 110.000 | 27.000 | 25.000 | 20.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -22.3% | AssemblyScript | loss | yes | 0/0/26 | 0.102 | no |
| 16 | Chromium | -3.0% | AssemblyScript | loss | yes | 0/0/26 | 0.150 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 0/0/26 | 0.000 | no |
| 16 | WebKit | -20.0% | AssemblyScript | loss | yes | 1/3/22 | 0.500 | no |
| 64 | Node | -4.6% | AssemblyScript | loss | yes | 2/0/24 | 0.037 | no |
| 64 | Chromium | +0.9% | AssemblyScript | tie | no | 16/5/5 | 0.150 | yes |
| 64 | Firefox | +20.0% | AssemblyScript | loss | yes | 1/0/25 | 0.000 | no |
| 64 | WebKit | tie | C, C++, Zig | tie | yes | 5/18/3 | 0.000 | yes |
| 0 to 127 | Node | -8.6% | C++ | lead | yes | 26/0/0 | 0.265 | no |
| 0 to 127 | Chromium | tie | C++ | lead | yes | 26/0/0 | 0.350 | no |
| 0 to 127 | Firefox | -12.5% | C, C++ | tie | no | 3/10/13 | 0.000 | yes |
| 0 to 127 | WebKit | tie | C, C++ | tie | no | 14/11/1 | 0.000 | yes |
| 0 to 15 | Node | -24.2% | Rust | lead | yes | 26/0/0 | 0.049 | no |
| 0 to 15 | Chromium | -4.2% | Rust | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 15 | Firefox | tie | Rust, Zig | tie | yes | 7/13/6 | 0.500 | yes |
| 0 to 15 | WebKit | tie | Rust, Zig | lead | no | 15/9/2 | 0.000 | no |
| 128 to 255 | Node | -5.9% | C++ | lead | yes | 24/0/2 | 0.330 | no |
| 128 to 255 | Chromium | -1.7% | C | lead | yes | 24/0/2 | 0.350 | no |
| 128 to 255 | Firefox | -8.3% | C, C++ | tie | no | 2/15/9 | 1.000 | yes |
| 128 to 255 | WebKit | -8.3% | C, C++ | tie | yes | 6/16/4 | 0.000 | yes |
| 32 | Node | -2.2% | AssemblyScript | loss | yes | 0/0/26 | 0.467 | no |
| 32 | Chromium | -6.7% | AssemblyScript | loss | yes | 1/0/25 | 0.100 | no |
| 32 | Firefox | -16.7% | AssemblyScript | loss | yes | 0/3/23 | 0.500 | no |
| 32 | WebKit | -20.0% | AssemblyScript | loss | yes | 0/5/21 | 0.000 | no |
| 96 | Node | -4.8% | AssemblyScript | loss | yes | 9/0/17 | 0.400 | yes |
| 96 | Chromium | -9.1% | AssemblyScript | lead | yes | 20/1/5 | 0.100 | no |
| 96 | Firefox | +14.3% | AssemblyScript | loss | yes | 0/0/26 | 0.000 | no |
| 96 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | no | 16/9/1 | 0.000 | no |
| 384 to 511 | Node | -5.4% | C | lead | yes | 20/0/6 | 0.613 | no |
| 384 to 511 | Chromium | -3.7% | C | lead | no | 20/1/5 | 0.400 | no |
| 384 to 511 | Firefox | tie | C | tie | yes | 6/10/10 | 0.500 | yes |
| 384 to 511 | WebKit | -5.0% | C, C++ | loss | yes | 1/1/24 | 1.000 | no |

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 2028 | 1620 | 1236 | 11 | 11 | 11 |
| Prior | 2054 | 1646 | 1292 | 11 | 11 | 11 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 2028 | 1620 | 1236 | 11 | 11 | 11 |

## Arithmetic probes

| Bytes | Engine | Prior | Right | Left | Both | Literal | Together | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 5.710 | 5.001 | 4.699 | 4.395 | 5.547 | 4.508 | 5.696 |
| 16 | Chromium | 4.400 | 4.250 | 4.200 | 4.400 | 4.450 | 4.250 | 4.450 |
| 16 | Firefox | 5.500 | 5.000 | 5.000 | 5.500 | 5.000 | 6.000 | 6.000 |
| 16 | WebKit | 4.000 | 4.500 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 64 | Node | 4.411 | 4.550 | 4.281 | 4.303 | 4.407 | 4.302 | 4.517 |
| 64 | Chromium | 4.700 | 4.900 | 4.700 | 4.800 | 4.700 | 4.700 | 4.750 |
| 64 | Firefox | 6.000 | 5.000 | 5.000 | 6.000 | 6.000 | 6.500 | 5.500 |
| 64 | WebKit | 5.000 | 5.000 | 5.000 | 4.500 | 5.000 | 4.000 | 4.000 |
| 0 to 127 | Node | 6.482 | 6.385 | 5.982 | 6.036 | 6.570 | 5.990 | 6.462 |
| 0 to 127 | Chromium | 6.050 | 5.850 | 5.750 | 5.750 | 6.000 | 5.800 | 6.100 |
| 0 to 127 | Firefox | 7.000 | 7.000 | 7.000 | 7.000 | 7.000 | 7.000 | 7.000 |
| 0 to 127 | WebKit | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| 0 to 15 | Node | 5.480 | 4.885 | 4.479 | 4.139 | 5.488 | 4.233 | 5.379 |
| 0 to 15 | Chromium | 4.300 | 4.200 | 4.000 | 4.100 | 4.300 | 4.100 | 4.300 |
| 0 to 15 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 |
| 0 to 15 | WebKit | 5.500 | 5.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 |
| 128 to 255 | Node | 9.982 | 10.321 | 9.957 | 9.573 | 10.003 | 9.702 | 10.057 |
| 128 to 255 | Chromium | 10.150 | 10.000 | 10.500 | 9.550 | 10.500 | 10.200 | 10.100 |
| 128 to 255 | Firefox | 11.000 | 12.000 | 11.000 | 11.000 | 12.000 | 11.000 | 12.000 |
| 128 to 255 | WebKit | 12.500 | 12.500 | 13.000 | 12.000 | 11.500 | 12.000 | 12.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/sums/probes/runs.json) | 26 | 2,936,012,800 | 71 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/sums/compiled/runs.json) | 26 | 8,589,934,592 | 214 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/sums/repeat/runs.json) | 26 | 8,589,934,592 | 217 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |

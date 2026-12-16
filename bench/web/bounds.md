# One check for a scaled word offset

For 64-byte fields in Chromium, Metal Lang counted 1,048,576 fields and stored the results in **3.3 and 3.2 ms**. The previous build, e8b6d51, took 4.7 and 4.65 ms. Metal Lang beat the fastest peer, AssemblyScript, in all 52 paired rounds on Chromium.

The same change cost **12.1% and 12.2%** at 64 bytes on Node. Metal Lang took 4.643 and 4.721 ms against 4.143 and 4.207 ms for e8b6d51. AssemblyScript finished in 3.899 and 3.920 ms. At 16 and 32 bytes, Metal Lang improved in both runs on Node and Chromium, but still trailed AssemblyScript on both engines.

Across 32 combinations of engine and field size, Metal Lang beat its previous median twice in 25 cases and trailed it twice in one. Against the fastest of five peer builds, the first run gave 16 leads, seven ties and nine losses. The repeat gave 16 leads, six ties and ten losses. **Fourteen leads and nine losses** held across all four schedules with margins larger than the differences between duplicate builds in both runs. The other nine results include ties and uncertain differences.

## What the index proves

The [row loop](scan_rows.kn) checks a variable field and writes one count per row.

```
let start=bit(i,15);
let size=width+bit(ushr(i,4),mask);
let key=bit(ushr(i,11)+salt,255);
store32(out,i*4,countbyte(data,start,size,key));
i=i+1;
```

There are 4,194,301 possible starting bytes for a four-byte word in the 4,194,304-byte output. Only 1,048,576 of them are multiples of four. One unsigned comparison of the full 64-bit index against 1,048,576 rules out negative indices, overflowing products and partial stores. The [emitter](../../src/wasm_task.s) uses this rule for a local index times a positive signed literal from 2 through 2,147,483,647. It rounds the number of valid starts up when dividing by the stride. A buffer smaller than the word has zero valid starts. The storage limit is 512 MiB, so a passing offset fits in 32 bits. The same argument covers 64-bit words and unaligned accesses.

For a store, moving the check before the value could skip a write or a call. Metal Lang combines the checks only for a single local, a literal or a complete inline count with three local operands. None can change the index or write to memory. Invalid inputs still trap. For other values, multiplication overflow traps before evaluating the value and a bad destination traps after evaluating it. The check that a value fits the destination width is separate. A successful store also proves that an immediately following increment of that same local cannot overflow. A reassignment, a control flow join or a different local invalidates that shortcut.

The [counter](../../src/wasm_stream.s) knows that the start is at most 15 and the key at most 255. The short branch accepts lengths through the smaller of 127 and the declared capacity. In the example even the largest short field fits at start 15, so the branch can skip the two comparisons. Only directly initialized immutable locals with a literal mask supply these upper bounds. Longer fields still call the checked helper. Both [signed sums](sums.md) still trap on overflow.

[Lean](../../proofs/WasmCount.lean) verifies the arithmetic, including narrowing and the next increment. The [offset tests](../../tests/wasm.mjs) also check the emitted Wasm. An early version reused the end position of a shortened load when a later expression reached the old position. The two-load regression returned 0 instead of 128. The emitter now consumes the recorded offset before shortening it. The tests also fill the 4,096-entry table and force a checked fallback. [Separate tests](../../tests/wasm_fixed.mjs) check masked and mutable locals, reused slots across procedures, boundary lengths and observable writes before traps.

## Where the instructions changed

Node's optimized caller now compares the index with `0x100000`, then uses a 32-bit shift beside the store at offset `0x50000`. The old code checked the signed product, shifted a 64-bit register and separately checked the destination. The program shrank from 2,028 to 1,959 Wasm bytes, the timed driver from 1,620 to 1,551 bytes and the optimized caller from 1,236 to 1,128 instruction bytes. Both callers contain 11 vector byte comparisons across all paths.

[AssemblyScript](scan_rows.ts) uses 32-bit arithmetic and [a 16-byte loop](count.ts). Its Wasm loop has one vector comparison. Node emits four comparison, mask and population count groups in the 760-byte caller. The [C and C++ loop](scan_rows.c) calls a [counter](count_matched.c) with vector subtraction in the Clang assembly and `vpsubb` in the optimized helper. The inlining trace keeps that helper out of the caller. [Rust](scan_rows.rs) uses checked slices. Its assembly widens byte lanes, and the optimized code uses `vpmovzxbw`, `vpmovzxwd` and `vpaddd`. The machine code table counts static instructions in callers warmed separately at 64 bytes. It cannot establish the cause of the Node slowdown. Browser machine code was outside this study.

## Choosing when to compute the address

The [first probes](bound_probes.py) edit the e8b6d51 loop. Prior and Copy both use that build. Masks removes the two comparisons proved by literal masks. Shift checks the product by shifting left and back with sign extension. Round combines Shift and Masks. Scale replaces the product and destination checks with one index check and computes the address before the count. Direct combines Scale and Masks. Step also removes the increment check. At 64 bytes Step improved on Direct in Chromium, from 4.9 to 3.4 ms, but regressed in Node, from 3.683 to 4.654 ms.

The [second probes](bound_address.py) keep four controls and move the address calculation after the count. Late and Next read the index again. Carry and Post keep it on the operand stack. Next and Post share Step's shorter increment. On Node at 64 bytes, Carry took 3.389 ms and Next took 4.658 ms. Carry also lost ground against Next at 16 bytes on Chromium, taking 4.4 ms against 2.85 ms. We chose Next for its short fields in Chromium, gains across variable widths and ability to avoid keeping the address live across the count. The compiler must reproduce its driver byte for byte. No variant won everywhere.

## Measurement

The [compiler comparison](bound_runs.py) checks the previous Metal Lang build and all five peer programs against the [signed sum manifest](history/sums/compiled/builds.json). The [new manifest](history/bounds/compiled/builds.json) includes versions, input hashes, original programs, timed modules and Node instruction counts. The adapter preserves each compiled row loop, removes unused Metal Lang I/O, relocates the helper call and checks the bodies. Here Copy runs the new Metal Lang bytes in a second instance. C and C++ also produced identical drivers. Rebuilding after the two-load fix reproduced the complete manifest.

The [timer](scan_rows.js) covers arithmetic, counting and output stores for 1,048,576 fields. Each batch uses all 16 starting offsets and 256 keys. Lengths within a range occur equally often. The raw name `aligned` denotes a 64-byte length with all 16 offsets. Outside the timed region the harness fills output with a sentinel, compares every count with independent histograms and checks the input for changes. These are valid requests on a small resident input. Metal Lang checks arithmetic and bounds. Rust uses slices. The other peers use raw memory. This comparison does not measure startup or sustained streaming.

Each run uses two schedules in fresh processes. The second reverses engine, workload and instance creation order and applies the same seeded shuffle to the reversed list. All programs share a salt within a round. Each workload has three warmups per schedule and 13 timed rounds for compiled builds or seven for probes. The repeat uses the identical timed binaries. The host was an Intel Core i9-14900HX running Linux 7.3.6-17-omarchy and Python 3.14.10. Measurements used CPU 26, nice level 18 and idle I/O priority.

Tables show pooled median milliseconds per batch, rounded for display. Lower is faster. **Both orders** compares Metal Lang with the fastest peer in each schedule. **Paired** counts faster, equal and slower rounds against the first peer with the lowest pooled median. **Copy gap** is the larger of the two absolute differences between duplicate medians. **Within gap** flags margins no larger than this. The gap gives no confidence interval. Coarse timers can yield ties. Choosing probes and the fastest peer on one host can bias results. CPU pressure, throttling and I/O pressure occurred in all four studies. The repeat also recorded memory pressure. All samples are included. The raw files preserve flags and gaps. Acceptance was not run.

## Reproduce

Use the [toolchain](README.md) at the recorded versions. From the repository root, set `cpu` to an available logical CPU, leave another available for observation and use an on-disk `TMPDIR`. At the revision of this report run the following commands.

```sh
make -j1 slop
out="$PWD/build/web-bench/bounds"
mkdir -p "$out/src-e8b6d51" "$out/probes"
git archive e8b6d51 Makefile src native | tar -xf - -C "$out/src-e8b6d51"
make -C "$out/src-e8b6d51" -j1 slop
cp "$out/src-e8b6d51/slop" "$out/e8b6d51"
python3 bench/web/bound_probes.py --cpu "$cpu"
cp "$out/runs.json" "$out/probes/"
python3 bench/web/bound_address.py --cpu "$cpu"
python3 bench/web/bound_runs.py --cpu "$cpu"
python3 bench/web/bound_runs.py --cpu "$cpu" --repeat
python3 bench/web/bound_report.py --input "$out" --rebuilt
```

To check [the archive](history/bounds) without timing, stop after copying the old compiler. On matching hardware with the same tools run the following checks.

```sh
python3 bench/web/bound_runs.py
python3 bench/web/bound_report.py --rebuilt
node bench/web/test_spans.mjs bounds
python3 bench/web/test_bound_runs.py
make -j1 kern
KERN_WABT=1 node tests/wasm.mjs
KERN_WABT=1 node tests/wasm_fixed.mjs
make -j1 wasm-proofs
```

The compiled assembly, Wasm text, driver disassembly, optimized Node listings and inlining traces are under `build/web-bench/bounds/compiled`. The [driver tests](test_spans.mjs) cover every match pattern below 16 bytes for keys zero and 255, all starting offsets and boundary lengths through the end of the input. The [report](bound_report.py) regenerates the tables. The [web check](report.py) compares them with this page.

<!-- bound results -->

## Compiled results

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2.

### Agreement across runs

The first two columns count engines where both Slop medians beat or trailed e8b6d51. The peer columns require the same result against the fastest peer in each of four schedules and a margin larger than the copy gap in both runs. Other results include ties, changes of order and small differences.

| Bytes | Faster twice | Slower twice | Slop led peers | Slop trailed peers | Other peer results |
| --- | --- | --- | --- | --- | --- |
| 16 | 3 | 0 | 0 | 3 | 1 |
| 32 | 4 | 0 | 0 | 2 | 2 |
| 64 | 2 | 1 | 2 | 2 | 0 |
| 0 to 127 | 4 | 0 | 3 | 0 | 1 |
| 0 to 15 | 4 | 0 | 3 | 0 | 1 |
| 128 to 255 | 3 | 0 | 2 | 0 | 2 |
| 96 | 3 | 0 | 2 | 1 | 1 |
| 384 to 511 | 2 | 0 | 2 | 1 | 1 |
| Total | 25 | 1 | 14 | 9 | 9 |

### First comparison

Slop recorded **16/7/9** against the lowest peer median and **27/4/1** against e8b6d51, in faster/equal/slower order. The peer result held in both schedules in 29 of 32 cases. In 7 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 3.140 | 4.064 | 4.653 | 4.648 | 5.835 | 2.590 | 3.887 | 3.154 |
| 16 | Chromium | 2.900 | 4.250 | 4.900 | 4.950 | 5.400 | 2.700 | 4.400 | 2.900 |
| 16 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 2.000 | 4.500 | 4.000 |
| 16 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 2.500 |
| 32 | Node | 3.877 | 4.134 | 5.752 | 5.859 | 9.537 | 2.718 | 4.174 | 3.880 |
| 32 | Chromium | 3.000 | 4.000 | 6.000 | 6.000 | 9.000 | 2.900 | 4.200 | 3.000 |
| 32 | Firefox | 3.000 | 4.500 | 4.000 | 5.000 | 10.000 | 3.000 | 4.000 | 3.500 |
| 32 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 4.643 | 4.143 | 6.202 | 6.199 | 14.242 | 3.899 | 4.938 | 4.642 |
| 64 | Chromium | 3.300 | 4.700 | 5.500 | 5.400 | 13.350 | 4.800 | 5.000 | 3.300 |
| 64 | Firefox | 5.000 | 6.000 | 5.000 | 5.000 | 15.000 | 4.000 | 5.000 | 5.000 |
| 64 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 0 to 127 | Node | 5.549 | 5.860 | 7.509 | 7.517 | 15.992 | 8.667 | 8.733 | 5.561 |
| 0 to 127 | Chromium | 4.800 | 5.700 | 7.350 | 7.400 | 15.100 | 8.700 | 8.600 | 4.850 |
| 0 to 127 | Firefox | 6.000 | 7.000 | 6.000 | 6.000 | 16.000 | 9.000 | 9.000 | 6.000 |
| 0 to 127 | WebKit | 5.000 | 6.000 | 7.000 | 6.500 | 16.000 | 11.000 | 8.000 | 5.000 |
| 0 to 15 | Node | 3.850 | 4.024 | 7.912 | 7.894 | 5.136 | 6.839 | 6.411 | 3.803 |
| 0 to 15 | Chromium | 3.000 | 4.100 | 7.800 | 7.800 | 5.100 | 6.650 | 6.000 | 3.000 |
| 0 to 15 | Firefox | 3.000 | 4.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 3.000 |
| 0 to 15 | WebKit | 4.000 | 5.000 | 8.000 | 8.000 | 5.000 | 8.000 | 5.000 | 4.000 |
| 128 to 255 | Node | 9.407 | 9.514 | 10.534 | 10.543 | 37.273 | 13.705 | 12.804 | 9.399 |
| 128 to 255 | Chromium | 9.500 | 9.600 | 10.450 | 10.400 | 34.650 | 13.700 | 12.800 | 9.300 |
| 128 to 255 | Firefox | 10.000 | 11.000 | 10.000 | 10.000 | 39.500 | 14.000 | 13.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 43.000 | 15.000 | 13.000 | 10.000 |
| 96 | Node | 4.965 | 5.168 | 7.589 | 7.613 | 19.952 | 5.152 | 5.720 | 4.947 |
| 96 | Chromium | 4.400 | 5.300 | 7.600 | 7.600 | 18.700 | 5.550 | 6.000 | 4.500 |
| 96 | Firefox | 7.000 | 7.000 | 7.000 | 7.000 | 21.000 | 5.000 | 7.000 | 7.000 |
| 96 | WebKit | 5.000 | 6.000 | 6.000 | 6.000 | 21.000 | 6.000 | 6.000 | 5.000 |
| 384 to 511 | Node | 12.764 | 13.144 | 14.056 | 14.076 | 77.788 | 23.147 | 19.888 | 12.761 |
| 384 to 511 | Chromium | 13.000 | 13.400 | 14.200 | 14.100 | 70.800 | 23.500 | 21.050 | 13.050 |
| 384 to 511 | Firefox | 14.000 | 15.000 | 14.000 | 14.000 | 91.500 | 24.000 | 22.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 17.000 | 15.000 | 15.000 | 96.000 | 24.000 | 22.000 | 17.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -22.7% | AssemblyScript | loss | yes | 0/0/26 | 0.014 | no |
| 16 | Chromium | -31.8% | AssemblyScript | loss | yes | 1/2/23 | 0.050 | no |
| 16 | Firefox | tie | AssemblyScript | loss | yes | 0/0/26 | 1.000 | no |
| 16 | WebKit | -25.0% | AssemblyScript, Zig | tie | yes | 6/18/2 | 0.500 | yes |
| 32 | Node | -6.2% | AssemblyScript | loss | yes | 0/0/26 | 0.107 | no |
| 32 | Chromium | -25.0% | AssemblyScript | loss | yes | 3/3/20 | 0.000 | no |
| 32 | Firefox | -33.3% | AssemblyScript | tie | no | 10/9/7 | 1.000 | yes |
| 32 | WebKit | -25.0% | AssemblyScript | tie | yes | 7/19/0 | 0.000 | yes |
| 64 | Node | +12.1% | AssemblyScript | loss | yes | 7/0/19 | 0.004 | no |
| 64 | Chromium | -29.8% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 64 | Firefox | -16.7% | AssemblyScript | loss | yes | 0/2/24 | 0.000 | no |
| 64 | WebKit | -25.0% | C, C++, AssemblyScript, Zig | lead | yes | 20/6/0 | 1.000 | no |
| 0 to 127 | Node | -5.3% | C | lead | yes | 26/0/0 | 0.012 | no |
| 0 to 127 | Chromium | -15.8% | C | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 127 | Firefox | -14.3% | C, C++ | tie | no | 11/9/6 | 0.000 | yes |
| 0 to 127 | WebKit | -16.7% | C++ | lead | yes | 26/0/0 | 0.500 | no |
| 0 to 15 | Node | -4.3% | Rust | lead | yes | 26/0/0 | 0.047 | no |
| 0 to 15 | Chromium | -26.8% | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Firefox | -25.0% | Rust, Zig | lead | no | 20/4/2 | 0.000 | no |
| 0 to 15 | WebKit | -20.0% | Rust, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 128 to 255 | Node | -1.1% | C | lead | yes | 26/0/0 | 0.009 | no |
| 128 to 255 | Chromium | -1.0% | C++ | lead | yes | 23/0/3 | 0.200 | no |
| 128 to 255 | Firefox | -9.1% | C, C++ | tie | yes | 6/11/9 | 0.000 | yes |
| 128 to 255 | WebKit | tie | C, C++ | tie | yes | 6/19/1 | 0.000 | yes |
| 96 | Node | -3.9% | AssemblyScript | lead | yes | 23/0/3 | 0.025 | no |
| 96 | Chromium | -17.0% | AssemblyScript | lead | yes | 26/0/0 | 0.100 | no |
| 96 | Firefox | tie | AssemblyScript | loss | yes | 0/3/23 | 0.000 | no |
| 96 | WebKit | -16.7% | C, C++, AssemblyScript, Zig | lead | yes | 25/1/0 | 0.000 | no |
| 384 to 511 | Node | -2.9% | C | lead | yes | 24/0/2 | 0.020 | no |
| 384 to 511 | Chromium | -3.0% | C++ | lead | yes | 25/0/1 | 0.100 | no |
| 384 to 511 | Firefox | -6.7% | C, C++ | tie | yes | 12/10/4 | 0.000 | yes |
| 384 to 511 | WebKit | tie | C, C++ | loss | yes | 0/0/26 | 0.000 | no |

### Same binaries in a second run

Slop recorded **16/6/10** against the lowest peer median and **27/4/1** against e8b6d51, in faster/equal/slower order. The peer result held in both schedules in 29 of 32 cases. In 8 cases the difference was within the copy gap.

| Bytes | Engine | Slop | Prior | C | C++ | Rust | AssemblyScript | Zig | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 3.180 | 4.106 | 4.711 | 4.665 | 5.904 | 2.610 | 3.960 | 3.249 |
| 16 | Chromium | 2.900 | 4.200 | 4.950 | 5.000 | 5.400 | 2.700 | 4.400 | 2.900 |
| 16 | Firefox | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 2.000 | 4.000 | 4.000 |
| 16 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 6.000 | 3.000 | 3.000 | 3.000 |
| 32 | Node | 3.906 | 4.152 | 6.072 | 6.096 | 9.733 | 2.719 | 4.199 | 3.885 |
| 32 | Chromium | 3.000 | 4.000 | 6.000 | 6.000 | 9.000 | 2.900 | 4.200 | 3.000 |
| 32 | Firefox | 3.500 | 5.000 | 4.500 | 5.000 | 10.000 | 3.000 | 4.000 | 3.000 |
| 32 | WebKit | 3.000 | 4.000 | 5.000 | 5.000 | 9.000 | 3.000 | 4.000 | 3.000 |
| 64 | Node | 4.721 | 4.207 | 6.305 | 6.281 | 14.905 | 3.920 | 5.019 | 4.676 |
| 64 | Chromium | 3.200 | 4.650 | 5.350 | 5.400 | 13.200 | 4.800 | 5.000 | 3.250 |
| 64 | Firefox | 5.000 | 6.000 | 5.000 | 5.000 | 15.000 | 4.000 | 6.000 | 5.000 |
| 64 | WebKit | 4.000 | 4.000 | 5.000 | 5.000 | 15.000 | 5.000 | 5.000 | 4.000 |
| 0 to 127 | Node | 5.559 | 5.854 | 7.509 | 7.524 | 15.951 | 8.702 | 8.704 | 5.554 |
| 0 to 127 | Chromium | 4.800 | 5.700 | 7.400 | 7.350 | 15.100 | 8.700 | 8.600 | 4.800 |
| 0 to 127 | Firefox | 6.000 | 7.000 | 6.000 | 6.000 | 17.000 | 10.000 | 9.000 | 6.000 |
| 0 to 127 | WebKit | 5.000 | 6.000 | 7.000 | 7.000 | 17.000 | 10.000 | 8.000 | 5.000 |
| 0 to 15 | Node | 3.435 | 4.005 | 7.875 | 7.879 | 5.144 | 6.906 | 6.378 | 3.454 |
| 0 to 15 | Chromium | 3.000 | 4.100 | 7.700 | 7.700 | 5.100 | 6.600 | 5.900 | 3.000 |
| 0 to 15 | Firefox | 3.500 | 4.000 | 7.000 | 7.000 | 5.000 | 7.000 | 5.000 | 3.000 |
| 0 to 15 | WebKit | 4.000 | 5.000 | 8.000 | 8.000 | 5.000 | 8.000 | 5.000 | 4.000 |
| 128 to 255 | Node | 9.420 | 9.542 | 10.585 | 10.560 | 37.212 | 13.764 | 12.793 | 9.390 |
| 128 to 255 | Chromium | 9.200 | 9.650 | 10.400 | 10.400 | 34.100 | 13.600 | 12.750 | 9.400 |
| 128 to 255 | Firefox | 10.000 | 11.000 | 10.000 | 10.000 | 39.000 | 14.000 | 13.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 44.000 | 15.000 | 13.000 | 10.000 |
| 96 | Node | 4.911 | 5.175 | 7.582 | 7.559 | 19.989 | 5.185 | 5.713 | 4.907 |
| 96 | Chromium | 4.400 | 5.200 | 7.500 | 7.500 | 18.650 | 5.350 | 6.000 | 4.400 |
| 96 | Firefox | 7.000 | 7.000 | 6.000 | 7.000 | 20.000 | 5.000 | 7.000 | 7.000 |
| 96 | WebKit | 5.000 | 6.000 | 6.000 | 7.000 | 22.000 | 6.000 | 6.000 | 5.000 |
| 384 to 511 | Node | 12.756 | 13.140 | 14.064 | 14.057 | 77.717 | 23.173 | 19.904 | 12.739 |
| 384 to 511 | Chromium | 13.000 | 13.300 | 14.100 | 14.100 | 69.950 | 23.400 | 20.800 | 12.900 |
| 384 to 511 | Firefox | 14.000 | 14.000 | 14.000 | 14.000 | 92.000 | 23.500 | 22.000 | 14.000 |
| 384 to 511 | WebKit | 17.000 | 18.000 | 15.000 | 15.000 | 99.000 | 25.000 | 22.000 | 17.000 |

| Bytes | Engine | vs prior | Fastest peer | Slop | Both orders | Paired | Copy gap | Within gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | -22.5% | AssemblyScript | loss | yes | 0/0/26 | 0.068 | no |
| 16 | Chromium | -31.0% | AssemblyScript | loss | yes | 0/2/24 | 0.050 | no |
| 16 | Firefox | -20.0% | AssemblyScript | loss | yes | 0/0/26 | 0.000 | no |
| 16 | WebKit | -25.0% | AssemblyScript, Zig | tie | no | 10/13/3 | 0.000 | yes |
| 32 | Node | -5.9% | AssemblyScript | loss | yes | 1/0/25 | 0.024 | no |
| 32 | Chromium | -25.0% | AssemblyScript | loss | yes | 3/7/16 | 0.000 | no |
| 32 | Firefox | -30.0% | AssemblyScript | loss | no | 4/9/13 | 0.500 | yes |
| 32 | WebKit | -25.0% | AssemblyScript | tie | yes | 6/20/0 | 0.000 | yes |
| 64 | Node | +12.2% | AssemblyScript | loss | yes | 1/0/25 | 0.045 | no |
| 64 | Chromium | -31.2% | AssemblyScript | lead | yes | 26/0/0 | 0.050 | no |
| 64 | Firefox | -16.7% | AssemblyScript | loss | yes | 0/4/22 | 0.000 | no |
| 64 | WebKit | tie | C, C++, AssemblyScript, Zig | lead | yes | 23/3/0 | 0.000 | no |
| 0 to 127 | Node | -5.0% | C | lead | yes | 26/0/0 | 0.016 | no |
| 0 to 127 | Chromium | -15.8% | C++ | lead | yes | 26/0/0 | 0.050 | no |
| 0 to 127 | Firefox | -14.3% | C, C++ | tie | no | 7/12/7 | 0.000 | yes |
| 0 to 127 | WebKit | -16.7% | C, C++ | lead | yes | 25/1/0 | 0.000 | no |
| 0 to 15 | Node | -14.2% | Rust | lead | yes | 26/0/0 | 0.019 | no |
| 0 to 15 | Chromium | -26.8% | Rust | lead | yes | 26/0/0 | 0.000 | no |
| 0 to 15 | Firefox | -12.5% | Rust, Zig | lead | yes | 19/7/0 | 0.500 | no |
| 0 to 15 | WebKit | -20.0% | Rust, Zig | lead | yes | 25/0/1 | 0.000 | no |
| 128 to 255 | Node | -1.3% | C++ | lead | yes | 25/0/1 | 0.030 | no |
| 128 to 255 | Chromium | -4.7% | C, C++ | lead | yes | 26/0/0 | 0.200 | no |
| 128 to 255 | Firefox | -9.1% | C, C++ | tie | yes | 2/13/11 | 0.000 | yes |
| 128 to 255 | WebKit | tie | C, C++ | tie | yes | 11/15/0 | 0.000 | yes |
| 96 | Node | -5.1% | AssemblyScript | lead | yes | 25/0/1 | 0.023 | no |
| 96 | Chromium | -15.4% | AssemblyScript | lead | yes | 26/0/0 | 0.000 | no |
| 96 | Firefox | tie | AssemblyScript | loss | yes | 0/2/24 | 1.000 | no |
| 96 | WebKit | -16.7% | C, AssemblyScript, Zig | lead | yes | 26/0/0 | 1.000 | yes |
| 384 to 511 | Node | -2.9% | C++ | lead | yes | 25/0/1 | 0.017 | no |
| 384 to 511 | Chromium | -2.3% | C, C++ | lead | yes | 24/0/2 | 0.100 | no |
| 384 to 511 | Firefox | tie | C, C++ | tie | yes | 13/3/10 | 0.000 | yes |
| 384 to 511 | WebKit | -5.6% | C, C++ | loss | yes | 1/0/25 | 0.000 | no |

## Node machine code

| Build | Program | Driver | Loop | Compares | Masks | Population counts |
| --- | --- | --- | --- | --- | --- | --- |
| Slop | 1959 | 1551 | 1128 | 11 | 11 | 11 |
| Prior | 2028 | 1620 | 1236 | 11 | 11 | 11 |
| C | 1102 | 1140 | 352 | 0 | 0 | 0 |
| C++ | 1102 | 1140 | 352 | 0 | 0 | 0 |
| Rust | 481 | 492 | 1048 | 4 | 0 | 0 |
| AssemblyScript | 395 | 421 | 760 | 4 | 4 | 4 |
| Zig | 630 | 672 | 1796 | 13 | 9 | 9 |
| Copy | 1959 | 1551 | 1128 | 11 | 11 | 11 |

## Bounds probes

| Bytes | Engine | Prior | Masks | Shift | Scale | Round | Direct | Step | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 4.180 | 4.098 | 4.233 | 4.061 | 3.632 | 3.474 | 3.435 | 4.129 |
| 16 | Chromium | 4.400 | 3.700 | 3.700 | 3.750 | 3.550 | 3.300 | 3.150 | 4.400 |
| 16 | Firefox | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| 16 | WebKit | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| 32 | Node | 4.298 | 3.944 | 3.896 | 4.052 | 3.768 | 3.766 | 4.011 | 4.308 |
| 32 | Chromium | 4.100 | 4.000 | 4.000 | 4.100 | 3.950 | 4.350 | 3.400 | 4.200 |
| 32 | Firefox | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 5.000 |
| 32 | WebKit | 4.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| 64 | Node | 4.173 | 3.985 | 4.118 | 4.166 | 4.767 | 3.683 | 4.654 | 4.161 |
| 64 | Chromium | 4.700 | 4.600 | 4.700 | 4.600 | 4.700 | 4.900 | 3.400 | 4.650 |
| 64 | Firefox | 6.000 | 6.000 | 5.500 | 5.000 | 6.000 | 5.000 | 5.000 | 6.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.000 | 3.500 | 4.000 |
| 0 to 127 | Node | 5.848 | 5.938 | 5.594 | 5.880 | 5.455 | 5.439 | 5.576 | 5.845 |
| 0 to 127 | Chromium | 5.700 | 5.300 | 5.500 | 5.450 | 5.300 | 5.400 | 4.900 | 5.700 |
| 0 to 127 | Firefox | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 7.000 |
| 0 to 127 | WebKit | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.500 |
| 0 to 15 | Node | 4.141 | 4.057 | 4.288 | 4.939 | 3.950 | 4.411 | 3.587 | 4.169 |
| 0 to 15 | Chromium | 4.100 | 3.550 | 3.750 | 3.600 | 4.500 | 4.500 | 3.200 | 4.000 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 |
| 0 to 15 | WebKit | 5.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| 128 to 255 | Node | 9.715 | 10.064 | 9.522 | 9.290 | 9.547 | 9.722 | 9.519 | 9.686 |
| 128 to 255 | Chromium | 9.650 | 9.500 | 9.200 | 9.200 | 9.650 | 9.250 | 9.300 | 9.400 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 | 9.000 | 10.000 | 10.000 |

## Address probes

| Bytes | Engine | Prior | Direct | Step | Late | Next | Carry | Post | Copy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | Node | 4.163 | 3.558 | 3.264 | 3.748 | 3.244 | 3.715 | 3.295 | 4.232 |
| 16 | Chromium | 4.300 | 3.200 | 3.250 | 4.400 | 2.850 | 4.400 | 3.150 | 4.400 |
| 16 | Firefox | 5.000 | 4.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| 16 | WebKit | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| 32 | Node | 4.373 | 3.625 | 3.895 | 3.476 | 3.962 | 3.454 | 3.902 | 4.205 |
| 32 | Chromium | 4.000 | 4.150 | 3.200 | 3.400 | 3.000 | 3.400 | 3.000 | 3.950 |
| 32 | Firefox | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| 32 | WebKit | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| 64 | Node | 4.141 | 3.669 | 4.657 | 3.444 | 4.658 | 3.389 | 4.671 | 4.135 |
| 64 | Chromium | 4.700 | 4.900 | 3.400 | 3.600 | 3.200 | 3.600 | 3.200 | 4.600 |
| 64 | Firefox | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 4.500 | 6.000 |
| 64 | WebKit | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.500 | 4.000 |
| 0 to 127 | Node | 5.845 | 5.443 | 5.587 | 5.502 | 5.559 | 5.507 | 5.551 | 5.830 |
| 0 to 127 | Chromium | 5.700 | 5.350 | 4.900 | 5.200 | 4.800 | 5.200 | 4.800 | 5.700 |
| 0 to 127 | Firefox | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 | 7.000 |
| 0 to 127 | WebKit | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 | 6.000 |
| 0 to 15 | Node | 4.009 | 4.211 | 3.466 | 4.181 | 3.973 | 4.172 | 3.934 | 4.012 |
| 0 to 15 | Chromium | 4.100 | 4.500 | 3.200 | 4.300 | 3.000 | 4.300 | 3.050 | 4.100 |
| 0 to 15 | Firefox | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 |
| 0 to 15 | WebKit | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| 128 to 255 | Node | 9.673 | 9.452 | 9.328 | 9.115 | 9.481 | 9.098 | 9.401 | 9.541 |
| 128 to 255 | Chromium | 9.700 | 9.300 | 9.300 | 9.300 | 9.400 | 9.300 | 9.200 | 9.400 |
| 128 to 255 | Firefox | 10.000 | 10.000 | 11.000 | 10.000 | 10.000 | 10.000 | 10.000 | 11.000 |
| 128 to 255 | WebKit | 10.000 | 10.000 | 9.000 | 10.000 | 10.000 | 10.000 | 10.000 | 10.000 |

## Samples

| Run | CPU | Checks | Host samples | Flags |
| --- | --- | --- | --- | --- |
| [probes](history/bounds/probes/runs.json) | 26 | 4,026,531,840 | 78 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [address](history/bounds/address/runs.json) | 26 | 4,026,531,840 | 83 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [compiled](history/bounds/compiled/runs.json) | 26 | 8,589,934,592 | 192 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [repeat](history/bounds/repeat/runs.json) | 26 | 8,589,934,592 | 194 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |

# Named integer batches in Metal Lang

The [filters library](../../docs/web/filters.kn) exports eight functions and has no `main`. Metal Lang can now run four signed 32-bit rows or two signed 64-bit rows per iteration. [Try the SDK example](../../docs/web.md#filter-signed-integers-in-batches).

Compared with the same filters compiled by b17ee46, the SIMD library led in 23 of 32 cases, lost two and left seven uncertain. Both losses were 64-bit medians. Compared with the fastest peer per schedule, Metal Lang led five cases, lost three and left 24 uncertain. All three peer losses were 64-bit medians too. The SIMD module occupies 2,654 bytes, up from 1,347. Use the scalar build if its size or performance suits the workload better.

## What the generated code does

[Metal Lang](../../src/wasm_simd.s) checks the full input extent first. The i32 path analyzes the original expression with full signed input ranges. The final result must fit a signed word. Unsafe narrowing would skip a checked conversion on some rows. When the proof fails, the map calls the checked scalar export for each row. Unsupported operations, zero arguments and expressions over the planner limit also keep the scalar loop. A short final group takes that same path. See the [cursor](../../proofs/WasmChunks.lean) and [bitwise](../../proofs/WasmSigned.lean) lemmas and the [differential tests](../../tests/wasm.mjs).

- For `clip`, Node emits a packed signed maximum and minimum. Median time fell 70.4% to 75.3% against the previous compiler on Node. For `lower`, two contiguous loads and two shuffles separate the interleaved columns. Metal Lang, explicit C SIMD and Rust all use `vshufps` and `vpminsd` here. Their timing differences were inconclusive.
- For `middle`, Metal Lang gathers three columns with lane loads and uses signed vector minima and maxima. On Chromium it took 53.3% to 55.4% less time than b17ee46. The 64-bit case has a different cost. Metal Lang's optimized Node loop uses three `vmovddup` and `vpinsrq` pairs, then four `vpcmpgtq` comparisons with masks and selects. Explicit C SIMD starts with `vmovsd` and `vpinsrq` and interleaves the third load pair with the comparisons. Rust reuses a comparison mask. On Firefox the prior scalar loop beat Metal Lang SIMD by a wide margin. The Node disassembly cannot explain Firefox's timings.
- In both runs the monitor flagged CPU pressure and an increase in a throttle counter. Some short browser measurements were quantized to whole milliseconds. The duplicate controls and opposite orders help expose variation. These results cover one host, two input widths and one row count. They give no ranking for other workloads, CPUs or language implementations.

## Measurement

The [runner](filter_runs.py) builds [direct Wasm exports](filter_build.py) for [C and C++](filters.c), [Rust](filters.rs), [Zig](filters.zig) and [AssemblyScript](filters.ts). Each processes the same interleaved input in place. C and C++ compile to identical bytes. A second C build explicitly uses SIMD intrinsics. Rust uses safe slices. Metal Lang keeps its public extent check. The other languages receive valid pointers and counts, with the slice length also passed to Rust. This comparison covers valid inputs only.

The [harness](filters.js) uses 131,075 rows, including signed limits and deterministic random words. Every timed block resets the input and calls the Wasm export 32 times. Instantiation, growth, input generation, two warmup blocks of eight repetitions and validation are outside the timer. A separate Reset entry measures copying alone. No time is subtracted. Each block's final result, remaining input and 16 guard bytes are checked against a JavaScript model. The harness uses raw exports, excluding SDK binding and worker overhead.

Each schedule puts every entry in each timed position once and each ordered pair in adjacent positions once. Reverse also reverses creation, case and engine order. Copy instantiates the same Metal Lang bytes separately. The [first run](history/named-simd/runs.json) and [repeat](history/named-simd/repeat.json) retain all 12,800 timings, orders, host flags and engine versions. Each includes 640 rounds with ten entries. The results below compare the best peer median for each schedule, including both C implementations.

## Reproduce

Check the archived tables without rerunning the benchmarks.

```sh
(cd bench/web/history/named-simd && sha256sum -c SHA256SUMS)
python3 bench/web/test_filter_runs.py
python3 bench/web/filter_report.py
python3 bench/web/report.py
```

For a fresh build use a checkout of [c8d9b23](https://github.com/ParkerrDev/metal-lang/tree/c8d9b23). Later releases changed the SIMD binary. Use the versions in the [manifest](history/named-simd/builds.json), the Rust wasm32-unknown-unknown target and the [browser setup](README.md). Set `TMPDIR` to a directory on disk. Run from the repository root. The build leaves the Wasm, WAT, compiler assembly where available and optimized V8 disassembly in the output folder. C, C++ and Rust use optimization level 3, Zig uses ReleaseFast and AssemblyScript uses its optimizer. All five peers enable SIMD.

```sh
out=build/web-bench/named-simd
mkdir -p "$out/src-b17ee46"
git archive b17ee46c875fa6495c3c20d51368ad2501e3bf7b Makefile src native | tar -xf - -C "$out/src-b17ee46"
make -j1 -C "$out/src-b17ee46" slop
cp "$out/src-b17ee46/slop" "$out/b17ee46"
make -j1 slop wasm-proofs
python3 tools/web_sdk.py --check
python3 bench/web/filter_runs.py
python3 bench/web/filter_report.py --rebuilt
```

GNU Binutils 2.47 includes source paths in debug information. With `objcopy --strip-debug`, b17ee46 hashes to `5101a822772ca2a95230b5a20baa0e70e9038b7b0dcb9756cbcb4918d0028210`. The timed compiler used f68054e plus the Wasm changes. Its stripped SHA-256 was `7185ccf5b9f206e16212dce81ec6bba4ab67b327b8a7fcb251a4fc501b43fd01`. The Metal Lang CLI help text hashed to `f6cc76e96728310844e8d3772b243d874c9c897ebbb99d74f9d0832d44b0d34a`. The SDK archive hashed to `4a81bc08437b3e0aafcd7de359f97ed56ad67d34e292354fc91a206f0aa40001`. Its two filter binaries matched the measured programs byte for byte.

To time the comparison, choose an available CPU and keep another available to the observer. Use an empty output directory for host logs. The observer refuses to overwrite either `host.json` or its private process trace. Two attempts to start the repeat stopped before collecting measurements because these files existed. Archive both locally between runs. Publish only the aggregate conditions included in the results.

```sh
cpu=26
trial=$(mktemp -d "$out/replay.XXXXXXXX")
for name in runs repeat; do
  python3 bench/web/filter_runs.py --cpu "$cpu" || exit 1
  python3 bench/web/filter_report.py --rebuilt >/dev/null || exit 1
  mv "$out/runs.json" "$trial/$name.json"
  mv "$out/host.json" "$trial/$name.host.json"
  mv "$out/host.json.processes.jsonl.gz" "$trial/$name.host.json.processes.jsonl.gz"
done
cp "$out/builds.json" "$out/code.json" "$trial/"
(cd "$trial" && sha256sum builds.json code.json runs.json repeat.json >SHA256SUMS)
python3 bench/web/filter_report.py --input "$trial"
```

<!-- named-simd results -->

## Results for 32 engine and filter pairs

| Comparison | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| b17ee46 | 23 | 0 | 7 | 2 |
| Fastest peer | 5 | 0 | 24 | 3 |

A lead or loss requires the same direction in all four schedules and a gap strictly larger than both differences between identical binaries in each schedule. A tie requires exact equality in all four. Everything else is uncertain. This is a descriptive check. It does not estimate statistical significance. The fastest peer may change in each schedule.

The last four columns show the change in median time from b17ee46. Negative means less time. F and R denote forward and reverse order.

| Engine | Filter | Previous | Fastest peer | 1 F | 1 R | 2 F | 2 R |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | lead | lead | -75.3% | -74.6% | -73.9% | -70.4% |
| Node | lower | lead | uncertain | -61.1% | -61.3% | -58.6% | -61.4% |
| Node | middle | lead | uncertain | -52.2% | -51.6% | -51.3% | -51.0% |
| Node | ascending | lead | uncertain | -27.1% | -25.6% | -27.0% | -27.7% |
| Node | choose | lead | uncertain | -27.8% | -26.2% | -27.2% | -28.1% |
| Node | intensity | lead | uncertain | -61.3% | -60.9% | -61.3% | -61.9% |
| Node | median64 | uncertain | loss | +4.6% | +2.5% | +0.2% | +4.1% |
| Node | choose64 | uncertain | lead | -3.4% | -4.5% | -3.4% | -2.5% |
| Chromium | clip | lead | lead | -75.6% | -75.0% | -75.0% | -74.5% |
| Chromium | lower | lead | uncertain | -60.9% | -60.4% | -60.9% | -60.8% |
| Chromium | middle | lead | lead | -55.4% | -53.3% | -54.3% | -54.7% |
| Chromium | ascending | lead | uncertain | -27.9% | -23.0% | -28.8% | -27.9% |
| Chromium | choose | lead | lead | -33.6% | -31.5% | -32.7% | -33.1% |
| Chromium | intensity | lead | uncertain | -60.3% | -59.1% | -60.4% | -60.4% |
| Chromium | median64 | loss | loss | +3.4% | +3.3% | +2.9% | +4.7% |
| Chromium | choose64 | lead | uncertain | -4.0% | -1.8% | -4.6% | -4.5% |
| Firefox | clip | lead | uncertain | -71.4% | -81.8% | -85.0% | -81.8% |
| Firefox | lower | lead | uncertain | -65.2% | -66.7% | -62.5% | -57.1% |
| Firefox | middle | lead | uncertain | -60.0% | -60.0% | -60.0% | -60.0% |
| Firefox | ascending | lead | uncertain | -55.6% | -50.0% | -50.0% | -50.0% |
| Firefox | choose | lead | uncertain | -42.9% | -42.9% | -46.7% | -50.0% |
| Firefox | intensity | lead | uncertain | -68.8% | -68.8% | -68.8% | -68.8% |
| Firefox | median64 | loss | loss | +18.2% | +22.7% | +27.3% | +40.0% |
| Firefox | choose64 | uncertain | uncertain | +12.5% | +4.5% | +0.0% | -38.5% |
| WebKit | clip | lead | uncertain | -75.0% | -75.0% | -75.0% | -66.7% |
| WebKit | lower | lead | uncertain | -40.0% | -66.7% | -50.0% | -60.0% |
| WebKit | middle | lead | uncertain | -50.0% | -45.5% | -41.2% | -45.5% |
| WebKit | ascending | uncertain | uncertain | -28.6% | -35.0% | -33.3% | -40.0% |
| WebKit | choose | uncertain | uncertain | -20.0% | -45.5% | -16.7% | -45.5% |
| WebKit | intensity | lead | uncertain | -57.1% | -53.3% | -55.6% | -56.2% |
| WebKit | median64 | uncertain | uncertain | +18.2% | -11.1% | +15.8% | -7.7% |
| WebKit | choose64 | uncertain | uncertain | +6.2% | -4.8% | +12.5% | +0.0% |

## Runtime and machine code

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The table gives Wasm module size and Node optimized instruction bytes per exported loop on x86_64 with V8 14.6.202.34-node.58. Separately compiled callees are excluded. The [listings](history/named-simd/code.json) use the hashes in the [build manifest](history/named-simd/builds.json).

| Build | Wasm bytes | clip | lower | middle | ascending | choose | intensity | median64 | choose64 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Slop | 2654 | 736 | 744 | 836 | 808 | 736 | 1080 | 1096 | 852 |
| Prior | 1347 | 364 | 368 | 604 | 508 | 504 | 696 | 492 | 376 |
| C | 1567 | 588 | 500 | 428 | 600 | 492 | 740 | 456 | 496 |
| C++ | 1567 | 588 | 500 | 428 | 600 | 492 | 740 | 456 | 496 |
| C SIMD | 3229 | 960 | 900 | 740 | 1088 | 892 | 1168 | 1088 | 1020 |
| Rust | 3731 | 796 | 856 | 992 | 1004 | 872 | 1292 | 1328 | 1144 |
| Zig | 1653 | 588 | 504 | 396 | 600 | 520 | 960 | 428 | 520 |
| AssemblyScript | 819 | 304 | 276 | 420 | 416 | 328 | 560 | 428 | 324 |

## Run 1

CPU 26, 66 observations. Flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased. Coverage gaps include energy_counters_missing_or_restricted, gpu_utilization_partial, no_wall_power_meter, process_access_partial, short_lived_processes_can_escape_sampling. Local measurement only. No external acceptance test ran.

Medians in milliseconds per 32 resets and calls. Reset measures the copies alone. Each table contains all 10 rounds per row in its median, including outliers.

### Forward

| Engine | Filter | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 1.0596 | 4.2974 | 1.1628 | 1.1665 | 1.2132 | 1.1645 | 1.1687 | 3.9135 | 1.0623 | 0.5057 |
| Node | lower | 1.7645 | 4.5368 | 3.5895 | 3.5948 | 1.8334 | 1.7707 | 3.6014 | 3.7126 | 1.7613 | 1.0358 |
| Node | middle | 3.9624 | 8.2843 | 8.3289 | 8.405 | 4.1118 | 5.9832 | 7.4699 | 8.1707 | 3.964 | 1.6452 |
| Node | ascending | 4.0337 | 5.5365 | 5.5948 | 5.572 | 4.011 | 6.5398 | 5.5572 | 7.6349 | 4.0956 | 1.6876 |
| Node | choose | 4.0094 | 5.5541 | 4.5731 | 4.5173 | 4.0233 | 5.7075 | 4.8832 | 5.0885 | 4.0284 | 1.7209 |
| Node | intensity | 5.3994 | 13.9557 | 10.9724 | 11.0661 | 5.3869 | 9.0119 | 18.8224 | 13.8689 | 5.44 | 1.7274 |
| Node | median64 | 10.6318 | 10.1651 | 11.3347 | 11.3256 | 9.9374 | 15.1053 | 10.5575 | 11.3072 | 10.6606 | 5.2374 |
| Node | choose64 | 7.337 | 7.5979 | 7.7091 | 7.7903 | 7.6827 | 9.4034 | 8.0598 | 8.2342 | 7.19 | 5.2843 |
| Chromium | clip | 1.05 | 4.3 | 1.3 | 1.2 | 1.2 | 1.3 | 1.3 | 4.3 | 1.1 | 0.5 |
| Chromium | lower | 1.8 | 4.6 | 3.65 | 3.6 | 1.8 | 1.7 | 3.6 | 3.8 | 1.8 | 1.0 |
| Chromium | middle | 3.7 | 8.3 | 8.3 | 8.2 | 3.9 | 5.9 | 7.45 | 8.2 | 3.7 | 1.65 |
| Chromium | ascending | 4.0 | 5.55 | 5.65 | 5.6 | 4.0 | 6.5 | 5.7 | 7.5 | 3.9 | 1.6 |
| Chromium | choose | 3.65 | 5.5 | 4.6 | 4.6 | 3.9 | 5.7 | 4.85 | 5.0 | 3.7 | 1.6 |
| Chromium | intensity | 5.4 | 13.6 | 9.0 | 9.0 | 5.25 | 8.9 | 18.0 | 13.9 | 5.4 | 1.6 |
| Chromium | median64 | 10.7 | 10.35 | 11.45 | 11.45 | 9.95 | 14.45 | 10.6 | 11.25 | 10.55 | 5.3 |
| Chromium | choose64 | 7.2 | 7.5 | 7.9 | 7.9 | 7.8 | 8.5 | 8.05 | 8.35 | 7.3 | 5.4 |
| Firefox | clip | 3.0 | 10.5 | 1.5 | 2.5 | 2.0 | 2.0 | 3.0 | 8.0 | 2.0 | 1.5 |
| Firefox | lower | 4.0 | 11.5 | 7.0 | 8.0 | 4.5 | 4.0 | 6.0 | 8.0 | 4.0 | 1.0 |
| Firefox | middle | 4.0 | 10.0 | 9.0 | 8.5 | 4.0 | 5.0 | 8.0 | 8.0 | 3.0 | 1.5 |
| Firefox | ascending | 4.0 | 9.0 | 6.5 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 4.0 | 2.0 |
| Firefox | choose | 4.0 | 7.0 | 5.0 | 5.5 | 4.5 | 5.0 | 6.0 | 5.0 | 4.0 | 2.0 |
| Firefox | intensity | 5.0 | 16.0 | 9.0 | 9.0 | 5.0 | 7.0 | 19.0 | 15.5 | 4.0 | 2.0 |
| Firefox | median64 | 13.0 | 11.0 | 11.0 | 11.5 | 14.0 | 16.5 | 11.0 | 11.0 | 13.0 | 5.0 |
| Firefox | choose64 | 9.0 | 8.0 | 8.5 | 8.0 | 8.0 | 9.0 | 9.0 | 8.0 | 8.5 | 5.0 |
| WebKit | clip | 1.0 | 4.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 4.0 | 1.5 | 1.0 |
| WebKit | lower | 3.0 | 5.0 | 3.5 | 4.0 | 2.0 | 2.0 | 3.5 | 4.5 | 3.0 | 1.0 |
| WebKit | middle | 4.0 | 8.0 | 9.0 | 8.5 | 5.0 | 7.0 | 7.0 | 8.5 | 6.0 | 2.0 |
| WebKit | ascending | 5.0 | 7.0 | 6.0 | 6.0 | 4.0 | 8.0 | 6.0 | 7.5 | 6.5 | 2.0 |
| WebKit | choose | 4.0 | 5.0 | 5.0 | 5.0 | 5.0 | 7.0 | 5.0 | 6.0 | 6.0 | 2.0 |
| WebKit | intensity | 6.0 | 14.0 | 9.0 | 9.0 | 6.0 | 8.0 | 30.0 | 14.0 | 7.0 | 2.0 |
| WebKit | median64 | 13.0 | 11.0 | 13.0 | 13.0 | 11.0 | 15.5 | 12.0 | 12.5 | 12.5 | 5.5 |
| WebKit | choose64 | 8.5 | 8.0 | 8.0 | 8.0 | 9.0 | 10.0 | 9.0 | 9.0 | 10.0 | 6.0 |

### Reverse

| Engine | Filter | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 1.1369 | 4.4839 | 1.1945 | 1.2057 | 1.2428 | 1.216 | 1.2464 | 4.2628 | 1.1757 | 0.546 |
| Node | lower | 1.8009 | 4.6562 | 3.6853 | 3.6924 | 1.8681 | 1.7746 | 3.6776 | 3.808 | 1.8266 | 1.0596 |
| Node | middle | 4.0811 | 8.4388 | 8.4484 | 8.4059 | 4.1455 | 6.1334 | 7.5493 | 8.2566 | 4.1141 | 1.783 |
| Node | ascending | 4.2135 | 5.6649 | 5.6714 | 5.6546 | 4.1075 | 6.5627 | 5.5418 | 7.677 | 4.1672 | 1.7643 |
| Node | choose | 4.2378 | 5.7436 | 4.8497 | 4.7656 | 4.1886 | 5.8277 | 4.905 | 5.3946 | 4.1684 | 1.738 |
| Node | intensity | 5.6284 | 14.4076 | 12.1567 | 11.6426 | 5.491 | 9.7354 | 19.9602 | 13.8567 | 5.5181 | 1.6666 |
| Node | median64 | 11.1076 | 10.834 | 12.1029 | 11.9995 | 10.9572 | 16.7478 | 10.6603 | 12.1226 | 10.7191 | 5.4778 |
| Node | choose64 | 7.7327 | 8.0956 | 8.3337 | 8.2664 | 8.8208 | 10.4131 | 8.6815 | 9.0497 | 7.6558 | 5.4979 |
| Chromium | clip | 1.1 | 4.4 | 1.3 | 1.3 | 1.25 | 1.3 | 1.3 | 4.2 | 1.1 | 0.5 |
| Chromium | lower | 1.8 | 4.55 | 3.6 | 3.65 | 1.8 | 1.75 | 3.7 | 3.75 | 1.8 | 1.0 |
| Chromium | middle | 3.85 | 8.25 | 8.3 | 8.35 | 4.2 | 6.0 | 7.4 | 8.3 | 3.8 | 1.7 |
| Chromium | ascending | 4.35 | 5.65 | 6.35 | 6.05 | 4.25 | 7.35 | 6.7 | 8.9 | 4.5 | 1.85 |
| Chromium | choose | 3.8 | 5.55 | 4.8 | 4.75 | 4.1 | 5.9 | 4.95 | 5.15 | 3.85 | 1.7 |
| Chromium | intensity | 5.75 | 14.05 | 9.1 | 9.15 | 5.55 | 9.2 | 19.05 | 14.65 | 5.4 | 1.65 |
| Chromium | median64 | 11.0 | 10.65 | 11.75 | 12.05 | 10.55 | 14.8 | 10.85 | 11.75 | 11.0 | 5.6 |
| Chromium | choose64 | 8.0 | 8.15 | 8.55 | 8.55 | 8.4 | 9.3 | 8.75 | 9.0 | 8.0 | 5.8 |
| Firefox | clip | 1.0 | 5.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 5.0 | 1.0 | 0.0 |
| Firefox | lower | 2.0 | 6.0 | 4.0 | 3.5 | 2.0 | 2.0 | 4.0 | 4.0 | 2.0 | 1.0 |
| Firefox | middle | 4.0 | 10.0 | 8.0 | 8.0 | 4.0 | 5.0 | 8.0 | 8.0 | 4.0 | 2.0 |
| Firefox | ascending | 4.0 | 8.0 | 6.0 | 6.5 | 4.5 | 6.0 | 6.0 | 8.5 | 4.5 | 2.0 |
| Firefox | choose | 4.0 | 7.0 | 5.5 | 5.0 | 4.0 | 5.0 | 5.5 | 5.0 | 4.0 | 2.0 |
| Firefox | intensity | 5.0 | 16.0 | 9.0 | 9.0 | 5.0 | 7.0 | 18.0 | 16.0 | 5.0 | 2.0 |
| Firefox | median64 | 13.5 | 11.0 | 12.0 | 12.0 | 14.0 | 16.0 | 11.0 | 11.0 | 13.0 | 5.0 |
| Firefox | choose64 | 11.5 | 11.0 | 10.0 | 9.5 | 8.5 | 9.0 | 10.0 | 8.5 | 8.0 | 7.0 |
| WebKit | clip | 1.5 | 6.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 4.0 | 1.0 | 0.5 |
| WebKit | lower | 2.5 | 7.5 | 4.0 | 4.0 | 2.5 | 2.0 | 4.0 | 5.0 | 2.0 | 1.0 |
| WebKit | middle | 6.0 | 11.0 | 8.5 | 8.0 | 4.0 | 7.0 | 7.0 | 8.0 | 4.0 | 2.0 |
| WebKit | ascending | 6.5 | 10.0 | 6.0 | 6.0 | 4.0 | 7.0 | 6.0 | 7.0 | 4.0 | 1.5 |
| WebKit | choose | 6.0 | 11.0 | 5.0 | 4.0 | 4.0 | 7.0 | 4.5 | 6.0 | 4.0 | 2.0 |
| WebKit | intensity | 7.0 | 15.0 | 9.0 | 9.0 | 6.0 | 8.0 | 30.0 | 14.0 | 6.0 | 2.0 |
| WebKit | median64 | 12.0 | 13.5 | 12.0 | 12.5 | 10.5 | 15.5 | 11.0 | 12.5 | 12.0 | 6.0 |
| WebKit | choose64 | 10.0 | 10.5 | 8.0 | 8.0 | 9.0 | 9.0 | 8.0 | 9.0 | 8.0 | 5.0 |

## Run 2

CPU 26, 66 observations. Flags include cpu_pressure_over_5pct, cpu_throttle_counter_increased. Coverage gaps include energy_counters_missing_or_restricted, gpu_utilization_partial, no_wall_power_meter, process_access_partial, short_lived_processes_can_escape_sampling. Local measurement only. No external acceptance test ran.

Medians in milliseconds per 32 resets and calls. Reset measures the copies alone. Each table contains all 10 rounds per row in its median, including outliers.

### Forward

| Engine | Filter | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 1.1372 | 4.3654 | 1.2575 | 1.2196 | 1.2456 | 1.2039 | 1.2017 | 3.9466 | 1.1327 | 0.5251 |
| Node | lower | 1.9901 | 4.8051 | 3.9577 | 4.0562 | 2.0812 | 2.1672 | 4.526 | 4.5175 | 2.0964 | 1.2381 |
| Node | middle | 3.9649 | 8.1373 | 8.2215 | 8.221 | 3.9886 | 5.9059 | 7.391 | 8.1117 | 3.9368 | 1.6811 |
| Node | ascending | 3.9927 | 5.4728 | 5.5129 | 5.4411 | 3.9446 | 6.4657 | 5.4568 | 7.5478 | 3.9705 | 1.6332 |
| Node | choose | 3.996 | 5.4922 | 4.4652 | 4.4699 | 3.946 | 5.6498 | 4.6989 | 5.0467 | 3.9405 | 1.6467 |
| Node | intensity | 5.3354 | 13.7976 | 10.9956 | 10.9984 | 5.2808 | 8.8994 | 18.6983 | 13.782 | 5.3117 | 1.6272 |
| Node | median64 | 10.5299 | 10.5078 | 11.3741 | 11.3349 | 9.998 | 15.2557 | 10.5892 | 11.2994 | 10.6116 | 5.2896 |
| Node | choose64 | 7.2725 | 7.5301 | 7.7244 | 7.7709 | 7.6676 | 9.4668 | 7.9531 | 8.2466 | 7.2352 | 5.3255 |
| Chromium | clip | 1.1 | 4.4 | 1.3 | 1.3 | 1.2 | 1.3 | 1.3 | 4.1 | 1.1 | 0.5 |
| Chromium | lower | 1.8 | 4.6 | 3.65 | 3.55 | 1.8 | 1.8 | 3.6 | 3.7 | 1.8 | 1.1 |
| Chromium | middle | 3.75 | 8.2 | 8.25 | 8.3 | 4.0 | 6.0 | 7.45 | 8.1 | 3.7 | 1.7 |
| Chromium | ascending | 3.95 | 5.55 | 5.9 | 5.95 | 4.0 | 6.45 | 6.05 | 7.55 | 4.0 | 1.7 |
| Chromium | choose | 3.7 | 5.5 | 4.6 | 4.6 | 3.95 | 5.7 | 4.8 | 5.0 | 3.7 | 1.6 |
| Chromium | intensity | 5.4 | 13.65 | 9.05 | 8.95 | 5.35 | 8.9 | 18.05 | 13.85 | 5.4 | 1.65 |
| Chromium | median64 | 10.8 | 10.5 | 11.7 | 11.5 | 10.1 | 14.55 | 10.6 | 11.3 | 10.7 | 5.35 |
| Chromium | choose64 | 7.2 | 7.55 | 7.8 | 7.85 | 7.8 | 8.4 | 8.0 | 8.15 | 7.35 | 5.3 |
| Firefox | clip | 1.5 | 10.0 | 3.0 | 2.0 | 3.0 | 2.0 | 3.0 | 9.5 | 2.0 | 1.0 |
| Firefox | lower | 3.0 | 8.0 | 6.0 | 6.0 | 4.5 | 4.0 | 6.0 | 8.0 | 3.0 | 2.0 |
| Firefox | middle | 4.0 | 10.0 | 9.0 | 9.0 | 4.5 | 5.5 | 8.0 | 8.5 | 4.0 | 1.5 |
| Firefox | ascending | 4.0 | 8.0 | 6.0 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 4.0 | 1.5 |
| Firefox | choose | 4.0 | 7.5 | 6.0 | 5.5 | 5.0 | 5.0 | 6.0 | 5.0 | 3.5 | 2.0 |
| Firefox | intensity | 5.0 | 16.0 | 9.0 | 9.0 | 4.5 | 7.0 | 18.0 | 16.0 | 4.0 | 2.0 |
| Firefox | median64 | 14.0 | 11.0 | 11.5 | 11.5 | 14.0 | 16.0 | 11.0 | 11.0 | 14.0 | 5.5 |
| Firefox | choose64 | 8.0 | 8.0 | 8.5 | 9.0 | 8.0 | 8.0 | 9.0 | 8.0 | 8.5 | 5.0 |
| WebKit | clip | 1.0 | 4.0 | 1.0 | 1.0 | 1.5 | 1.0 | 1.0 | 4.0 | 2.0 | 1.0 |
| WebKit | lower | 2.0 | 4.0 | 3.5 | 3.0 | 2.0 | 2.0 | 3.0 | 5.0 | 3.0 | 1.0 |
| WebKit | middle | 5.0 | 8.5 | 9.0 | 9.0 | 4.0 | 7.0 | 7.0 | 8.0 | 6.0 | 1.5 |
| WebKit | ascending | 4.0 | 6.0 | 6.0 | 6.0 | 4.0 | 7.0 | 6.0 | 7.0 | 6.0 | 2.0 |
| WebKit | choose | 5.0 | 6.0 | 5.0 | 5.0 | 5.0 | 7.0 | 5.0 | 6.0 | 6.0 | 2.0 |
| WebKit | intensity | 6.0 | 13.5 | 9.0 | 9.0 | 6.0 | 8.0 | 29.5 | 14.0 | 7.0 | 2.0 |
| WebKit | median64 | 11.0 | 9.5 | 12.0 | 12.0 | 10.0 | 15.0 | 10.0 | 11.0 | 12.0 | 5.0 |
| WebKit | choose64 | 9.0 | 8.0 | 8.0 | 8.0 | 9.0 | 10.0 | 8.0 | 9.0 | 10.0 | 5.0 |

### Reverse

| Engine | Filter | Slop | Prior | C | C++ | C SIMD | Rust | Zig | AssemblyScript | Copy | Reset |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Node | clip | 1.3902 | 4.7028 | 1.5065 | 1.5147 | 1.5649 | 1.5043 | 1.5071 | 4.2729 | 1.3969 | 0.834 |
| Node | lower | 1.7503 | 4.5323 | 3.5798 | 3.545 | 1.8155 | 1.7262 | 3.5458 | 3.7336 | 1.7655 | 1.0416 |
| Node | middle | 4.0264 | 8.2154 | 8.3091 | 8.3014 | 4.0495 | 5.9844 | 7.4574 | 8.2079 | 4.0181 | 1.7011 |
| Node | ascending | 4.1845 | 5.7895 | 5.7701 | 5.815 | 4.1241 | 6.8601 | 5.7468 | 7.9823 | 4.1777 | 1.7261 |
| Node | choose | 4.2882 | 5.9645 | 4.9693 | 4.766 | 4.1923 | 6.2538 | 5.3159 | 5.6892 | 4.373 | 1.7762 |
| Node | intensity | 5.6147 | 14.7415 | 11.6164 | 11.6329 | 5.5621 | 9.5169 | 19.883 | 14.637 | 5.6387 | 1.7258 |
| Node | median64 | 11.2715 | 10.8242 | 11.9756 | 12.0747 | 10.5135 | 16.0836 | 11.1275 | 11.897 | 11.2311 | 5.5715 |
| Node | choose64 | 7.9136 | 8.1169 | 8.398 | 8.7171 | 8.3903 | 10.1003 | 8.7094 | 8.975 | 7.9623 | 5.7824 |
| Chromium | clip | 1.2 | 4.7 | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 | 4.4 | 1.2 | 0.5 |
| Chromium | lower | 1.9 | 4.85 | 3.9 | 3.85 | 1.9 | 1.9 | 3.8 | 4.0 | 1.9 | 1.1 |
| Chromium | middle | 4.1 | 9.05 | 9.0 | 9.0 | 4.3 | 6.5 | 8.1 | 8.95 | 4.1 | 1.8 |
| Chromium | ascending | 4.4 | 6.1 | 6.3 | 6.35 | 4.5 | 7.2 | 6.4 | 8.3 | 4.3 | 1.8 |
| Chromium | choose | 4.05 | 6.05 | 5.1 | 5.1 | 4.35 | 6.25 | 5.35 | 5.6 | 4.1 | 1.8 |
| Chromium | intensity | 5.9 | 14.9 | 10.0 | 9.85 | 5.8 | 9.8 | 19.85 | 15.35 | 5.9 | 1.8 |
| Chromium | median64 | 11.15 | 10.65 | 11.65 | 11.75 | 10.35 | 14.9 | 10.6 | 11.5 | 11.6 | 5.65 |
| Chromium | choose64 | 7.5 | 7.85 | 8.25 | 7.95 | 7.8 | 8.75 | 8.25 | 8.55 | 7.75 | 5.4 |
| Firefox | clip | 1.0 | 5.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.5 | 4.5 | 1.0 | 0.5 |
| Firefox | lower | 3.0 | 7.0 | 4.0 | 4.0 | 2.0 | 2.0 | 4.0 | 4.0 | 2.0 | 1.0 |
| Firefox | middle | 4.0 | 10.0 | 9.0 | 8.0 | 4.0 | 5.0 | 7.0 | 8.0 | 4.0 | 2.0 |
| Firefox | ascending | 4.0 | 8.0 | 6.0 | 6.0 | 4.0 | 6.0 | 6.0 | 8.0 | 5.0 | 2.0 |
| Firefox | choose | 4.0 | 8.0 | 5.5 | 6.0 | 5.0 | 5.0 | 6.0 | 5.0 | 4.0 | 2.0 |
| Firefox | intensity | 5.0 | 16.0 | 9.0 | 10.0 | 5.5 | 7.0 | 19.0 | 16.0 | 4.0 | 2.0 |
| Firefox | median64 | 14.0 | 10.0 | 12.0 | 11.0 | 14.0 | 16.0 | 11.0 | 12.0 | 13.0 | 5.0 |
| Firefox | choose64 | 8.0 | 13.0 | 12.5 | 13.0 | 13.0 | 9.0 | 9.5 | 12.0 | 8.0 | 6.0 |
| WebKit | clip | 2.0 | 6.0 | 1.0 | 1.0 | 1.5 | 1.0 | 1.0 | 4.0 | 1.0 | 1.0 |
| WebKit | lower | 3.0 | 7.5 | 3.5 | 4.0 | 2.0 | 2.0 | 3.5 | 5.0 | 2.0 | 1.0 |
| WebKit | middle | 6.0 | 11.0 | 9.0 | 8.0 | 4.0 | 7.0 | 7.0 | 9.0 | 5.0 | 2.0 |
| WebKit | ascending | 6.0 | 10.0 | 6.0 | 6.0 | 5.0 | 7.5 | 6.0 | 7.0 | 4.5 | 2.0 |
| WebKit | choose | 6.0 | 11.0 | 5.0 | 5.0 | 5.0 | 7.0 | 5.0 | 6.0 | 5.0 | 2.0 |
| WebKit | intensity | 7.0 | 16.0 | 9.0 | 9.0 | 6.0 | 9.0 | 30.0 | 14.5 | 6.0 | 2.0 |
| WebKit | median64 | 12.0 | 13.0 | 12.0 | 12.0 | 10.0 | 15.0 | 10.0 | 12.0 | 11.5 | 5.5 |
| WebKit | choose64 | 11.0 | 11.0 | 8.0 | 8.0 | 9.0 | 10.0 | 8.5 | 9.0 | 8.0 | 6.0 |

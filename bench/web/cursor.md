# Byte offsets for a rolling sum

On Node and Chromium, Metal Lang’s [rolling sum](../../docs/web/rolling.kn) took **25.4% to 29.5% less time** on scattered rejections than [ada4f07](window.md). In all four engine and width combinations, Metal Lang also beat the fastest peer. The saving against that peer ranged from 5.5% to 18.2% across 16 pairs of schedule medians. The fastest competitor was either C select or the new C bytes loop.

Valid i32 readings took 5.0% to 7.9% less time on Node than they did with ada4f07. All four medians were below [2932f27](rolling.md) as well, though the difference from that older compiler was within control variation in at least one schedule. Clustered errors cost 5.3% to 6.9% more time on Node i64 than with ada4f07.

Against all peers Metal Lang recorded **11 leads, seven ties, 36 uncertain cases and two losses**. On Node i32, clustered errors took 8.0% to 11.5% longer than C groups. On WebKit i32 with every reading rejected, Metal Lang took 2.5 to 3 ms against 1 to 2 ms for the fastest peer. WebKit i64 was slower in all four schedules on that same input, but control variation makes it uncertain.

## How the loop works

Metal Lang’s [rolling sum](../../docs/web/rolling.kn) keeps the last 64 accepted readings. The [batch compiler](../../src/wasm_batch.s) checks four at once when built with `--opt`. It keeps those inputs in locals. If their OR is at most 65,535, each one fits. The four cell positions depend only on the initial cursor and the window mask. Loads and stores still alternate, so a small window can use the same cell twice in one group. If the AND exceeds the limit, all four readings must be rejected.

For any remaining group, the first inconclusive check runs four conditional updates. The second runs to the next multiple of 16 readings. The third runs to the next multiple of 1,024. The longer span and a successful OR both reset the count. A rejected group leaves the count alone. All paths stop at the end of the last complete group and run the original method on the tail.

Inside a conditional update the cursor is a byte offset. For a private table of eight-byte words, advance by eight on acceptance or zero on rejection. Apply the original mask scaled by eight. Convert back to a slot number when the loop ends. The compiler requires a low-bit mask that fits after scaling and a bound that covers all possible writers, even when the source method would skip the load. An unproven cursor or result keeps its original checks.

The [Lean model](../../proofs/WasmChunks.lean) covers the four indices, the scaled cursor and the clamped loop end. [Execution tests](../../tests/wasm.mjs) check one to 512 cells, partial resets, 48-bit readings and the completed prefix when an i32 result overflows. [Browser tests](../../tests/wasm_browser.py) compare separate input and output with scalar calls to another instance, including calls that cross both retry boundaries.

## Why these choices

The [first probes](cursor_probes.py) isolate redundant work in [ada4f07](window.md). Direct replaces an unsigned rejection followed by a zero test with the complementary unsigned comparison. Span also computes one stopping point and uses the same conditional loop for short and long runs. Index adds four positions computed from the initial cursor and sums the differences. Cache adds input locals to Span. Both combines Index and Cache. In the first Node i32 schedule, Direct took 3.224 ms on scattered errors compared with 3.738 ms for Prior. Cache took 1.741 ms on valid input compared with 1.873 ms for Span.

The [next probes](cursor_variants.py) change Both’s conditional path. Slot carries the cursor as a 32-bit index. Scaled carries the byte offset. Single takes one row per iteration. Long and Short try group checks every 1,024 or 64 rows instead of every 256. On Chromium i64 with scattered errors, Long took 2.65 and 2.80 ms. Short took 3.45 and 3.75 ms.

The original Burst input rejects all 12 leading readings. The AND test settles all three groups, so this fixture cannot measure recovery after a mixed burst. [Two more inputs](cursor_retry.py) test isolated mixed bursts and occasional errors. In the first Node i32 schedule, Long took 2.262 ms on mixed bursts and Prior took 2.170 ms. Quick and Steady try a short span of 16 or 64 rows after the third inconclusive group. Twice and Early try 64 or 16 after the second. The next inconclusive check starts a long span if no OR has passed. Early took 1.889 ms on mixed bursts but 1.993 ms on clustered errors against Prior’s 1.937 ms. The compiler follows Early and also uses the saved inputs for the AND.

The [new C implementation](cursor.c.in) gives Clang the same positions, scaled byte cursor and retry policy. It uses the original C scalar methods and private word size. The older [C select and C groups](window.c.in) are still in the field. Grouped is Metal Lang at [2932f27](rolling.md). Prior is [ada4f07](window.md). Both older Metal Lang modules and all previous peers match the earlier binaries and V8 listings at each width.

In the [optimized V8 listings](history/cursor/code.json.gz), Prior materializes two booleans per row in the conditional path, first for the unsigned rejection and then for its inverse. Metal Lang uses a single `setna` and a scaled address calculation for the cursor. V8 emits four `set` instructions across the new i32 batch, down from eight. The instruction bytes drop from 2,052 to 1,548. For C bytes, Clang uses another selection for the increment. V8 emits 15 conditional moves in that function and nine in Metal Lang’s. The [WebKit listings](history/cursor/webkit.json.gz) also show 15 conditional moves in C bytes and nine in Metal Lang at each width. Metal Lang uses a second memory for public data and eight-byte private cells even for i32. The timings do not isolate these differences.

## Measurement and scoring

Each timing covers one prepared, in-place call over 2,097,155 signed words. The [driver](rolling.js) fills the input and resets the window before starting the timer. It checks every output, a 16-byte guard and the 64 most recent cells after every call. It warms each instance twice. Copying, worker delivery and startup are outside the timer.

The first five inputs repeat the previous study. Valid has no errors. Edges clusters 86,484 rejections. Scattered rejects 524,688 readings. Burst rejects only the first 12. Invalid rejects every reading. Pulse rejects rows 0, 4 and 8 in each 2,048-row interval, including row 0 of the final partial interval, for 3,073 rejections. Sparse rejects 131,095 readings when the top four bits of the seeded generator are zero. An [independent implementation](test_cursor_runs.py) checks the new reference hashes.

Each program occupies each timing position once per schedule. Reversing the schedule also reverses instance creation, input order and engine order. The second run reverses the width order. For a lead or loss, the gap between Metal Lang’s median and the best competing median must exceed the largest absolute difference between duplicate instances of Metal Lang, Prior, C select and the identical C and C++ modules. A tie requires equal medians. All four schedules must agree. A zero sample anywhere makes that case uncertain.

The archive holds 49,536 samples in 3,840 rounds. The 704 exploratory rounds have no weight in the scores. The two final runs supply the other 3,136 rounds. Firefox recorded 23 zeros, affecting valid i32 and both invalid cases. The monitor flagged CPU and I/O pressure and increased throttle counters. Some exploratory runs also saw memory pressure. These measurements cover one loaded x86-64 host. Other processors, error patterns and end-to-end applications remain untested.

## Reproduce

Use the commit introducing this report. The [manifest](history/cursor/SHA256SUMS) covers every raw schedule, the build records and both sets of optimized listings. The [recorded tools](history/cursor/builds.json), Rust’s wasm32-unknown-unknown target and [browser prerequisites](README.md) are needed for a full rebuild. Replay needs Python.

The [native mask change](https://github.com/ParkerrDev/metal-lang/commit/5337e2d49f64ee1c9ad57ec631fe9f54fb0a52c4) landed during timing. Rebuilding on that revision with the same Wasm changes gave byte-identical i32 and i64 modules in both default and optimized builds. The help text also matched. Compiler hashes use GNU Binutils 2.47 `objcopy --strip-debug`. To reproduce the timing compiler, use the same `src/wasm_batch.s` on [ada4f07](https://github.com/ParkerrDev/metal-lang/commit/ada4f0750f39885e08a20c10704a5b2beeb734c7).

| Artifact | SHA-256 |
| --- | --- |
| Compiler used to build timed modules, stripped | `79946a14d5f66bde905eddacbe15ce7cdc641fcf996eb05046f6ab582469396d` |
| Compiler after integrating 5337e2d, stripped | `fb51462b2363203ac7fb15ae21cd868f5a35a82ee913c2faf48b1f17e9e49d88` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/cursor_report.py
python3 bench/web/test_cursor_runs.py
make -j1 slop
root=build/web-bench
for pair in rolling/58a6239 window/2932f27 cursor/ada4f07; do
  rev=${pair#*/}
  src="$root/${pair%/*}/src-$rev"
  mkdir -p "$src"
  git archive "$rev" Makefile src native | tar -x -C "$src"
  make -j1 -C "$src" slop
  cp "$src/slop" "$root/$pair"
done
python3 bench/web/rolling_runs.py
python3 bench/web/window_runs.py
python3 bench/web/cursor_runs.py
python3 bench/web/cursor_report.py --rebuilt
```

The rolling and window builders supply the previous competitors. The cursor builder compiles the extra C strategy, probes and Metal Lang programs. It saves WABT disassembly, Clang assembly for the new peer and optimized Node listings. Capture WebKit in a separate run with concurrent compilation disabled. The [reader](window_listing.py) records relative branch targets and replaces process-local pointers with labels.

```sh
python3 bench/web/window_webkit.py build/web-bench/cursor Prior Metal Lang C Zig 'C select' 'C groups' 'C bytes'
python3 bench/web/cursor_report.py --rebuilt --webkit
```

For new timings use fresh trial directories, an available CPU and a second CPU for the observer. Keep the original archive for comparison.

```sh
cpu=27
python3 bench/web/cursor_probes.py --cpu "$cpu"
python3 bench/web/cursor_variants.py --cpu "$cpu"
python3 bench/web/cursor_retry.py --cpu "$cpu"
python3 bench/web/cursor_runs.py --trial first --cpu "$cpu"
python3 bench/web/cursor_runs.py --trial second --cpu "$cpu"
python3 bench/web/cursor_report.py --archive --input build/web-bench/cursor/new --rebuilt --webkit
```

<!-- cursor results -->

## Results across 56 cases

| Inputs | Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| First five | ada4f07 | 9 | 7 | 23 | 1 |
| First five | 2932f27 | 13 | 4 | 22 | 1 |
| First five | C select | 19 | 1 | 20 | 0 |
| First five | Previous peers | 10 | 5 | 23 | 2 |
| First five | All peers | 7 | 5 | 26 | 2 |
| All seven | ada4f07 | 16 | 9 | 30 | 1 |
| All seven | 2932f27 | 16 | 8 | 31 | 1 |
| All seven | C select | 25 | 2 | 29 | 0 |
| All seven | Previous peers | 15 | 7 | 32 | 2 |
| All seven | All peers | 11 | 7 | 36 | 2 |

| Width | Engine | Input | ada4f07 | 2932f27 | C select | Previous peers | All peers | Fastest peer at least once | Zero samples |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | lead | uncertain | lead | uncertain | uncertain | C bytes, C groups | 0 |
| i32 | Node | edges | uncertain | loss | lead | loss | loss | C groups | 0 |
| i32 | Node | scattered | lead | lead | lead | lead | lead | C bytes, C select | 0 |
| i32 | Node | burst | lead | lead | lead | uncertain | uncertain | C bytes | 0 |
| i32 | Node | invalid | lead | lead | lead | lead | lead | Zig | 0 |
| i32 | Node | pulse | lead | lead | lead | lead | uncertain | C bytes | 0 |
| i32 | Node | sparse | lead | uncertain | lead | lead | lead | C select | 0 |
| i32 | Chromium | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups | 0 |
| i32 | Chromium | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C groups | 0 |
| i32 | Chromium | scattered | lead | lead | lead | lead | lead | C bytes, C select | 0 |
| i32 | Chromium | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups | 0 |
| i32 | Chromium | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes | 0 |
| i32 | Chromium | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes | 0 |
| i32 | Chromium | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C select | 0 |
| i32 | Firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups | 2 |
| i32 | Firefox | edges | tie | tie | uncertain | tie | tie | C bytes, C groups | 0 |
| i32 | Firefox | scattered | lead | lead | uncertain | uncertain | uncertain | C bytes, C groups, C select | 0 |
| i32 | Firefox | burst | tie | uncertain | lead | uncertain | uncertain | C bytes, C groups | 0 |
| i32 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C++, Zig | 17 |
| i32 | Firefox | pulse | tie | tie | lead | uncertain | uncertain | C bytes, C groups | 0 |
| i32 | Firefox | sparse | lead | tie | tie | tie | tie | C bytes, C groups, C select | 0 |
| i32 | WebKit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C++ | 0 |
| i32 | WebKit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i32 | WebKit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C groups, C select | 0 |
| i32 | WebKit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i32 | WebKit | invalid | uncertain | uncertain | uncertain | loss | loss | C, C bytes, C groups, C++ | 0 |
| i32 | WebKit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i32 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C select, C++ | 0 |
| i64 | Node | valid | uncertain | uncertain | lead | lead | lead | C bytes | 0 |
| i64 | Node | edges | loss | uncertain | lead | uncertain | uncertain | C groups | 0 |
| i64 | Node | scattered | lead | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Node | burst | uncertain | lead | lead | lead | uncertain | C bytes | 0 |
| i64 | Node | invalid | uncertain | lead | lead | lead | uncertain | C bytes | 0 |
| i64 | Node | pulse | lead | lead | lead | lead | lead | C bytes | 0 |
| i64 | Node | sparse | lead | uncertain | uncertain | uncertain | uncertain | C select | 0 |
| i64 | Chromium | valid | uncertain | uncertain | lead | lead | lead | C bytes | 0 |
| i64 | Chromium | edges | uncertain | uncertain | lead | uncertain | uncertain | C groups | 0 |
| i64 | Chromium | scattered | lead | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Chromium | burst | uncertain | lead | lead | lead | uncertain | C bytes | 0 |
| i64 | Chromium | invalid | lead | uncertain | lead | uncertain | uncertain | C bytes | 0 |
| i64 | Chromium | pulse | lead | lead | lead | lead | lead | C bytes | 0 |
| i64 | Chromium | sparse | lead | uncertain | lead | lead | lead | C select | 0 |
| i64 | Firefox | valid | tie | tie | uncertain | tie | tie | C bytes, C groups | 0 |
| i64 | Firefox | edges | tie | tie | lead | tie | tie | C bytes, C groups | 0 |
| i64 | Firefox | scattered | uncertain | lead | tie | tie | tie | C bytes, C groups, C select | 0 |
| i64 | Firefox | burst | tie | uncertain | lead | tie | tie | C bytes, C groups | 0 |
| i64 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++, Zig | 4 |
| i64 | Firefox | pulse | tie | tie | uncertain | tie | tie | C bytes, C groups | 0 |
| i64 | Firefox | sparse | uncertain | tie | uncertain | uncertain | uncertain | C bytes, C select | 0 |
| i64 | WebKit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i64 | WebKit | edges | tie | tie | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i64 | WebKit | scattered | uncertain | lead | uncertain | uncertain | uncertain | C bytes, C select | 0 |
| i64 | WebKit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i64 | WebKit | invalid | tie | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++, Zig | 0 |
| i64 | WebKit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C++ | 0 |
| i64 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C select, C++ | 0 |

## Module size and generated instructions

Wasm gives the module size in bytes. V8 gives optimized instruction bytes in the batch function. WebKit counts conditional moves across that function. Empty cells indicate that no WebKit listing was collected.

| Program | i32 Wasm | i32 V8 | i32 WebKit | i64 Wasm | i64 V8 | i64 WebKit |
| --- | --- | --- | --- | --- | --- | --- |
| Prior | 1655 | 2052 | 8 | 1554 | 2044 | 8 |
| Grouped | 1472 | 1456 |  | 1372 | 1384 |  |
| Direct | 1651 | 2052 |  | 1550 | 2068 |  |
| Span | 1567 | 1668 |  | 1474 | 1604 |  |
| Index | 1523 | 1668 |  | 1434 | 1604 |  |
| Cache | 1563 | 1604 |  | 1470 | 1604 |  |
| Both | 1515 | 1604 |  | 1426 | 1604 |  |
| Slot | 1487 | 1604 |  | 1398 | 1604 |  |
| Scaled | 1485 | 1548 |  | 1396 | 1548 |  |
| Single | 1275 | 1616 |  | 1195 | 1620 |  |
| Long | 1485 | 1548 |  | 1396 | 1548 |  |
| Short | 1485 | 1548 |  | 1396 | 1548 |  |
| Quick | 1496 | 1548 |  | 1408 | 1548 |  |
| Steady | 1497 | 1548 |  | 1408 | 1548 |  |
| Twice | 1497 | 1548 |  | 1408 | 1548 |  |
| Early | 1496 | 1548 |  | 1408 | 1548 |  |
| Slop | 1480 | 1548 | 9 | 1392 | 1548 | 9 |
| C | 458 | 516 | 0 | 462 | 516 | 0 |
| C++ | 458 | 516 |  | 462 | 516 |  |
| Rust | 637 | 312 |  | 656 | 320 |  |
| Zig | 470 | 500 | 0 | 474 | 504 | 0 |
| AssemblyScript | 348 | 616 |  | 351 | 624 |  |
| C select | 454 | 596 | 2 | 463 | 608 | 2 |
| C groups | 1611 | 1884 | 8 | 1631 | 1952 | 8 |
| C bytes | 1301 | 1636 | 15 | 1317 | 1644 | 15 |

## Recorded conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The raw files include monitoring gaps. No external acceptance test ran.

| Raw samples | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [i32 probes](history/cursor/i32-probes.json) | 27 | 15 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 variants](history/cursor/i32-variants.json) | 27 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 retry](history/cursor/i32-retry.json) | 27 | 18 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 first](history/cursor/i32-first.json) | 27 | 133 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 second](history/cursor/i32-second.json) | 27 | 128 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 probes](history/cursor/i64-probes.json) | 27 | 25 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |
| [i64 variants](history/cursor/i64-variants.json) | 27 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 retry](history/cursor/i64-retry.json) | 27 | 28 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, memory_pressure_over_5pct |
| [i64 first](history/cursor/i64-first.json) | 27 | 291 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 second](history/cursor/i64-second.json) | 27 | 225 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds per prepared call

Each cell summarizes eight exploratory or fourteen final samples. B marks a second instance of the same module. Clang emitted identical modules for the original C and C++ loops.

### Probes run, forward order

| Width | Engine | Input | Prior | Direct | Span | Index | Cache | Both | C select | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.874 | 1.875 | 1.873 | 1.866 | 1.741 | 1.728 | 2.857 | 1.860 |
| i32 | Node | scattered | 3.738 | 3.224 | 2.980 | 2.947 | 2.973 | 2.965 | 2.913 | 3.736 |
| i32 | Node | edges | 1.951 | 1.955 | 2.078 | 2.093 | 1.961 | 1.979 | 2.914 | 1.953 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 2.500 | 3.500 | 3.000 | 4.500 | 4.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 4.000 | 4.000 | 4.500 | 4.000 | 4.500 | 5.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.500 | 4.000 |
| i64 | Node | valid | 1.876 | 1.898 | 1.940 | 1.860 | 1.869 | 1.844 | 2.919 | 1.892 |
| i64 | Node | scattered | 3.512 | 3.225 | 2.993 | 2.999 | 2.993 | 3.026 | 3.032 | 3.518 |
| i64 | Node | edges | 2.073 | 2.061 | 2.136 | 2.092 | 2.114 | 2.079 | 2.996 | 2.081 |
| i64 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 5.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 5.000 | 4.000 |

### Probes run, reverse order

| Width | Engine | Input | Prior | Direct | Span | Index | Cache | Both | C select | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.878 | 1.862 | 1.856 | 1.869 | 1.747 | 1.754 | 2.826 | 1.872 |
| i32 | Node | scattered | 3.616 | 3.164 | 2.911 | 2.939 | 2.844 | 2.896 | 2.818 | 3.635 |
| i32 | Node | edges | 1.860 | 1.887 | 2.017 | 2.038 | 1.887 | 1.889 | 2.840 | 1.868 |
| i32 | WebKit | valid | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 |
| i32 | WebKit | edges | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | Node | valid | 1.916 | 1.917 | 1.953 | 1.884 | 1.837 | 1.852 | 2.947 | 1.902 |
| i64 | Node | scattered | 3.520 | 3.219 | 3.000 | 2.965 | 3.030 | 2.973 | 2.970 | 3.470 |
| i64 | Node | edges | 2.039 | 2.008 | 2.121 | 2.056 | 2.041 | 2.038 | 2.986 | 2.011 |
| i64 | WebKit | valid | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 |
| i64 | WebKit | scattered | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |

### Variants run, forward order

| Width | Engine | Input | Both | Slot | Scaled | Single | Long | Short | C select | Both B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.958 | 1.879 | 1.949 | 1.984 | 2.023 | 1.954 | 3.391 | 2.005 |
| i32 | Node | scattered | 3.165 | 3.295 | 3.018 | 3.233 | 2.885 | 3.746 | 3.202 | 3.277 |
| i32 | Node | edges | 2.213 | 2.150 | 2.150 | 2.259 | 2.254 | 2.022 | 3.075 | 2.153 |
| i32 | Node | burst | 1.957 | 1.847 | 1.913 | 1.980 | 1.986 | 1.999 | 3.325 | 1.963 |
| i32 | Chromium | valid | 2.100 | 2.050 | 1.950 | 2.150 | 2.100 | 2.000 | 3.500 | 2.200 |
| i32 | Chromium | scattered | 3.400 | 3.550 | 3.300 | 3.550 | 2.950 | 4.000 | 3.350 | 3.600 |
| i32 | Chromium | edges | 2.000 | 2.150 | 2.100 | 2.150 | 2.050 | 2.100 | 3.100 | 2.100 |
| i32 | Chromium | burst | 2.000 | 2.150 | 1.900 | 1.900 | 1.950 | 1.950 | 3.250 | 2.050 |
| i64 | Node | valid | 2.007 | 2.153 | 2.010 | 1.988 | 2.035 | 1.987 | 3.210 | 2.091 |
| i64 | Node | scattered | 3.268 | 3.425 | 3.012 | 3.191 | 2.893 | 3.724 | 3.089 | 3.304 |
| i64 | Node | edges | 2.145 | 2.261 | 2.309 | 2.325 | 2.117 | 2.270 | 3.205 | 2.295 |
| i64 | Node | burst | 2.031 | 2.209 | 2.042 | 2.054 | 2.159 | 2.042 | 3.251 | 2.003 |
| i64 | Chromium | valid | 2.250 | 2.300 | 2.200 | 2.100 | 2.200 | 2.250 | 3.700 | 2.300 |
| i64 | Chromium | scattered | 3.000 | 3.050 | 2.750 | 2.950 | 2.650 | 3.450 | 2.900 | 3.000 |
| i64 | Chromium | edges | 2.200 | 2.200 | 2.300 | 2.150 | 2.200 | 2.300 | 3.200 | 2.250 |
| i64 | Chromium | burst | 1.950 | 2.000 | 2.000 | 1.900 | 2.000 | 2.000 | 3.200 | 2.000 |

### Variants run, reverse order

| Width | Engine | Input | Both | Slot | Scaled | Single | Long | Short | C select | Both B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.904 | 1.729 | 2.042 | 1.842 | 1.826 | 1.855 | 3.203 | 1.826 |
| i32 | Node | scattered | 3.410 | 3.367 | 3.032 | 3.415 | 3.093 | 3.827 | 3.168 | 3.079 |
| i32 | Node | edges | 2.133 | 1.994 | 1.979 | 2.142 | 2.071 | 2.101 | 3.114 | 2.118 |
| i32 | Node | burst | 1.850 | 1.978 | 2.117 | 2.061 | 2.017 | 1.992 | 3.242 | 1.947 |
| i32 | Chromium | valid | 1.900 | 1.900 | 1.850 | 1.800 | 1.850 | 1.800 | 3.000 | 1.900 |
| i32 | Chromium | scattered | 3.850 | 4.100 | 3.400 | 3.800 | 3.300 | 4.450 | 3.750 | 3.900 |
| i32 | Chromium | edges | 2.550 | 2.650 | 2.450 | 2.400 | 2.450 | 2.500 | 3.700 | 2.500 |
| i32 | Chromium | burst | 2.150 | 2.100 | 2.150 | 2.150 | 2.250 | 2.200 | 3.500 | 2.150 |
| i64 | Node | valid | 1.930 | 1.969 | 1.894 | 1.922 | 1.928 | 1.875 | 3.147 | 1.862 |
| i64 | Node | scattered | 3.060 | 3.186 | 2.931 | 3.068 | 2.648 | 3.642 | 3.236 | 3.221 |
| i64 | Node | edges | 2.137 | 2.226 | 2.148 | 2.097 | 2.116 | 2.071 | 3.091 | 2.099 |
| i64 | Node | burst | 2.000 | 2.139 | 1.961 | 1.996 | 2.003 | 2.031 | 3.270 | 2.079 |
| i64 | Chromium | valid | 2.000 | 2.200 | 2.000 | 1.950 | 1.900 | 1.950 | 3.400 | 2.000 |
| i64 | Chromium | scattered | 3.150 | 3.350 | 3.000 | 3.100 | 2.800 | 3.750 | 3.100 | 3.150 |
| i64 | Chromium | edges | 2.150 | 2.400 | 2.200 | 2.250 | 2.300 | 2.150 | 3.000 | 2.250 |
| i64 | Chromium | burst | 1.900 | 2.050 | 2.000 | 1.800 | 1.950 | 1.900 | 3.000 | 2.000 |

### Retry run, forward order

| Width | Engine | Input | Prior | Long | Quick | Steady | Twice | Early | C select | Long B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | scattered | 3.864 | 2.755 | 2.828 | 2.792 | 2.765 | 2.761 | 3.052 | 2.750 |
| i32 | Node | edges | 1.937 | 1.960 | 1.903 | 1.906 | 2.136 | 1.993 | 2.872 | 1.892 |
| i32 | Node | pulse | 2.170 | 2.262 | 1.871 | 1.897 | 1.876 | 1.889 | 3.035 | 2.300 |
| i32 | Node | sparse | 3.966 | 2.973 | 3.227 | 3.162 | 2.954 | 3.034 | 3.091 | 3.002 |
| i32 | Chromium | scattered | 3.900 | 2.800 | 2.800 | 2.800 | 2.800 | 2.800 | 3.000 | 2.800 |
| i32 | Chromium | edges | 2.000 | 2.000 | 2.000 | 2.100 | 2.300 | 2.100 | 3.000 | 2.050 |
| i32 | Chromium | pulse | 2.250 | 2.200 | 1.900 | 1.900 | 1.900 | 1.850 | 3.050 | 2.300 |
| i32 | Chromium | sparse | 4.000 | 2.900 | 3.300 | 3.200 | 3.000 | 2.950 | 3.100 | 2.900 |
| i64 | Node | scattered | 3.603 | 2.661 | 2.681 | 2.709 | 2.667 | 2.616 | 3.034 | 2.703 |
| i64 | Node | edges | 1.973 | 1.991 | 2.032 | 2.004 | 2.229 | 2.122 | 3.021 | 2.014 |
| i64 | Node | pulse | 2.105 | 2.244 | 1.876 | 1.880 | 1.881 | 1.901 | 2.929 | 2.222 |
| i64 | Node | sparse | 3.717 | 2.882 | 3.172 | 3.212 | 2.947 | 2.910 | 3.062 | 2.837 |
| i64 | Chromium | scattered | 3.800 | 2.750 | 2.800 | 2.850 | 2.850 | 2.800 | 3.200 | 2.800 |
| i64 | Chromium | edges | 2.100 | 2.050 | 2.100 | 2.100 | 2.350 | 2.150 | 3.150 | 2.100 |
| i64 | Chromium | pulse | 2.300 | 2.500 | 2.100 | 2.050 | 2.050 | 2.050 | 3.350 | 2.550 |
| i64 | Chromium | sparse | 4.050 | 2.900 | 3.350 | 3.200 | 3.000 | 3.050 | 3.100 | 3.000 |

### Retry run, reverse order

| Width | Engine | Input | Prior | Long | Quick | Steady | Twice | Early | C select | Long B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | scattered | 3.870 | 2.746 | 2.791 | 2.793 | 2.751 | 2.750 | 3.034 | 2.748 |
| i32 | Node | edges | 1.956 | 1.973 | 1.981 | 1.953 | 2.193 | 2.045 | 2.932 | 1.960 |
| i32 | Node | pulse | 2.178 | 2.273 | 1.849 | 1.869 | 1.867 | 1.851 | 3.002 | 2.264 |
| i32 | Node | sparse | 3.734 | 2.759 | 3.000 | 3.008 | 2.798 | 2.763 | 2.842 | 2.755 |
| i32 | Chromium | scattered | 4.200 | 2.850 | 2.850 | 2.950 | 2.850 | 2.850 | 3.100 | 2.800 |
| i32 | Chromium | edges | 2.000 | 1.900 | 1.900 | 1.900 | 2.200 | 2.000 | 2.850 | 1.900 |
| i32 | Chromium | pulse | 2.200 | 2.250 | 1.850 | 1.800 | 1.900 | 1.850 | 3.000 | 2.300 |
| i32 | Chromium | sparse | 3.900 | 2.900 | 3.200 | 3.200 | 2.900 | 3.050 | 3.000 | 2.950 |
| i64 | Node | scattered | 3.657 | 2.709 | 2.714 | 2.688 | 2.674 | 2.711 | 3.019 | 2.690 |
| i64 | Node | edges | 2.248 | 2.233 | 2.219 | 2.368 | 2.537 | 2.234 | 3.263 | 2.317 |
| i64 | Node | pulse | 2.080 | 2.233 | 1.853 | 1.887 | 1.861 | 1.866 | 3.181 | 2.214 |
| i64 | Node | sparse | 3.947 | 2.909 | 3.101 | 3.100 | 2.918 | 2.890 | 3.022 | 2.970 |
| i64 | Chromium | scattered | 3.650 | 2.700 | 2.750 | 2.700 | 2.700 | 2.700 | 3.100 | 2.700 |
| i64 | Chromium | edges | 2.200 | 2.150 | 2.150 | 2.050 | 2.300 | 2.200 | 3.100 | 2.100 |
| i64 | Chromium | pulse | 2.150 | 2.200 | 1.950 | 1.900 | 1.900 | 1.900 | 3.050 | 2.200 |
| i64 | Chromium | sparse | 3.900 | 3.050 | 3.300 | 3.150 | 3.050 | 3.000 | 3.100 | 2.900 |

### First run, forward order

| Width | Engine | Input | Slop | Prior | Grouped | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | Slop B | Prior B | C select B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.822 | 1.918 | 1.864 | 2.475 | 2.536 | 5.835 | 2.302 | 3.161 | 2.952 | 1.775 | 1.809 | 1.821 | 1.964 | 2.988 |
| i32 | Node | edges | 2.056 | 1.969 | 1.853 | 2.509 | 2.531 | 5.868 | 2.394 | 3.200 | 2.961 | 1.845 | 2.135 | 2.040 | 1.966 | 2.950 |
| i32 | Node | scattered | 2.709 | 3.816 | 5.440 | 6.119 | 6.059 | 8.401 | 6.016 | 6.904 | 3.037 | 3.543 | 2.935 | 2.694 | 3.861 | 3.034 |
| i32 | Node | burst | 1.787 | 1.916 | 1.956 | 2.395 | 2.435 | 5.763 | 2.247 | 3.639 | 2.928 | 1.772 | 1.767 | 1.784 | 1.918 | 3.000 |
| i32 | Node | invalid | 0.909 | 1.043 | 1.190 | 1.302 | 1.301 | 1.703 | 1.171 | 1.852 | 2.859 | 1.239 | 1.310 | 0.915 | 1.046 | 2.858 |
| i32 | Node | pulse | 1.797 | 2.112 | 1.943 | 2.405 | 2.475 | 5.770 | 2.255 | 3.120 | 2.927 | 1.940 | 1.791 | 1.799 | 2.140 | 2.930 |
| i32 | Node | sparse | 2.890 | 3.813 | 2.841 | 3.390 | 3.380 | 6.431 | 3.168 | 4.666 | 2.934 | 3.623 | 3.093 | 2.888 | 3.815 | 2.939 |
| i32 | Chromium | valid | 1.800 | 2.000 | 1.850 | 2.400 | 2.400 | 5.750 | 2.200 | 3.300 | 2.900 | 1.950 | 1.950 | 4.300 | 1.900 | 2.900 |
| i32 | Chromium | edges | 2.000 | 1.900 | 1.800 | 2.500 | 2.500 | 5.700 | 2.400 | 3.400 | 2.900 | 2.000 | 2.200 | 4.500 | 2.000 | 2.900 |
| i32 | Chromium | scattered | 2.800 | 3.900 | 5.700 | 6.000 | 6.050 | 8.900 | 6.050 | 7.200 | 3.000 | 3.600 | 3.050 | 2.850 | 3.850 | 3.000 |
| i32 | Chromium | burst | 1.800 | 2.000 | 2.200 | 2.400 | 2.450 | 5.900 | 2.300 | 3.400 | 2.900 | 2.000 | 1.950 | 4.500 | 2.000 | 2.950 |
| i32 | Chromium | invalid | 0.900 | 1.300 | 1.300 | 1.300 | 1.400 | 1.700 | 1.200 | 1.900 | 2.950 | 1.200 | 0.900 | 3.800 | 1.200 | 2.900 |
| i32 | Chromium | pulse | 1.900 | 2.100 | 2.200 | 2.350 | 2.400 | 5.950 | 2.300 | 3.400 | 3.000 | 2.200 | 2.000 | 4.450 | 2.200 | 3.000 |
| i32 | Chromium | sparse | 3.000 | 3.900 | 3.050 | 3.400 | 3.400 | 6.600 | 3.300 | 4.400 | 3.100 | 3.800 | 3.250 | 4.050 | 3.900 | 3.050 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 3.000 | 4.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | scattered | 3.000 | 4.000 | 5.500 | 6.000 | 6.500 | 9.000 | 7.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | invalid | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 | 1.500 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 3.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 6.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.500 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 5.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 8.500 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 7.000 | 6.500 | 7.000 | 11.000 | 8.000 | 9.000 | 5.000 | 6.000 | 5.000 | 4.000 | 5.500 | 5.000 |
| i32 | WebKit | burst | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 5.000 |
| i32 | WebKit | invalid | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 4.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 |
| i32 | WebKit | pulse | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.500 | 4.000 | 3.000 | 4.000 | 4.000 | 4.500 |
| i32 | WebKit | sparse | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 6.500 | 5.000 |
| i64 | Node | valid | 1.844 | 1.915 | 1.909 | 2.466 | 2.496 | 5.201 | 2.420 | 3.234 | 3.072 | 2.084 | 1.965 | 1.871 | 1.903 | 3.085 |
| i64 | Node | edges | 2.099 | 1.993 | 1.930 | 2.614 | 2.646 | 5.262 | 2.469 | 3.233 | 3.035 | 2.163 | 2.255 | 2.099 | 2.009 | 3.055 |
| i64 | Node | scattered | 2.681 | 3.666 | 5.600 | 5.913 | 5.843 | 8.237 | 5.951 | 7.106 | 3.072 | 3.524 | 3.103 | 2.661 | 3.649 | 3.050 |
| i64 | Node | burst | 1.842 | 1.912 | 2.166 | 2.433 | 2.475 | 5.071 | 2.400 | 3.167 | 2.982 | 2.075 | 1.952 | 1.866 | 1.932 | 3.034 |
| i64 | Node | invalid | 1.371 | 1.454 | 1.613 | 1.638 | 1.628 | 1.973 | 1.497 | 2.270 | 3.029 | 2.562 | 1.488 | 1.348 | 1.430 | 2.990 |
| i64 | Node | pulse | 1.919 | 2.129 | 2.225 | 2.494 | 2.493 | 5.188 | 2.487 | 3.268 | 3.065 | 2.231 | 2.028 | 1.944 | 2.130 | 3.090 |
| i64 | Node | sparse | 2.902 | 3.860 | 2.963 | 3.303 | 3.304 | 5.856 | 3.237 | 4.479 | 3.046 | 3.828 | 3.258 | 2.971 | 3.743 | 3.068 |
| i64 | Chromium | valid | 1.850 | 2.000 | 2.000 | 2.500 | 2.500 | 5.150 | 2.450 | 3.400 | 3.100 | 2.300 | 2.100 | 1.900 | 2.000 | 3.100 |
| i64 | Chromium | edges | 2.100 | 2.100 | 2.000 | 2.700 | 2.700 | 5.300 | 2.500 | 3.500 | 3.100 | 2.200 | 2.400 | 2.200 | 2.200 | 3.100 |
| i64 | Chromium | scattered | 2.700 | 3.700 | 5.600 | 6.000 | 6.100 | 8.400 | 6.150 | 7.400 | 3.100 | 3.600 | 3.250 | 2.700 | 3.700 | 3.100 |
| i64 | Chromium | burst | 1.900 | 2.000 | 2.200 | 2.450 | 2.450 | 5.100 | 2.450 | 3.400 | 3.050 | 2.400 | 2.000 | 1.900 | 2.050 | 3.000 |
| i64 | Chromium | invalid | 1.300 | 1.600 | 1.550 | 1.600 | 1.600 | 1.900 | 1.500 | 2.100 | 3.000 | 1.600 | 1.400 | 1.400 | 1.550 | 3.000 |
| i64 | Chromium | pulse | 1.900 | 2.200 | 2.350 | 2.500 | 2.550 | 5.250 | 2.500 | 3.500 | 3.100 | 2.550 | 2.100 | 1.950 | 2.200 | 3.200 |
| i64 | Chromium | sparse | 2.900 | 3.900 | 3.000 | 3.300 | 3.400 | 6.100 | 3.300 | 4.600 | 3.100 | 3.900 | 3.400 | 2.900 | 3.900 | 3.050 |
| i64 | Firefox | valid | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | scattered | 3.000 | 4.000 | 6.000 | 6.500 | 6.000 | 9.500 | 6.500 | 7.500 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | invalid | 2.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.500 | 1.000 | 1.500 | 3.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | valid | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 3.500 | 3.000 | 4.000 | 5.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.500 | 3.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.500 |
| i64 | WebKit | scattered | 3.000 | 4.000 | 6.500 | 6.000 | 6.000 | 11.000 | 8.000 | 8.000 | 4.500 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.000 | 3.500 | 4.000 | 5.000 |
| i64 | WebKit | invalid | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.500 | 3.000 | 5.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 5.000 |
| i64 | WebKit | sparse | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 6.000 | 5.000 |

### First run, reverse order

| Width | Engine | Input | Slop | Prior | Grouped | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | Slop B | Prior B | C select B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.799 | 1.924 | 1.878 | 2.432 | 2.467 | 5.876 | 2.285 | 3.163 | 2.957 | 1.790 | 1.774 | 1.789 | 1.941 | 2.966 |
| i32 | Node | edges | 2.029 | 1.985 | 1.887 | 2.523 | 2.525 | 5.869 | 2.413 | 3.125 | 2.959 | 1.879 | 2.113 | 2.029 | 1.952 | 2.937 |
| i32 | Node | scattered | 2.750 | 3.878 | 5.526 | 6.214 | 6.219 | 8.539 | 6.100 | 6.958 | 3.032 | 3.546 | 2.973 | 2.740 | 3.882 | 3.032 |
| i32 | Node | burst | 1.802 | 1.939 | 1.940 | 2.468 | 2.447 | 5.771 | 2.267 | 3.115 | 2.937 | 1.772 | 1.770 | 1.779 | 1.964 | 2.929 |
| i32 | Node | invalid | 0.937 | 1.063 | 1.222 | 1.332 | 1.333 | 1.747 | 1.205 | 1.889 | 2.917 | 1.272 | 1.352 | 0.937 | 1.063 | 2.933 |
| i32 | Node | pulse | 1.852 | 2.218 | 2.022 | 2.430 | 2.439 | 6.086 | 2.365 | 3.273 | 3.085 | 2.244 | 1.888 | 1.899 | 2.208 | 3.012 |
| i32 | Node | sparse | 2.883 | 3.891 | 2.869 | 3.376 | 3.369 | 6.477 | 3.214 | 4.821 | 2.943 | 3.680 | 3.179 | 2.911 | 3.840 | 2.942 |
| i32 | Chromium | valid | 1.700 | 2.200 | 1.800 | 2.400 | 2.400 | 5.900 | 2.300 | 3.400 | 2.950 | 2.150 | 2.100 | 1.700 | 2.000 | 3.000 |
| i32 | Chromium | edges | 2.000 | 2.200 | 1.900 | 2.500 | 2.500 | 5.900 | 2.400 | 3.500 | 3.000 | 2.000 | 2.200 | 2.050 | 2.000 | 3.000 |
| i32 | Chromium | scattered | 2.800 | 3.950 | 5.700 | 6.150 | 6.100 | 8.900 | 6.100 | 7.350 | 3.050 | 3.600 | 3.100 | 2.800 | 3.900 | 3.000 |
| i32 | Chromium | burst | 1.750 | 2.200 | 2.100 | 2.400 | 2.400 | 5.800 | 2.300 | 3.300 | 2.950 | 2.000 | 2.050 | 1.700 | 1.900 | 2.900 |
| i32 | Chromium | invalid | 0.900 | 1.250 | 1.400 | 1.300 | 1.300 | 1.700 | 1.200 | 1.800 | 2.900 | 1.200 | 0.950 | 0.950 | 1.200 | 2.900 |
| i32 | Chromium | pulse | 1.800 | 2.400 | 2.150 | 2.400 | 2.400 | 5.800 | 2.300 | 3.300 | 3.000 | 2.100 | 2.000 | 1.700 | 2.200 | 2.900 |
| i32 | Chromium | sparse | 2.950 | 4.200 | 3.000 | 3.400 | 3.400 | 6.450 | 3.200 | 4.450 | 2.950 | 3.700 | 3.200 | 2.950 | 3.800 | 2.900 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | scattered | 2.500 | 4.500 | 6.000 | 6.000 | 7.000 | 9.000 | 7.000 | 8.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | invalid | 1.000 | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 2.000 | 3.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 6.000 | 3.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 1.500 | 1.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | edges | 3.500 | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 4.000 | 5.000 | 7.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | burst | 3.000 | 4.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | invalid | 3.000 | 3.000 | 2.000 | 2.500 | 2.500 | 3.500 | 3.000 | 4.000 | 3.000 | 1.000 | 1.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | pulse | 3.000 | 4.000 | 3.500 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | sparse | 4.000 | 6.000 | 5.000 | 6.000 | 6.000 | 9.000 | 5.000 | 6.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 |
| i64 | Node | valid | 2.112 | 2.173 | 2.166 | 2.675 | 2.746 | 5.454 | 2.724 | 3.475 | 3.347 | 2.395 | 2.325 | 2.186 | 2.212 | 3.404 |
| i64 | Node | edges | 2.307 | 2.190 | 2.118 | 2.854 | 2.865 | 5.573 | 2.662 | 3.401 | 3.238 | 2.354 | 2.408 | 2.306 | 2.244 | 3.207 |
| i64 | Node | scattered | 2.963 | 4.084 | 6.183 | 6.466 | 6.456 | 9.160 | 6.694 | 8.146 | 3.490 | 3.938 | 3.417 | 2.951 | 4.007 | 3.426 |
| i64 | Node | burst | 2.048 | 2.014 | 2.353 | 2.530 | 2.679 | 5.517 | 2.649 | 3.796 | 3.234 | 2.368 | 2.170 | 1.976 | 2.004 | 3.231 |
| i64 | Node | invalid | 1.514 | 1.580 | 1.727 | 1.740 | 1.693 | 2.065 | 1.594 | 2.387 | 3.194 | 2.651 | 1.554 | 1.447 | 1.565 | 3.184 |
| i64 | Node | pulse | 2.126 | 2.392 | 2.380 | 2.714 | 2.784 | 5.501 | 2.735 | 3.624 | 3.372 | 2.579 | 2.210 | 2.162 | 2.358 | 3.304 |
| i64 | Node | sparse | 3.424 | 4.478 | 3.510 | 3.891 | 3.872 | 7.145 | 3.898 | 5.278 | 3.634 | 4.628 | 3.930 | 3.491 | 4.533 | 3.572 |
| i64 | Chromium | valid | 2.100 | 2.150 | 2.100 | 2.650 | 2.600 | 6.200 | 2.600 | 3.700 | 3.300 | 2.400 | 2.200 | 2.000 | 2.200 | 3.300 |
| i64 | Chromium | edges | 2.250 | 2.400 | 2.150 | 2.800 | 2.850 | 5.400 | 2.750 | 3.750 | 3.200 | 2.350 | 2.400 | 2.300 | 2.250 | 3.200 |
| i64 | Chromium | scattered | 2.750 | 3.900 | 5.800 | 6.100 | 6.050 | 8.100 | 6.600 | 7.800 | 3.150 | 3.650 | 3.200 | 2.900 | 3.950 | 3.200 |
| i64 | Chromium | burst | 1.950 | 2.100 | 2.300 | 2.500 | 2.550 | 5.100 | 2.500 | 3.400 | 3.200 | 2.350 | 2.050 | 2.000 | 2.100 | 3.000 |
| i64 | Chromium | invalid | 1.550 | 1.750 | 1.800 | 1.900 | 1.800 | 2.100 | 1.650 | 2.200 | 3.250 | 1.800 | 1.600 | 1.600 | 1.800 | 3.300 |
| i64 | Chromium | pulse | 2.000 | 2.350 | 2.350 | 2.750 | 2.800 | 5.900 | 2.900 | 3.700 | 3.300 | 2.550 | 2.200 | 2.000 | 2.400 | 3.300 |
| i64 | Chromium | sparse | 3.150 | 4.250 | 3.300 | 3.600 | 3.500 | 6.650 | 3.550 | 4.800 | 3.400 | 4.500 | 3.600 | 3.100 | 4.100 | 3.300 |
| i64 | Firefox | valid | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 8.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.500 | 5.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | scattered | 3.000 | 4.000 | 6.000 | 7.000 | 7.000 | 10.000 | 7.000 | 8.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.500 | 3.000 | 7.500 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.500 | 4.000 | 7.500 | 4.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 |
| i64 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 7.500 | 4.000 | 5.000 | 3.500 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 4.000 | 5.000 | 5.500 | 8.500 | 5.500 | 5.500 | 3.000 | 2.000 | 2.000 | 3.000 | 4.000 | 3.500 |
| i64 | WebKit | scattered | 4.000 | 5.000 | 8.000 | 9.000 | 8.500 | 12.000 | 8.000 | 9.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 4.000 |
| i64 | WebKit | burst | 3.000 | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 |
| i64 | WebKit | invalid | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.500 | 2.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | pulse | 3.000 | 4.000 | 4.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | WebKit | sparse | 5.000 | 6.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 |

### Second run, forward order

| Width | Engine | Input | Slop | Prior | Grouped | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | Slop B | Prior B | C select B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.712 | 1.856 | 1.774 | 2.314 | 2.361 | 5.536 | 2.175 | 3.023 | 2.791 | 1.710 | 1.719 | 1.721 | 1.871 | 2.840 |
| i32 | Node | edges | 2.016 | 1.945 | 1.855 | 2.488 | 2.462 | 5.759 | 2.364 | 3.114 | 2.931 | 1.832 | 2.088 | 2.020 | 1.946 | 2.932 |
| i32 | Node | scattered | 2.739 | 3.793 | 5.413 | 6.059 | 6.057 | 8.509 | 5.990 | 6.752 | 2.958 | 3.477 | 2.899 | 2.712 | 3.805 | 2.977 |
| i32 | Node | burst | 1.774 | 1.894 | 1.938 | 2.368 | 2.343 | 5.759 | 2.245 | 3.113 | 2.926 | 1.744 | 1.742 | 1.743 | 1.875 | 2.902 |
| i32 | Node | invalid | 0.915 | 1.052 | 1.190 | 1.299 | 1.301 | 1.698 | 1.168 | 1.873 | 2.843 | 1.228 | 1.322 | 0.904 | 1.047 | 2.855 |
| i32 | Node | pulse | 1.796 | 2.113 | 1.944 | 2.373 | 2.384 | 5.693 | 2.242 | 3.128 | 2.928 | 1.940 | 1.788 | 1.791 | 2.116 | 2.927 |
| i32 | Node | sparse | 2.789 | 3.713 | 2.804 | 3.331 | 3.294 | 6.368 | 3.095 | 4.572 | 2.855 | 3.547 | 3.101 | 2.809 | 3.699 | 2.852 |
| i32 | Chromium | valid | 1.800 | 2.000 | 1.800 | 2.400 | 2.400 | 5.700 | 2.300 | 3.300 | 2.900 | 2.000 | 2.000 | 1.900 | 2.000 | 3.000 |
| i32 | Chromium | edges | 2.000 | 1.950 | 1.850 | 2.500 | 2.450 | 5.700 | 2.400 | 3.400 | 2.850 | 2.100 | 2.200 | 2.050 | 1.900 | 2.800 |
| i32 | Chromium | scattered | 2.700 | 3.800 | 5.550 | 5.900 | 5.900 | 8.650 | 5.950 | 7.000 | 2.900 | 3.500 | 2.950 | 2.700 | 3.700 | 2.900 |
| i32 | Chromium | burst | 1.700 | 1.900 | 2.100 | 2.300 | 2.200 | 5.500 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.750 | 1.900 | 2.800 |
| i32 | Chromium | invalid | 0.900 | 1.100 | 1.250 | 1.300 | 1.300 | 1.700 | 1.200 | 1.800 | 2.700 | 1.200 | 0.900 | 1.200 | 1.100 | 2.800 |
| i32 | Chromium | pulse | 1.700 | 2.100 | 2.100 | 2.300 | 2.300 | 5.600 | 2.200 | 3.200 | 2.850 | 2.100 | 1.900 | 1.800 | 2.100 | 2.900 |
| i32 | Chromium | sparse | 2.800 | 3.700 | 2.900 | 3.200 | 3.200 | 6.200 | 3.100 | 4.300 | 2.800 | 3.600 | 3.100 | 3.000 | 3.800 | 2.850 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | scattered | 3.000 | 4.000 | 5.500 | 6.000 | 6.000 | 8.500 | 6.000 | 7.500 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | Firefox | burst | 1.500 | 1.500 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | invalid | 1.000 | 1.000 | 1.000 | 1.500 | 1.500 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 3.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 1.500 | 2.000 | 3.000 |
| i32 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 6.500 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | valid | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.500 | 4.000 | 4.000 | 3.000 | 4.000 | 5.000 |
| i32 | WebKit | edges | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 5.000 |
| i32 | WebKit | scattered | 3.500 | 4.000 | 7.000 | 6.000 | 6.000 | 11.000 | 8.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| i32 | WebKit | burst | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 5.000 |
| i32 | WebKit | invalid | 2.500 | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 1.000 | 2.000 | 3.000 | 2.000 | 5.000 |
| i32 | WebKit | pulse | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 8.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 |
| i32 | WebKit | sparse | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 9.000 | 6.000 | 6.000 | 5.000 | 5.000 | 5.000 | 4.000 | 5.500 | 4.000 |
| i64 | Node | valid | 1.990 | 2.072 | 2.124 | 2.624 | 2.647 | 5.483 | 2.644 | 3.480 | 3.280 | 2.259 | 2.118 | 1.986 | 2.099 | 3.235 |
| i64 | Node | edges | 2.417 | 2.260 | 2.332 | 2.993 | 3.002 | 6.125 | 2.765 | 3.758 | 3.554 | 2.493 | 2.616 | 2.301 | 2.275 | 3.417 |
| i64 | Node | scattered | 2.827 | 3.789 | 5.783 | 6.276 | 6.055 | 8.411 | 6.152 | 7.179 | 3.181 | 3.684 | 3.164 | 2.705 | 3.880 | 3.144 |
| i64 | Node | burst | 1.954 | 2.010 | 2.247 | 2.622 | 2.570 | 5.338 | 2.573 | 3.361 | 3.236 | 2.218 | 2.098 | 1.945 | 2.053 | 3.191 |
| i64 | Node | invalid | 1.403 | 1.577 | 1.628 | 1.703 | 1.759 | 2.039 | 1.611 | 2.380 | 3.252 | 2.734 | 1.599 | 1.423 | 1.578 | 3.099 |
| i64 | Node | pulse | 1.938 | 2.172 | 2.202 | 2.473 | 2.521 | 5.813 | 2.434 | 3.327 | 3.041 | 2.230 | 2.014 | 1.881 | 2.104 | 3.095 |
| i64 | Node | sparse | 3.170 | 4.113 | 3.198 | 3.665 | 3.533 | 6.367 | 3.524 | 5.067 | 3.243 | 4.191 | 3.665 | 3.104 | 4.154 | 3.250 |
| i64 | Chromium | valid | 2.050 | 2.150 | 2.100 | 2.700 | 2.700 | 5.550 | 2.600 | 3.700 | 3.300 | 2.500 | 2.200 | 2.000 | 2.200 | 3.300 |
| i64 | Chromium | edges | 2.450 | 2.350 | 2.150 | 3.100 | 3.000 | 6.450 | 2.900 | 4.050 | 3.500 | 2.500 | 2.650 | 2.400 | 2.450 | 3.550 |
| i64 | Chromium | scattered | 2.700 | 3.800 | 5.800 | 6.450 | 6.300 | 8.700 | 6.300 | 7.550 | 3.300 | 3.800 | 3.300 | 2.800 | 3.750 | 3.100 |
| i64 | Chromium | burst | 1.900 | 2.000 | 2.200 | 2.400 | 2.400 | 5.800 | 2.400 | 3.300 | 3.000 | 2.350 | 2.000 | 1.900 | 1.950 | 3.100 |
| i64 | Chromium | invalid | 1.500 | 1.700 | 1.600 | 1.650 | 1.700 | 2.000 | 1.550 | 2.200 | 3.100 | 1.700 | 1.450 | 1.400 | 1.700 | 3.100 |
| i64 | Chromium | pulse | 2.000 | 2.250 | 2.300 | 2.600 | 2.600 | 5.300 | 2.500 | 3.600 | 3.200 | 2.450 | 2.150 | 1.900 | 2.300 | 3.200 |
| i64 | Chromium | sparse | 3.000 | 3.900 | 3.100 | 3.350 | 3.400 | 6.200 | 3.400 | 4.900 | 3.100 | 4.000 | 3.300 | 2.950 | 3.900 | 3.100 |
| i64 | Firefox | valid | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 7.000 | 4.000 | 3.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | scattered | 3.000 | 4.000 | 6.000 | 7.000 | 6.000 | 10.000 | 7.000 | 7.000 | 3.000 | 4.000 | 3.500 | 3.000 | 4.000 | 3.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.000 | 1.500 | 1.000 | 1.000 | 2.000 | 3.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.500 | 3.500 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | valid | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 8.500 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 4.000 | 5.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 9.000 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 | 5.000 |
| i64 | WebKit | scattered | 4.000 | 4.500 | 7.000 | 7.000 | 7.000 | 12.000 | 9.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.500 | 5.000 |
| i64 | WebKit | burst | 3.000 | 3.500 | 3.000 | 3.500 | 4.000 | 9.000 | 6.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | invalid | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 9.000 | 5.000 | 5.500 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | sparse | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 9.000 | 6.000 | 6.000 | 5.000 | 6.000 | 5.000 | 4.500 | 6.000 | 5.000 |

### Second run, reverse order

| Width | Engine | Input | Slop | Prior | Grouped | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | Slop B | Prior B | C select B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.747 | 1.898 | 1.804 | 2.398 | 2.414 | 5.603 | 2.189 | 3.099 | 2.865 | 1.756 | 1.737 | 1.749 | 1.872 | 2.868 |
| i32 | Node | edges | 2.023 | 1.941 | 1.844 | 2.499 | 2.526 | 5.674 | 2.494 | 3.141 | 2.886 | 1.825 | 2.133 | 2.076 | 1.982 | 2.990 |
| i32 | Node | scattered | 2.958 | 4.006 | 5.833 | 6.206 | 6.343 | 8.944 | 6.480 | 7.118 | 3.302 | 3.885 | 3.304 | 3.074 | 4.284 | 3.342 |
| i32 | Node | burst | 1.772 | 1.925 | 1.995 | 2.473 | 2.363 | 5.710 | 2.280 | 3.209 | 2.988 | 2.048 | 1.755 | 1.777 | 1.925 | 2.927 |
| i32 | Node | invalid | 0.901 | 1.018 | 1.142 | 1.256 | 1.257 | 1.639 | 1.143 | 1.795 | 2.752 | 1.208 | 1.220 | 0.900 | 1.018 | 2.771 |
| i32 | Node | pulse | 1.747 | 2.043 | 1.879 | 2.390 | 2.346 | 5.524 | 2.173 | 3.024 | 2.820 | 1.877 | 1.733 | 1.736 | 2.040 | 2.819 |
| i32 | Node | sparse | 2.784 | 3.666 | 2.744 | 3.223 | 3.230 | 6.149 | 3.056 | 4.139 | 2.817 | 3.490 | 2.992 | 2.767 | 3.662 | 2.831 |
| i32 | Chromium | valid | 1.650 | 2.100 | 1.750 | 2.300 | 2.350 | 5.600 | 2.200 | 3.200 | 2.800 | 1.900 | 1.950 | 1.700 | 1.850 | 2.800 |
| i32 | Chromium | edges | 2.000 | 2.100 | 1.800 | 2.350 | 2.400 | 5.500 | 2.350 | 3.300 | 2.800 | 1.900 | 2.100 | 2.000 | 1.900 | 2.900 |
| i32 | Chromium | scattered | 2.650 | 3.700 | 5.350 | 5.800 | 5.800 | 8.400 | 5.750 | 6.800 | 2.900 | 3.400 | 2.900 | 2.600 | 3.700 | 2.850 |
| i32 | Chromium | burst | 1.700 | 2.100 | 2.100 | 2.300 | 2.300 | 5.550 | 2.200 | 3.200 | 2.850 | 1.900 | 1.900 | 1.700 | 1.900 | 2.800 |
| i32 | Chromium | invalid | 1.000 | 1.200 | 1.300 | 1.300 | 1.300 | 1.650 | 1.150 | 1.800 | 2.800 | 1.200 | 1.000 | 0.900 | 1.200 | 2.700 |
| i32 | Chromium | pulse | 1.700 | 2.200 | 2.100 | 2.400 | 2.350 | 5.600 | 2.200 | 3.200 | 2.850 | 2.000 | 1.900 | 1.700 | 2.050 | 2.800 |
| i32 | Chromium | sparse | 2.850 | 4.100 | 2.900 | 3.300 | 3.200 | 6.200 | 3.100 | 4.350 | 2.800 | 3.650 | 3.100 | 2.800 | 3.700 | 2.800 |
| i32 | Firefox | valid | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 5.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | scattered | 3.000 | 4.000 | 6.000 | 6.000 | 6.000 | 9.000 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | invalid | 1.000 | 2.000 | 1.000 | 2.000 | 1.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 3.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i32 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 6.500 | 4.000 | 5.000 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 1.500 | 1.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | edges | 3.500 | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 4.000 | 5.000 | 7.000 | 8.000 | 8.000 | 11.000 | 7.000 | 8.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | burst | 3.000 | 4.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i32 | WebKit | invalid | 3.000 | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 | 1.000 | 2.000 | 2.000 | 3.000 |
| i32 | WebKit | pulse | 3.500 | 4.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 1.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | sparse | 4.000 | 6.000 | 5.000 | 5.500 | 6.000 | 9.000 | 5.500 | 6.000 | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 |
| i64 | Node | valid | 1.776 | 1.840 | 1.828 | 2.344 | 2.376 | 4.941 | 2.323 | 3.089 | 2.919 | 2.009 | 1.895 | 1.784 | 1.833 | 2.932 |
| i64 | Node | edges | 2.040 | 1.922 | 1.859 | 2.538 | 2.540 | 5.067 | 2.405 | 3.104 | 2.969 | 2.111 | 2.192 | 2.011 | 1.944 | 2.934 |
| i64 | Node | scattered | 2.683 | 3.636 | 5.530 | 5.943 | 5.950 | 8.169 | 5.917 | 7.056 | 3.040 | 3.565 | 3.127 | 2.687 | 3.653 | 3.098 |
| i64 | Node | burst | 1.837 | 1.920 | 2.156 | 2.440 | 2.470 | 5.071 | 2.423 | 3.202 | 3.034 | 2.088 | 1.978 | 1.885 | 1.920 | 3.059 |
| i64 | Node | invalid | 1.290 | 1.457 | 1.558 | 1.578 | 1.585 | 1.916 | 1.520 | 2.222 | 2.967 | 2.557 | 1.468 | 1.365 | 1.430 | 2.976 |
| i64 | Node | pulse | 1.874 | 2.084 | 2.186 | 2.437 | 2.425 | 5.100 | 2.425 | 3.185 | 2.998 | 2.197 | 1.962 | 1.870 | 2.102 | 3.002 |
| i64 | Node | sparse | 2.961 | 3.865 | 2.994 | 3.316 | 3.315 | 6.023 | 3.259 | 4.536 | 3.056 | 3.871 | 3.311 | 2.956 | 3.822 | 3.074 |
| i64 | Chromium | valid | 1.800 | 1.900 | 1.900 | 2.400 | 2.400 | 5.100 | 2.400 | 3.400 | 3.000 | 2.250 | 2.000 | 1.800 | 1.900 | 3.000 |
| i64 | Chromium | edges | 2.250 | 2.200 | 2.000 | 2.700 | 2.700 | 5.650 | 2.650 | 3.500 | 3.150 | 2.250 | 2.400 | 2.150 | 2.200 | 3.100 |
| i64 | Chromium | scattered | 2.800 | 3.800 | 5.800 | 6.300 | 6.300 | 8.500 | 6.300 | 7.700 | 3.250 | 3.800 | 3.250 | 2.800 | 3.800 | 3.250 |
| i64 | Chromium | burst | 2.100 | 2.200 | 2.400 | 2.650 | 2.700 | 5.500 | 2.700 | 3.700 | 3.300 | 2.550 | 2.150 | 2.050 | 2.200 | 3.300 |
| i64 | Chromium | invalid | 1.450 | 1.700 | 1.600 | 1.700 | 1.650 | 2.000 | 1.500 | 2.100 | 3.050 | 1.700 | 1.450 | 1.500 | 1.700 | 3.100 |
| i64 | Chromium | pulse | 2.000 | 2.300 | 2.300 | 2.600 | 2.550 | 5.300 | 2.600 | 3.600 | 3.200 | 2.550 | 2.100 | 1.900 | 2.300 | 3.200 |
| i64 | Chromium | sparse | 3.000 | 4.100 | 3.050 | 3.400 | 3.400 | 6.200 | 3.400 | 4.600 | 3.150 | 4.050 | 3.400 | 3.000 | 4.100 | 3.200 |
| i64 | Firefox | valid | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | scattered | 3.000 | 4.000 | 6.000 | 7.000 | 6.500 | 10.000 | 7.000 | 8.000 | 3.000 | 3.500 | 4.000 | 3.000 | 4.000 | 3.500 |
| i64 | Firefox | burst | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.500 | 3.000 | 2.000 | 1.500 | 1.500 | 2.000 | 3.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 4.000 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 |
| i64 | Firefox | sparse | 3.000 | 4.000 | 3.000 | 4.000 | 4.000 | 8.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 4.000 | 4.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 4.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | scattered | 4.000 | 5.000 | 8.000 | 8.000 | 8.000 | 12.000 | 8.000 | 9.000 | 3.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | burst | 3.500 | 4.000 | 4.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.500 | 3.000 | 3.000 |
| i64 | WebKit | invalid | 3.000 | 3.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | WebKit | pulse | 3.000 | 4.000 | 3.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | WebKit | sparse | 4.500 | 6.000 | 4.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 3.000 | 4.000 | 3.000 | 3.000 | 5.000 | 3.000 |

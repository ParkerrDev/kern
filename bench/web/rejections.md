# Checking runs of rejected readings

When every reading was −1, Metal Lang’s i32 [rolling sum](../../docs/web/rolling.kn) took **48.3% to 51.6% less time on Node** and **50.0% to 54.5% less on Chromium** than [f713299](cursor.md). Against the fastest peer both results were uncertain. When every reading was too high instead, Metal Lang led the fastest peer on Node and tied it on Chromium.

On the seven earlier inputs Metal Lang recorded 10 leads, three ties, 43 uncertain comparisons and no losses against the expanded field. Both previous losses are now uncertain. Node i32 took 11.6% to 14.3% less time on clustered errors than f713299. It was faster than C groups in all four schedules, but the difference did not always exceed control variation. WebKit i32 on all −1 had 40 zero samples. Node i64 took 0.2% to 4.3% longer than f713299 on scattered errors, also uncertain.

Across all nine inputs Metal Lang recorded **11 leads, four ties, 52 uncertain comparisons and five losses**. All five losses came from Intervals, a held-out pattern of 19 rejected readings followed by 18 valid ones. Against the fastest peer, Metal Lang took 34.5% to 42.8% longer on Node i32 and 28.2% to 39.1% longer on Chromium i32. Firefox i32 took 3 ms against 2 ms in every schedule. The i64 losses ranged from 18.2% to 24.0% across Node and Chromium. C groups or Zig set the fastest time in those i64 cases.

## What changed

Metal Lang’s [rolling sum](../../docs/web/rolling.kn) accepts values from 0 to 65,535. Each accepted value replaces the oldest of 64 cells. A rejection returns −1 and leaves the cells, sum and cursor alone.

The [batch compiler](../../src/wasm_batch.s) already tested four readings together. If their OR fits, all four fit. If their AND exceeds the limit, all four fail. The previous version kept a byte offset only while processing mixed groups. Metal Lang now converts the cursor once on entry to the grouped loop and back before the tail. For four valid inputs it addresses the private eight-byte cells at offsets of 0, 8, 16 and 24 bytes from that cursor, applying the scaled window mask. Each write still precedes the next read, even for windows with fewer than four cells.

The [grouped C loop](window.c.in) gave a clue about rejected groups. Clang combined four i32 results into two i64 stores. In the previous [WebKit listings](history/cursor/webkit.json.gz), C groups writes two words at a time while Metal Lang writes one. Metal Lang now repeats the exact 32-bit rejection value in both halves of each store. After a proven rejection of four readings, the loop checks another 32 bytes at a time. It ANDs four 64-bit loads. For i32 it folds the upper and lower halves together before sign extension. If the original comparison proves every reading fails, four stores complete that block. Otherwise the ordinary four-reading test resumes at the same position.

The check stops at the rounded end of the input. It never consumes a partial group or updates the mixed-group counter. The [4, 16 and 1,024 row retry policy](cursor.md) stays in place. The compiler still requires a complete match for the method and proofs of the cursor and result bounds. The default SDK loop is unchanged.

The [Lean lemmas](../../proofs/WasmChunks.lean) cover byte arithmetic, the packed lower bound, signed rejection values and the extra 32-byte access. [Execution tests](../../tests/wasm.mjs) compare all cells and the entire public memory with a reference, including a single valid value in each lane near the page boundary. [Browser tests](../../tests/wasm_browser.py) compare separate input and output with scalar calls across long rejection runs.

## Which alternatives worked

The [store probes](reject_probes.py) start from [f713299](cursor.md), labelled Prior. Pair combines i32 stores and reverses store order at both widths. Run and Eight also check four or eight more readings at a time. Fill and Sixteen scan four or sixteen readings per step, then use one `memory.fill` for the run of −1 results. In the reverse Node schedule on all high values, Eight took 0.467 ms against Prior’s 0.900 ms for i32. For i64, Run took 1.051 ms, Prior 1.197 ms and Fill 1.666 ms. The compiler checks 32 bytes at either width.

The [cursor probes](reject_variants.py) add the byte cursor to those choices. Byte keeps the previous retry policy. Short checks only four readings on each of the first two inconclusive groups before a long span on the third. Loop and Inline use a branch per reading for those first two groups, either in a loop or with saved inputs. Twice starts the long span on the second group. In the forward Node i32 schedule, Inline took 1.459 ms against Byte’s 1.722 ms on clustered errors, but 1.966 ms against 1.442 ms on mixed bursts.

The [retry probes](reject_retry.py) try a short span before a long one. First branches per reading on the first mixed group, Staged on the first two. Third also delays the short span to the third group and the long one to the fourth. Later uses those thresholds with conditional updates throughout. In the forward Node i32 schedule, Third took 1.495 ms against Byte’s 1.715 ms on clustered errors but 3.244 ms against 2.702 ms on sparse ones. Metal Lang uses Byte. Its i64 binary matches that probe exactly. WABT places the i32 custom section after the code in the probe. The i32 sizes, decoded batch instructions and optimized V8 listings match.

## Comparison

The previous eight peers include the original C, C++, Rust, Zig and AssemblyScript loops plus C select, C groups and C bytes. All eight and Prior match their earlier binaries and V8 listings. The new [C runs](reject.c.in) uses the same byte cursor, 32-byte check and retry policy as Metal Lang. It uses fixed-size copies for 64-bit loads and a 32-byte fill for the outputs. Clang at `-O3` emits four i64 stores for that fill. C uses one memory and native-width private cells. Metal Lang keeps public data in a separate memory and always uses eight-byte private cells.

C groups handles each of the first two mixed groups with individual branches. Metal Lang can instead run all the way to the next multiple of 16 on the second group. On Intervals that can skip the valid group which would reset the miss counter, sending Metal Lang into a much longer stretch of individual checks. The [model](reject_report.py) counts these stretches below. The [Zig loop](carry.zig.in) calls [push](events.zig) on every reading. In the i64 Wasm a single unsigned comparison skips the cell update on rejection. V8 repeats that test across multiple readings in the optimized loop.

In the i32 [optimized V8 code](history/rejections/code.json.gz), both Metal Lang and C runs use a right shift by 32, a bitwise AND and four 64-bit stores. V8 also emits extra loads at offsets 8, 16 and 24 in Metal Lang’s check. Metal Lang’s optimized batch grew from 1,548 to 2,000 instruction bytes at both widths. Its Wasm modules grew by 74 bytes for i32 and 80 for i64. The [WebKit archive](history/rejections/webkit.json.gz) covers eight programs at each width. The timings do not isolate the effects of individual instructions.

## Measurement and scoring

Each timed call processes 2,097,155 signed readings in place. The [driver](rolling.js) resets state and copies input before starting the timer. It checks every output, a 16-byte guard and the most recent 64 cells after each call. Every instance gets two warmups. Startup, copying and worker delivery are outside the measurements.

The [first seven inputs](cursor.md) repeat the previous distributions. Invalid is entirely −1. Above replaces every value with a seeded integer from 65,536 to 131,071. Intervals uses the same high values for the first 19 of each 37 readings, then 18 valid readings. It rejects 1,076,920 values. This input was held out of the probes. An [independent implementation](test_reject_runs.py) verifies both new reference hashes and counts.

Each program occupies every timing position once in a schedule. The reverse schedule also reverses creation, input and engine order. The second run reverses width order. Within each schedule a lead or loss must exceed the largest median gap between duplicate instances of Metal Lang, Prior, C runs or the identical C and C++ binaries. A tie requires equal medians. All four schedules must agree. Any zero sample makes the entire case uncertain. The fastest peer can change each time.

The archive contains 62,592 timings in 4,800 rounds. The 768 exploratory rounds do not count toward scores. The other 4,032 rounds cover nine inputs, two widths, four engines and four schedules. Firefox recorded 242 zero samples and WebKit 72 across the scored rounds, affecting 12 cases. The unscored WebKit probes had another 21. The monitor flagged CPU and I/O pressure and increased throttle counters. These observations cover one loaded x86-64 host. Other processors, other input distributions and end-to-end applications remain untested.

## Reproduce

Use the commit introducing this report. The [manifest](history/rejections/SHA256SUMS) covers every raw schedule, the build records and both sets of optimized listings. The [recorded tools](history/rejections/builds.json), Rust’s wasm32-unknown-unknown target and [browser prerequisites](README.md) are needed for a full rebuild. Replay needs Python.

The [native scan change](https://github.com/ParkerrDev/metal-lang/commit/f18a932e60916eba76e9451cdd0e38318934a410) landed during timing. Rebuilding with that change produced byte-identical default and optimized modules at both widths. The Metal Lang help text also matched. Compiler hashes use GNU Binutils 2.47 `objcopy --strip-debug`. To reproduce the timing compiler, use this report’s `src/wasm.s` and `src/wasm_batch.s` on [f713299](https://github.com/ParkerrDev/metal-lang/commit/f7132998f7d080f2c5d05636ebc62eaf4a0dd47c).

| Artifact | SHA-256 |
| --- | --- |
| Compiler used to build timed modules, stripped | `2ae8496210b918d4b85b7b396bc442ed4ad29a0e8db069cd959f258da7111564` |
| Compiler after integrating f18a932, stripped | `4fcd6ef15d5612d9f824688679900f7e32b472460b6c29fcfa677d1fe1c4b0ae` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/reject_report.py
python3 bench/web/test_reject_runs.py
make -j1 slop
root=build/web-bench
for pair in rolling/58a6239 window/2932f27 cursor/ada4f07 rejections/f713299; do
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
python3 bench/web/reject_runs.py
python3 bench/web/reject_report.py --rebuilt
```

The rolling, window and cursor builders supply the previous competitors. The [last builder](reject_runs.py) compiles C runs, the probes and the Metal Lang programs. It saves WABT disassembly, Clang assembly for the new peer and optimized Node listings. A clean rebuild initially differed at one process address in each Fill and Sixteen listing. The [report](reject_report.py) now labels the randomized page of the V8 `memory.fill` helper, keeping the page offset, call sequence and instruction positions. The timed binaries and raw samples are unchanged. Capture WebKit in a separate run with concurrent compilation disabled. The [reader](window_listing.py) records relative branch targets and replaces process-local pointers with labels.

```sh
python3 bench/web/window_webkit.py build/web-bench/rejections Prior Metal Lang C Zig 'C select' 'C groups' 'C bytes' 'C runs'
python3 bench/web/reject_report.py --rebuilt --webkit
```

For new timings use fresh trial directories, an available CPU and a second CPU for the observer. Keep the original archive for comparison.

```sh
cpu=27
python3 bench/web/reject_probes.py --cpu "$cpu"
python3 bench/web/reject_variants.py --cpu "$cpu"
python3 bench/web/reject_retry.py --cpu "$cpu"
python3 bench/web/reject_runs.py --trial first --cpu "$cpu"
python3 bench/web/reject_runs.py --trial second --cpu "$cpu"
python3 bench/web/reject_report.py --archive --input build/web-bench/rejections/new --rebuilt --webkit
```

<!-- rejection results -->

## Why intervals differ

Across 2,097,152 complete rows, a model of the two retry policies sends 1,575,580 readings through individual checks in Slop and 340,080 in C groups. Slop starts 2,048 long spans. C groups starts 0. The model omits the three tail readings. These counts follow from the input pattern.

## Results across 72 cases

| Inputs | Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- | --- |
| First seven | f713299 | 12 | 4 | 40 | 0 |
| First seven | C groups | 25 | 1 | 30 | 0 |
| First seven | C runs | 14 | 1 | 41 | 0 |
| First seven | Previous peers | 21 | 4 | 31 | 0 |
| First seven | All peers | 10 | 3 | 43 | 0 |
| All nine | f713299 | 15 | 6 | 51 | 0 |
| All nine | C groups | 29 | 1 | 37 | 5 |
| All nine | C runs | 19 | 2 | 51 | 0 |
| All nine | Previous peers | 25 | 4 | 38 | 5 |
| All nine | All peers | 11 | 4 | 52 | 5 |

| Width | Engine | Input | f713299 | C groups | C runs | Previous peers | All peers | Fastest peer at least once | Zero samples |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Node | edges | lead | uncertain | lead | uncertain | uncertain | C groups | 0 |
| i32 | Node | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i32 | Node | burst | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Node | invalid | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Node | pulse | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Node | sparse | lead | lead | lead | lead | lead | C select | 0 |
| i32 | Node | above | lead | lead | lead | lead | lead | C runs | 0 |
| i32 | Node | intervals | uncertain | loss | lead | loss | loss | C groups | 0 |
| i32 | Chromium | valid | uncertain | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Chromium | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C groups, C runs | 0 |
| i32 | Chromium | scattered | uncertain | lead | lead | uncertain | uncertain | C bytes, C select | 0 |
| i32 | Chromium | burst | uncertain | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Chromium | invalid | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i32 | Chromium | pulse | uncertain | lead | uncertain | uncertain | uncertain | C runs | 0 |
| i32 | Chromium | sparse | uncertain | lead | lead | uncertain | uncertain | C select | 0 |
| i32 | Chromium | above | lead | lead | tie | lead | tie | C runs | 0 |
| i32 | Chromium | intervals | uncertain | loss | lead | loss | loss | C groups | 0 |
| i32 | Firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 2 |
| i32 | Firefox | edges | uncertain | tie | tie | tie | tie | C bytes, C groups, C runs | 0 |
| i32 | Firefox | scattered | uncertain | uncertain | uncertain | tie | uncertain | C bytes, C groups, C runs, C select | 0 |
| i32 | Firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 1 |
| i32 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 102 |
| i32 | Firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 1 |
| i32 | Firefox | sparse | tie | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs, C select | 0 |
| i32 | Firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C runs | 105 |
| i32 | Firefox | intervals | tie | loss | uncertain | loss | loss | C groups, C++ | 0 |
| i32 | WebKit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i32 | WebKit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, Zig | 0 |
| i32 | WebKit | scattered | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C runs, C select | 0 |
| i32 | WebKit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i32 | WebKit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 40 |
| i32 | WebKit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i32 | WebKit | sparse | tie | uncertain | uncertain | uncertain | uncertain | C, C bytes, C runs, C++, Zig | 0 |
| i32 | WebKit | above | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 32 |
| i32 | WebKit | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i64 | Node | valid | lead | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | edges | lead | lead | lead | lead | lead | C groups, C runs | 0 |
| i64 | Node | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Node | burst | lead | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | invalid | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i64 | Node | pulse | lead | lead | lead | lead | lead | C runs | 0 |
| i64 | Node | sparse | uncertain | lead | lead | lead | lead | C select | 0 |
| i64 | Node | above | lead | lead | uncertain | lead | uncertain | C runs | 0 |
| i64 | Node | intervals | uncertain | loss | lead | loss | loss | C groups, Zig | 0 |
| i64 | Chromium | valid | uncertain | lead | uncertain | uncertain | uncertain | C runs | 0 |
| i64 | Chromium | edges | uncertain | uncertain | lead | uncertain | uncertain | C groups | 0 |
| i64 | Chromium | scattered | uncertain | lead | lead | lead | lead | C bytes, C select | 0 |
| i64 | Chromium | burst | uncertain | lead | uncertain | lead | uncertain | C runs | 0 |
| i64 | Chromium | invalid | uncertain | lead | uncertain | lead | uncertain | C runs | 0 |
| i64 | Chromium | pulse | uncertain | lead | uncertain | lead | uncertain | C runs | 0 |
| i64 | Chromium | sparse | uncertain | lead | lead | lead | lead | C select | 0 |
| i64 | Chromium | above | uncertain | lead | uncertain | lead | uncertain | C runs | 0 |
| i64 | Chromium | intervals | uncertain | loss | lead | loss | loss | C groups, Zig | 0 |
| i64 | Firefox | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 1 |
| i64 | Firefox | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 1 |
| i64 | Firefox | scattered | tie | uncertain | uncertain | tie | tie | C bytes, C groups, C runs, C select | 0 |
| i64 | Firefox | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 1 |
| i64 | Firefox | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 13 |
| i64 | Firefox | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 0 |
| i64 | Firefox | sparse | tie | uncertain | uncertain | tie | tie | C groups, C runs, C select | 0 |
| i64 | Firefox | above | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C groups, C runs | 15 |
| i64 | Firefox | intervals | uncertain | uncertain | uncertain | uncertain | uncertain | C groups | 0 |
| i64 | WebKit | valid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i64 | WebKit | edges | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i64 | WebKit | scattered | uncertain | uncertain | uncertain | uncertain | uncertain | C bytes, C runs, C select | 0 |
| i64 | WebKit | burst | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i64 | WebKit | invalid | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Rust, Zig | 0 |
| i64 | WebKit | pulse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Zig | 0 |
| i64 | WebKit | sparse | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C runs, C++, Zig | 0 |
| i64 | WebKit | above | uncertain | uncertain | uncertain | uncertain | uncertain | C, C bytes, C groups, C runs, C++, Rust | 0 |
| i64 | WebKit | intervals | tie | uncertain | uncertain | uncertain | uncertain | C, C groups, C++, Zig | 0 |

## Module size and generated instructions

Wasm gives the module size in bytes. V8 gives optimized instruction bytes in the batch function. WebKit counts conditional moves across that function. Empty cells indicate that no WebKit listing was collected.

| Program | i32 Wasm | i32 V8 | i32 WebKit | i64 Wasm | i64 V8 | i64 WebKit |
| --- | --- | --- | --- | --- | --- | --- |
| Prior | 1480 | 1548 | 9 | 1392 | 1548 | 9 |
| Pair | 1464 | 1548 |  | 1392 | 1548 |  |
| Run | 1536 | 2000 |  | 1484 | 2000 |  |
| Eight | 1566 | 2064 |  | 1546 | 1864 |  |
| Fill | 1520 | 2084 |  | 1436 | 2156 |  |
| Sixteen | 1564 | 2212 |  | 1522 | 2084 |  |
| Byte | 1554 | 2000 |  | 1472 | 2000 |  |
| Short | 1543 | 2000 |  | 1460 | 2000 |  |
| Loop | 1627 | 2388 |  | 1541 | 2400 |  |
| Inline | 1781 | 2192 |  | 1686 | 2200 |  |
| Twice | 1627 | 2388 |  | 1541 | 2400 |  |
| First | 1653 | 2388 |  | 1568 | 2388 |  |
| Staged | 1653 | 2452 |  | 1568 | 2452 |  |
| Third | 1653 | 2388 |  | 1568 | 2388 |  |
| Later | 1554 | 2000 |  | 1472 | 2000 |  |
| Slop | 1554 | 2000 | 9 | 1472 | 2000 | 9 |
| C | 458 | 516 | 0 | 462 | 516 | 0 |
| C++ | 458 | 516 |  | 462 | 516 |  |
| Rust | 637 | 312 |  | 656 | 320 |  |
| Zig | 470 | 500 | 0 | 474 | 504 | 0 |
| AssemblyScript | 348 | 616 |  | 351 | 624 |  |
| C select | 454 | 596 | 2 | 463 | 608 | 2 |
| C groups | 1611 | 1884 | 8 | 1631 | 1952 | 8 |
| C bytes | 1301 | 1636 | 15 | 1317 | 1644 | 15 |
| C runs | 1431 | 2076 | 15 | 1441 | 2352 | 15 |

## Recorded conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The raw files include monitoring gaps. No external acceptance test ran.

| Raw samples | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [i32 probes](history/rejections/i32-probes.json) | 27 | 14 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 variants](history/rejections/i32-variants.json) | 27 | 20 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 retry](history/rejections/i32-retry.json) | 27 | 19 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 first](history/rejections/i32-first.json) | 27 | 153 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 second](history/rejections/i32-second.json) | 27 | 170 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 probes](history/rejections/i64-probes.json) | 27 | 23 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 variants](history/rejections/i64-variants.json) | 27 | 33 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 retry](history/rejections/i64-retry.json) | 27 | 30 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i64 first](history/rejections/i64-first.json) | 27 | 260 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 second](history/rejections/i64-second.json) | 27 | 254 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |

## Median milliseconds per prepared call

Each cell summarizes eight exploratory or fourteen final samples. B marks a second instance of the same module. Clang emitted identical modules for the original C and C++ loops.

### Probes run, forward order

| Width | Engine | Input | Prior | Pair | Run | Eight | Fill | Sixteen | C groups | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | invalid | 0.908 | 0.894 | 0.526 | 0.467 | 0.783 | 0.729 | 1.207 | 0.895 |
| i32 | Node | above | 0.905 | 0.895 | 0.529 | 0.468 | 0.793 | 0.734 | 1.193 | 0.896 |
| i32 | Node | edges | 1.945 | 1.967 | 1.961 | 1.957 | 1.895 | 1.897 | 1.758 | 1.945 |
| i32 | WebKit | invalid | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.500 | 3.000 |
| i32 | WebKit | above | 2.000 | 2.000 | 1.000 | 1.000 | 1.000 | 0.500 | 2.000 | 2.500 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 3.500 | 4.000 | 3.500 |
| i64 | Node | invalid | 1.196 | 1.213 | 1.089 | 1.102 | 1.676 | 1.680 | 2.084 | 1.209 |
| i64 | Node | above | 1.199 | 1.221 | 1.050 | 1.164 | 1.705 | 1.703 | 2.304 | 1.220 |
| i64 | Node | edges | 2.036 | 2.070 | 1.974 | 2.054 | 2.067 | 2.027 | 2.081 | 1.999 |
| i64 | WebKit | invalid | 3.000 | 3.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 |
| i64 | WebKit | above | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | edges | 3.000 | 2.000 | 3.000 | 2.500 | 3.000 | 3.000 | 4.000 | 3.000 |

### Probes run, reverse order

| Width | Engine | Input | Prior | Pair | Run | Eight | Fill | Sixteen | C groups | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | invalid | 0.932 | 0.900 | 0.506 | 0.455 | 0.781 | 0.736 | 1.220 | 0.896 |
| i32 | Node | above | 0.900 | 0.887 | 0.524 | 0.467 | 0.783 | 0.723 | 1.202 | 0.890 |
| i32 | Node | edges | 1.944 | 1.958 | 1.955 | 1.960 | 1.894 | 1.906 | 1.760 | 1.961 |
| i32 | WebKit | invalid | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 |
| i32 | WebKit | above | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 |
| i32 | WebKit | edges | 3.500 | 3.500 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 |
| i64 | Node | invalid | 1.199 | 1.203 | 1.042 | 1.111 | 1.664 | 1.681 | 2.438 | 1.237 |
| i64 | Node | above | 1.197 | 1.217 | 1.051 | 1.098 | 1.666 | 1.677 | 2.247 | 1.215 |
| i64 | Node | edges | 2.010 | 2.045 | 1.981 | 1.991 | 2.095 | 2.034 | 2.113 | 2.043 |
| i64 | WebKit | invalid | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 |
| i64 | WebKit | above | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 | 3.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 |

### Variants run, forward order

| Width | Engine | Input | Prior | Byte | Short | Loop | Inline | Twice | C groups | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.709 | 1.433 | 1.435 | 1.427 | 1.427 | 1.418 | 1.717 | 1.720 |
| i32 | Node | edges | 2.000 | 1.722 | 1.637 | 1.482 | 1.459 | 2.472 | 1.775 | 1.989 |
| i32 | Node | scattered | 2.584 | 2.588 | 2.571 | 2.663 | 2.623 | 2.574 | 3.344 | 2.580 |
| i32 | Node | pulse | 1.722 | 1.442 | 1.977 | 1.967 | 1.966 | 1.972 | 1.860 | 1.734 |
| i32 | Node | sparse | 2.753 | 2.699 | 2.678 | 2.867 | 2.814 | 2.577 | 3.497 | 2.770 |
| i32 | Chromium | valid | 1.700 | 1.450 | 1.450 | 1.450 | 1.500 | 1.450 | 1.900 | 1.700 |
| i32 | Chromium | edges | 2.000 | 1.800 | 1.700 | 1.500 | 1.450 | 2.500 | 2.050 | 2.000 |
| i32 | Chromium | scattered | 2.650 | 2.600 | 2.600 | 2.600 | 2.600 | 2.600 | 3.400 | 2.650 |
| i32 | Chromium | pulse | 1.700 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.100 | 1.700 |
| i32 | Chromium | sparse | 2.850 | 2.700 | 2.700 | 2.900 | 2.800 | 2.600 | 3.600 | 2.800 |
| i64 | Node | valid | 1.761 | 1.572 | 1.635 | 1.605 | 1.562 | 1.631 | 1.993 | 1.744 |
| i64 | Node | edges | 2.006 | 1.799 | 1.766 | 1.670 | 1.617 | 2.460 | 2.103 | 2.034 |
| i64 | Node | scattered | 2.526 | 2.549 | 2.527 | 2.585 | 2.601 | 2.531 | 3.383 | 2.535 |
| i64 | Node | pulse | 1.771 | 1.564 | 2.004 | 2.013 | 2.015 | 1.988 | 2.075 | 1.773 |
| i64 | Node | sparse | 2.800 | 2.690 | 2.680 | 2.851 | 2.820 | 2.540 | 3.643 | 2.778 |
| i64 | Chromium | valid | 1.800 | 1.500 | 1.500 | 1.500 | 1.600 | 1.600 | 2.050 | 1.700 |
| i64 | Chromium | edges | 2.000 | 1.800 | 1.700 | 1.700 | 1.600 | 2.450 | 2.100 | 2.000 |
| i64 | Chromium | scattered | 2.500 | 2.600 | 2.600 | 2.600 | 2.600 | 2.600 | 3.400 | 2.550 |
| i64 | Chromium | pulse | 1.800 | 1.600 | 2.000 | 2.000 | 2.000 | 2.000 | 2.400 | 1.800 |
| i64 | Chromium | sparse | 2.800 | 2.750 | 2.700 | 2.850 | 2.800 | 2.600 | 3.800 | 2.850 |

### Variants run, reverse order

| Width | Engine | Input | Prior | Byte | Short | Loop | Inline | Twice | C groups | Prior B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.716 | 1.420 | 1.418 | 1.421 | 1.442 | 1.420 | 1.713 | 1.712 |
| i32 | Node | edges | 1.957 | 1.716 | 1.630 | 1.482 | 1.456 | 2.467 | 1.756 | 1.945 |
| i32 | Node | scattered | 2.591 | 2.581 | 2.585 | 2.653 | 2.630 | 2.586 | 3.335 | 2.583 |
| i32 | Node | pulse | 1.750 | 1.462 | 1.980 | 1.984 | 2.009 | 1.974 | 1.874 | 1.726 |
| i32 | Node | sparse | 2.795 | 2.722 | 2.665 | 2.891 | 2.826 | 2.604 | 3.499 | 2.789 |
| i32 | Chromium | valid | 1.700 | 1.500 | 1.500 | 1.400 | 1.500 | 1.400 | 1.900 | 1.700 |
| i32 | Chromium | edges | 2.000 | 1.800 | 1.700 | 1.500 | 1.500 | 2.500 | 1.900 | 2.000 |
| i32 | Chromium | scattered | 2.600 | 2.700 | 2.700 | 2.650 | 2.600 | 2.600 | 3.400 | 2.600 |
| i32 | Chromium | pulse | 1.700 | 1.500 | 2.000 | 1.950 | 2.000 | 2.000 | 2.000 | 1.700 |
| i32 | Chromium | sparse | 2.800 | 2.800 | 2.750 | 2.900 | 2.800 | 2.600 | 3.600 | 2.800 |
| i64 | Node | valid | 1.738 | 1.528 | 1.540 | 1.605 | 1.534 | 1.524 | 1.985 | 1.764 |
| i64 | Node | edges | 1.976 | 1.795 | 1.733 | 1.711 | 1.612 | 2.420 | 2.065 | 2.012 |
| i64 | Node | scattered | 2.533 | 2.539 | 2.510 | 2.620 | 2.582 | 2.551 | 3.347 | 2.508 |
| i64 | Node | pulse | 1.832 | 1.576 | 2.003 | 2.036 | 2.024 | 2.019 | 2.136 | 1.805 |
| i64 | Node | sparse | 2.751 | 2.719 | 2.702 | 2.839 | 2.808 | 2.549 | 3.672 | 2.765 |
| i64 | Chromium | valid | 1.800 | 1.600 | 1.600 | 1.500 | 1.600 | 1.600 | 2.200 | 1.800 |
| i64 | Chromium | edges | 1.900 | 1.850 | 1.700 | 1.650 | 1.600 | 2.500 | 2.100 | 2.050 |
| i64 | Chromium | scattered | 2.500 | 2.600 | 2.600 | 2.700 | 2.600 | 2.650 | 3.400 | 2.600 |
| i64 | Chromium | pulse | 1.850 | 1.600 | 2.000 | 2.000 | 2.050 | 2.000 | 2.300 | 1.800 |
| i64 | Chromium | sparse | 2.900 | 2.800 | 2.700 | 2.900 | 2.900 | 2.600 | 3.800 | 2.900 |

### Retry run, forward order

| Width | Engine | Input | Prior | Byte | First | Staged | Third | Later | C groups | Byte B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | edges | 1.986 | 1.715 | 1.678 | 1.674 | 1.495 | 1.653 | 1.806 | 1.720 |
| i32 | Node | scattered | 2.592 | 2.602 | 2.625 | 2.682 | 2.700 | 2.607 | 3.348 | 2.584 |
| i32 | Node | pulse | 1.740 | 1.444 | 1.452 | 1.451 | 1.444 | 1.465 | 1.883 | 1.443 |
| i32 | Node | sparse | 2.791 | 2.702 | 2.883 | 2.928 | 3.244 | 2.837 | 3.458 | 2.716 |
| i32 | WebKit | edges | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 3.000 | 3.500 | 4.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 |
| i32 | WebKit | pulse | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | sparse | 4.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.000 | 4.000 |
| i64 | Node | edges | 2.072 | 1.813 | 1.961 | 1.831 | 1.681 | 1.745 | 2.077 | 1.801 |
| i64 | Node | scattered | 2.547 | 2.560 | 2.612 | 2.646 | 2.677 | 2.572 | 3.395 | 2.534 |
| i64 | Node | pulse | 1.774 | 1.568 | 1.562 | 1.621 | 1.629 | 1.561 | 2.105 | 1.576 |
| i64 | Node | sparse | 2.752 | 2.710 | 2.845 | 2.926 | 3.233 | 2.942 | 3.620 | 2.705 |
| i64 | WebKit | edges | 2.500 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | scattered | 3.000 | 3.000 | 3.500 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 |
| i64 | WebKit | pulse | 2.500 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | sparse | 4.000 | 3.000 | 3.500 | 3.500 | 5.000 | 4.500 | 5.500 | 4.000 |

### Retry run, reverse order

| Width | Engine | Input | Prior | Byte | First | Staged | Third | Later | C groups | Byte B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | edges | 1.953 | 1.706 | 1.631 | 1.662 | 1.485 | 1.646 | 1.765 | 1.716 |
| i32 | Node | scattered | 2.598 | 2.585 | 2.615 | 2.694 | 2.719 | 2.638 | 3.340 | 2.615 |
| i32 | Node | pulse | 1.739 | 1.452 | 1.441 | 1.440 | 1.441 | 1.442 | 1.907 | 1.445 |
| i32 | Node | sparse | 2.798 | 2.705 | 2.872 | 2.928 | 3.239 | 2.862 | 3.480 | 2.722 |
| i32 | WebKit | edges | 3.500 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.500 |
| i32 | WebKit | pulse | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | sparse | 4.500 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 |
| i64 | Node | edges | 2.049 | 1.863 | 2.067 | 1.844 | 1.737 | 1.825 | 2.145 | 1.920 |
| i64 | Node | scattered | 2.591 | 2.589 | 2.649 | 2.727 | 2.747 | 2.654 | 3.410 | 2.578 |
| i64 | Node | pulse | 1.828 | 1.626 | 1.630 | 1.653 | 1.674 | 1.659 | 2.145 | 1.625 |
| i64 | Node | sparse | 2.775 | 2.709 | 2.899 | 2.992 | 3.234 | 2.944 | 3.656 | 2.690 |
| i64 | WebKit | edges | 3.500 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.500 | 2.000 | 2.500 |
| i64 | WebKit | sparse | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 |

### First run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | Slop B | Prior B | C runs B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.412 | 1.720 | 2.358 | 2.359 | 5.548 | 2.166 | 3.004 | 2.832 | 1.706 | 1.702 | 1.465 | 1.425 | 1.729 | 1.460 |
| i32 | Node | edges | 1.709 | 1.995 | 2.447 | 2.404 | 5.645 | 2.322 | 3.523 | 2.834 | 1.771 | 2.074 | 1.846 | 1.716 | 1.976 | 1.854 |
| i32 | Node | scattered | 2.592 | 2.580 | 5.841 | 5.843 | 7.997 | 5.750 | 6.550 | 2.863 | 3.339 | 2.830 | 2.967 | 2.587 | 2.576 | 2.976 |
| i32 | Node | burst | 1.415 | 1.720 | 2.344 | 2.281 | 5.549 | 2.179 | 3.010 | 2.820 | 1.707 | 1.713 | 1.461 | 1.418 | 1.727 | 1.455 |
| i32 | Node | invalid | 0.464 | 0.899 | 1.282 | 1.297 | 1.678 | 1.152 | 1.839 | 2.772 | 1.219 | 1.281 | 0.480 | 0.457 | 0.912 | 0.484 |
| i32 | Node | pulse | 1.444 | 1.737 | 2.359 | 2.377 | 5.562 | 2.193 | 3.024 | 2.813 | 1.869 | 1.738 | 1.483 | 1.448 | 1.742 | 1.496 |
| i32 | Node | sparse | 2.707 | 2.801 | 3.219 | 3.223 | 6.180 | 3.061 | 4.348 | 2.828 | 3.496 | 2.991 | 3.045 | 2.717 | 2.777 | 3.047 |
| i32 | Node | above | 0.464 | 0.886 | 1.255 | 1.261 | 1.644 | 1.130 | 1.780 | 2.752 | 1.199 | 1.237 | 0.482 | 0.463 | 0.895 | 0.487 |
| i32 | Node | intervals | 2.495 | 2.507 | 2.198 | 2.181 | 3.432 | 2.192 | 2.650 | 3.091 | 1.856 | 2.690 | 2.693 | 2.497 | 2.529 | 2.720 |
| i32 | Chromium | valid | 1.500 | 1.700 | 2.300 | 2.300 | 5.500 | 2.200 | 3.200 | 2.800 | 1.900 | 1.800 | 1.600 | 1.700 | 1.700 | 1.600 |
| i32 | Chromium | edges | 1.700 | 2.000 | 2.400 | 2.400 | 5.500 | 2.300 | 3.300 | 2.900 | 2.000 | 2.100 | 1.900 | 2.050 | 2.000 | 2.000 |
| i32 | Chromium | scattered | 2.600 | 2.600 | 5.750 | 5.750 | 8.400 | 5.800 | 6.900 | 2.900 | 3.450 | 3.000 | 3.000 | 2.700 | 2.600 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.750 | 2.400 | 2.300 | 5.600 | 2.200 | 3.300 | 2.900 | 1.900 | 1.900 | 1.700 | 1.800 | 1.700 | 1.650 |
| i32 | Chromium | invalid | 0.500 | 1.000 | 1.300 | 1.300 | 1.650 | 1.200 | 1.800 | 2.800 | 1.200 | 1.000 | 0.500 | 0.500 | 0.900 | 0.500 |
| i32 | Chromium | pulse | 1.500 | 1.700 | 2.300 | 2.300 | 5.600 | 2.300 | 3.300 | 2.900 | 2.050 | 1.900 | 1.600 | 1.800 | 1.700 | 1.600 |
| i32 | Chromium | sparse | 3.050 | 3.150 | 3.600 | 3.550 | 6.950 | 3.400 | 4.500 | 3.050 | 3.800 | 3.250 | 3.400 | 3.000 | 3.000 | 3.400 |
| i32 | Chromium | above | 0.500 | 0.900 | 1.300 | 1.300 | 1.600 | 1.100 | 1.800 | 2.850 | 1.200 | 0.950 | 0.500 | 0.500 | 1.000 | 0.500 |
| i32 | Chromium | intervals | 2.600 | 2.600 | 2.250 | 2.300 | 3.650 | 2.300 | 2.850 | 3.200 | 2.000 | 2.800 | 2.800 | 2.700 | 2.600 | 2.800 |
| i32 | Firefox | valid | 1.000 | 2.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 3.500 | 6.000 | 3.000 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 2.500 | 6.000 | 7.000 | 8.500 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 |
| i32 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 1.500 | 2.000 | 2.000 | 1.000 | 2.000 | 1.000 |
| i32 | Firefox | invalid | 1.000 | 2.000 | 1.500 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.500 | 4.500 | 3.000 | 2.000 | 1.500 | 1.500 | 1.000 | 2.000 | 1.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.500 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.500 | 3.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 1.000 |
| i32 | Firefox | intervals | 3.000 | 3.000 | 2.500 | 2.000 | 4.000 | 2.500 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 2.000 | 2.500 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 |
| i32 | WebKit | edges | 2.500 | 3.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 4.000 | 3.500 | 7.000 | 7.000 | 8.000 | 7.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 4.500 | 5.000 | 5.000 |
| i32 | WebKit | burst | 2.000 | 3.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.500 | 1.000 | 2.000 | 1.000 | 1.000 | 3.000 | 1.000 |
| i32 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | sparse | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 4.500 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| i32 | WebKit | above | 1.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.500 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |
| i32 | WebKit | intervals | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i64 | Node | valid | 1.670 | 1.914 | 2.585 | 2.634 | 5.343 | 2.525 | 3.449 | 3.198 | 2.105 | 2.076 | 1.957 | 1.643 | 1.946 | 1.947 |
| i64 | Node | edges | 1.855 | 2.080 | 2.597 | 2.671 | 5.376 | 2.551 | 3.613 | 3.193 | 2.232 | 2.221 | 2.216 | 1.902 | 2.257 | 2.324 |
| i64 | Node | scattered | 2.880 | 2.762 | 6.461 | 6.353 | 8.819 | 6.402 | 7.740 | 3.414 | 3.849 | 3.361 | 3.436 | 2.838 | 2.853 | 3.419 |
| i64 | Node | burst | 1.692 | 1.874 | 2.501 | 2.546 | 5.218 | 2.474 | 3.458 | 3.160 | 2.205 | 2.028 | 1.897 | 1.680 | 1.924 | 1.875 |
| i64 | Node | invalid | 1.251 | 1.421 | 1.670 | 1.717 | 2.139 | 1.582 | 2.415 | 3.129 | 2.508 | 1.597 | 1.201 | 1.196 | 1.386 | 1.295 |
| i64 | Node | pulse | 1.645 | 1.913 | 2.414 | 2.420 | 5.155 | 2.361 | 3.646 | 2.993 | 2.168 | 1.974 | 1.790 | 1.602 | 1.828 | 1.847 |
| i64 | Node | sparse | 2.834 | 2.851 | 3.277 | 3.242 | 6.125 | 3.207 | 4.373 | 3.005 | 3.895 | 3.321 | 3.419 | 2.756 | 2.826 | 3.266 |
| i64 | Node | above | 1.160 | 1.290 | 1.629 | 1.578 | 1.937 | 1.451 | 2.173 | 2.901 | 2.443 | 1.449 | 1.139 | 1.118 | 1.345 | 1.148 |
| i64 | Node | intervals | 2.673 | 2.634 | 2.332 | 2.346 | 3.438 | 2.205 | 2.864 | 3.166 | 2.215 | 2.941 | 3.091 | 2.848 | 2.738 | 2.894 |
| i64 | Chromium | valid | 1.700 | 1.900 | 2.600 | 2.600 | 5.900 | 2.500 | 8.050 | 3.200 | 2.400 | 2.050 | 1.900 | 2.050 | 1.900 | 2.000 |
| i64 | Chromium | edges | 2.200 | 2.400 | 2.900 | 2.900 | 5.650 | 2.750 | 8.000 | 3.450 | 2.450 | 2.550 | 2.500 | 2.450 | 2.300 | 2.450 |
| i64 | Chromium | scattered | 2.750 | 2.750 | 5.900 | 5.950 | 8.350 | 6.150 | 7.650 | 3.200 | 3.700 | 3.100 | 3.300 | 2.700 | 2.800 | 3.450 |
| i64 | Chromium | burst | 1.700 | 1.850 | 2.500 | 2.600 | 5.050 | 2.400 | 7.500 | 2.950 | 2.500 | 2.050 | 1.900 | 2.000 | 1.900 | 1.900 |
| i64 | Chromium | invalid | 1.450 | 1.650 | 1.800 | 1.700 | 2.200 | 1.700 | 2.300 | 3.200 | 1.800 | 1.600 | 1.500 | 1.450 | 1.600 | 1.500 |
| i64 | Chromium | pulse | 1.900 | 2.200 | 2.650 | 2.750 | 5.800 | 2.600 | 8.000 | 3.350 | 2.600 | 2.350 | 2.100 | 2.200 | 2.100 | 2.150 |
| i64 | Chromium | sparse | 2.900 | 3.200 | 3.500 | 3.450 | 6.150 | 3.400 | 7.500 | 3.150 | 4.100 | 3.600 | 3.650 | 3.100 | 3.200 | 3.500 |
| i64 | Chromium | above | 1.450 | 1.600 | 1.800 | 1.800 | 2.150 | 1.650 | 2.300 | 3.100 | 1.800 | 1.600 | 1.400 | 1.400 | 1.600 | 1.300 |
| i64 | Chromium | intervals | 3.100 | 3.000 | 2.800 | 2.900 | 3.900 | 2.600 | 4.900 | 3.850 | 2.500 | 3.400 | 3.400 | 3.150 | 3.150 | 3.500 |
| i64 | Firefox | valid | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 3.500 | 2.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 7.000 | 9.000 | 7.000 | 8.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.500 | 2.000 | 2.000 | 1.500 | 1.500 | 1.500 |
| i64 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 1.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 4.000 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 |
| i64 | Firefox | above | 1.000 | 1.500 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.000 | 1.500 | 1.500 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 3.000 | 2.500 | 6.000 | 6.000 | 5.000 | 3.000 | 4.000 | 3.000 | 2.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 |
| i64 | WebKit | scattered | 3.000 | 3.500 | 6.000 | 6.000 | 8.000 | 6.000 | 9.000 | 5.000 | 5.500 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | burst | 2.000 | 3.000 | 3.000 | 3.500 | 5.000 | 4.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 |
| i64 | WebKit | invalid | 2.000 | 3.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | WebKit | pulse | 2.000 | 3.000 | 4.000 | 4.000 | 5.500 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | sparse | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 6.000 | 6.000 | 5.000 | 4.500 | 5.000 | 5.000 |
| i64 | WebKit | above | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |

### First run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | Slop B | Prior B | C runs B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.451 | 1.733 | 2.391 | 2.372 | 5.596 | 2.184 | 3.048 | 2.857 | 1.731 | 1.737 | 1.477 | 1.442 | 1.746 | 1.490 |
| i32 | Node | edges | 1.742 | 1.976 | 2.481 | 2.383 | 5.625 | 2.310 | 3.064 | 2.870 | 1.787 | 2.036 | 1.884 | 1.749 | 1.980 | 1.878 |
| i32 | Node | scattered | 2.663 | 2.662 | 5.997 | 6.184 | 8.266 | 5.886 | 6.780 | 2.927 | 3.482 | 2.934 | 3.033 | 2.663 | 2.717 | 3.070 |
| i32 | Node | burst | 1.470 | 1.779 | 2.444 | 2.446 | 5.767 | 2.243 | 3.115 | 2.934 | 1.772 | 1.775 | 1.503 | 1.474 | 1.780 | 1.520 |
| i32 | Node | invalid | 0.491 | 1.016 | 1.473 | 1.485 | 1.915 | 1.333 | 2.101 | 3.206 | 1.408 | 1.462 | 0.529 | 0.496 | 1.011 | 0.522 |
| i32 | Node | pulse | 1.423 | 1.714 | 2.256 | 2.261 | 5.525 | 2.164 | 2.978 | 2.782 | 1.877 | 1.721 | 1.473 | 1.438 | 1.710 | 1.472 |
| i32 | Node | sparse | 2.704 | 2.749 | 3.283 | 3.255 | 6.319 | 3.082 | 4.173 | 2.840 | 3.506 | 2.999 | 3.042 | 2.749 | 2.767 | 3.046 |
| i32 | Node | above | 0.427 | 0.883 | 1.246 | 1.258 | 1.651 | 1.132 | 1.789 | 2.744 | 1.193 | 1.276 | 0.442 | 0.436 | 0.880 | 0.442 |
| i32 | Node | intervals | 2.493 | 2.483 | 2.179 | 2.160 | 3.535 | 2.156 | 2.665 | 3.055 | 1.834 | 2.719 | 2.707 | 2.474 | 2.464 | 2.729 |
| i32 | Chromium | valid | 1.450 | 1.700 | 2.300 | 2.300 | 5.500 | 2.200 | 3.600 | 2.800 | 1.900 | 2.000 | 1.600 | 1.500 | 1.700 | 1.600 |
| i32 | Chromium | edges | 1.700 | 1.900 | 2.400 | 2.400 | 5.600 | 2.300 | 3.350 | 2.800 | 1.900 | 2.200 | 1.950 | 1.800 | 2.000 | 1.900 |
| i32 | Chromium | scattered | 2.700 | 2.700 | 5.950 | 5.850 | 8.500 | 5.800 | 6.950 | 2.950 | 3.400 | 2.900 | 3.000 | 2.700 | 2.650 | 3.000 |
| i32 | Chromium | burst | 1.500 | 1.800 | 2.400 | 2.400 | 5.700 | 2.200 | 3.300 | 2.900 | 1.950 | 2.000 | 1.700 | 1.500 | 1.750 | 1.650 |
| i32 | Chromium | invalid | 0.450 | 0.950 | 1.300 | 1.300 | 1.700 | 1.200 | 1.800 | 2.800 | 1.200 | 1.000 | 0.500 | 0.450 | 0.900 | 0.500 |
| i32 | Chromium | pulse | 1.500 | 1.700 | 2.300 | 2.300 | 5.600 | 2.200 | 3.250 | 2.900 | 2.000 | 1.850 | 1.600 | 1.500 | 1.700 | 1.600 |
| i32 | Chromium | sparse | 2.800 | 2.900 | 3.200 | 3.200 | 6.150 | 3.100 | 4.500 | 2.900 | 3.600 | 3.100 | 3.100 | 2.700 | 2.900 | 3.100 |
| i32 | Chromium | above | 0.500 | 0.900 | 1.300 | 1.300 | 1.600 | 1.100 | 1.800 | 2.800 | 1.200 | 0.900 | 0.500 | 0.500 | 0.900 | 0.400 |
| i32 | Chromium | intervals | 2.500 | 2.600 | 2.200 | 2.200 | 3.400 | 2.200 | 2.750 | 3.100 | 1.950 | 2.700 | 2.800 | 2.500 | 2.500 | 2.800 |
| i32 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 1.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 7.000 | 8.500 | 6.000 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | burst | 1.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.500 |
| i32 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.500 | 1.000 |
| i32 | Firefox | pulse | 1.000 | 2.000 | 3.000 | 3.000 | 6.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 6.500 | 4.000 | 5.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | Firefox | above | 1.000 | 1.000 | 2.000 | 1.500 | 2.000 | 1.500 | 3.000 | 3.000 | 1.000 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 |
| i32 | Firefox | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 |
| i32 | WebKit | edges | 3.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | burst | 3.000 | 3.500 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i32 | WebKit | invalid | 1.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.500 | 0.000 |
| i32 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.500 | 1.000 |
| i32 | WebKit | sparse | 4.000 | 4.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 3.500 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 |
| i32 | WebKit | above | 1.000 | 2.500 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 4.500 | 1.000 | 1.000 | 1.000 | 1.000 | 3.000 | 0.000 |
| i32 | WebKit | intervals | 4.000 | 4.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 5.000 | 2.000 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | Node | valid | 1.670 | 1.851 | 2.412 | 2.404 | 4.968 | 2.409 | 3.153 | 3.005 | 2.066 | 1.948 | 1.828 | 1.699 | 1.861 | 1.840 |
| i64 | Node | edges | 1.872 | 2.123 | 2.584 | 2.555 | 5.015 | 2.426 | 3.160 | 2.951 | 2.131 | 2.235 | 2.172 | 1.889 | 2.065 | 2.153 |
| i64 | Node | scattered | 2.606 | 2.588 | 5.719 | 5.721 | 7.937 | 5.830 | 6.958 | 3.001 | 3.482 | 3.022 | 3.175 | 2.639 | 2.627 | 3.149 |
| i64 | Node | burst | 1.582 | 1.836 | 2.338 | 2.372 | 4.886 | 2.378 | 3.387 | 2.963 | 2.051 | 1.924 | 1.788 | 1.636 | 1.838 | 1.827 |
| i64 | Node | invalid | 1.254 | 1.349 | 1.619 | 1.632 | 1.919 | 1.563 | 2.193 | 2.944 | 2.637 | 1.518 | 1.248 | 1.258 | 1.373 | 1.318 |
| i64 | Node | pulse | 1.686 | 1.859 | 2.382 | 2.398 | 4.988 | 2.340 | 3.103 | 2.958 | 2.217 | 1.948 | 1.837 | 1.665 | 1.875 | 1.858 |
| i64 | Node | sparse | 2.742 | 2.837 | 3.145 | 3.157 | 5.723 | 3.154 | 4.388 | 2.932 | 3.691 | 3.221 | 3.256 | 2.755 | 2.852 | 3.276 |
| i64 | Node | above | 1.041 | 1.191 | 1.493 | 1.481 | 1.823 | 1.398 | 2.120 | 2.838 | 2.732 | 1.373 | 1.094 | 1.083 | 1.213 | 1.108 |
| i64 | Node | intervals | 2.588 | 2.616 | 2.320 | 2.287 | 3.234 | 2.191 | 2.787 | 3.159 | 2.145 | 2.805 | 2.875 | 2.591 | 2.589 | 2.898 |
| i64 | Chromium | valid | 1.600 | 1.800 | 2.400 | 2.400 | 5.000 | 2.400 | 3.300 | 3.000 | 2.300 | 1.950 | 1.800 | 1.600 | 1.900 | 1.800 |
| i64 | Chromium | edges | 1.850 | 2.050 | 2.500 | 2.500 | 5.500 | 2.400 | 3.300 | 2.900 | 2.100 | 2.200 | 2.150 | 1.850 | 2.150 | 2.100 |
| i64 | Chromium | scattered | 2.550 | 2.600 | 5.700 | 5.700 | 8.000 | 5.700 | 7.000 | 2.900 | 3.500 | 3.000 | 3.150 | 2.600 | 2.600 | 3.150 |
| i64 | Chromium | burst | 1.600 | 1.800 | 2.400 | 2.400 | 5.050 | 2.400 | 3.400 | 3.000 | 2.400 | 2.000 | 1.900 | 1.600 | 2.000 | 1.850 |
| i64 | Chromium | invalid | 1.100 | 1.350 | 1.600 | 1.600 | 1.900 | 1.500 | 2.000 | 2.900 | 1.600 | 1.400 | 1.200 | 1.200 | 1.600 | 1.200 |
| i64 | Chromium | pulse | 1.700 | 1.900 | 2.450 | 2.500 | 5.150 | 2.450 | 3.400 | 3.050 | 2.500 | 2.000 | 1.900 | 1.700 | 2.000 | 1.900 |
| i64 | Chromium | sparse | 2.850 | 2.900 | 3.200 | 3.200 | 5.850 | 3.250 | 4.650 | 3.000 | 3.800 | 3.300 | 3.350 | 2.900 | 3.000 | 3.400 |
| i64 | Chromium | above | 1.250 | 1.400 | 1.600 | 1.600 | 1.900 | 1.550 | 2.100 | 2.950 | 1.600 | 1.500 | 1.350 | 1.300 | 1.600 | 1.250 |
| i64 | Chromium | intervals | 2.700 | 2.700 | 2.350 | 2.400 | 3.400 | 2.300 | 2.950 | 3.300 | 2.250 | 3.000 | 3.000 | 2.700 | 2.700 | 3.000 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 7.000 | 9.000 | 7.000 | 8.000 | 3.000 | 4.000 | 3.000 | 3.500 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | burst | 1.000 | 1.500 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.500 | 2.000 | 3.000 | 3.500 | 2.000 | 2.000 | 2.000 | 1.000 | 1.000 | 1.500 |
| i64 | Firefox | pulse | 1.500 | 2.000 | 3.000 | 4.000 | 6.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 | 3.500 |
| i64 | Firefox | above | 1.500 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 2.000 | 2.000 | 1.000 | 1.000 | 2.000 | 1.000 |
| i64 | Firefox | intervals | 3.000 | 3.000 | 6.000 | 6.000 | 5.000 | 3.000 | 3.000 | 3.000 | 2.500 | 4.000 | 3.000 | 3.000 | 2.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.500 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 |
| i64 | WebKit | scattered | 4.000 | 4.500 | 8.000 | 8.000 | 12.000 | 8.000 | 9.000 | 4.500 | 4.000 | 3.000 | 3.000 | 3.500 | 4.000 | 3.000 |
| i64 | WebKit | burst | 3.000 | 4.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | WebKit | invalid | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 5.000 | 1.000 | 2.000 | 1.000 | 2.000 | 3.000 | 1.500 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | WebKit | sparse | 4.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 |
| i64 | WebKit | above | 2.000 | 2.500 | 2.000 | 2.000 | 3.000 | 2.000 | 3.500 | 5.000 | 1.000 | 2.000 | 1.000 | 2.000 | 3.000 | 1.000 |
| i64 | WebKit | intervals | 4.000 | 4.000 | 4.000 | 4.000 | 5.500 | 4.000 | 4.000 | 5.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |

### Second run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | Slop B | Prior B | C runs B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.542 | 1.851 | 2.580 | 2.583 | 6.016 | 2.369 | 3.263 | 3.058 | 1.860 | 1.855 | 1.553 | 1.534 | 1.871 | 1.591 |
| i32 | Node | edges | 1.865 | 2.111 | 2.545 | 2.582 | 6.059 | 2.433 | 3.754 | 3.092 | 1.928 | 2.190 | 2.010 | 1.845 | 2.142 | 1.987 |
| i32 | Node | scattered | 2.829 | 2.830 | 6.338 | 6.383 | 8.779 | 6.270 | 7.111 | 3.117 | 3.652 | 3.064 | 3.244 | 2.831 | 2.831 | 3.241 |
| i32 | Node | burst | 1.584 | 1.926 | 2.541 | 2.558 | 6.240 | 2.444 | 3.382 | 3.172 | 1.917 | 1.919 | 1.635 | 1.603 | 1.924 | 1.630 |
| i32 | Node | invalid | 0.497 | 1.005 | 1.435 | 1.409 | 1.860 | 1.279 | 2.025 | 3.105 | 1.336 | 1.407 | 0.498 | 0.494 | 0.995 | 0.499 |
| i32 | Node | pulse | 1.470 | 1.759 | 2.383 | 2.388 | 5.681 | 2.277 | 3.323 | 2.909 | 1.918 | 1.764 | 1.524 | 1.492 | 1.788 | 1.493 |
| i32 | Node | sparse | 2.720 | 2.795 | 3.283 | 3.300 | 6.233 | 3.056 | 4.474 | 2.859 | 3.499 | 3.034 | 3.066 | 2.722 | 2.757 | 3.084 |
| i32 | Node | above | 0.423 | 0.892 | 1.299 | 1.274 | 1.636 | 1.153 | 1.799 | 2.751 | 1.201 | 1.264 | 0.469 | 0.443 | 0.897 | 0.474 |
| i32 | Node | intervals | 2.527 | 2.509 | 2.190 | 2.195 | 3.465 | 2.193 | 2.694 | 3.070 | 1.840 | 2.724 | 2.754 | 2.511 | 2.517 | 2.738 |
| i32 | Chromium | valid | 1.850 | 2.150 | 2.900 | 2.950 | 6.750 | 2.800 | 4.150 | 3.600 | 2.400 | 2.400 | 2.100 | 2.200 | 2.100 | 2.000 |
| i32 | Chromium | edges | 1.900 | 2.200 | 2.600 | 2.600 | 6.100 | 2.500 | 3.700 | 3.100 | 2.100 | 2.400 | 2.150 | 2.300 | 2.200 | 2.100 |
| i32 | Chromium | scattered | 2.950 | 3.000 | 6.400 | 6.600 | 9.400 | 6.550 | 7.700 | 3.200 | 3.850 | 3.450 | 3.300 | 2.950 | 3.000 | 3.450 |
| i32 | Chromium | burst | 1.700 | 1.950 | 2.600 | 2.700 | 6.150 | 2.400 | 3.700 | 3.250 | 2.150 | 2.150 | 1.800 | 2.050 | 1.950 | 1.750 |
| i32 | Chromium | invalid | 0.500 | 1.000 | 1.400 | 1.300 | 1.750 | 1.200 | 1.850 | 2.900 | 1.300 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 |
| i32 | Chromium | pulse | 1.600 | 1.800 | 2.400 | 2.400 | 5.950 | 2.300 | 3.500 | 3.000 | 2.300 | 2.000 | 1.700 | 2.000 | 1.800 | 1.700 |
| i32 | Chromium | sparse | 3.000 | 3.000 | 3.500 | 3.400 | 6.800 | 3.300 | 4.750 | 3.000 | 3.800 | 3.300 | 3.300 | 3.200 | 3.050 | 3.300 |
| i32 | Chromium | above | 0.500 | 1.000 | 1.400 | 1.400 | 1.800 | 1.200 | 1.950 | 3.050 | 1.300 | 1.000 | 0.500 | 0.500 | 1.000 | 0.500 |
| i32 | Chromium | intervals | 2.800 | 2.700 | 2.400 | 2.400 | 3.900 | 2.400 | 3.000 | 3.300 | 2.100 | 3.000 | 3.000 | 2.800 | 2.700 | 2.950 |
| i32 | Firefox | valid | 2.000 | 2.000 | 4.000 | 4.000 | 6.000 | 4.000 | 4.000 | 3.500 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 4.000 | 3.000 | 7.000 | 7.000 | 10.000 | 7.000 | 8.000 | 4.000 | 4.000 | 4.000 | 3.500 | 3.000 | 3.500 | 4.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 0.000 | 0.500 | 1.000 | 0.500 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 3.000 | 4.000 | 7.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 1.500 | 1.000 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | above | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 4.000 | 2.000 | 1.000 | 0.500 | 1.000 | 1.000 | 0.500 |
| i32 | Firefox | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 |
| i32 | WebKit | valid | 2.000 | 3.000 | 4.000 | 3.500 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 3.500 |
| i32 | WebKit | edges | 2.000 | 3.000 | 3.500 | 4.000 | 6.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 4.000 | 4.000 | 7.000 | 7.000 | 8.000 | 7.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| i32 | WebKit | burst | 2.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 4.000 | 4.000 |
| i32 | WebKit | invalid | 1.000 | 3.000 | 2.500 | 2.000 | 3.000 | 2.500 | 4.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 3.000 | 1.000 |
| i32 | WebKit | pulse | 2.500 | 3.000 | 4.000 | 4.000 | 5.000 | 3.500 | 5.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.500 | 4.000 |
| i32 | WebKit | sparse | 4.500 | 4.500 | 5.000 | 5.000 | 7.000 | 5.000 | 7.000 | 6.000 | 7.000 | 6.000 | 6.000 | 6.000 | 6.000 | 6.000 |
| i32 | WebKit | above | 1.000 | 3.000 | 2.500 | 3.000 | 3.000 | 3.000 | 4.000 | 5.000 | 2.000 | 2.000 | 1.000 | 1.000 | 3.000 | 1.000 |
| i32 | WebKit | intervals | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.500 | 5.000 | 4.000 | 5.000 | 5.000 | 5.000 | 5.000 | 5.000 |
| i64 | Node | valid | 1.645 | 1.844 | 2.443 | 2.455 | 5.101 | 2.420 | 3.217 | 3.059 | 2.099 | 1.924 | 1.862 | 1.633 | 1.870 | 1.855 |
| i64 | Node | edges | 1.906 | 2.094 | 2.638 | 2.649 | 5.255 | 2.479 | 3.493 | 3.103 | 2.178 | 2.307 | 2.191 | 1.925 | 2.117 | 2.214 |
| i64 | Node | scattered | 2.730 | 2.697 | 5.951 | 5.970 | 8.279 | 5.999 | 7.204 | 3.087 | 3.623 | 3.112 | 3.260 | 2.737 | 2.714 | 3.257 |
| i64 | Node | burst | 1.616 | 1.831 | 2.410 | 2.391 | 5.123 | 2.394 | 3.138 | 3.004 | 2.084 | 1.946 | 1.821 | 1.674 | 1.838 | 1.821 |
| i64 | Node | invalid | 1.143 | 1.373 | 1.561 | 1.552 | 1.882 | 1.455 | 2.197 | 2.881 | 2.371 | 1.476 | 1.174 | 1.189 | 1.298 | 1.162 |
| i64 | Node | pulse | 1.703 | 1.863 | 2.453 | 2.417 | 4.965 | 2.394 | 3.176 | 2.992 | 2.209 | 1.982 | 1.881 | 1.665 | 1.868 | 1.870 |
| i64 | Node | sparse | 2.727 | 2.805 | 3.137 | 3.131 | 5.689 | 3.136 | 4.062 | 2.913 | 3.692 | 3.132 | 3.207 | 2.703 | 2.780 | 3.216 |
| i64 | Node | above | 1.175 | 1.313 | 1.642 | 1.565 | 1.852 | 1.444 | 2.134 | 2.870 | 2.342 | 1.436 | 1.146 | 1.181 | 1.280 | 1.143 |
| i64 | Node | intervals | 2.561 | 2.580 | 2.288 | 2.250 | 3.218 | 2.166 | 2.759 | 3.125 | 2.095 | 2.837 | 2.844 | 2.597 | 2.562 | 2.858 |
| i64 | Chromium | valid | 1.500 | 1.750 | 2.300 | 2.350 | 4.900 | 2.300 | 7.400 | 2.900 | 2.350 | 1.900 | 1.800 | 1.600 | 1.800 | 1.800 |
| i64 | Chromium | edges | 1.800 | 2.000 | 2.500 | 2.500 | 4.900 | 2.400 | 7.000 | 2.900 | 2.100 | 2.200 | 2.200 | 1.800 | 2.000 | 2.150 |
| i64 | Chromium | scattered | 2.550 | 2.600 | 5.500 | 5.550 | 7.900 | 5.600 | 7.300 | 2.900 | 3.500 | 3.000 | 3.100 | 2.600 | 2.550 | 3.200 |
| i64 | Chromium | burst | 1.600 | 1.850 | 2.400 | 2.400 | 4.900 | 2.400 | 7.350 | 2.900 | 2.300 | 1.900 | 1.800 | 1.600 | 1.800 | 1.800 |
| i64 | Chromium | invalid | 1.000 | 1.300 | 1.550 | 1.500 | 1.800 | 1.300 | 2.000 | 2.800 | 1.550 | 1.300 | 1.050 | 1.000 | 1.250 | 1.000 |
| i64 | Chromium | pulse | 1.600 | 1.800 | 2.300 | 2.350 | 4.900 | 2.300 | 7.300 | 2.900 | 2.350 | 1.950 | 1.750 | 1.600 | 1.800 | 1.800 |
| i64 | Chromium | sparse | 2.800 | 2.800 | 3.100 | 3.100 | 5.600 | 3.100 | 6.900 | 2.900 | 3.700 | 3.100 | 3.200 | 2.700 | 2.800 | 3.200 |
| i64 | Chromium | above | 1.050 | 1.200 | 1.500 | 1.500 | 1.800 | 1.500 | 2.000 | 2.900 | 1.500 | 1.300 | 1.100 | 1.000 | 1.300 | 1.100 |
| i64 | Chromium | intervals | 2.600 | 2.600 | 2.300 | 2.300 | 3.200 | 2.200 | 4.100 | 3.100 | 2.150 | 2.800 | 2.900 | 2.600 | 2.600 | 2.800 |
| i64 | Firefox | valid | 1.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 |
| i64 | Firefox | edges | 1.500 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 6.000 | 6.000 | 9.500 | 6.500 | 7.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.500 | 2.000 | 3.000 |
| i64 | Firefox | burst | 1.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.500 | 3.000 | 1.500 | 2.000 | 2.000 | 1.500 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 2.000 |
| i64 | Firefox | pulse | 1.000 | 2.000 | 3.000 | 3.000 | 6.500 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 8.000 | 4.000 | 5.000 | 3.000 | 4.000 | 3.500 | 3.500 | 3.000 | 3.000 | 4.000 |
| i64 | Firefox | above | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| i64 | Firefox | intervals | 3.000 | 2.000 | 6.000 | 6.000 | 5.000 | 3.000 | 4.000 | 3.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 2.000 | 3.000 | 3.500 | 3.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 |
| i64 | WebKit | edges | 2.000 | 3.000 | 3.500 | 3.500 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i64 | WebKit | scattered | 4.000 | 3.000 | 6.000 | 6.000 | 8.000 | 6.000 | 9.000 | 5.000 | 6.000 | 5.000 | 5.000 | 4.000 | 4.000 | 5.000 |
| i64 | WebKit | burst | 2.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.500 |
| i64 | WebKit | invalid | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | WebKit | pulse | 2.000 | 2.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | sparse | 3.000 | 3.500 | 4.000 | 4.000 | 6.000 | 4.000 | 6.000 | 5.000 | 6.000 | 5.000 | 5.000 | 4.500 | 4.000 | 5.000 |
| i64 | WebKit | above | 2.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | WebKit | intervals | 3.000 | 3.000 | 3.000 | 2.500 | 4.000 | 3.000 | 4.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 |

### Second run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | C bytes | C runs | Slop B | Prior B | C runs B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.700 | 2.008 | 2.651 | 2.687 | 6.618 | 2.589 | 4.434 | 3.235 | 2.045 | 2.034 | 1.723 | 1.683 | 1.979 | 1.726 |
| i32 | Node | edges | 1.895 | 2.177 | 2.664 | 2.681 | 6.197 | 2.603 | 3.717 | 3.234 | 1.971 | 2.334 | 2.123 | 1.952 | 2.323 | 2.025 |
| i32 | Node | scattered | 2.907 | 2.839 | 6.565 | 6.474 | 8.881 | 6.639 | 7.356 | 3.230 | 3.668 | 3.116 | 3.247 | 2.820 | 2.905 | 3.257 |
| i32 | Node | burst | 1.584 | 1.893 | 2.589 | 2.578 | 6.285 | 2.369 | 3.423 | 3.166 | 1.895 | 1.897 | 1.629 | 1.574 | 1.925 | 1.606 |
| i32 | Node | invalid | 0.502 | 1.023 | 1.408 | 1.417 | 1.879 | 1.341 | 2.046 | 3.096 | 1.337 | 1.422 | 0.530 | 0.487 | 0.994 | 0.509 |
| i32 | Node | pulse | 1.763 | 2.076 | 2.817 | 2.718 | 6.804 | 2.622 | 3.812 | 3.471 | 2.287 | 2.120 | 1.808 | 1.761 | 2.114 | 1.803 |
| i32 | Node | sparse | 3.369 | 3.494 | 4.020 | 4.036 | 7.677 | 3.866 | 5.452 | 3.568 | 4.423 | 3.811 | 3.862 | 3.429 | 3.455 | 3.853 |
| i32 | Node | above | 0.524 | 1.106 | 1.582 | 1.597 | 2.094 | 1.418 | 2.264 | 3.482 | 1.510 | 1.605 | 0.554 | 0.536 | 1.102 | 0.560 |
| i32 | Node | intervals | 2.962 | 3.056 | 2.658 | 2.559 | 4.149 | 2.545 | 3.114 | 3.545 | 2.075 | 3.193 | 3.226 | 2.920 | 2.975 | 3.265 |
| i32 | Chromium | valid | 1.850 | 2.100 | 2.900 | 2.800 | 6.900 | 2.800 | 4.100 | 3.600 | 2.300 | 2.450 | 2.000 | 1.850 | 2.100 | 2.000 |
| i32 | Chromium | edges | 2.200 | 2.500 | 3.000 | 3.050 | 7.100 | 2.900 | 4.350 | 3.500 | 2.400 | 2.800 | 2.400 | 2.200 | 2.500 | 2.400 |
| i32 | Chromium | scattered | 3.250 | 3.200 | 7.200 | 7.050 | 10.200 | 7.000 | 8.200 | 3.400 | 4.100 | 3.650 | 3.650 | 3.200 | 3.300 | 3.650 |
| i32 | Chromium | burst | 1.800 | 1.950 | 2.600 | 2.700 | 6.600 | 2.700 | 3.850 | 3.400 | 2.200 | 2.300 | 1.900 | 1.750 | 2.000 | 2.000 |
| i32 | Chromium | invalid | 0.500 | 1.100 | 1.600 | 1.550 | 2.000 | 1.400 | 2.100 | 3.150 | 1.450 | 1.200 | 0.550 | 0.550 | 1.100 | 0.550 |
| i32 | Chromium | pulse | 1.850 | 2.150 | 2.950 | 2.750 | 6.550 | 2.700 | 4.000 | 3.600 | 2.750 | 2.450 | 2.000 | 1.900 | 2.050 | 2.000 |
| i32 | Chromium | sparse | 3.300 | 3.350 | 3.900 | 3.900 | 7.250 | 3.600 | 5.550 | 3.500 | 4.250 | 3.600 | 3.750 | 3.250 | 3.350 | 3.800 |
| i32 | Chromium | above | 0.500 | 1.000 | 1.500 | 1.500 | 2.050 | 1.400 | 2.150 | 3.400 | 1.500 | 1.100 | 0.500 | 0.550 | 1.000 | 0.600 |
| i32 | Chromium | intervals | 3.200 | 3.200 | 2.700 | 2.800 | 4.250 | 2.750 | 3.500 | 3.850 | 2.300 | 3.400 | 3.400 | 3.100 | 3.100 | 3.400 |
| i32 | Firefox | valid | 2.000 | 1.000 | 4.000 | 3.000 | 7.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.500 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 3.000 | 4.000 | 7.000 | 8.000 | 10.000 | 7.000 | 9.000 | 3.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 4.000 | 3.500 | 6.000 | 4.000 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 3.000 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 | 1.000 |
| i32 | Firefox | pulse | 2.000 | 2.000 | 3.500 | 3.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | sparse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 6.000 | 4.000 | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 |
| i32 | Firefox | above | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 1.500 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 |
| i32 | Firefox | intervals | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 2.500 | 4.000 | 4.000 | 2.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.500 |
| i32 | WebKit | valid | 4.000 | 4.000 | 6.000 | 6.000 | 10.000 | 6.000 | 6.000 | 5.500 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 |
| i32 | WebKit | edges | 4.000 | 4.000 | 5.500 | 5.000 | 9.000 | 5.000 | 6.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i32 | WebKit | scattered | 5.000 | 5.000 | 9.000 | 9.000 | 12.000 | 8.000 | 9.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i32 | WebKit | burst | 4.000 | 4.000 | 6.000 | 6.000 | 10.000 | 6.000 | 6.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 1.000 |
| i32 | WebKit | invalid | 1.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 4.000 | 5.000 | 1.000 | 1.000 | 1.000 | 1.000 | 3.000 | 0.000 |
| i32 | WebKit | pulse | 3.000 | 4.000 | 6.000 | 5.500 | 9.500 | 6.000 | 5.500 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | sparse | 5.000 | 5.000 | 6.000 | 6.000 | 10.000 | 6.000 | 6.500 | 5.000 | 4.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 |
| i32 | WebKit | above | 1.000 | 3.000 | 3.000 | 2.000 | 4.000 | 3.000 | 4.000 | 5.000 | 1.000 | 1.000 | 0.000 | 1.000 | 3.000 | 1.000 |
| i32 | WebKit | intervals | 4.000 | 4.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.000 | 5.000 | 2.000 | 3.000 | 3.000 | 4.000 | 4.000 | 3.000 |
| i64 | Node | valid | 1.738 | 1.941 | 2.567 | 2.593 | 5.354 | 2.539 | 3.406 | 3.183 | 2.198 | 2.087 | 1.957 | 1.744 | 1.949 | 1.911 |
| i64 | Node | edges | 1.990 | 2.190 | 2.725 | 2.762 | 5.371 | 2.581 | 3.333 | 3.167 | 2.278 | 2.385 | 2.268 | 2.003 | 2.196 | 2.297 |
| i64 | Node | scattered | 2.804 | 2.798 | 6.194 | 6.216 | 8.591 | 6.214 | 7.461 | 3.212 | 3.741 | 3.233 | 3.386 | 2.825 | 2.772 | 3.364 |
| i64 | Node | burst | 1.640 | 1.843 | 2.373 | 2.402 | 4.898 | 2.377 | 3.156 | 2.931 | 2.104 | 1.925 | 1.806 | 1.674 | 1.860 | 1.860 |
| i64 | Node | invalid | 1.231 | 1.376 | 1.635 | 1.645 | 2.002 | 1.568 | 2.320 | 3.089 | 2.845 | 1.527 | 1.214 | 1.161 | 1.364 | 1.284 |
| i64 | Node | pulse | 1.795 | 1.982 | 2.545 | 2.560 | 5.363 | 2.516 | 3.377 | 3.153 | 2.294 | 2.083 | 1.938 | 1.705 | 1.990 | 1.933 |
| i64 | Node | sparse | 2.965 | 3.077 | 3.461 | 3.459 | 6.218 | 3.385 | 4.509 | 3.173 | 4.019 | 3.449 | 3.539 | 2.945 | 3.046 | 3.531 |
| i64 | Node | above | 1.181 | 1.389 | 1.656 | 1.656 | 1.992 | 1.570 | 2.319 | 3.089 | 2.611 | 1.530 | 1.244 | 1.203 | 1.355 | 1.239 |
| i64 | Node | intervals | 2.809 | 2.850 | 2.517 | 2.480 | 3.529 | 2.340 | 2.984 | 3.440 | 2.318 | 3.075 | 3.075 | 2.849 | 2.810 | 3.103 |
| i64 | Chromium | valid | 1.750 | 1.900 | 2.500 | 2.550 | 5.400 | 2.600 | 3.600 | 3.200 | 2.350 | 2.100 | 1.900 | 1.700 | 1.900 | 2.000 |
| i64 | Chromium | edges | 2.000 | 2.200 | 2.700 | 2.700 | 5.400 | 2.600 | 3.600 | 3.200 | 2.300 | 2.400 | 2.300 | 2.000 | 2.300 | 2.400 |
| i64 | Chromium | scattered | 2.700 | 2.700 | 5.950 | 5.850 | 8.400 | 6.100 | 7.400 | 3.100 | 3.600 | 3.100 | 3.300 | 2.750 | 2.750 | 3.300 |
| i64 | Chromium | burst | 1.700 | 1.950 | 2.400 | 2.500 | 5.150 | 2.500 | 3.400 | 3.100 | 2.400 | 2.000 | 1.900 | 1.800 | 1.900 | 1.900 |
| i64 | Chromium | invalid | 1.300 | 1.500 | 1.700 | 1.700 | 2.100 | 1.600 | 2.200 | 3.100 | 1.700 | 1.550 | 1.400 | 1.300 | 1.500 | 1.350 |
| i64 | Chromium | pulse | 1.700 | 1.900 | 2.450 | 2.450 | 5.100 | 2.400 | 3.400 | 3.000 | 2.400 | 2.000 | 1.900 | 1.600 | 1.900 | 1.900 |
| i64 | Chromium | sparse | 2.800 | 2.800 | 3.200 | 3.200 | 5.800 | 3.100 | 4.550 | 2.900 | 3.800 | 3.200 | 3.300 | 2.800 | 2.900 | 3.300 |
| i64 | Chromium | above | 1.200 | 1.400 | 1.600 | 1.650 | 1.900 | 1.500 | 2.050 | 2.850 | 1.650 | 1.450 | 1.250 | 1.200 | 1.400 | 1.300 |
| i64 | Chromium | intervals | 2.600 | 2.600 | 2.300 | 2.300 | 3.300 | 2.200 | 2.900 | 3.200 | 2.200 | 2.850 | 2.900 | 2.700 | 2.650 | 2.900 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 3.500 | 4.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.000 | 3.000 | 7.000 | 6.000 | 9.000 | 7.000 | 8.000 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 3.000 |
| i64 | Firefox | burst | 1.500 | 2.000 | 3.000 | 3.500 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.500 | 2.000 | 1.000 | 1.000 | 1.500 | 1.000 |
| i64 | Firefox | pulse | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 3.000 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | sparse | 3.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 2.500 | 4.000 |
| i64 | Firefox | above | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | 1.000 | 1.000 | 2.000 | 1.500 |
| i64 | Firefox | intervals | 3.000 | 3.000 | 6.000 | 6.000 | 5.000 | 3.000 | 4.000 | 4.000 | 2.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 1.500 |
| i64 | WebKit | edges | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 5.000 | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.000 |
| i64 | WebKit | scattered | 4.000 | 4.000 | 8.000 | 8.000 | 11.000 | 8.000 | 9.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 5.000 | 5.000 | 9.000 | 5.000 | 5.000 | 4.500 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 |
| i64 | WebKit | invalid | 2.000 | 2.500 | 3.000 | 2.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 1.500 | 1.000 | 2.000 | 3.000 | 1.000 |
| i64 | WebKit | pulse | 3.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 4.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | sparse | 5.000 | 5.000 | 6.000 | 6.000 | 9.000 | 6.000 | 6.000 | 5.000 | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 |
| i64 | WebKit | above | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 3.500 | 5.000 | 1.500 | 2.000 | 1.000 | 2.000 | 3.000 | 1.000 |
| i64 | WebKit | intervals | 4.000 | 4.000 | 4.000 | 4.000 | 5.000 | 4.000 | 4.000 | 5.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |

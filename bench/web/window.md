# Conditional updates for rolling sums

On WebKit, the optimized [rolling sum](../../docs/web/rolling.kn) used **25.0% to 38.5% less time with i32** and **28.6% to 42.9% less with i64** on scattered rejections than [2932f27](rolling.md). Each range compares four pairs of medians on the same inputs. On Node, valid i32 readings took **3.3% to 7.9% longer**. This is the only clear loss to 2932f27 in this run. Valid i64 medians also rose in Node, but the control spread leaves that difference uncertain.

The five original peers rarely beat Metal Lang in this test. Adding [two C implementations](window.c.in) changes the result significantly. Metal Lang led the original peers in 23 of 40 cases and the expanded field in five. The single conditional C loop beat Metal Lang on scattered errors in Node and Chromium at both widths. The grouped C version won the i32 burst case in Node. Metal Lang also lost the i64 invalid case in WebKit. No single implementation won everywhere.

## A replacement that can leave the window alone

The earlier [group check](rolling.md) takes the bitwise OR of four readings. If the OR is within the unsigned input limit, all four can be added. For eligible windows, Metal Lang now tries a second test when the first fails. If the bitwise AND also exceeds the limit, all four must be rejected. The loop writes the method’s rejection result four times and leaves the state alone.

For groups the tests cannot settle, Metal Lang checks each reading in turn. After three such groups without an intervening all-valid check, it switches to conditional replacements. The new loop chooses between the incoming value and the old word. On rejection the difference is zero, the cursor advances by zero and the output is the original rejection constant. The selection lasts at most until the next multiple of 256 rows. One to three leftover rows keep the original method body.

[The compiler](../../src/wasm_batch.s) first requires an exact match for the checked replacement, including the load and store offsets, the cursor update, the result and the absence of further effects. It checks the bound from all possible writers before reading a private word on a rejected row. It also requires a mask of consecutive low bits. An uncertain index, a second effect or a different update keeps the original checks. [Lean](../../proofs/WasmChunks.lean) covers the AND bound, the masked cursor, the replacement and the retry boundary. [Execution tests](../../tests/wasm.mjs) include partial resets with stale words, a cursor that can be out of bounds, trapping prefixes, both output layouts and several window sizes. The [browser test](../../tests/wasm_browser.py) calls each prepared batch twice and compares it with scalar calls.

The new paths add 183 Wasm bytes for i32 and 182 for i64. They require `--opt`. The SDK’s default builds stay unchanged.

## Which changes helped

The [first probes](window_probes.py) replace the previous four checked steps in the fallback loop. Select chooses both the saved word and the next cursor. Delta selects a zero difference on rejection. Mask adds the acceptance bit to the cursor before masking. Four repeats Mask four times at fixed offsets. In the first Node i32 schedule, Four took 3.096 ms on scattered errors compared with 5.632 ms for Prior. On clustered errors it took 2.296 ms compared with 2.022 ms for Prior.

The [next probes](window_variants.py) defer conditional updates until the third inconclusive group. Sticky stays in that path to the end. Retry resumes group checks every 256 rows. Fill adds the AND test and uses a short loop for the first two inconclusive groups. Burst expands the short loop into four steps. The compiler follows Fill. It avoids Sticky’s long slowdown after a short burst of bad inputs and uses less code than Burst. The compiler also retains the exact original comparison and extension when deriving each acceptance bit.

The [C variants](window.c.in) append a new batch method to the same scalar methods used previously. C select applies conditional replacements throughout. C groups uses the OR, AND, conditional updates and retries. They keep the same count check, reject the same inputs and preserve the same window. C and C++ refer to the unmodified control loops. All original peers and the prior Metal Lang binaries match the earlier [build records](history/rolling/builds.json).

The original Clang assembly and the [WebKit listings](history/window/webkit.json.gz) both have a per-reading branch in the C control. The optimizing WebKit tier emits two conditional moves in C select and eight in each four-row implementation. The Metal Lang code also accesses a second memory for public data, with extra address and bounds instructions. The [V8 listings](history/window/code.json.gz) show 596 optimized instruction bytes for the C select i32 batch and 2,052 for Metal Lang, including its alternate paths. The measurements do not isolate the effect of code size or memory layout.

## Measurement and scoring

The [driver](rolling.js) times one prepared in-place call over 2,097,155 signed words. It resets state and fills memory before starting the timer. It checks every output, a 16-byte guard and the most recent 64 readings after each call. The [fixture extension](window_variants.py) adds two cases to the original three. Valid has no rejections. Edges has 86,484 rejections in clusters every 97 rows. Scattered has 524,688 selected from the high bits of a seeded generator. Burst rejects the first 12 readings and accepts the rest. Invalid rejects every reading.

Each program runs twice to warm up. A balanced schedule places each program in each position once. The reverse schedule also reverses instance creation, fixture order and engine order. The second full run reverses the width order. For each schedule compare Metal Lang’s median with Prior and the fastest peer in each field. A nonzero gap must exceed the largest difference between duplicate instances of Metal Lang, Prior, grouped C and the identical C and C++ modules. All four schedules must agree for a lead, tie or loss. A zero sample makes the whole case uncertain. All seven zero samples are retained.

The archive contains 27,136 timings in 2,432 rounds. Of these, 512 exploratory rounds tested code changes. Only the 1,920 final rounds count toward the scores. The second probes ran on Node and WebKit. The final runs used all four engines. The monitor recorded CPU and I/O pressure, throttling and some memory pressure. This evidence comes from one loaded x86-64 machine. The scores say nothing about other hosts, other rejection distributions, SDK copy times or worker delivery.

## Reproduce

Replay with Python from the revision introducing this report. The [manifest](history/window/SHA256SUMS) covers every schedule, module description and normalized listing. For a full rebuild, use the [recorded tools](history/window/builds.json), Rust’s wasm32-unknown-unknown target and the [browser prerequisites](README.md).

| Artifact | SHA-256 |
| --- | --- |
| Metal Lang compiler after GNU Binutils 2.47 `objcopy --strip-debug` | `d6290ef42abf2297afdcfa3eb233f5d2d2df4f92980bf470245c7d4160f61dad` |
| Metal Lang help text | `e276f190f0ab4614986912206413f54bf885564b13111de5d7bbe364a567f225` |
| Metal Lang Web SDK | `26935154516135ba2d5ad578bb3deb145e1fc6d1dd79a7ab13c1f7b05dbde7ab` |

```sh
python3 bench/web/window_report.py
python3 bench/web/test_window_runs.py
make -j1 slop
root=build/web-bench
for pair in rolling/58a6239 window/2932f27; do
  rev=${pair#*/}
  src="$root/${pair%/*}/src-$rev"
  mkdir -p "$src"
  git archive "$rev" Makefile src native | tar -x -C "$src"
  make -j1 -C "$src" slop
  cp "$src/slop" "$root/$pair"
done
python3 bench/web/rolling_runs.py
python3 bench/web/window_runs.py
python3 bench/web/window_report.py --rebuilt
```

The rolling builder supplies the original peer binaries. The window builder records the new modules, WABT disassembly, compiler assembly for the new C peers and optimized Node code. Capture WebKit separately with concurrent compilation disabled. The [listing reader](window_listing.py) keeps the optimized function, makes branch targets relative and replaces process-local pointers with labels. Diagnostic calls contribute no timings.

```sh
python3 bench/web/window_webkit.py build/web-bench/window Prior Metal Lang C Zig 'C select' 'C groups'
python3 bench/web/window_report.py --rebuilt --webkit
```

For a new measurement use fresh trial directories and choose an available CPU. Leave a second CPU for the observer. Rebuild the listings above before archiving the new runs.

```sh
cpu=26
python3 bench/web/window_probes.py --cpu "$cpu"
python3 bench/web/window_variants.py --cpu "$cpu"
python3 bench/web/window_runs.py --trial first --cpu "$cpu"
python3 bench/web/window_runs.py --trial second --cpu "$cpu"
python3 bench/web/window_report.py --archive --input build/web-bench/window/new --rebuilt --webkit
```

<!-- window results -->

## Results across 40 cases

| Slop against | Leads | Ties | Uncertain | Losses |
| --- | --- | --- | --- | --- |
| 2932f27 | 11 | 8 | 20 | 1 |
| Original peers | 23 | 0 | 17 | 0 |
| All peers | 5 | 3 | 26 | 6 |

| Width | Engine | Input | Prior | Original peers | All peers | Fastest at least once | Zero samples |
| --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | loss | lead | uncertain | C groups | 0 |
| i32 | Node | edges | uncertain | lead | uncertain | C groups | 0 |
| i32 | Node | scattered | lead | lead | loss | C select | 0 |
| i32 | Node | burst | uncertain | lead | loss | C groups | 0 |
| i32 | Node | invalid | lead | lead | lead | Zig | 0 |
| i32 | Chromium | valid | uncertain | lead | uncertain | C groups | 0 |
| i32 | Chromium | edges | uncertain | lead | uncertain | C groups | 0 |
| i32 | Chromium | scattered | lead | lead | loss | C select | 0 |
| i32 | Chromium | burst | lead | lead | uncertain | C groups | 0 |
| i32 | Chromium | invalid | lead | uncertain | uncertain | C groups, Zig | 0 |
| i32 | Firefox | valid | uncertain | uncertain | uncertain | C groups | 3 |
| i32 | Firefox | edges | tie | uncertain | tie | C groups | 0 |
| i32 | Firefox | scattered | uncertain | uncertain | uncertain | C groups, C select | 0 |
| i32 | Firefox | burst | tie | uncertain | uncertain | C groups | 0 |
| i32 | Firefox | invalid | uncertain | uncertain | uncertain | C, C groups, C++, Rust, Zig | 4 |
| i32 | WebKit | valid | tie | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i32 | WebKit | edges | tie | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i32 | WebKit | scattered | lead | lead | uncertain | C select | 0 |
| i32 | WebKit | burst | uncertain | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i32 | WebKit | invalid | uncertain | uncertain | uncertain | C groups | 0 |
| i64 | Node | valid | uncertain | lead | uncertain | C groups | 0 |
| i64 | Node | edges | uncertain | lead | lead | C groups | 0 |
| i64 | Node | scattered | lead | lead | loss | C select | 0 |
| i64 | Node | burst | lead | lead | lead | C groups | 0 |
| i64 | Node | invalid | uncertain | uncertain | uncertain | Zig | 0 |
| i64 | Chromium | valid | uncertain | lead | lead | C groups, C++ | 0 |
| i64 | Chromium | edges | uncertain | lead | uncertain | C groups | 0 |
| i64 | Chromium | scattered | lead | lead | loss | C select | 0 |
| i64 | Chromium | burst | uncertain | lead | lead | C groups, Zig | 0 |
| i64 | Chromium | invalid | uncertain | uncertain | uncertain | C++, Zig | 0 |
| i64 | Firefox | valid | uncertain | lead | uncertain | C groups | 0 |
| i64 | Firefox | edges | tie | lead | tie | C groups | 0 |
| i64 | Firefox | scattered | lead | lead | uncertain | C groups, C select | 0 |
| i64 | Firefox | burst | tie | lead | tie | C groups | 0 |
| i64 | Firefox | invalid | uncertain | uncertain | uncertain | C, C groups, C++, Rust, Zig | 0 |
| i64 | WebKit | valid | tie | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i64 | WebKit | edges | tie | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i64 | WebKit | scattered | lead | lead | uncertain | C groups, C select | 0 |
| i64 | WebKit | burst | uncertain | uncertain | uncertain | C, C groups, C++, Zig | 0 |
| i64 | WebKit | invalid | uncertain | uncertain | loss | C, C groups, C++, Zig | 0 |

## Module size and generated instructions

Wasm measures the whole module in bytes. V8 counts instruction bytes in the optimized batch function. WebKit counts conditional move instructions in the optimized batch function, including all paths. An empty cell means the listing was not collected.

| Program | i32 Wasm | i32 V8 | i32 WebKit | i64 Wasm | i64 V8 | i64 WebKit |
| --- | --- | --- | --- | --- | --- | --- |
| Prior | 1472 | 1456 | 1 | 1372 | 1384 | 1 |
| Select | 1228 | 1548 |  | 1141 | 1488 |  |
| Delta | 1230 | 1672 |  | 1142 | 1608 |  |
| Mask | 1224 | 1544 |  | 1137 | 1544 |  |
| Four | 1467 | 1536 |  | 1371 | 1536 |  |
| Sticky | 1566 | 1988 |  | 1466 | 2004 |  |
| Retry | 1575 | 1988 |  | 1475 | 2004 |  |
| Fill | 1650 | 2052 |  | 1550 | 2068 |  |
| Burst | 1885 | 1856 |  | 1773 | 1864 |  |
| Slop | 1655 | 2052 | 8 | 1554 | 2044 | 8 |
| C | 458 | 516 | 0 | 462 | 516 | 0 |
| C++ | 458 | 516 |  | 462 | 516 |  |
| Rust | 637 | 312 |  | 656 | 320 |  |
| Zig | 470 | 500 | 0 | 474 | 504 | 0 |
| AssemblyScript | 348 | 616 |  | 351 | 624 |  |
| C select | 454 | 596 | 2 | 463 | 608 | 2 |
| C groups | 1611 | 1884 | 8 | 1631 | 1952 | 8 |

## Recorded conditions

Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0, WebKit 27.2. The files include monitoring gaps. No external acceptance test ran.

| Raw samples | CPU | Observations | Flags |
| --- | --- | --- | --- |
| [i32 probes](history/window/i32-probes.json) | 26 | 27 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 variants](history/window/i32-variants.json) | 26 | 20 | cpu_pressure_over_5pct, cpu_throttle_counter_increased |
| [i32 first](history/window/i32-first.json) | 26 | 83 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i32 second](history/window/i32-second.json) | 26 | 75 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 probes](history/window/i64-probes.json) | 26 | 38 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 variants](history/window/i64-variants.json) | 26 | 31 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 first](history/window/i64-first.json) | 26 | 120 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct |
| [i64 second](history/window/i64-second.json) | 26 | 117 | cpu_pressure_over_5pct, cpu_throttle_counter_increased, io_pressure_over_5pct, memory_pressure_over_5pct |

## Median milliseconds per prepared call

Each cell summarizes eight exploratory or twelve final samples. B marks a second instance of the same module. Clang emitted identical modules for the original C and C++ loops.

### Probes run, forward order

| Width | Engine | Input | Prior | Select | Delta | Mask | Four | C | Prior B | Select B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | edges | 2.022 | 2.258 | 2.211 | 2.369 | 2.296 | 2.760 | 2.092 | 2.524 |
| i32 | Node | scattered | 5.632 | 3.391 | 3.733 | 3.325 | 3.096 | 6.439 | 5.699 | 3.320 |
| i32 | Chromium | edges | 2.050 | 2.400 | 2.400 | 2.400 | 2.350 | 2.750 | 2.100 | 2.500 |
| i32 | Chromium | scattered | 5.900 | 3.250 | 3.850 | 3.350 | 2.950 | 5.950 | 5.650 | 3.450 |
| i32 | Firefox | edges | 2.000 | 3.000 | 3.500 | 3.000 | 3.500 | 6.500 | 3.000 | 3.000 |
| i32 | Firefox | scattered | 6.000 | 4.000 | 4.500 | 3.500 | 3.000 | 8.000 | 6.500 | 5.000 |
| i32 | WebKit | edges | 3.000 | 3.500 | 3.000 | 3.000 | 4.500 | 6.000 | 4.000 | 4.500 |
| i32 | WebKit | scattered | 8.000 | 4.000 | 5.000 | 4.000 | 5.000 | 9.000 | 8.000 | 5.000 |
| i64 | Node | edges | 2.073 | 2.265 | 2.385 | 2.308 | 2.252 | 2.755 | 2.128 | 2.193 |
| i64 | Node | scattered | 6.097 | 3.460 | 3.855 | 3.322 | 3.122 | 6.346 | 6.077 | 3.444 |
| i64 | Chromium | edges | 2.050 | 2.400 | 2.350 | 2.550 | 2.300 | 2.950 | 2.000 | 2.400 |
| i64 | Chromium | scattered | 6.050 | 3.350 | 3.850 | 3.100 | 2.850 | 5.850 | 5.850 | 3.200 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.500 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 7.000 | 4.000 | 4.500 | 3.000 | 3.000 | 7.000 | 7.000 | 5.000 |
| i64 | WebKit | edges | 3.500 | 3.000 | 3.000 | 3.000 | 4.000 | 5.500 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 8.000 | 4.000 | 5.000 | 4.000 | 5.000 | 9.000 | 8.000 | 5.000 |

### Probes run, reverse order

| Width | Engine | Input | Prior | Select | Delta | Mask | Four | C | Prior B | Select B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | edges | 1.829 | 2.103 | 2.156 | 2.115 | 2.105 | 2.513 | 1.851 | 2.155 |
| i32 | Node | scattered | 5.768 | 3.265 | 3.688 | 3.279 | 2.873 | 6.042 | 5.463 | 3.192 |
| i32 | Chromium | edges | 2.000 | 2.550 | 2.400 | 2.500 | 2.450 | 2.750 | 1.950 | 2.400 |
| i32 | Chromium | scattered | 5.500 | 3.150 | 3.800 | 3.100 | 2.850 | 5.950 | 5.450 | 3.150 |
| i32 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 2.000 | 2.500 |
| i32 | Firefox | scattered | 11.000 | 8.000 | 5.000 | 4.000 | 3.500 | 8.000 | 9.000 | 5.500 |
| i32 | WebKit | edges | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 9.000 | 5.000 | 6.000 | 4.500 | 4.000 | 7.000 | 8.000 | 4.000 |
| i64 | Node | edges | 1.942 | 2.035 | 2.194 | 2.149 | 2.095 | 2.566 | 1.848 | 2.065 |
| i64 | Node | scattered | 6.150 | 3.397 | 3.812 | 3.324 | 3.087 | 6.235 | 6.040 | 3.667 |
| i64 | Chromium | edges | 1.950 | 2.300 | 2.350 | 2.300 | 2.100 | 2.600 | 1.950 | 2.250 |
| i64 | Chromium | scattered | 5.600 | 3.100 | 3.700 | 3.000 | 2.800 | 5.950 | 5.500 | 3.200 |
| i64 | Firefox | edges | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 4.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 6.000 | 3.000 | 4.000 | 3.000 | 3.000 | 6.500 | 6.000 | 4.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 3.000 | 3.000 | 3.000 |
| i64 | WebKit | scattered | 8.000 | 4.500 | 5.500 | 4.000 | 3.500 | 6.000 | 7.000 | 4.000 |

### Variants run, forward order

| Width | Engine | Input | Prior | Sticky | Retry | Fill | Burst | C | Prior B | Fill B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | edges | 1.787 | 1.927 | 1.930 | 1.897 | 1.849 | 2.441 | 1.774 | 1.908 |
| i32 | Node | scattered | 5.235 | 2.680 | 3.200 | 3.172 | 3.139 | 5.862 | 5.215 | 3.165 |
| i32 | Node | burst | 1.885 | 2.711 | 1.911 | 1.843 | 1.864 | 2.364 | 1.874 | 1.848 |
| i32 | Node | invalid | 1.138 | 2.642 | 2.672 | 1.168 | 1.132 | 1.277 | 1.166 | 1.132 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 5.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 7.000 | 4.000 | 4.000 | 4.000 | 5.000 | 8.000 | 7.000 | 5.000 |
| i32 | WebKit | burst | 2.500 | 3.000 | 3.000 | 3.000 | 4.000 | 5.000 | 4.000 | 4.000 |
| i32 | WebKit | invalid | 3.000 | 3.000 | 3.500 | 2.500 | 2.000 | 2.000 | 2.000 | 2.500 |
| i64 | Node | edges | 2.031 | 2.141 | 2.209 | 2.143 | 2.116 | 2.672 | 2.042 | 2.104 |
| i64 | Node | scattered | 5.970 | 3.074 | 3.514 | 3.542 | 3.499 | 6.378 | 5.864 | 3.480 |
| i64 | Node | burst | 2.166 | 2.728 | 2.002 | 1.932 | 1.923 | 2.405 | 2.169 | 1.976 |
| i64 | Node | invalid | 1.660 | 2.699 | 2.812 | 1.545 | 1.559 | 1.686 | 1.683 | 1.500 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.500 | 4.000 | 5.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 7.000 | 3.500 | 4.000 | 4.000 | 5.000 | 7.000 | 7.000 | 5.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 3.000 | 3.000 | 3.500 | 5.000 | 3.500 | 4.000 |
| i64 | WebKit | invalid | 2.000 | 4.000 | 3.500 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 |

### Variants run, reverse order

| Width | Engine | Input | Prior | Sticky | Retry | Fill | Burst | C | Prior B | Fill B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | edges | 1.806 | 1.955 | 1.948 | 1.916 | 1.852 | 2.392 | 1.796 | 1.933 |
| i32 | Node | scattered | 5.175 | 2.667 | 3.168 | 3.193 | 3.106 | 5.780 | 5.221 | 3.159 |
| i32 | Node | burst | 1.863 | 2.654 | 1.898 | 1.848 | 1.852 | 2.340 | 1.863 | 1.834 |
| i32 | Node | invalid | 1.145 | 2.655 | 2.718 | 1.176 | 1.182 | 1.265 | 1.152 | 1.139 |
| i32 | WebKit | edges | 4.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 | 3.000 | 3.000 |
| i32 | WebKit | scattered | 7.500 | 5.000 | 5.000 | 4.000 | 4.000 | 6.000 | 7.000 | 4.000 |
| i32 | WebKit | burst | 3.500 | 4.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 |
| i32 | WebKit | invalid | 2.500 | 4.500 | 5.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 |
| i64 | Node | edges | 1.896 | 2.054 | 2.040 | 2.008 | 1.951 | 2.519 | 1.907 | 2.005 |
| i64 | Node | scattered | 5.487 | 2.836 | 3.246 | 3.311 | 3.263 | 5.802 | 5.522 | 3.321 |
| i64 | Node | burst | 2.134 | 2.747 | 1.937 | 1.914 | 1.946 | 2.411 | 2.151 | 1.929 |
| i64 | Node | invalid | 1.608 | 2.712 | 2.731 | 1.438 | 1.371 | 1.633 | 1.643 | 1.447 |
| i64 | WebKit | edges | 4.000 | 4.000 | 4.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 |
| i64 | WebKit | scattered | 7.000 | 4.000 | 5.000 | 4.000 | 4.000 | 6.000 | 7.000 | 4.000 |
| i64 | WebKit | burst | 4.000 | 5.000 | 4.000 | 3.000 | 3.000 | 3.500 | 3.000 | 3.000 |
| i64 | WebKit | invalid | 2.000 | 4.000 | 4.000 | 3.000 | 3.000 | 2.000 | 2.000 | 3.000 |

### First run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | Slop B | Prior B | C groups B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 2.036 | 1.971 | 2.587 | 2.574 | 6.086 | 2.412 | 3.313 | 3.077 | 1.874 | 2.055 | 1.993 | 1.922 |
| i32 | Node | edges | 2.002 | 1.937 | 2.567 | 2.590 | 6.122 | 2.482 | 3.245 | 3.085 | 1.927 | 2.081 | 1.992 | 1.913 |
| i32 | Node | scattered | 3.882 | 5.527 | 6.121 | 6.209 | 8.765 | 6.128 | 6.821 | 2.972 | 3.479 | 3.886 | 5.562 | 3.507 |
| i32 | Node | burst | 2.312 | 2.310 | 2.788 | 2.804 | 6.943 | 2.670 | 3.762 | 3.594 | 2.125 | 2.312 | 2.327 | 2.095 |
| i32 | Node | invalid | 1.140 | 1.264 | 1.378 | 1.409 | 1.842 | 1.259 | 2.013 | 3.047 | 1.329 | 1.122 | 1.253 | 1.339 |
| i32 | Chromium | valid | 2.000 | 2.000 | 2.500 | 2.500 | 5.900 | 2.450 | 3.550 | 3.100 | 2.100 | 2.050 | 2.000 | 2.200 |
| i32 | Chromium | edges | 2.250 | 2.100 | 2.800 | 2.850 | 6.600 | 2.700 | 3.900 | 3.300 | 2.200 | 2.300 | 2.100 | 2.300 |
| i32 | Chromium | scattered | 4.150 | 5.700 | 6.450 | 6.450 | 9.750 | 6.650 | 8.200 | 3.300 | 3.850 | 4.400 | 6.100 | 3.850 |
| i32 | Chromium | burst | 2.050 | 2.200 | 2.450 | 2.500 | 6.050 | 2.400 | 3.450 | 3.050 | 2.100 | 2.000 | 2.300 | 2.100 |
| i32 | Chromium | invalid | 1.300 | 1.500 | 1.400 | 1.400 | 1.800 | 1.300 | 1.900 | 3.100 | 1.400 | 1.300 | 1.400 | 1.300 |
| i32 | Firefox | valid | 2.000 | 2.000 | 4.000 | 3.500 | 7.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 5.000 | 6.000 | 7.000 | 7.000 | 10.000 | 7.500 | 9.000 | 4.000 | 4.000 | 5.000 | 7.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 3.000 | 4.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 1.500 | 3.500 | 3.000 | 1.000 | 1.000 | 2.000 | 1.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 4.000 | 3.000 | 5.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 6.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 5.000 | 8.000 | 7.000 | 7.000 | 8.500 | 8.000 | 9.000 | 5.000 | 6.000 | 6.000 | 8.000 | 6.000 |
| i32 | WebKit | burst | 4.000 | 3.000 | 4.000 | 4.000 | 5.000 | 4.000 | 5.500 | 5.000 | 4.000 | 5.000 | 4.000 | 4.000 |
| i32 | WebKit | invalid | 3.000 | 3.000 | 2.500 | 3.000 | 3.000 | 2.500 | 4.000 | 5.000 | 1.000 | 3.000 | 2.000 | 2.000 |
| i64 | Node | valid | 1.940 | 1.900 | 2.467 | 2.535 | 5.088 | 2.447 | 3.248 | 3.012 | 2.091 | 2.017 | 1.917 | 2.066 |
| i64 | Node | edges | 2.117 | 2.094 | 2.811 | 2.840 | 5.301 | 2.622 | 3.548 | 3.257 | 2.336 | 2.195 | 2.074 | 2.288 |
| i64 | Node | scattered | 3.855 | 5.960 | 6.306 | 6.284 | 8.569 | 6.330 | 7.595 | 3.265 | 3.804 | 3.875 | 5.869 | 3.798 |
| i64 | Node | burst | 1.931 | 2.210 | 2.425 | 2.446 | 4.980 | 2.409 | 3.149 | 3.003 | 2.110 | 1.943 | 2.205 | 2.120 |
| i64 | Node | invalid | 1.645 | 1.730 | 1.750 | 1.795 | 2.080 | 1.688 | 2.434 | 3.129 | 2.515 | 1.690 | 1.798 | 2.665 |
| i64 | Chromium | valid | 2.150 | 2.000 | 2.500 | 2.500 | 5.000 | 2.500 | 3.350 | 3.050 | 2.450 | 2.100 | 2.050 | 2.350 |
| i64 | Chromium | edges | 2.350 | 2.200 | 2.800 | 2.800 | 5.400 | 2.700 | 3.600 | 3.300 | 2.350 | 2.350 | 2.150 | 2.400 |
| i64 | Chromium | scattered | 3.700 | 5.500 | 6.000 | 5.850 | 8.100 | 6.000 | 7.400 | 3.000 | 3.550 | 3.700 | 5.550 | 3.600 |
| i64 | Chromium | burst | 2.150 | 2.300 | 2.500 | 2.500 | 5.050 | 2.500 | 3.400 | 3.100 | 2.400 | 2.100 | 2.200 | 2.400 |
| i64 | Chromium | invalid | 1.750 | 1.700 | 1.800 | 1.750 | 2.100 | 1.700 | 2.150 | 2.950 | 1.800 | 1.800 | 1.700 | 1.700 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.500 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 4.000 | 6.000 | 6.000 | 6.000 | 9.500 | 7.000 | 7.000 | 3.000 | 4.000 | 4.000 | 6.000 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.500 | 3.500 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.500 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 4.000 | 7.000 | 6.000 | 6.000 | 8.000 | 6.000 | 8.000 | 4.500 | 5.000 | 5.000 | 7.500 | 5.500 |
| i64 | WebKit | burst | 3.000 | 3.000 | 3.500 | 4.000 | 6.000 | 3.500 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | invalid | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.000 | 2.000 | 2.500 | 2.500 | 2.500 |

### First run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | Slop B | Prior B | C groups B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.947 | 1.804 | 2.401 | 2.413 | 5.698 | 2.214 | 3.081 | 2.815 | 1.793 | 1.928 | 1.855 | 1.777 |
| i32 | Node | edges | 1.911 | 1.813 | 2.380 | 2.420 | 5.551 | 2.296 | 3.007 | 2.849 | 1.781 | 1.873 | 1.808 | 1.776 |
| i32 | Node | scattered | 3.673 | 5.258 | 5.878 | 6.019 | 8.171 | 5.772 | 6.587 | 2.872 | 3.441 | 3.687 | 5.203 | 3.384 |
| i32 | Node | burst | 1.890 | 1.922 | 2.462 | 2.390 | 5.559 | 2.226 | 3.062 | 2.894 | 1.747 | 1.860 | 1.931 | 1.770 |
| i32 | Node | invalid | 1.083 | 1.205 | 1.309 | 1.332 | 1.692 | 1.196 | 1.846 | 2.891 | 1.315 | 1.093 | 1.271 | 1.309 |
| i32 | Chromium | valid | 2.050 | 2.000 | 2.600 | 2.650 | 6.700 | 2.600 | 3.850 | 3.200 | 2.100 | 2.050 | 2.100 | 2.150 |
| i32 | Chromium | edges | 2.000 | 2.050 | 2.750 | 2.600 | 6.300 | 2.400 | 3.700 | 3.400 | 2.150 | 2.050 | 2.000 | 2.200 |
| i32 | Chromium | scattered | 4.250 | 6.250 | 6.600 | 6.550 | 9.900 | 6.450 | 7.600 | 3.100 | 3.800 | 4.300 | 5.950 | 3.750 |
| i32 | Chromium | burst | 2.450 | 2.600 | 2.900 | 2.900 | 7.000 | 2.800 | 4.000 | 3.600 | 2.500 | 2.400 | 2.650 | 2.400 |
| i32 | Chromium | invalid | 1.350 | 1.650 | 1.500 | 1.500 | 2.000 | 1.400 | 2.100 | 3.350 | 1.400 | 1.300 | 1.600 | 1.400 |
| i32 | Firefox | valid | 1.500 | 2.000 | 3.500 | 3.000 | 6.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 6.500 | 4.000 | 5.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 4.000 | 6.000 | 7.000 | 7.000 | 9.000 | 6.000 | 8.000 | 3.000 | 3.500 | 4.000 | 6.000 | 4.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 4.000 | 3.000 | 7.000 | 4.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 1.000 | 2.000 | 2.000 | 1.000 |
| i32 | WebKit | valid | 4.000 | 4.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | edges | 5.000 | 5.000 | 6.000 | 6.000 | 10.000 | 6.000 | 6.000 | 4.000 | 2.000 | 4.000 | 3.000 | 2.000 |
| i32 | WebKit | scattered | 6.000 | 8.000 | 9.000 | 9.000 | 12.500 | 9.000 | 9.000 | 3.000 | 4.000 | 5.000 | 8.000 | 4.000 |
| i32 | WebKit | burst | 5.000 | 4.000 | 6.000 | 6.000 | 10.000 | 6.000 | 6.000 | 4.000 | 2.000 | 4.000 | 3.000 | 2.000 |
| i32 | WebKit | invalid | 3.000 | 3.000 | 3.000 | 3.000 | 4.000 | 3.000 | 3.000 | 3.500 | 1.000 | 3.000 | 3.000 | 1.000 |
| i64 | Node | valid | 2.047 | 1.977 | 2.464 | 2.487 | 4.986 | 2.448 | 3.207 | 2.973 | 2.125 | 1.967 | 1.994 | 2.144 |
| i64 | Node | edges | 2.064 | 1.994 | 2.601 | 2.583 | 5.071 | 2.495 | 3.146 | 3.035 | 2.167 | 2.076 | 1.993 | 2.168 |
| i64 | Node | scattered | 3.585 | 5.573 | 5.684 | 5.669 | 7.924 | 5.780 | 6.931 | 2.947 | 3.493 | 3.610 | 5.470 | 3.497 |
| i64 | Node | burst | 2.009 | 2.231 | 2.468 | 2.459 | 5.090 | 2.470 | 3.171 | 3.032 | 2.138 | 2.027 | 2.231 | 2.146 |
| i64 | Node | invalid | 1.616 | 1.706 | 1.720 | 1.795 | 2.010 | 1.640 | 2.282 | 2.953 | 2.163 | 1.600 | 1.709 | 2.365 |
| i64 | Chromium | valid | 2.050 | 2.050 | 2.550 | 2.400 | 5.000 | 2.500 | 3.300 | 3.000 | 2.600 | 2.350 | 2.000 | 2.500 |
| i64 | Chromium | edges | 2.100 | 2.000 | 2.700 | 2.600 | 5.050 | 2.500 | 3.450 | 3.000 | 2.250 | 2.300 | 2.000 | 2.250 |
| i64 | Chromium | scattered | 3.700 | 5.600 | 5.950 | 5.950 | 8.100 | 5.900 | 7.350 | 3.100 | 3.550 | 3.800 | 5.500 | 3.600 |
| i64 | Chromium | burst | 2.200 | 2.350 | 2.600 | 2.600 | 5.400 | 2.550 | 3.650 | 3.300 | 2.650 | 2.400 | 2.350 | 2.600 |
| i64 | Chromium | invalid | 1.900 | 1.800 | 1.900 | 1.850 | 2.200 | 1.700 | 2.400 | 3.350 | 1.900 | 1.800 | 1.800 | 1.900 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.500 | 7.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 4.000 | 4.500 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 4.000 | 7.000 | 7.000 | 7.000 | 11.000 | 7.000 | 8.000 | 3.000 | 4.000 | 4.000 | 6.500 | 4.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.500 | 3.000 | 7.000 | 3.500 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 2.000 | 2.000 | 2.000 | 2.500 | 3.000 | 2.500 | 4.000 | 4.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | valid | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | scattered | 5.000 | 7.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.500 | 4.000 | 4.000 | 4.000 | 7.000 | 4.000 |
| i64 | WebKit | burst | 4.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | invalid | 3.000 | 2.000 | 2.500 | 2.500 | 3.000 | 3.000 | 3.000 | 3.000 | 2.000 | 3.000 | 2.000 | 1.500 |

### Second run, forward order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | Slop B | Prior B | C groups B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.865 | 1.785 | 2.355 | 2.304 | 5.583 | 2.179 | 3.037 | 2.841 | 1.718 | 1.872 | 1.789 | 1.720 |
| i32 | Node | edges | 1.902 | 1.808 | 2.431 | 2.447 | 5.626 | 2.292 | 3.017 | 2.853 | 1.781 | 1.899 | 1.798 | 1.790 |
| i32 | Node | scattered | 3.728 | 5.353 | 5.905 | 5.970 | 8.346 | 5.870 | 6.617 | 2.890 | 3.367 | 3.697 | 5.274 | 3.418 |
| i32 | Node | burst | 1.885 | 1.924 | 2.328 | 2.338 | 5.596 | 2.201 | 3.072 | 2.876 | 1.854 | 1.895 | 1.939 | 1.854 |
| i32 | Node | invalid | 1.057 | 1.199 | 1.303 | 1.303 | 1.703 | 1.180 | 1.858 | 2.854 | 1.242 | 1.057 | 1.195 | 1.247 |
| i32 | Chromium | valid | 1.900 | 1.800 | 2.400 | 2.300 | 5.500 | 2.200 | 3.200 | 2.800 | 1.900 | 1.900 | 1.800 | 1.900 |
| i32 | Chromium | edges | 1.900 | 1.800 | 2.450 | 2.400 | 5.700 | 2.300 | 3.300 | 2.800 | 2.000 | 1.900 | 1.800 | 2.000 |
| i32 | Chromium | scattered | 3.700 | 5.400 | 5.800 | 5.850 | 8.500 | 5.800 | 7.000 | 2.900 | 3.400 | 3.700 | 5.450 | 3.400 |
| i32 | Chromium | burst | 1.900 | 2.100 | 2.350 | 2.400 | 5.600 | 2.200 | 3.250 | 2.900 | 2.000 | 1.900 | 2.100 | 2.000 |
| i32 | Chromium | invalid | 1.150 | 1.400 | 1.300 | 1.300 | 1.700 | 1.200 | 1.800 | 2.800 | 1.200 | 1.200 | 1.400 | 1.250 |
| i32 | Firefox | valid | 2.000 | 1.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.500 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 4.000 | 6.000 | 6.500 | 6.000 | 9.000 | 6.000 | 7.000 | 3.000 | 3.000 | 4.000 | 6.000 | 4.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.500 | 3.000 | 1.000 | 1.500 | 2.000 | 1.000 |
| i32 | WebKit | valid | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i32 | WebKit | scattered | 4.000 | 6.500 | 6.000 | 6.000 | 8.000 | 7.000 | 8.000 | 4.500 | 5.000 | 5.000 | 7.000 | 5.500 |
| i32 | WebKit | burst | 3.000 | 3.000 | 3.000 | 3.000 | 4.500 | 3.000 | 5.000 | 4.000 | 4.000 | 4.000 | 3.500 | 4.000 |
| i32 | WebKit | invalid | 2.500 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 4.000 | 1.000 | 3.000 | 2.000 | 1.000 |
| i64 | Node | valid | 2.031 | 1.974 | 2.444 | 2.442 | 5.013 | 2.460 | 3.212 | 3.019 | 2.184 | 2.038 | 2.038 | 2.202 |
| i64 | Node | edges | 2.081 | 2.051 | 2.625 | 2.714 | 5.022 | 2.516 | 3.155 | 3.026 | 2.216 | 2.088 | 2.014 | 2.195 |
| i64 | Node | scattered | 3.573 | 5.505 | 5.865 | 5.751 | 7.942 | 5.907 | 6.984 | 3.010 | 3.483 | 3.573 | 5.473 | 3.449 |
| i64 | Node | burst | 1.974 | 2.189 | 2.472 | 2.476 | 4.957 | 2.419 | 3.129 | 2.967 | 2.101 | 2.000 | 2.160 | 2.090 |
| i64 | Node | invalid | 1.550 | 1.648 | 1.687 | 1.686 | 1.967 | 1.649 | 2.234 | 2.939 | 2.318 | 1.579 | 1.656 | 2.461 |
| i64 | Chromium | valid | 2.200 | 2.100 | 2.700 | 2.600 | 5.500 | 2.600 | 3.600 | 3.200 | 2.400 | 2.150 | 2.100 | 2.400 |
| i64 | Chromium | edges | 2.200 | 2.000 | 2.800 | 2.700 | 5.300 | 2.600 | 3.500 | 3.150 | 2.300 | 2.200 | 2.000 | 2.300 |
| i64 | Chromium | scattered | 3.650 | 5.450 | 5.900 | 5.850 | 8.100 | 5.900 | 7.250 | 3.000 | 3.600 | 3.600 | 5.500 | 3.600 |
| i64 | Chromium | burst | 2.100 | 2.200 | 2.500 | 2.500 | 5.600 | 2.500 | 3.400 | 3.000 | 2.450 | 2.050 | 2.200 | 2.550 |
| i64 | Chromium | invalid | 1.800 | 1.700 | 1.800 | 1.700 | 2.100 | 1.700 | 2.150 | 3.000 | 1.750 | 1.800 | 1.700 | 1.800 |
| i64 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 4.000 | 4.000 | 3.500 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.500 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 4.000 | 6.000 | 7.000 | 7.000 | 10.000 | 7.000 | 8.000 | 3.000 | 4.000 | 4.000 | 6.000 | 3.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 7.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | WebKit | valid | 3.000 | 3.000 | 4.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | edges | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 4.000 | 4.000 |
| i64 | WebKit | scattered | 4.000 | 7.000 | 6.000 | 6.000 | 8.500 | 6.000 | 8.000 | 5.000 | 6.000 | 5.000 | 7.000 | 5.000 |
| i64 | WebKit | burst | 3.000 | 3.000 | 3.000 | 3.000 | 5.000 | 3.000 | 5.000 | 5.000 | 4.000 | 4.000 | 3.500 | 4.000 |
| i64 | WebKit | invalid | 3.000 | 2.000 | 2.000 | 2.000 | 3.000 | 2.000 | 3.000 | 5.000 | 2.000 | 3.000 | 2.000 | 2.000 |

### Second run, reverse order

| Width | Engine | Input | Slop | Prior | C | C++ | Rust | Zig | AssemblyScript | C select | C groups | Slop B | Prior B | C groups B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| i32 | Node | valid | 1.971 | 1.896 | 2.499 | 2.492 | 5.865 | 2.310 | 3.207 | 2.996 | 2.108 | 1.972 | 1.853 | 2.077 |
| i32 | Node | edges | 1.981 | 1.851 | 2.456 | 2.452 | 5.682 | 2.334 | 3.052 | 2.964 | 1.882 | 1.914 | 1.824 | 1.888 |
| i32 | Node | scattered | 3.718 | 5.395 | 5.930 | 5.984 | 8.129 | 5.920 | 6.626 | 2.917 | 3.410 | 3.696 | 5.336 | 3.417 |
| i32 | Node | burst | 1.878 | 1.907 | 2.420 | 2.352 | 5.615 | 2.197 | 3.040 | 2.877 | 1.740 | 1.875 | 1.919 | 1.741 |
| i32 | Node | invalid | 1.047 | 1.177 | 1.298 | 1.286 | 1.669 | 1.161 | 1.817 | 2.810 | 1.226 | 1.059 | 1.182 | 1.245 |
| i32 | Chromium | valid | 1.900 | 1.800 | 2.300 | 2.300 | 5.700 | 2.300 | 3.300 | 2.900 | 2.100 | 1.900 | 1.900 | 2.000 |
| i32 | Chromium | edges | 2.000 | 1.900 | 2.550 | 2.600 | 5.900 | 2.400 | 3.500 | 3.000 | 2.000 | 2.000 | 1.900 | 2.000 |
| i32 | Chromium | scattered | 3.800 | 5.550 | 6.000 | 5.950 | 8.550 | 5.950 | 7.100 | 2.950 | 3.500 | 3.800 | 5.500 | 3.500 |
| i32 | Chromium | burst | 1.900 | 2.100 | 2.400 | 2.300 | 5.600 | 2.200 | 3.200 | 2.800 | 1.950 | 1.900 | 2.100 | 1.900 |
| i32 | Chromium | invalid | 1.200 | 1.400 | 1.300 | 1.300 | 1.700 | 1.200 | 1.800 | 2.900 | 1.300 | 1.200 | 1.500 | 1.200 |
| i32 | Firefox | valid | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | edges | 2.000 | 2.000 | 3.000 | 4.000 | 6.000 | 3.000 | 4.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | scattered | 5.000 | 6.000 | 7.000 | 7.000 | 9.000 | 6.000 | 7.500 | 3.000 | 4.000 | 4.000 | 6.000 | 3.000 |
| i32 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 1.500 | 2.000 | 2.000 | 2.000 |
| i32 | Firefox | invalid | 1.000 | 1.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.500 | 1.500 | 1.500 |
| i32 | WebKit | valid | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 1.000 |
| i32 | WebKit | edges | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | scattered | 5.000 | 8.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.000 | 3.000 | 4.000 | 4.000 | 7.000 | 4.000 |
| i32 | WebKit | burst | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 1.500 | 3.000 | 3.000 | 2.000 |
| i32 | WebKit | invalid | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 3.000 | 3.000 | 1.000 | 3.000 | 2.000 | 1.000 |
| i64 | Node | valid | 1.983 | 1.960 | 2.461 | 2.469 | 5.293 | 2.492 | 3.181 | 3.052 | 2.215 | 1.984 | 1.970 | 2.185 |
| i64 | Node | edges | 2.066 | 2.011 | 2.605 | 2.554 | 5.013 | 2.482 | 3.126 | 2.973 | 2.175 | 2.048 | 2.028 | 2.185 |
| i64 | Node | scattered | 3.552 | 5.451 | 5.713 | 5.659 | 7.890 | 5.741 | 6.908 | 2.981 | 3.448 | 3.530 | 5.407 | 3.390 |
| i64 | Node | burst | 1.907 | 2.172 | 2.458 | 2.441 | 4.974 | 2.405 | 3.175 | 3.062 | 2.118 | 1.944 | 2.157 | 2.088 |
| i64 | Node | invalid | 1.572 | 1.676 | 1.680 | 1.675 | 1.978 | 1.596 | 2.259 | 2.981 | 2.543 | 1.605 | 1.654 | 2.790 |
| i64 | Chromium | valid | 2.000 | 2.000 | 2.500 | 2.450 | 4.950 | 2.400 | 3.250 | 3.050 | 2.300 | 2.050 | 1.950 | 2.400 |
| i64 | Chromium | edges | 2.100 | 2.000 | 2.600 | 2.600 | 5.100 | 2.500 | 3.350 | 3.000 | 2.200 | 2.200 | 2.000 | 2.200 |
| i64 | Chromium | scattered | 3.750 | 5.700 | 6.400 | 5.950 | 8.200 | 6.650 | 7.400 | 3.100 | 3.700 | 3.600 | 5.700 | 3.950 |
| i64 | Chromium | burst | 2.000 | 2.200 | 2.500 | 2.500 | 5.000 | 2.500 | 3.350 | 3.050 | 2.300 | 2.000 | 2.250 | 2.250 |
| i64 | Chromium | invalid | 1.750 | 1.700 | 1.750 | 1.700 | 2.000 | 1.650 | 2.150 | 3.000 | 1.700 | 1.750 | 1.800 | 1.750 |
| i64 | Firefox | valid | 1.500 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | edges | 2.000 | 2.000 | 4.000 | 4.000 | 7.000 | 3.000 | 4.500 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | scattered | 3.500 | 5.500 | 6.000 | 6.000 | 9.500 | 7.000 | 7.500 | 3.000 | 3.000 | 4.000 | 6.000 | 3.000 |
| i64 | Firefox | burst | 2.000 | 2.000 | 3.000 | 3.000 | 6.000 | 3.000 | 3.000 | 3.000 | 2.000 | 2.000 | 2.000 | 2.000 |
| i64 | Firefox | invalid | 1.500 | 2.000 | 2.000 | 2.000 | 2.000 | 2.000 | 3.000 | 3.000 | 2.000 | 1.000 | 2.000 | 2.000 |
| i64 | WebKit | valid | 4.000 | 4.000 | 5.000 | 5.000 | 8.500 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | edges | 4.000 | 4.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | scattered | 5.000 | 7.000 | 8.000 | 8.000 | 11.000 | 8.000 | 8.000 | 3.500 | 3.000 | 4.000 | 7.000 | 4.000 |
| i64 | WebKit | burst | 4.000 | 3.000 | 5.000 | 5.000 | 8.000 | 5.000 | 5.000 | 3.000 | 2.000 | 3.000 | 3.000 | 2.000 |
| i64 | WebKit | invalid | 3.000 | 3.000 | 2.000 | 2.500 | 3.000 | 2.500 | 3.000 | 3.000 | 1.500 | 3.000 | 2.500 | 1.000 |

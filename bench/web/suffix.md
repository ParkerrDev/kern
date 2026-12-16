# Filling the end of a constant row

**Metal Lang's SIMD ripple modules each shrank by 60 bytes. Compared with the previous SDK, median frame time fell in 16 cases, tied in six and rose in 18.** The change helps most on short repeats in Node and Chromium and on a 48,000-pixel row in Firefox. It also removes an overlapping store. The results do not show a general speedup.

## Compared with the previous Metal Lang SDK

| SIMD | Faster | Equal | Slower | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: |
| portable | 10 | 1 | 9 | 5 | 5 |
| relaxed | 6 | 5 | 9 | 6 | 10 |

Each row covers five frame sizes on four engines. Prior is the Metal Lang SDK at `902f5e6`. Stable counts cases where all four orders give the same outcome as the pooled median. The last column counts cases where the gap between the medians is no larger than the gap between two instances of the new Metal Lang binary. These checks show sensitivity to order and instance placement. They do not give confidence intervals.

The [probe](fills.md) and this run agree on the 1,027-pixel frame in Node and Chromium. The compiled relaxed loop reduced median time by 11.6% and 11.3% respectively, with 23 and 27 wins in 28 paired blocks. Firefox tied at the median despite 21 faster blocks. In WebKit the probe's 6.3% reduction reversed to a 3.4% increase. A second instance of the same new module in WebKit ran faster than both at the median.

The 1,535-pixel frame leaves 511 repeated pixels in each row. The new loop's last seven pixels take single-lane stores. Portable Metal Lang was slower on all four engines. Node took 1.4% longer and lost every paired block. Firefox took 6.7% longer, although the identical Metal Lang copy tied the previous SDK. Relaxed Metal Lang lost on Node and WebKit, tied in Firefox and led by 0.4% in Chromium.

The 960-pixel frame never enters the fill loop, yet the portable Firefox median fell 5.6%. The second Metal Lang instance tied the old binary. Code placement, timer resolution and system load can matter even where the executed algorithm is unchanged.

At width 2,400 both Node medians rose by about 1%. WebKit also took longer in both modes. The relaxed Firefox median fell 8.3%, with 12 faster blocks, 11 ties and five slower blocks. The host sampler recorded a gap during this size.

On the panorama, both Firefox medians fell 9.5%, to 39.58 microseconds. WebKit's portable median fell 4.5% and its relaxed median tied. In Node the portable path took 1.3% longer while the identical copy edged out the previous SDK.

## Compared with other languages

| SIMD | Peer | Slop faster | Equal | Slop slower |
| --- | --- | ---: | ---: | ---: |
| portable | Fastest source | 12 | 4 | 4 |
| portable | Hoisted AS | 5 | 5 | 10 |
| portable | Fastest including hoisted AS | 5 | 4 | 11 |
| relaxed | Fastest source | 15 | 3 | 2 |
| relaxed | Hoisted AS | 9 | 3 | 8 |
| relaxed | Fastest including hoisted AS | 8 | 4 | 8 |

| SIMD | Same result in all four orders | Gap no larger than copy spread |
| --- | --- | ---: |
| portable | 8 | 8 |
| relaxed | 10 | 5 |

Fastest source takes the lowest median among C, C++, Rust, Zig and AssemblyScript for the same SIMD mode. Hoisted AS is a separate hand-edited AssemblyScript module with invariant operands moved out of the loop. The combined comparison includes it as an additional peer. Each order gets its own fastest source peer for the stability check. Ties use the stored samples before rounding.

Metal Lang led the best compiler-produced peer in 27 of 40 cases, tied in seven and trailed in six. Only 18 of the 40 outcomes held across all four orders. Including the hand-edited implementation changed the count to 13 leads, eight ties and 19 losses. Five of the six losses against compiler output were in WebKit. The sixth was portable SIMD at width 1,535 in Firefox. The extra Metal Lang instance tied the best source peer in three of those six losses.

The distinction matters even on a frame without a repeated suffix. At 960 × 400 on Node, both Metal Lang modes beat each of the five compiler outputs in all 28 blocks. Hoisted AS beat portable Metal Lang in 27 of those blocks and relaxed Metal Lang in 26. Changing the suffix alone leaves this gap open.

## What changed

In the [ripple shader](../../docs/web/ripples.kn), horizontal position stops changing at column 1,023. The [compiler](../../src/wasm_simd.s) can broadcast lane three of the last computed group once it proves the remaining pixels have that color. This works in both the direct and cached paths. The previous loop required at least four pixels after the computed prefix. Shorter suffixes went through scalar calls. Longer ones ended with a vector store that could overlap an earlier store.

The new loop writes two adjacent 16-byte vectors while eight pixels fit, then writes one 32-bit lane per remaining pixel. A three-pixel suffix needs three stores and no scalar calls. The [Lean proofs](../../proofs/WasmChunks.lean) show how the groups and remainder cover exactly the suffix and why the 32-byte lookahead cannot wrap within the checked memory limit. They cover the arithmetic. The [executable tests](../../tests/wasm.mjs) also compare actual pixels and unused memory, including full pages, every remainder and the fallback for wide uniforms.

The relaxed compiler output is byte-identical to the **Two** probe. TurboFan on this host uses two adjacent `vmovdqu` stores in the repeated loop and `vmovss` for a single lane. The broadcast still goes through `vpextrd`, `vmovd` and `vpshufd`. The Zig relaxed build uses one `vpshufd` for the same broadcast. The [shuffle probe](fills.md) tests that difference separately. WebKit's optimized code for both Metal Lang modes extracts lane zero with `vpextrd` and writes it with `movl`. Those instruction sequences alone do not explain the timing differences.

| Renderer | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Slop portable | 2578 | 6640 | 9072 |
| C portable | 4115 | 8868 | 16112 |
| C++ portable | 4115 | 8868 | 16112 |
| Rust portable | 3843 | 9028 | 9448 |
| Zig portable | 3813 | 8596 | 10400 |
| AssemblyScript portable | 2410 | 4300 | 6716 |
| Slop relaxed | 2583 | 6576 | 8880 |
| C relaxed | 4120 | 8804 | 15920 |
| C++ relaxed | 4120 | 8804 | 15920 |
| Rust relaxed | 3853 | 8908 | 9192 |
| Zig relaxed | 3818 | 8532 | 10272 |
| AssemblyScript relaxed | 2415 | 4240 | 6652 |
| Hoisted portable | 2170 | 4200 | 7128 |
| Hoisted relaxed | 2175 | 4140 | 6936 |
| Prior portable | 2638 | 6612 | 9384 |
| Prior relaxed | 2643 | 6552 | 9192 |

The [code captures](history/suffix/tiers.json) count instruction bytes across all defined functions on x86-64. They run separately from timing. Liftoff code grew by 28 bytes for the portable loop and 24 for the relaxed loop. TurboFan code shrank by 312 bytes in each mode.

## Method and raw data

The [builder](suffix.py) checks every peer hash against the [previous six-language study](six.md) and rebuilds Metal Lang from the same scalar shader. The five compiler-produced peers and Hoisted use the same two-dot arithmetic as before. C and C++ have identical module bytes in each mode. The two Metal Lang copies use their respective current binaries. All 18 entries share the [driver](pixels.js), including the previous Metal Lang pair.

| Frame | Dimensions | Pixels after column 1,023 per row | Calls per block | Observations |
| --- | ---: | ---: | ---: | --- |
| edge | 1,027 × 373 | 3 | 240 | [edge.json](history/suffix/edge.json) |
| scene | 960 × 400 | 0 | 240 | [scene.json](history/suffix/scene.json) |
| odd | 1,535 × 250 | 511 | 240 | [odd.json](history/suffix/odd.json) |
| wide | 2,400 × 160 | 1,376 | 240 | [wide.json](history/suffix/wide.json) |
| panorama | 48,000 × 8 | 46,976 | 480 | [panorama.json](history/suffix/panorama.json) |

Each engine ran four schedules combining forward and reverse module construction with both directions of a seeded shuffle. Each schedule warmed up for three blocks and retained seven. Inputs changed each block. The driver checked the final frame of every block against an independent scalar calculation, including the sentinel beyond the output. It also ran 14 separate checks per module before timing. Timing includes the call and drawing into resident memory. Compilation, verification and display are excluded.

We measured 2,903,040 timed calls in 560 blocks on CPU 27 of one Linux x86-64 host with Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Host observations recorded CPU and I/O pressure and CPU throttling in all five runs. The first three also recorded GPU throttling. None had independent acceptance. The [probe](fills.md) helped select this loop on the same machine and shader. These results do not cover other hardware or applications.

The first process exited with signal 15 during the odd frame after completing edge and scene. [Two sets of printed medians](history/suffix/interrupted.txt) survive for that frame, one line per engine. Each line gives the shape, order, engine and per-frame milliseconds in the JSON `sha256` key order. They lack the underlying block samples and are excluded. During recovery a compiler output write failed with E06 and a compiler link failed with a filesystem space error. The rebuilt module matched the probe. We checked the saved bytes, source fingerprints, Rust entry points and tool versions before restarting the entire odd frame and continuing with wide and panorama.

## Portable SIMD

Times are pooled medians in milliseconds per frame across 28 blocks. Time change is relative to Prior. Negative means faster. Each paired count gives faster, equal and slower blocks for Metal Lang against that column.

### Previous SDK

| Frame | Engine | Prior | Slop | Time change | Paired | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 0.088853 | 0.080818 | -9.0% | 24/0/4 | yes | no |
| edge | chromium | 0.092708 | 0.082083 | -11.5% | 23/0/5 | no | no |
| edge | firefox | 0.091667 | 0.085417 | -6.8% | 21/3/4 | yes | no |
| edge | webkit | 0.114583 | 0.120833 | +5.5% | 12/1/15 | no | no |
| scene | node | 0.074729 | 0.074727 | -0.002% | 15/0/13 | no | yes |
| scene | chromium | 0.087083 | 0.085625 | -1.7% | 12/0/16 | no | no |
| scene | firefox | 0.075000 | 0.070833 | -5.6% | 15/7/6 | no | yes |
| scene | webkit | 0.102083 | 0.104167 | +2.0% | 13/0/15 | no | no |
| odd | node | 0.060151 | 0.060969 | +1.4% | 0/0/28 | yes | no |
| odd | chromium | 0.062083 | 0.062708 | +1.0% | 12/2/14 | no | no |
| odd | firefox | 0.062500 | 0.066667 | +6.7% | 2/8/18 | no | yes |
| odd | webkit | 0.081250 | 0.083333 | +2.6% | 14/0/14 | no | no |
| wide | node | 0.053350 | 0.053862 | +1.0% | 5/0/23 | yes | no |
| wide | chromium | 0.056875 | 0.055417 | -2.6% | 15/1/12 | no | no |
| wide | firefox | 0.054167 | 0.054167 | equal | 16/4/8 | no | yes |
| wide | webkit | 0.066667 | 0.068750 | +3.1% | 7/6/15 | no | no |
| panorama | node | 0.043238 | 0.043791 | +1.3% | 9/0/19 | yes | yes |
| panorama | chromium | 0.044583 | 0.043750 | -1.9% | 14/1/13 | no | no |
| panorama | firefox | 0.043750 | 0.039583 | -9.5% | 21/1/6 | no | no |
| panorama | webkit | 0.045833 | 0.043750 | -4.5% | 12/12/4 | no | no |

### Frame times

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 0.080818 | 0.104122 | 0.102109 | 0.108498 | 0.104692 | 0.233131 | 0.078444 | 0.080682 |
| edge | chromium | 0.082083 | 0.110417 | 0.113125 | 0.109792 | 0.107083 | 0.110833 | 0.079792 | 0.083542 |
| edge | firefox | 0.085417 | 0.085417 | 0.087500 | 0.095833 | 0.091667 | 0.085417 | 0.083333 | 0.085417 |
| edge | webkit | 0.120833 | 0.116667 | 0.116667 | 0.116667 | 0.116667 | 0.118750 | 0.110417 | 0.116667 |
| scene | node | 0.074727 | 0.096576 | 0.096584 | 0.099201 | 0.096557 | 0.213200 | 0.071838 | 0.074684 |
| scene | chromium | 0.085625 | 0.108333 | 0.104167 | 0.114167 | 0.106042 | 0.102500 | 0.081458 | 0.085417 |
| scene | firefox | 0.070833 | 0.075000 | 0.075000 | 0.083333 | 0.079167 | 0.079167 | 0.070833 | 0.075000 |
| scene | webkit | 0.104167 | 0.112500 | 0.112500 | 0.108333 | 0.116667 | 0.104167 | 0.104167 | 0.104167 |
| odd | node | 0.060969 | 0.078634 | 0.078692 | 0.080843 | 0.079446 | 0.153255 | 0.061413 | 0.061085 |
| odd | chromium | 0.062708 | 0.080417 | 0.083542 | 0.082708 | 0.080208 | 0.082083 | 0.061667 | 0.063125 |
| odd | firefox | 0.066667 | 0.066667 | 0.062500 | 0.070833 | 0.066667 | 0.066667 | 0.062500 | 0.062500 |
| odd | webkit | 0.083333 | 0.085417 | 0.087500 | 0.087500 | 0.091667 | 0.081250 | 0.083333 | 0.083333 |
| wide | node | 0.053862 | 0.064805 | 0.064837 | 0.065816 | 0.065135 | 0.112292 | 0.054234 | 0.053828 |
| wide | chromium | 0.055417 | 0.074167 | 0.067917 | 0.069167 | 0.067083 | 0.067083 | 0.062500 | 0.055417 |
| wide | firefox | 0.054167 | 0.054167 | 0.054167 | 0.060417 | 0.058333 | 0.058333 | 0.054167 | 0.054167 |
| wide | webkit | 0.068750 | 0.066667 | 0.066667 | 0.077083 | 0.070833 | 0.066667 | 0.066667 | 0.068750 |
| panorama | node | 0.043791 | 0.044311 | 0.044114 | 0.044787 | 0.044091 | 0.046753 | 0.043768 | 0.043196 |
| panorama | chromium | 0.043750 | 0.044687 | 0.044167 | 0.044375 | 0.044583 | 0.044479 | 0.044063 | 0.043750 |
| panorama | firefox | 0.039583 | 0.043750 | 0.043750 | 0.043750 | 0.043750 | 0.043750 | 0.043750 | 0.039583 |
| panorama | webkit | 0.043750 | 0.043750 | 0.043750 | 0.056250 | 0.043750 | 0.043750 | 0.043750 | 0.043750 |

### Paired blocks

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 5/0/23 | 17/0/11 |
| edge | chromium | 27/0/1 | 28/0/0 | 27/0/1 | 27/0/1 | 27/0/1 | 6/0/22 | 12/4/12 |
| edge | firefox | 14/6/8 | 14/5/9 | 25/1/2 | 22/3/3 | 18/3/7 | 8/5/15 | 10/8/10 |
| edge | webkit | 15/5/8 | 22/2/4 | 16/2/10 | 18/3/7 | 11/8/9 | 12/1/15 | 12/1/15 |
| scene | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 1/0/27 | 15/0/13 |
| scene | chromium | 26/0/2 | 25/0/3 | 25/0/3 | 25/0/3 | 26/0/2 | 10/0/18 | 14/0/14 |
| scene | firefox | 10/9/9 | 13/10/5 | 24/1/3 | 22/3/3 | 22/3/3 | 7/12/9 | 10/11/7 |
| scene | webkit | 16/6/6 | 16/4/8 | 18/4/6 | 15/5/8 | 13/8/7 | 14/0/14 | 14/0/14 |
| odd | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 23/0/5 | 15/0/13 |
| odd | chromium | 26/0/2 | 26/0/2 | 26/0/2 | 26/0/2 | 26/0/2 | 11/2/15 | 16/0/12 |
| odd | firefox | 8/9/11 | 8/7/13 | 22/2/4 | 11/10/7 | 14/9/5 | 4/5/19 | 9/7/12 |
| odd | webkit | 11/14/3 | 14/12/2 | 22/6/0 | 14/12/2 | 0/12/16 | 14/0/14 | 14/0/14 |
| wide | node | 27/0/1 | 27/0/1 | 27/0/1 | 27/0/1 | 28/0/0 | 23/0/5 | 8/0/20 |
| wide | chromium | 26/0/2 | 21/0/7 | 22/1/5 | 21/1/6 | 23/0/5 | 21/1/6 | 10/1/17 |
| wide | firefox | 13/7/8 | 12/6/10 | 22/2/4 | 21/3/4 | 14/8/6 | 11/8/9 | 11/6/11 |
| wide | webkit | 5/14/9 | 6/15/7 | 27/0/1 | 6/19/3 | 1/15/12 | 10/3/15 | 14/3/11 |
| panorama | node | 21/0/7 | 17/0/11 | 20/0/8 | 19/0/9 | 22/0/6 | 18/0/10 | 5/0/23 |
| panorama | chromium | 20/1/7 | 21/1/6 | 20/2/6 | 21/0/7 | 21/1/6 | 15/2/11 | 16/1/11 |
| panorama | firefox | 22/1/5 | 21/3/4 | 21/1/6 | 21/4/3 | 21/2/5 | 22/3/3 | 10/6/12 |
| panorama | webkit | 8/4/16 | 7/5/16 | 28/0/0 | 7/4/17 | 7/4/17 | 5/9/14 | 9/15/4 |

## Relaxed SIMD

### Previous SDK

| Frame | Engine | Prior | Slop | Time change | Paired | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 0.070830 | 0.062647 | -11.6% | 23/0/5 | yes | no |
| edge | chromium | 0.071875 | 0.063750 | -11.3% | 27/0/1 | yes | no |
| edge | firefox | 0.070833 | 0.070833 | equal | 21/2/5 | no | yes |
| edge | webkit | 0.120833 | 0.125000 | +3.4% | 10/11/7 | no | yes |
| scene | node | 0.057468 | 0.057504 | +0.1% | 9/0/19 | no | yes |
| scene | chromium | 0.058542 | 0.060000 | +2.5% | 12/4/12 | no | no |
| scene | firefox | 0.058333 | 0.058333 | equal | 11/9/8 | no | yes |
| scene | webkit | 0.108333 | 0.108333 | equal | 9/10/9 | no | yes |
| odd | node | 0.050442 | 0.050742 | +0.6% | 3/0/25 | yes | no |
| odd | chromium | 0.052083 | 0.051875 | -0.4% | 14/1/13 | no | yes |
| odd | firefox | 0.054167 | 0.054167 | equal | 6/7/15 | no | yes |
| odd | webkit | 0.083333 | 0.085417 | +2.5% | 11/3/14 | no | yes |
| wide | node | 0.046524 | 0.046873 | +0.7% | 3/0/25 | yes | no |
| wide | chromium | 0.048125 | 0.049792 | +3.5% | 10/2/16 | no | no |
| wide | firefox | 0.050000 | 0.045833 | -8.3% | 12/11/5 | no | no |
| wide | webkit | 0.066667 | 0.070833 | +6.2% | 2/13/13 | no | no |
| panorama | node | 0.043170 | 0.042864 | -0.7% | 15/0/13 | no | no |
| panorama | chromium | 0.043438 | 0.043542 | +0.2% | 9/2/17 | no | yes |
| panorama | firefox | 0.043750 | 0.039583 | -9.5% | 20/3/5 | yes | no |
| panorama | webkit | 0.045833 | 0.045833 | equal | 6/21/1 | yes | yes |

### Frame times

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 0.062647 | 0.108100 | 0.107980 | 0.108698 | 0.104929 | 0.232370 | 0.062722 | 0.062525 |
| edge | chromium | 0.063750 | 0.109583 | 0.107500 | 0.110000 | 0.108125 | 0.105833 | 0.063333 | 0.063333 |
| edge | firefox | 0.070833 | 0.075000 | 0.077083 | 0.083333 | 0.085417 | 0.075000 | 0.066667 | 0.066667 |
| edge | webkit | 0.125000 | 0.125000 | 0.122917 | 0.122917 | 0.125000 | 0.114583 | 0.114583 | 0.114583 |
| scene | node | 0.057504 | 0.098637 | 0.098699 | 0.099326 | 0.098336 | 0.213269 | 0.056507 | 0.057457 |
| scene | chromium | 0.060000 | 0.112083 | 0.106667 | 0.106875 | 0.101250 | 0.104167 | 0.057083 | 0.058958 |
| scene | firefox | 0.058333 | 0.066667 | 0.066667 | 0.070833 | 0.075000 | 0.066667 | 0.058333 | 0.058333 |
| scene | webkit | 0.108333 | 0.112500 | 0.112500 | 0.108333 | 0.110417 | 0.108333 | 0.108333 | 0.108333 |
| odd | node | 0.050742 | 0.078042 | 0.078122 | 0.081339 | 0.078311 | 0.153203 | 0.051879 | 0.050826 |
| odd | chromium | 0.051875 | 0.082917 | 0.080417 | 0.081667 | 0.079167 | 0.083333 | 0.053958 | 0.052500 |
| odd | firefox | 0.054167 | 0.058333 | 0.058333 | 0.058333 | 0.062500 | 0.058333 | 0.054167 | 0.054167 |
| odd | webkit | 0.085417 | 0.089583 | 0.095833 | 0.095833 | 0.087500 | 0.085417 | 0.087500 | 0.087500 |
| wide | node | 0.046873 | 0.065546 | 0.065436 | 0.066214 | 0.065738 | 0.112473 | 0.047566 | 0.046813 |
| wide | chromium | 0.049792 | 0.068958 | 0.067708 | 0.068750 | 0.068542 | 0.066250 | 0.048542 | 0.049375 |
| wide | firefox | 0.045833 | 0.050000 | 0.050000 | 0.054167 | 0.056250 | 0.050000 | 0.050000 | 0.045833 |
| wide | webkit | 0.070833 | 0.070833 | 0.072917 | 0.079167 | 0.070833 | 0.070833 | 0.066667 | 0.070833 |
| panorama | node | 0.042864 | 0.044020 | 0.044129 | 0.044809 | 0.044280 | 0.047115 | 0.043406 | 0.042856 |
| panorama | chromium | 0.043542 | 0.044063 | 0.043958 | 0.044583 | 0.044167 | 0.044583 | 0.043854 | 0.043437 |
| panorama | firefox | 0.039583 | 0.043750 | 0.043750 | 0.043750 | 0.043750 | 0.043750 | 0.043750 | 0.039583 |
| panorama | webkit | 0.045833 | 0.045833 | 0.043750 | 0.056250 | 0.043750 | 0.043750 | 0.043750 | 0.044792 |

### Paired blocks

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 14/0/14 | 14/0/14 |
| edge | chromium | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 15/3/10 | 16/2/10 |
| edge | firefox | 23/1/4 | 21/3/4 | 25/0/3 | 23/0/5 | 20/4/4 | 3/8/17 | 6/8/14 |
| edge | webkit | 14/9/5 | 20/4/4 | 13/7/8 | 15/6/7 | 10/9/9 | 8/8/12 | 10/7/11 |
| scene | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 2/0/26 | 14/0/14 |
| scene | chromium | 27/0/1 | 26/0/2 | 27/0/1 | 26/0/2 | 27/0/1 | 8/1/19 | 15/0/13 |
| scene | firefox | 22/2/4 | 21/3/4 | 22/2/4 | 25/1/2 | 18/4/6 | 5/12/11 | 10/7/11 |
| scene | webkit | 15/4/9 | 14/11/3 | 4/13/11 | 6/12/10 | 1/15/12 | 3/16/9 | 7/10/11 |
| odd | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 27/0/1 | 18/0/10 |
| odd | chromium | 27/0/1 | 27/0/1 | 27/0/1 | 27/0/1 | 28/0/0 | 23/0/5 | 18/1/9 |
| odd | firefox | 15/7/6 | 19/5/4 | 18/4/6 | 24/1/3 | 19/4/5 | 8/6/14 | 9/9/10 |
| odd | webkit | 12/16/0 | 28/0/0 | 28/0/0 | 14/0/14 | 14/0/14 | 14/1/13 | 14/1/13 |
| wide | node | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 28/0/0 | 24/0/4 | 11/0/17 |
| wide | chromium | 27/1/0 | 27/0/1 | 26/0/2 | 27/0/1 | 26/0/2 | 13/0/15 | 11/1/16 |
| wide | firefox | 20/6/2 | 19/5/4 | 23/4/1 | 25/2/1 | 18/7/3 | 11/9/8 | 8/11/9 |
| wide | webkit | 8/11/9 | 15/13/0 | 28/0/0 | 8/12/8 | 4/16/8 | 3/11/14 | 5/19/4 |
| panorama | node | 26/0/2 | 27/0/1 | 28/0/0 | 27/0/1 | 28/0/0 | 24/0/4 | 14/0/14 |
| panorama | chromium | 21/0/7 | 22/0/6 | 20/0/8 | 20/1/7 | 22/0/6 | 17/1/10 | 12/3/13 |
| panorama | firefox | 25/2/1 | 24/3/1 | 19/2/7 | 22/3/3 | 22/2/4 | 21/3/4 | 7/8/13 |
| panorama | webkit | 6/17/5 | 2/17/9 | 28/0/0 | 6/10/12 | 7/11/10 | 9/9/10 | 8/11/9 |

## Reproduce

Use the [web toolchain](README.md#reproduce) and run from the root of the checkout that introduced this report. Pick an available CPU for another run. The [report checker](suffix_report.py) verifies all the observations, schedules, module identities, pixel counts and tables. The code capture also saves V8 and WebKit disassembly under `build/web-bench/suffix`.

```sh
make -j1 slop
mkdir -p build
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
git show 5379aca:docs/downloads/slop-web.zip > build/stack-reference.zip
git show 902f5e6:docs/downloads/slop-web.zip > build/fill-reference.zip
python3 bench/web/suffix_report.py
python3 bench/web/test_suffix.py
python3 bench/web/halfwords_codegen.py --suffix
cmp build/web-bench/suffix/tiers.json bench/web/history/suffix/tiers.json
python3 bench/web/suffix.py --cpu 27 --output build/suffix-trial
python3 bench/web/suffix_report.py --input build/suffix-trial
```

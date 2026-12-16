# Copying completed rows in a Wasm frame

**Metal Lang cut median frame time by 22.8% to 34.5% at 160 × 2,400 and by 80.2% to 85.2% at 8 × 48,000** against its previous SDK. At those two sizes it led in 575 of 576 paired blocks across four engines and two SIMD modes. A single repeated row at 374 × 1,025 gave mixed results. Neither landscape case had a consistent outcome against the previous SDK across all four schedules.

The other compilers also benefit from copying rows. On the narrowest frame, Rust led Metal Lang in Node and Chromium in both modes. Across all 40 comparisons Metal Lang led the fastest of five other compiler outputs 22 times, tied eight times and trailed ten times. Including a hand-edited AssemblyScript control gave eight leads, eight ties and 24 losses.

## What changes in the compiler

The [ripple shader](../../docs/web/ripples.kn) clamps both coordinates at 1,023. Every column can have its own color. At any fixed column, all rows from index 1,023 onward have that column's color at row 1,023. The [renderer](../../src/wasm_simd.s) now proves when this property holds for a pure expression in either SIMD mode. A shader with no finite bound on its vertical dependence keeps the original row loop.

The compiler analyzes each coordinate separately. A pure operation stops varying once all of its operands stop varying, including the condition of a select. For `min(y,b)`, the first usable row must also reach an upper bound on `b`. For example, `min(y,bit(min(y,37),7))` stays in the range zero through seven but keeps changing up to row 37. Using row seven as the source would be wrong.

The render entry checks the original width times height against memory using unsigned 64-bit arithmetic. A failed check traps before any store. A zero dimension returns immediately. Narrow rows without a complete vector and frames with a uniform outside signed 32-bit range use the original scalar path.

The emitter keeps the checked byte length on the Wasm stack and caps the number of rows it computes through the first steady row. Both the direct loop and the column cache work within those rows. The cache may occupy the source row temporarily. Every computed pixel, including any scalar tail and repeated right edge, replaces the scratch data before the first copy.

Each `memory.copy` reads from the start of the first steady row. It takes the smaller of the complete matching span and the space left in the frame. A 2,400-row frame with 1,024 computed rows copies 1,376 rows in eleven calls. The first ten copy 1,023 rows in total. The eleventh copies 353. The [proofs](../../proofs/WasmChunks.lean) cover equality at every column, positive progress, disjoint source and destination, the final partial copy and a maximum of 29 steps under the module's page limit.

The [tests](../../tests/wasm.mjs) compare both varying and repeated rows with scalar output. They cover forwarded coordinates, changing clamp bounds, unequal widths, direct and cached execution, wide uniforms, exact pages and unused bytes after the frame. The new cases checked 15,283,676 pixels and 60 oversized frames on this host.

## Against the previous SDK

The two controls use the exact portable and relaxed modules from [8a276e7](radii.md). No copies covers Scene and Wide. Copies covers First, Tall and Strip. Stable counts cases where the outcome against the prior build was the same in all four orders. Within copy spread counts gaps no larger than the difference between two instances of the current Metal Lang bytes.

| Frames | SIMD | Faster | Equal | Slower | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| No copies | portable | 3 | 2 | 3 | 0 | 6 |
| Copies | portable | 9 | 1 | 2 | 8 | 2 |
| All | portable | 12 | 3 | 5 | 8 | 8 |
| No copies | relaxed | 3 | 3 | 2 | 0 | 6 |
| Copies | relaxed | 8 | 1 | 3 | 8 | 3 |
| All | relaxed | 11 | 4 | 5 | 8 | 9 |

In the first frame with one row to copy, Node's portable median fell by 3.5%, although the previous build won 21 of the 36 blocks. Chromium and Firefox took 3.9% and 5.9% longer with the new build. WebKit tied. In relaxed mode the new version trailed in three cases and tied in WebKit.

At 2,400 × 160, the two Chromium portable medians differed by less than 0.001%. The tables retain the ordering of those unrounded values. This gap was smaller than the spread between duplicate instances and is too small to interpret as a speed change.

## Against other compilers

The [builder](repeated.py) adds the same height limit and doubling copies to the prior C, C++, Rust, Zig and AssemblyScript sources. Each checks the full output size first. Rust uses checked lengths and two disjoint slices. The Metal Lang shader source is unchanged. Only Hoisted AS starts from hand-edited Wasm. Its original portable and relaxed hashes must match the previous study before the new copy loop is added.

Fastest source takes the lowest median of the five compiler outputs. The combined row includes the hand-edited AssemblyScript control. Each row covers five sizes on four engines. Equal means the unrounded medians matched.

| SIMD | Peer | Slop faster | Equal | Slop slower |
| --- | --- | ---: | ---: | ---: |
| portable | Fastest source | 10 | 5 | 5 |
| portable | Hoisted AS | 7 | 4 | 9 |
| portable | Fastest including hoisted AS | 4 | 4 | 12 |
| relaxed | Fastest source | 12 | 3 | 5 |
| relaxed | Hoisted AS | 5 | 5 | 10 |
| relaxed | Fastest including hoisted AS | 4 | 4 | 12 |

| SIMD | Same result in all four orders | Gap no larger than copy spread |
| --- | --- | ---: |
| portable | 13 | 6 |
| relaxed | 15 | 5 |

The consistency and copy spread counts here use the fastest source result. They measure sensitivity to the order and to duplicate instances. They are not confidence intervals.

On Tall, the new portable renderer led the five matched source builds in Node and Chromium. Firefox tied the fastest. WebKit took 79.17 microseconds against 75.00 for C++. AssemblyScript led relaxed Metal Lang on WebKit. With Hoisted AS included, Metal Lang had no outright lead on Tall in either mode.

On Strip, Rust beat portable Metal Lang in 30 of 36 Node blocks and 23 Chromium blocks. Firefox tied the fastest source result in each mode. In WebKit, Rust led portable Metal Lang and Zig led relaxed Metal Lang. C and C++ produced identical Wasm within each mode. Both sets of independent timings appear below.

## Portable SIMD

Times are median milliseconds per frame. Negative changes are faster. Paired counts faster, equal and slower blocks for Metal Lang against the previous SDK in the first table and against the named column in the third.

| Frame | Engine | Prior | Slop | Time change | Paired | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.073985 | 0.074098 | +0.2% | 23/0/13 | no | yes |
| scene | chromium | 0.073958 | 0.074583 | +0.8% | 15/4/17 | no | yes |
| scene | firefox | 0.075000 | 0.075000 | equal | 12/11/13 | no | yes |
| scene | webkit | 0.104167 | 0.104167 | equal | 15/6/15 | no | yes |
| wide | node | 0.057646 | 0.057231 | -0.7% | 27/0/9 | no | yes |
| wide | chromium | 0.057083 | 0.057083 | under 0.001% slower | 17/3/16 | no | yes |
| wide | firefox | 0.058333 | 0.056250 | -3.6% | 15/13/8 | no | no |
| wide | webkit | 0.081250 | 0.077083 | -5.1% | 16/7/13 | no | no |
| first | node | 0.093969 | 0.090674 | -3.5% | 15/0/21 | no | yes |
| first | chromium | 0.100833 | 0.104792 | +3.9% | 14/2/20 | no | no |
| first | firefox | 0.106250 | 0.112500 | +5.9% | 13/7/16 | no | no |
| first | webkit | 0.116667 | 0.116667 | equal | 16/1/19 | no | yes |
| tall | node | 0.085952 | 0.061146 | -28.9% | 36/0/0 | yes | no |
| tall | chromium | 0.086042 | 0.061250 | -28.8% | 36/0/0 | yes | no |
| tall | firefox | 0.087500 | 0.062500 | -28.6% | 35/0/1 | yes | no |
| tall | webkit | 0.120833 | 0.079167 | -34.5% | 36/0/0 | yes | no |
| strip | node | 0.253128 | 0.047313 | -81.3% | 36/0/0 | yes | no |
| strip | chromium | 0.254583 | 0.047500 | -81.3% | 36/0/0 | yes | no |
| strip | firefox | 0.279167 | 0.045833 | -83.6% | 36/0/0 | yes | no |
| strip | webkit | 0.337500 | 0.050000 | -85.2% | 36/0/0 | yes | no |

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.074098 | 0.099428 | 0.100277 | 0.100383 | 0.098363 | 0.168270 | 0.072841 | 0.075219 |
| scene | chromium | 0.074583 | 0.100208 | 0.099167 | 0.100000 | 0.098333 | 0.102708 | 0.072500 | 0.073958 |
| scene | firefox | 0.075000 | 0.079167 | 0.079167 | 0.081250 | 0.079167 | 0.075000 | 0.075000 | 0.075000 |
| scene | webkit | 0.104167 | 0.110417 | 0.110417 | 0.108333 | 0.108333 | 0.106250 | 0.108333 | 0.106250 |
| wide | node | 0.057231 | 0.070097 | 0.070572 | 0.071205 | 0.070312 | 0.101040 | 0.057519 | 0.057651 |
| wide | chromium | 0.057083 | 0.070000 | 0.070000 | 0.072708 | 0.069167 | 0.070000 | 0.057500 | 0.057292 |
| wide | firefox | 0.056250 | 0.062500 | 0.058333 | 0.062500 | 0.062500 | 0.058333 | 0.058333 | 0.056250 |
| wide | webkit | 0.077083 | 0.079167 | 0.079167 | 0.087500 | 0.079167 | 0.077083 | 0.079167 | 0.079167 |
| first | node | 0.090674 | 0.116864 | 0.116460 | 0.111255 | 0.113263 | 0.184732 | 0.086328 | 0.094379 |
| first | chromium | 0.104792 | 0.124375 | 0.126250 | 0.120417 | 0.117083 | 0.127083 | 0.096667 | 0.101667 |
| first | firefox | 0.112500 | 0.104167 | 0.104167 | 0.114583 | 0.108333 | 0.104167 | 0.097917 | 0.116667 |
| first | webkit | 0.116667 | 0.129167 | 0.125000 | 0.116667 | 0.125000 | 0.120833 | 0.120833 | 0.116667 |
| tall | node | 0.061146 | 0.067599 | 0.067699 | 0.067777 | 0.066885 | 0.096211 | 0.057916 | 0.061119 |
| tall | chromium | 0.061250 | 0.067500 | 0.067500 | 0.068125 | 0.066875 | 0.068333 | 0.057917 | 0.061458 |
| tall | firefox | 0.062500 | 0.062500 | 0.062500 | 0.066667 | 0.062500 | 0.062500 | 0.058333 | 0.062500 |
| tall | webkit | 0.079167 | 0.077083 | 0.075000 | 0.077083 | 0.079167 | 0.075000 | 0.079167 | 0.079167 |
| strip | node | 0.047313 | 0.048646 | 0.048568 | 0.046933 | 0.047759 | 0.048391 | 0.047285 | 0.047288 |
| strip | chromium | 0.047500 | 0.048750 | 0.048750 | 0.047083 | 0.047917 | 0.047917 | 0.047917 | 0.047500 |
| strip | firefox | 0.045833 | 0.050000 | 0.050000 | 0.050000 | 0.045833 | 0.045833 | 0.045833 | 0.047917 |
| strip | webkit | 0.050000 | 0.050000 | 0.050000 | 0.045833 | 0.050000 | 0.050000 | 0.050000 | 0.050000 |

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 11/0/25 | 20/0/16 |
| scene | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 3/0/33 | 13/8/15 |
| scene | firefox | 29/7/0 | 28/6/2 | 35/1/0 | 30/5/1 | 14/14/8 | 8/17/11 | 12/15/9 |
| scene | webkit | 17/7/12 | 18/5/13 | 16/11/9 | 17/4/15 | 14/4/18 | 18/1/17 | 16/6/14 |
| wide | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 24/0/12 | 17/0/19 |
| wide | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 23/4/9 | 21/4/11 |
| wide | firefox | 27/5/4 | 24/8/4 | 34/1/1 | 26/6/4 | 19/12/5 | 19/10/7 | 12/11/13 |
| wide | webkit | 11/17/8 | 16/11/9 | 30/5/1 | 18/9/9 | 6/11/19 | 14/4/18 | 16/4/16 |
| first | node | 36/0/0 | 36/0/0 | 35/0/1 | 36/0/0 | 36/0/0 | 0/0/36 | 20/0/16 |
| first | chromium | 35/0/1 | 35/0/1 | 35/0/1 | 34/0/2 | 36/0/0 | 5/0/31 | 20/3/13 |
| first | firefox | 6/4/26 | 8/1/27 | 21/7/8 | 7/4/25 | 6/6/24 | 0/4/32 | 11/12/13 |
| first | webkit | 17/7/12 | 17/3/16 | 6/13/17 | 17/1/18 | 14/8/14 | 18/0/18 | 17/1/18 |
| tall | node | 35/0/1 | 35/0/1 | 35/0/1 | 35/0/1 | 36/0/0 | 2/0/34 | 18/0/18 |
| tall | chromium | 34/1/1 | 36/0/0 | 36/0/0 | 35/1/0 | 35/0/1 | 0/0/36 | 12/6/18 |
| tall | firefox | 8/17/11 | 7/16/13 | 28/6/2 | 5/16/15 | 10/19/7 | 3/8/25 | 12/16/8 |
| tall | webkit | 13/7/16 | 13/5/18 | 12/8/16 | 15/3/18 | 10/6/20 | 14/5/17 | 13/13/10 |
| strip | node | 32/0/4 | 32/0/4 | 6/0/30 | 31/0/5 | 32/0/4 | 14/0/22 | 12/0/24 |
| strip | chromium | 29/2/5 | 28/0/8 | 8/5/23 | 31/1/4 | 24/5/7 | 22/2/12 | 20/4/12 |
| strip | firefox | 13/16/7 | 14/16/6 | 16/13/7 | 11/13/12 | 9/15/12 | 9/17/10 | 14/12/10 |
| strip | webkit | 6/15/15 | 8/17/11 | 3/11/22 | 5/15/16 | 7/19/10 | 8/12/16 | 11/18/7 |

## Relaxed SIMD

| Frame | Engine | Prior | Slop | Time change | Paired | Stable | Within copy spread |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.058918 | 0.058095 | -1.4% | 16/0/20 | no | yes |
| scene | chromium | 0.058750 | 0.058750 | equal | 11/8/17 | no | yes |
| scene | firefox | 0.058333 | 0.058333 | equal | 5/10/21 | no | yes |
| scene | webkit | 0.110417 | 0.112500 | +1.9% | 6/15/15 | no | no |
| wide | node | 0.050287 | 0.050345 | +0.1% | 18/0/18 | no | yes |
| wide | chromium | 0.050208 | 0.050000 | -0.4% | 14/7/15 | no | no |
| wide | firefox | 0.050000 | 0.050000 | equal | 8/14/14 | no | yes |
| wide | webkit | 0.083333 | 0.079167 | -5.0% | 17/5/14 | no | yes |
| first | node | 0.079287 | 0.079908 | +0.8% | 17/0/19 | no | yes |
| first | chromium | 0.084167 | 0.087708 | +4.2% | 9/2/25 | no | no |
| first | firefox | 0.093750 | 0.095833 | +2.2% | 11/6/19 | no | yes |
| first | webkit | 0.116667 | 0.116667 | equal | 20/2/14 | no | yes |
| tall | node | 0.071213 | 0.054818 | -23.0% | 36/0/0 | yes | no |
| tall | chromium | 0.071250 | 0.055000 | -22.8% | 36/0/0 | yes | no |
| tall | firefox | 0.070833 | 0.054167 | -23.5% | 36/0/0 | yes | no |
| tall | webkit | 0.127083 | 0.083333 | -34.4% | 36/0/0 | yes | no |
| strip | node | 0.248527 | 0.047201 | -81.0% | 36/0/0 | yes | no |
| strip | chromium | 0.240000 | 0.047500 | -80.2% | 36/0/0 | yes | no |
| strip | firefox | 0.254167 | 0.045833 | -82.0% | 36/0/0 | yes | no |
| strip | webkit | 0.316667 | 0.050000 | -84.2% | 36/0/0 | yes | no |

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.058095 | 0.099925 | 0.100414 | 0.100304 | 0.098817 | 0.218501 | 0.057408 | 0.059208 |
| scene | chromium | 0.058750 | 0.099167 | 0.098333 | 0.101458 | 0.098958 | 0.098542 | 0.057292 | 0.058750 |
| scene | firefox | 0.058333 | 0.066667 | 0.066667 | 0.075000 | 0.075000 | 0.070833 | 0.058333 | 0.058333 |
| scene | webkit | 0.112500 | 0.112500 | 0.116667 | 0.112500 | 0.116667 | 0.112500 | 0.112500 | 0.112500 |
| wide | node | 0.050345 | 0.070918 | 0.071019 | 0.072101 | 0.070576 | 0.121541 | 0.051936 | 0.050474 |
| wide | chromium | 0.050000 | 0.070000 | 0.070000 | 0.070417 | 0.070000 | 0.067917 | 0.051250 | 0.050000 |
| wide | firefox | 0.050000 | 0.054167 | 0.054167 | 0.058333 | 0.058333 | 0.058333 | 0.054167 | 0.050000 |
| wide | webkit | 0.079167 | 0.081250 | 0.081250 | 0.089583 | 0.085417 | 0.081250 | 0.077083 | 0.085417 |
| first | node | 0.079908 | 0.115700 | 0.112523 | 0.114130 | 0.112686 | 0.230246 | 0.073235 | 0.080575 |
| first | chromium | 0.087708 | 0.122708 | 0.125208 | 0.119583 | 0.120833 | 0.123125 | 0.080417 | 0.090208 |
| first | firefox | 0.095833 | 0.091667 | 0.091667 | 0.108333 | 0.093750 | 0.095833 | 0.083333 | 0.091667 |
| first | webkit | 0.116667 | 0.120833 | 0.129167 | 0.120833 | 0.120833 | 0.120833 | 0.120833 | 0.116667 |
| tall | node | 0.054818 | 0.066520 | 0.066446 | 0.067102 | 0.066330 | 0.116242 | 0.051341 | 0.054799 |
| tall | chromium | 0.055000 | 0.066667 | 0.066250 | 0.067500 | 0.066667 | 0.066250 | 0.051458 | 0.055000 |
| tall | firefox | 0.054167 | 0.054167 | 0.058333 | 0.062500 | 0.058333 | 0.062500 | 0.054167 | 0.054167 |
| tall | webkit | 0.083333 | 0.077083 | 0.081250 | 0.079167 | 0.079167 | 0.075000 | 0.083333 | 0.081250 |
| strip | node | 0.047201 | 0.048548 | 0.048582 | 0.046699 | 0.047929 | 0.048828 | 0.046736 | 0.047171 |
| strip | chromium | 0.047500 | 0.049583 | 0.049583 | 0.046250 | 0.047917 | 0.047917 | 0.047500 | 0.047500 |
| strip | firefox | 0.045833 | 0.045833 | 0.045833 | 0.045833 | 0.045833 | 0.045833 | 0.050000 | 0.050000 |
| strip | webkit | 0.050000 | 0.050000 | 0.050000 | 0.050000 | 0.045833 | 0.050000 | 0.050000 | 0.050000 |

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 9/0/27 | 20/0/16 |
| scene | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 4/3/29 | 16/3/17 |
| scene | firefox | 31/1/4 | 32/0/4 | 32/1/3 | 33/0/3 | 33/1/2 | 5/14/17 | 5/15/16 |
| scene | webkit | 11/16/9 | 15/18/3 | 4/16/16 | 15/14/7 | 2/21/13 | 5/10/21 | 14/15/7 |
| wide | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 32/0/4 | 15/0/21 |
| wide | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 32/0/4 | 18/4/14 |
| wide | firefox | 25/8/3 | 27/5/4 | 32/1/3 | 30/2/4 | 33/0/3 | 22/9/5 | 14/10/12 |
| wide | webkit | 12/15/9 | 19/10/7 | 32/4/0 | 16/7/13 | 14/8/14 | 11/9/16 | 15/7/14 |
| first | node | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 2/0/34 | 17/0/19 |
| first | chromium | 35/0/1 | 35/0/1 | 35/0/1 | 34/0/2 | 34/0/2 | 6/1/29 | 23/2/11 |
| first | firefox | 7/6/23 | 7/9/20 | 33/0/3 | 17/9/10 | 11/9/16 | 1/4/31 | 9/9/18 |
| first | webkit | 24/9/3 | 35/1/0 | 22/11/3 | 19/1/16 | 19/2/15 | 19/4/13 | 18/5/13 |
| tall | node | 35/0/1 | 34/0/2 | 36/0/0 | 36/0/0 | 36/0/0 | 3/0/33 | 15/0/21 |
| tall | chromium | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 36/0/0 | 1/0/35 | 12/4/20 |
| tall | firefox | 11/19/6 | 17/13/6 | 33/3/0 | 26/9/1 | 30/5/1 | 7/18/11 | 9/18/9 |
| tall | webkit | 5/12/19 | 3/18/15 | 5/7/24 | 8/14/14 | 3/12/21 | 4/10/22 | 9/17/10 |
| strip | node | 33/0/3 | 34/0/2 | 9/0/27 | 33/0/3 | 33/0/3 | 6/0/30 | 16/0/20 |
| strip | chromium | 32/1/3 | 31/0/5 | 4/0/32 | 22/5/9 | 23/3/10 | 12/7/17 | 14/6/16 |
| strip | firefox | 13/15/8 | 11/17/8 | 11/15/10 | 13/10/13 | 15/11/10 | 15/14/7 | 15/13/8 |
| strip | webkit | 10/17/9 | 13/19/4 | 7/20/9 | 5/14/17 | 11/20/5 | 8/17/11 | 12/17/7 |

## Machine code and size

Both Metal Lang modules grew by 96 Wasm bytes and 456 optimized V8 bytes. Portable SIMD still uses the signed distance calculation. Relaxed SIMD retains its exact byte lookup. Both have one bulk copy site after the two rendering paths. The C, C++ and Zig compiler assembly also shows `memory.copy`. Rust has separate copy sites for short tails. The [code sizes](history/repeated/tiers.json) include the instruction regions of all defined functions.

| Build | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Slop portable | 2666 | 6904 | 9320 |
| C portable | 4193 | 9360 | 16260 |
| C++ portable | 4193 | 9360 | 16260 |
| Rust portable | 4003 | 9224 | 9476 |
| Zig portable | 3876 | 9336 | 10624 |
| AssemblyScript portable | 2496 | 4452 | 6984 |
| Slop relaxed | 2679 | 6940 | 9336 |
| C relaxed | 4220 | 9408 | 16388 |
| C++ relaxed | 4220 | 9408 | 16388 |
| Rust relaxed | 4015 | 9268 | 9540 |
| Zig relaxed | 3903 | 9384 | 10752 |
| AssemblyScript relaxed | 2523 | 4528 | 7176 |
| Hoisted portable | 2251 | 4452 | 7508 |
| Hoisted relaxed | 2278 | 4488 | 7636 |
| Prior portable | 2570 | 6544 | 8864 |
| Prior relaxed | 2583 | 6576 | 8880 |

The V8 TurboFan x86-64 dumps show an indirect call and a result check in the new Metal Lang and AssemblyScript copy loops. WebKit's optimized dump includes a C call and short-copy loads and stores associated with the same Wasm opcode. These separate captures describe generated code. They do not measure how often each implementation enters a particular engine path.

## How to reproduce

| Frame | Width | Height | Rows computed by the new SIMD loop | Rows copied |
| --- | ---: | ---: | ---: | ---: |
| [Scene](history/repeated/scene.json) | 960 | 400 | 400 | 0 |
| [Wide](history/repeated/wide.json) | 2,400 | 160 | 160 | 0 |
| [First](history/repeated/first.json) | 374 | 1,025 | 1,024 | 1 |
| [Tall](history/repeated/tall.json) | 160 | 2,400 | 1,024 | 1,376 |
| [Strip](history/repeated/strip.json) | 8 | 48,000 | 1,024 | 46,976 |

The [driver](pixels.js) and [extra checks](repeated.py) exercise 20 boundary frames and two rejection cases for each instance before timing. All 18 entries run together. Each schedule uses three warmups and nine measured blocks of 240 calls per entry. Inputs change between blocks. The driver checks the final frame against a scalar implementation and inspects unused memory outside timing. Each runtime runs four schedules combining module creation order and the direction of the seeded shuffle. The 720 measured blocks include every order and size.

All runs used CPU 27 on one Linux x86-64 host, Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Every size recorded CPU pressure, I/O pressure and CPU throttling. These are local measurements of one shader with independent acceptance still open. Compilation, host display, other processors and other shaders remain unmeasured here.

Use the [web toolchain](README.md#reproduce) at the commit introducing this report. Choose a free CPU and a fresh output directory. Generated sources, compiler assembly, Wasm disassembly, V8 code for both tiers and WebKit optimized code stay under `build/web-bench/repeated`.

```sh
make -j1 slop
mkdir -p build
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
git show 5379aca:docs/downloads/slop-web.zip > build/stack-reference.zip
git show 8a276e7:docs/downloads/slop-web.zip > build/radii-reference.zip
python3 bench/web/repeated_report.py
python3 bench/web/test_repeated.py
python3 bench/web/halfwords_codegen.py --repeated
cmp build/web-bench/repeated/tiers.json bench/web/history/repeated/tiers.json
python3 bench/web/repeated.py --cpu 27 --output build/repeated-trial
python3 bench/web/repeated_report.py --input build/repeated-trial
```

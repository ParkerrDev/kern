# Independent halfword sums in the renderer

For a 960 × 400 frame the portable Metal Lang renderer took 0.097 to 0.124 ms on this host. That is 10.0% to 12.9% less than [8ada99d](history/8ada99d/ripples-simd.wat) in the same trials. The optimization also helps [AssemblyScript](loops.ts). With the same change it led the new renderer on Firefox at 960 × 400 and 2,400 × 160 and on WebKit at 960 × 400.

On WebKit at 2,400 × 160 the prototype led the original AssemblyScript in 21 of 22 pairs and tied once. Its 0.07222 ms pooled median was below the matched AssemblyScript median of 0.07500 ms, but an identical copy also took 0.07500 ms. The reverse order tied the matched peer. The gap is too small for a reliable performance claim.

At 48,000 × 8 most of each row repeats a single color. Several comparisons change direction with order. The new module lost 10 of 22 pairs to 8ada99d on WebKit despite a lower pooled median. Firefox tied the previous median. The [raw runs](history/halfwords/) retain all measurements.

## How the loop works

The [compiler](../../src/wasm_lanes.s) puts each rotated coordinate at the top of its own 16-bit lane. For an index of n bits starting at bit k, it shifts the input left by 16 minus k minus n before packing. It requires k + n ≤ 16. Independent wrapping halfword addition keeps a carry out of the adjacent field. A single unsigned shift by 16 minus n then selects the indices. The [proof](../../proofs/WasmDivision.lean) covers packing, extraction and the addition including halfword overflow. The existing guards on the frame, quotient, rotation and private intermediates still apply.

The first cached add, shift and swizzle are at Wasm offsets 0x636, 0x63b and 0x63e in Halfwords and 0x2a9, 0x2ae and 0x2b1 in AS halfwords. WABT 1.0.42 and REA 6.9.0 found the four exports unchanged and no imports in either compiler build. The interface comparison ID was `ev_fbddec14acdc5e199a722c5555caf58f2643d3d977d6e2bc2f29ee3295ab5d96`. Each raw run records the four binary digests and the duplicate control.

In the captured x86-64 code, V8 used `vpaddw` and immediate `vpsrlw` in place of `vpaddd`, `vpsrld` and `vpand`. WebKit no longer used `vandps` between the shift and swizzle. It still loaded the shift count into a vector register in each group. Both engines kept the saturating byte add, byte shuffle and signed dot product. The compiler's Wasm shrank from 2,738 to 2,719 bytes and optimized V8 code from 9,492 to 9,468 bytes. The AssemblyScript changes reduced the corresponding sizes from 2,607 to 2,515 and 7,036 to 6,908. Captures were separate from timing. Firefox machine code, non-x86 architectures and other languages remain untested in this comparison.

## Median milliseconds per frame

The last four columns give counts of faster, equal and slower blocks for Halfwords relative to the named build. Copy instantiates the prototype again. AS halfwords applies the transformation to AssemblyScript. AssemblyScript uses the unchanged four-vector source. The [driver](halfwords.py) checks both historical binary digests.

| Frame | Engine | Halfwords | 8ada99d | AssemblyScript | AS halfwords | Copy | vs 8ada99d | vs AS | vs AS halfwords | vs copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wide | node | 0.06369 | 0.07001 | 0.13843 | 0.12555 | 0.06279 | 20/0/2 | 22/0/0 | 22/0/0 | 8/0/14 |
| wide | chromium | 0.06403 | 0.07069 | 0.09278 | 0.08042 | 0.06389 | 20/0/2 | 22/0/0 | 22/0/0 | 12/1/9 |
| wide | firefox | 0.06528 | 0.07083 | 0.06944 | 0.06389 | 0.06389 | 20/0/2 | 18/3/1 | 2/10/10 | 8/6/8 |
| wide | webkit | 0.07222 | 0.08056 | 0.08056 | 0.07500 | 0.07500 | 20/2/0 | 21/1/0 | 13/5/4 | 8/7/7 |
| scene | node | 0.09689 | 0.11119 | 0.26806 | 0.24540 | 0.09696 | 22/0/0 | 22/0/0 | 22/0/0 | 14/0/8 |
| scene | chromium | 0.10097 | 0.11472 | 0.16444 | 0.13639 | 0.09931 | 21/0/1 | 22/0/0 | 22/0/0 | 11/0/11 |
| scene | firefox | 0.10000 | 0.11111 | 0.10833 | 0.09722 | 0.10000 | 21/0/1 | 19/0/3 | 3/4/15 | 10/8/4 |
| scene | webkit | 0.12361 | 0.13889 | 0.13472 | 0.12083 | 0.12500 | 22/0/0 | 21/0/1 | 7/5/10 | 10/6/6 |
| odd | node | 0.07725 | 0.08783 | 0.20537 | 0.18729 | 0.07995 | 20/0/2 | 22/0/0 | 22/0/0 | 14/0/8 |
| odd | chromium | 0.07583 | 0.08556 | 0.12431 | 0.10028 | 0.07542 | 22/0/0 | 22/0/0 | 22/0/0 | 14/0/8 |
| odd | firefox | 0.07778 | 0.08889 | 0.08611 | 0.08056 | 0.07778 | 21/1/0 | 20/1/1 | 12/7/3 | 11/3/8 |
| odd | webkit | 0.09028 | 0.10278 | 0.10000 | 0.09167 | 0.09167 | 19/1/2 | 22/0/0 | 6/10/6 | 8/7/7 |
| panorama | node | 0.04627 | 0.04673 | 0.04994 | 0.04964 | 0.04593 | 13/0/9 | 20/0/2 | 19/0/3 | 11/0/11 |
| panorama | chromium | 0.04758 | 0.04908 | 0.05067 | 0.04933 | 0.04875 | 13/0/9 | 19/0/3 | 16/0/6 | 9/0/13 |
| panorama | firefox | 0.05833 | 0.05833 | 0.05917 | 0.06000 | 0.05750 | 10/5/7 | 9/4/9 | 12/1/9 | 6/4/12 |
| panorama | webkit | 0.05167 | 0.05250 | 0.05667 | 0.05750 | 0.05333 | 9/3/10 | 11/7/4 | 11/7/4 | 10/2/10 |

The [wide](history/halfwords/wide.json), [scene](history/halfwords/scene.json) and [odd](history/halfwords/odd.json) inputs use 2,400 × 160, 960 × 400 and 1,535 × 250 pixels with 360 calls per block. The [panorama](history/halfwords/panorama.json) uses 600. The [runner](pixels.js) compares each final frame and the complete unused space with an independent formula outside timing. Frame setup, cache writes and output writes are timed. Inputs change between blocks. Display, compilation and input generation are excluded.

Each runtime ran two orders with three warmups followed by eleven retained blocks per order. The second order reverses the runtime and within-block schedules. Instantiation order stays fixed. Entries use pooled medians. Data came from Linux x86-64 on CPU 27, using Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. CPU pressure and throttling were reported throughout. I/O pressure and GPU throttling occurred in some studies. These exploratory results lack independent acceptance.

## Reproduce

Start with the [benchmark tools](README.md#reproduce), AssemblyScript 0.28.9 and WABT 1.0.42. Select an available CPU with another available for the observer. Use a new output directory on each timing run.

```sh
make -j1 wasm
python3 bench/web/check_halfwords.py
python3 bench/web/halfwords_codegen.py
python3 bench/web/halfwords.py --cpu 27 --output build/halfword-trial
python3 bench/web/check_halfwords.py --input build/halfword-trial
```

The archived runs pin the lane emitter before the optional relaxed instruction was added. Fresh runs verify the current emitter. The checker rebuilds both compiler versions of the shader from current source and the archived Wasm text respectively. It checks module and source hashes, schedules, frame counts, sample lengths and finite positive times. Generated AssemblyScript, Wasm and machine code are under `build/web-bench/halfwords`. Use 484f6d0 to repeat the older four-vector and canvas studies with their original compiler, SDK and harness.

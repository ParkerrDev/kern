# Computing a packed color with two dot products

**The new compiler reduced median frame time for both SDK renderers in all eight engine and size combinations.** For 960 × 400, the relaxed build took 29.0% less time in Node, 29.6% less in Chromium, 30.0% less in Firefox and 13.0% less in WebKit. The portable build saved 13.1% to 25.7%. For 2,400 × 160, the relaxed build saved 7.4% to 18.2% and the portable build saved 7.4% to 16.7%.

AssemblyScript also benefited from the transformation. At 960 × 400 the new Metal Lang relaxed build took 2.3% longer than the matched AssemblyScript shift in Node, 1.4% longer in Chromium and 2.6% longer in WebKit. Firefox tied at the median, with ten faster, fifteen equal and nineteen slower blocks for Metal Lang. For the wider frame Metal Lang had the lower relaxed median in Node, Chromium and WebKit and tied on Firefox. The WebKit lead was similar to the difference between identical copies, with seventeen paired wins and seventeen losses against AssemblyScript.

The portable comparison differs. On the smaller width Metal Lang led on WebKit, tied on Firefox and trailed on Node and Chromium. The experimental rounded multiply still gave the lowest WebKit median at both widths. AssemblyScript had the lower Q15 median at 960 × 400 and Metal Lang had the lower one at 2,400 × 160. These comparisons cover two languages on a single host.

## How the clamp supplies the color offset

The [ripple shader](../../docs/web/ripples.kn) looks up two heights between zero and four. Their weighted sum is `s = 2*i + j`. The previous cached loop computed `4278979851 + 859671 * min(8, s)` for each pixel. The output stores the low 32 bits, so the offset is also representable as the signed word −15,987,445.

The [compiler](../../src/wasm_lanes.s) now factors the slope and offset into products small enough for signed 16-bit lanes. The following values apply to this shader.

1. The first dot product uses weights 138 and 69. This yields `69*s`, at most 828, so the two halfwords in the result are `[69*s, 0]`.
2. A signed minimum with `[552, -1255]` gives `[69*min(8, s), -1255]`. The unused high halfword now holds a factor of the offset.
3. The second dot product uses weights 12,459 and 12,739. Since `69*12459 = 859671` and `-1255*12739 = -15987445`, the stored pixel is unchanged.

The compiler recognizes a constant cap followed by a constant multiply and add, in either operand order. It tries positive divisors up to the square root of each magnitude with a bound of 32,767 candidates. It also bounds the first divisor by the maximum sum and cap. The scaled weights, the scaled cap and every possible first dot must fit in nonnegative signed halfwords. A failed check retains the earlier arithmetic. The cache loads, store order, scalar tail, full frame guard and fallback for wide uniforms stay intact.

[Lean](../../proofs/WasmDivision.lean) models the range of the first dot and the final low word given exact factors. The proof covers the arithmetic. The [tests](../../tests/wasm.mjs) separately exercise the emitted code and check the scalar result, suffix and untouched memory. They cover both operand orders, negative factors, a prime square, out-of-range sums, factors that do not fit and nonconstant operands.

## Compared builds

- Dot and Portable dot are the new relaxed and portable SDK renderers. Stack and Portable come from the SDK at `5379aca`. Both generations have the same [stack layout for temporary colors](stack-frames.md). The demo uses portable SIMD.
- AS dot and AS portable dot use the same transformation in the hand-edited [AssemblyScript](loops.ts) controls. Their previous versions are AS shift and AS portable. The [builder](palette.py) replaces the weights, cap, scale and offset only in the cached loop and its constant setup.
- Q15 dot and AS Q15 dot also use the [rounded multiply](q15.md) for the lookup. Their earlier versions are Stack Q15 and AS all. These are experimental builds. Copy and AS copy instantiate Dot and AS dot a second time.

## Generated code

Optimized x86-64 captures in V8 and WebKit show the same three instructions in the new loops of both languages. The first `vpmaddwd` applies the scaled weights, `vpminsw` inserts the negative factor and the second `vpmaddwd` finishes the color. Both earlier loops used `vpmaddwd`, `vpminsd`, `vpmulld` and `vpaddd`. WebKit still constructs the shift count in a vector register. Its Q15 loop uses `vpmulhrsw` before the table lookup instead. These captures do not isolate individual instruction costs.

The new constant setup costs 20 Wasm bytes and the five color sites save 25. Each SDK renderer shrank by five bytes. At gzip level 9 the portable build grew by 19 bytes and the relaxed build grew by 17. REA inspected all six new modules with WABT 1.0.42. The IDs for Dot and AS dot were `ev_d79b74d8bdfdb5a4fc27232c1aca42b335e0b761dc26a8c79990f1f40410e0de` and `ev_f5fc4e27b8e29b4c69deb0f1fb414250e126d7c1d1202084aff86d5b2b8553d8`.

| Build | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Dot | 2643 | 6552 | 9192 |
| AS dot | 2175 | 4140 | 6936 |
| Portable dot | 2638 | 6612 | 9384 |
| AS portable dot | 2170 | 4200 | 7128 |
| Q15 dot | 2659 | 6632 | 9404 |
| AS Q15 dot | 2189 | 4220 | 7120 |
| Stack | 2648 | 6596 | 9340 |
| AS shift | 2220 | 4228 | 7192 |
| Portable | 2643 | 6660 | 9468 |
| AS portable | 2215 | 4288 | 7448 |
| Stack Q15 | 2664 | 6660 | 9336 |
| AS all | 2234 | 4308 | 7312 |

[Instruction sizes](history/palette/tiers.json) cover the entire module with one function for AssemblyScript and three for Metal Lang, including the scalar and batch entries. Machine code was captured separately from the timing runs.

## Median milliseconds per frame

Scene uses 960 × 400 pixels. Wide uses 2,400 × 160 and includes a repeated suffix. The [driver](pixels.js) crosses forward and reverse module creation with both directions of a seeded shuffle. Each schedule starts with three warmups and keeps all eleven 360-call blocks. The input changes between blocks. The driver checks each final frame against a scalar reference. It also checks unused memory on preflight cases, including scalar tails and wide uniforms. Times exclude compilation, display and verification.

| Frame | Engine | Dot | AS dot | Portable dot | AS portable dot | Q15 dot | AS Q15 dot | Stack | AS shift | Portable | AS portable | Stack Q15 | AS all | Copy | AS copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.05930 | 0.05795 | 0.07659 | 0.07409 | 0.07613 | 0.07325 | 0.08348 | 0.08278 | 0.09578 | 0.09394 | 0.10022 | 0.09745 | 0.05899 | 0.05856 |
| scene | chromium | 0.05944 | 0.05861 | 0.07694 | 0.07417 | 0.07625 | 0.07417 | 0.08444 | 0.08222 | 0.09625 | 0.09542 | 0.10194 | 0.09972 | 0.05958 | 0.05861 |
| scene | firefox | 0.05833 | 0.05833 | 0.07222 | 0.07222 | 0.07500 | 0.07222 | 0.08333 | 0.08056 | 0.09722 | 0.09444 | 0.10000 | 0.09722 | 0.05833 | 0.05833 |
| scene | webkit | 0.11111 | 0.10833 | 0.10139 | 0.10833 | 0.08611 | 0.08333 | 0.12778 | 0.12500 | 0.11667 | 0.11528 | 0.10000 | 0.09722 | 0.11111 | 0.10833 |
| wide | node | 0.04706 | 0.04793 | 0.05418 | 0.05451 | 0.05419 | 0.05481 | 0.05690 | 0.05796 | 0.06221 | 0.06307 | 0.06299 | 0.06373 | 0.04681 | 0.04810 |
| wide | chromium | 0.04722 | 0.04833 | 0.05472 | 0.05472 | 0.05389 | 0.05472 | 0.05722 | 0.05708 | 0.06222 | 0.06403 | 0.06389 | 0.06347 | 0.04694 | 0.04847 |
| wide | firefox | 0.05000 | 0.05000 | 0.05556 | 0.05556 | 0.05556 | 0.05694 | 0.06111 | 0.05972 | 0.06667 | 0.06667 | 0.06667 | 0.06667 | 0.05000 | 0.05000 |
| wide | webkit | 0.06944 | 0.07222 | 0.06944 | 0.06944 | 0.05972 | 0.06111 | 0.07500 | 0.07778 | 0.07500 | 0.07222 | 0.06389 | 0.06667 | 0.07222 | 0.06944 |

## Paired blocks

Counts give faster, equal and slower blocks for the first build in each heading. Each row covers 44 pairs per comparison.

| Frame | Engine | Dot vs Stack | AS dot vs AS shift | Dot vs AS dot | Portable dot vs Portable | AS portable dot vs AS portable | Portable dot vs AS portable dot | Q15 dot vs Stack Q15 | AS Q15 dot vs AS all | Q15 dot vs AS Q15 dot | Dot vs Copy | AS dot vs AS copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 44/0/0 | 44/0/0 | 8/0/36 | 44/0/0 | 44/0/0 | 5/0/39 | 44/0/0 | 44/0/0 | 7/0/37 | 18/0/26 | 18/0/26 |
| scene | chromium | 43/0/1 | 44/0/0 | 11/0/33 | 44/0/0 | 43/0/1 | 6/0/38 | 43/0/1 | 44/0/0 | 7/2/35 | 26/2/16 | 23/6/15 |
| scene | firefox | 44/0/0 | 44/0/0 | 10/15/19 | 42/0/2 | 42/0/2 | 10/13/21 | 43/0/1 | 44/0/0 | 6/8/30 | 14/15/15 | 8/20/16 |
| scene | webkit | 41/1/2 | 41/2/1 | 8/12/24 | 42/2/0 | 39/2/3 | 26/12/6 | 44/0/0 | 44/0/0 | 14/9/21 | 16/11/17 | 7/17/20 |
| wide | node | 42/0/2 | 44/0/0 | 33/0/11 | 40/0/4 | 43/0/1 | 30/0/14 | 44/0/0 | 44/0/0 | 34/0/10 | 24/0/20 | 23/0/21 |
| wide | chromium | 41/0/3 | 42/0/2 | 32/1/11 | 42/0/2 | 42/0/2 | 19/2/23 | 42/0/2 | 42/0/2 | 36/0/8 | 23/1/20 | 21/5/18 |
| wide | firefox | 43/0/1 | 43/1/0 | 14/9/21 | 39/1/4 | 39/3/2 | 16/13/15 | 36/4/4 | 36/3/5 | 22/8/14 | 18/8/18 | 16/16/12 |
| wide | webkit | 29/4/11 | 32/3/9 | 17/10/17 | 39/3/2 | 32/6/6 | 16/12/16 | 37/3/4 | 37/2/5 | 18/12/14 | 18/14/12 | 16/9/19 |

These exploratory runs used CPU 27 on Linux x86-64, Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Both runs recorded CPU and I/O pressure, CPU throttling and GPU throttling. The scene also recorded memory pressure. No trial has independent acceptance. The other languages, other processor architectures, Safari, Firefox machine code and end-to-end canvas delivery remain untested for this change.

## Reproduce

Use the [benchmark dependencies](README.md#reproduce), WABT 1.0.42 and AssemblyScript 0.28.9. Choose an available CPU and leave another available for observation. Use a fresh directory for each run. The two earlier SDK archives let the builder check both generations of controls before timing.

```sh
make -j1 wasm wasm-proofs
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
git show 5379aca:docs/downloads/slop-web.zip > build/stack-reference.zip
python3 bench/web/palette_report.py
python3 bench/web/halfwords_codegen.py --palette
cmp build/web-bench/palette/tiers.json bench/web/history/palette/tiers.json
python3 bench/web/palette.py --cpu 27 --output build/palette-run
python3 bench/web/palette_report.py --input build/palette-run
```

The first report verifies the [scene](history/palette/scene.json) and [wide](history/palette/wide.json) results against the rebuilt modules. Each file includes source hashes, module hashes, engine versions, creation order, execution order, pixel counts and all measured samples. The last command checks fresh observations. Machine code comparisons require matching Node, V8 and architecture. Wasm text, byte disassembly and machine listings stay in `build/web-bench/palette`. Host process logs stay in the trial directory.

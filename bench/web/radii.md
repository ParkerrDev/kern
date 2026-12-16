# Computing distances around a period

**The new portable Metal Lang renderer took less time in four comparisons with the previous SDK, tied in three and took longer in one.** Both Node and Chromium medians fell at both sizes. WebKit took 1.32% longer at 960 × 400. Compared with the fastest of five other compilers using the same distance calculation, Metal Lang led in six cases, tied in one and trailed in one. Including a hand-edited AssemblyScript control gave three leads, one tie and four losses.

## What the compiler can combine

The [paired renderer](../../src/wasm_lanes.s) combines two periodic functions. Each term measures the height of a triangular peak. For index `v`, radius `r` and period `p`, the height is `max(0, r - min(v, p - v))`. The [ripple shader](../../docs/web/ripples.kn) uses two such peaks, both of radius four and period 32.

The previous [portable loop](suffix.md) rotated both indices by the shared radius and looked up the heights in a single 16-byte table. That required matching radii from one to eight and a period of at least twice the radius. It supported periods up to 256.

Metal Lang can now use **different radii from 1 through 32,767** and a common power-of-two period from 2 through 32,768. The number of index bits plus the input shift still has to fit in 16 bits for each term. The compiler still checks independent use of the two terms, their weights and the range of every intermediate used in the transformation.

For a period of 32, each index occupies the top five bits of a halfword. An arithmetic shift right by eleven treats the upper half of the period as negative. The absolute value is the distance to the nearest peak. Subtracting it from the radius with unsigned saturation gives the height.

| Index | Signed shift | Distance | Height at radius 4 | Height at radius 9 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 4 | 9 |
| 3 | 3 | 3 | 1 | 6 |
| 15 | 15 | 15 | 0 | 0 |
| 16 | −16 | 16 | 0 | 0 |
| 26 | −6 | 6 | 0 | 3 |
| 31 | −1 | 1 | 3 | 8 |

The [Lean proofs](../../proofs/WasmDivision.lean) cover the signed quotient at the midpoint, the wrap at the end of the period, both weights and the scaled sum used for [two dot products](palette.md). The largest distance is 16,384. Two products of signed positive halfwords sum to at most 2,147,352,578. The [compiler tests](../../tests/wasm.mjs) compare the emitted code with scalar output across all 15 index widths. The first two rows of the largest-period test cover all 65,536 possible halfword sums. At period two the distance is the index itself. The test requires the absolute-value instruction for the remaining 14 widths. Other cases cover different radii, the reversed operand order, oversized inputs, shared subexpressions and untouched memory outside each frame.

Relaxed SIMD still uses a single byte lookup where both peaks fit the original shared table and every permitted result is exact. This requires a period of at most 32. Otherwise it uses the distance calculation. The relaxed ripple module is unchanged from `6036412`.

## Performance against matching peers

| Method | Peer | Slop faster | Equal | Slop slower |
| --- | --- | ---: | ---: | ---: |
| distance | Fastest source | 6 | 1 | 1 |
| distance | Hoisted AS | 3 | 1 | 4 |
| distance | Fastest including hoisted AS | 3 | 1 | 4 |
| lookup | Fastest source | 4 | 3 | 1 |
| lookup | Hoisted AS | 3 | 2 | 3 |
| lookup | Fastest including hoisted AS | 2 | 3 | 3 |

Fastest source uses the lowest pooled median among C, C++, Rust, Zig and AssemblyScript. Hoisted AS is the separate hand-edited AssemblyScript control. The combined row adds that control to the five compiler outputs. Each count covers four engines and two frame sizes. Ties use unrounded medians.

| Method | Same result in all four orders | Gap no larger than copy spread |
| --- | --- | ---: |
| distance | 5 | 3 |
| lookup | 4 | 4 |

The first column of counts compares each pooled result against compiler outputs with each order's separate outcome. The second counts cases where the gap to the fastest compiler output was no larger than the spread between two instances of the same Metal Lang binary. Neither count is a confidence interval.

At 960 × 400, Metal Lang beat all five compiler outputs in all 44 Node blocks. Hoisted AS beat Metal Lang in 38. On Chromium, Hoisted AS also won 38 blocks. The WebKit lead over AssemblyScript was 1.39 microseconds, as small as the gap between the two Metal Lang instances after rounding. The Firefox median tied AssemblyScript.

At 2,400 × 160 in WebKit, AssemblyScript led Metal Lang by 2.78 microseconds and won 29 of 44 paired blocks. The slower Metal Lang copy took 72.22 microseconds against 69.44 for Metal Lang and 66.67 for AssemblyScript. On Node, Metal Lang beat Hoisted AS in 31 blocks but trailed it by 0.12 microseconds at the median.

## Time change within each implementation

Negative means the distance version was faster than that language's lookup version.

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | -1.78% | +0.98% | +1.40% | -0.02% | +0.19% | -21.66% | -0.89% |
| scene | chromium | -1.09% | -2.43% | -2.02% | -0.14% | +0.14% | +1.49% | -1.12% |
| scene | firefox | equal | +9.09% | +11.11% | +1.67% | +8.47% | -3.57% | equal |
| scene | webkit | +1.32% | -2.38% | -4.65% | +5.26% | +2.38% | +4.00% | +4.00% |
| wide | node | -1.18% | +1.25% | +0.85% | -0.79% | -0.35% | -17.30% | -1.98% |
| wide | chromium | -1.75% | +0.20% | +2.50% | +1.44% | +1.48% | -1.44% | -1.75% |
| wide | firefox | equal | +10.00% | +4.76% | +2.27% | equal | -2.38% | +5.00% |
| wide | webkit | equal | equal | equal | +6.90% | +3.85% | -4.00% | -7.69% |

Each cell below counts faster, equal and slower paired blocks for distance against lookup.

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 34/0/10 | 11/0/33 | 13/0/31 | 19/0/25 | 22/0/22 | 44/0/0 | 26/0/18 |
| scene | chromium | 28/0/16 | 36/0/8 | 38/0/6 | 23/5/16 | 18/0/26 | 7/0/37 | 26/3/15 |
| scene | firefox | 7/13/24 | 1/2/41 | 1/0/43 | 17/14/13 | 0/1/43 | 26/16/2 | 6/16/22 |
| scene | webkit | 10/15/19 | 28/13/3 | 26/11/7 | 21/0/23 | 22/0/22 | 19/0/25 | 21/0/23 |
| wide | node | 35/0/9 | 8/0/36 | 9/0/35 | 29/0/15 | 31/0/13 | 44/0/0 | 36/0/8 |
| wide | chromium | 28/2/14 | 10/1/33 | 10/0/34 | 20/3/21 | 22/1/21 | 23/2/19 | 32/2/10 |
| wide | firefox | 11/13/20 | 6/9/29 | 8/11/25 | 12/10/22 | 8/13/23 | 16/18/10 | 8/10/26 |
| wide | webkit | 8/16/20 | 23/3/18 | 26/2/16 | 22/0/22 | 21/1/22 | 21/2/21 | 18/4/22 |

The same arithmetic had different costs across implementations. On Node, AssemblyScript's median fell by 21.66% on Scene and 17.30% on Wide. The hand-edited version saved 0.89% and 1.98%. On Firefox, both Metal Lang medians tied the previous SDK, although the new version lost more paired blocks than it won at each size.

## Portable frame times

Times are median milliseconds per frame. Copy is a second instance of Metal Lang in the same mode. In each paired table, counts are faster, equal and slower blocks for Metal Lang against that column.

### Signed distance

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.076284 | 0.101926 | 0.101830 | 0.103134 | 0.100588 | 0.174088 | 0.074412 | 0.076018 |
| scene | chromium | 0.075278 | 0.100556 | 0.101111 | 0.101944 | 0.099167 | 0.104028 | 0.073611 | 0.074722 |
| scene | firefox | 0.075000 | 0.083333 | 0.083333 | 0.084722 | 0.088889 | 0.075000 | 0.075000 | 0.075000 |
| scene | webkit | 0.106944 | 0.113889 | 0.113889 | 0.111111 | 0.119444 | 0.108333 | 0.108333 | 0.105556 |
| wide | node | 0.053653 | 0.066027 | 0.065869 | 0.066100 | 0.065363 | 0.094103 | 0.053535 | 0.053720 |
| wide | chromium | 0.054444 | 0.067917 | 0.068333 | 0.068333 | 0.066667 | 0.066528 | 0.054583 | 0.054444 |
| wide | firefox | 0.055556 | 0.061111 | 0.061111 | 0.062500 | 0.061111 | 0.056944 | 0.058333 | 0.055556 |
| wide | webkit | 0.069444 | 0.072222 | 0.072222 | 0.086111 | 0.075000 | 0.066667 | 0.066667 | 0.072222 |

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 6/0/38 | 18/0/26 |
| scene | chromium | 43/0/1 | 43/0/1 | 44/0/0 | 43/0/1 | 43/0/1 | 5/1/38 | 18/1/25 |
| scene | firefox | 41/2/1 | 43/0/1 | 43/0/1 | 44/0/0 | 16/17/11 | 8/22/14 | 14/18/12 |
| scene | webkit | 23/1/20 | 22/4/18 | 23/3/18 | 24/2/18 | 22/3/19 | 20/8/16 | 19/4/21 |
| wide | node | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 31/0/13 | 23/0/21 |
| wide | chromium | 43/0/1 | 44/0/0 | 43/0/1 | 43/0/1 | 43/0/1 | 20/5/19 | 21/2/21 |
| wide | firefox | 34/6/4 | 33/6/5 | 40/1/3 | 40/1/3 | 22/16/6 | 27/9/8 | 15/9/20 |
| wide | webkit | 13/15/16 | 12/18/14 | 41/0/3 | 19/11/14 | 6/9/29 | 7/9/28 | 25/1/18 |

### Table lookup

| Frame | Engine | Slop | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.077663 | 0.100935 | 0.100424 | 0.103156 | 0.100399 | 0.222234 | 0.075082 | 0.077499 |
| scene | chromium | 0.076111 | 0.103056 | 0.103194 | 0.102083 | 0.099028 | 0.102500 | 0.074444 | 0.076250 |
| scene | firefox | 0.075000 | 0.076389 | 0.075000 | 0.083333 | 0.081944 | 0.077778 | 0.075000 | 0.075000 |
| scene | webkit | 0.105556 | 0.116667 | 0.119444 | 0.105556 | 0.116667 | 0.104167 | 0.104167 | 0.104167 |
| wide | node | 0.054295 | 0.065212 | 0.065316 | 0.066628 | 0.065595 | 0.113786 | 0.054619 | 0.054565 |
| wide | chromium | 0.055417 | 0.067778 | 0.066667 | 0.067361 | 0.065694 | 0.067500 | 0.055556 | 0.055000 |
| wide | firefox | 0.055556 | 0.055556 | 0.058333 | 0.061111 | 0.061111 | 0.058333 | 0.055556 | 0.056944 |
| wide | webkit | 0.069444 | 0.072222 | 0.072222 | 0.080556 | 0.072222 | 0.069444 | 0.072222 | 0.072222 |

| Frame | Engine | C | C++ | Rust | Zig | AssemblyScript | Hoisted | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 4/0/40 | 26/0/18 |
| scene | chromium | 43/0/1 | 43/0/1 | 43/0/1 | 43/0/1 | 43/0/1 | 12/0/32 | 20/3/21 |
| scene | firefox | 19/13/12 | 14/22/8 | 43/0/1 | 41/1/2 | 35/4/5 | 13/15/16 | 17/18/9 |
| scene | webkit | 43/0/1 | 43/0/1 | 21/0/23 | 23/0/21 | 21/0/23 | 21/0/23 | 20/0/24 |
| wide | node | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 44/0/0 | 37/0/7 | 25/0/19 |
| wide | chromium | 43/0/1 | 44/0/0 | 44/0/0 | 43/0/1 | 44/0/0 | 26/3/15 | 18/5/21 |
| wide | firefox | 26/10/8 | 27/11/6 | 40/2/2 | 38/1/5 | 34/2/8 | 21/11/12 | 17/9/18 |
| wide | webkit | 25/9/10 | 27/9/8 | 29/9/6 | 23/4/17 | 18/5/21 | 20/1/23 | 21/3/20 |

## Relaxed controls

The first pair of counts compares relaxed Metal Lang with relaxed Hoisted AS. The last compares portable Metal Lang using distance with relaxed Metal Lang.

| Frame | Engine | Slop relaxed | Hoisted relaxed | Slop vs hoisted | Distance vs Slop relaxed |
| --- | --- | ---: | ---: | ---: | ---: |
| scene | node | 0.059865 | 0.058697 | 9/0/35 | 0/0/44 |
| scene | chromium | 0.058611 | 0.057778 | 8/1/35 | 0/0/44 |
| scene | firefox | 0.058333 | 0.058333 | 12/16/16 | 0/0/44 |
| scene | webkit | 0.113889 | 0.111111 | 6/11/27 | 40/1/3 |
| wide | node | 0.047251 | 0.048254 | 36/0/8 | 2/0/42 |
| wide | chromium | 0.048611 | 0.048611 | 31/3/10 | 0/0/44 |
| wide | firefox | 0.047222 | 0.050000 | 23/12/9 | 1/0/43 |
| wide | webkit | 0.075000 | 0.072222 | 6/18/20 | 27/7/10 |

## What ran

The [builder](radii.py) starts from the [six-language sources](six.py). For the new versions it removes the two column rotations and replaces the unsigned shift and table lookup with an arithmetic shift, absolute value and unsigned saturating subtraction. Both versions keep the same two dot products. Only Hoisted AS uses a hand-edited AssemblyScript module. Its change keeps the radii outside the hot loop, just as the previous version hoisted the lookup table. The Metal Lang input stays scalar. C and C++ produce byte-identical modules for each method and both timings are retained.

All lookup versions and the relaxed controls must match the corresponding hashes from the [compiled suffix study](history/suffix/scene.json). Each [raw file](history/radii) includes tool versions, module and source hashes, runtime versions, module creation order, execution order, verification counts and block times.

The [resident-memory harness](pixels.js) runs 18 entries together. Every runtime sees four orders crossing both module creation orders with both directions of the seeded shuffle. Each order has three warmup blocks and eleven measured blocks of 360 calls per entry. The inputs change between blocks. The harness checks the last frame of every block against an independent scalar calculation and checks unused pixels for stray writes. It also tests 14 boundary cases before timing. Frame times exclude compilation, verification and display.

- [Scene](history/radii/scene.json) measures 960 × 400. All columns use the cached computation.
- [Wide](history/radii/wide.json) measures 2,400 × 160. Only the first 1,024 columns need the computation.

Both runs used CPU 27 on the same Linux x86-64 host, Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Both recorded CPU and I/O pressure and CPU and GPU throttling. These are local observations without independent acceptance. This experiment covers two frame sizes and one shader. It does not measure application startup, display cost, other processors or the performance of larger periods.

## Machine code

In the optimized V8 x86-64 capture, the old portable Metal Lang loop used a logical shift, a constant address, `vpaddusb` with a memory operand and `vpshufb` to implement the standard byte lookup. The new loop uses `vpsraw`, `vpabsw` and `vpsubusw`. The two signed dot products and the minimum remain. WebKit also emitted `vpabsw` and `vpsubusw`. In V8, Metal Lang and Hoisted AS keep vector constants in registers across groups. The compiler-produced AssemblyScript loop still materializes weights inside the loop.

| Build | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Slop distance | 2570 | 6544 | 8864 |
| C distance | 4093 | 8756 | 15664 |
| C++ distance | 4093 | 8756 | 15664 |
| Rust distance | 3841 | 8860 | 9000 |
| Zig distance | 3791 | 8484 | 10144 |
| AssemblyScript distance | 2388 | 4164 | 6396 |
| Hoisted distance | 2148 | 4100 | 6872 |
| Slop lookup | 2578 | 6640 | 9072 |
| C lookup | 4115 | 8868 | 16112 |
| C++ lookup | 4115 | 8868 | 16112 |
| Rust lookup | 3843 | 9028 | 9448 |
| Zig lookup | 3813 | 8596 | 10400 |
| AssemblyScript lookup | 2410 | 4300 | 6716 |
| Hoisted lookup | 2170 | 4200 | 7128 |
| Slop relaxed | 2583 | 6576 | 8880 |
| Hoisted relaxed | 2175 | 4140 | 6936 |

[Code sizes](history/radii/tiers.json) cover the instruction regions of all defined functions. Capture runs separately from timing. Metal Lang saved eight Wasm bytes, nine gzip bytes, 96 V8 baseline bytes and 208 optimized bytes on the portable path.

## Reproduce

Use the [web toolchain](README.md#reproduce) from the checkout that introduced this report. Choose an available CPU and a fresh output directory for another run. The compiler assembly, disassembly and optimized machine code stay in `build/web-bench/radii`. The measured modules are the files named after each entry at the top level of that directory.

```sh
make -j1 slop
mkdir -p build
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
git show 5379aca:docs/downloads/slop-web.zip > build/stack-reference.zip
git show 6036412:docs/downloads/slop-web.zip > build/suffix-reference.zip
python3 bench/web/radii_report.py
python3 bench/web/test_radii.py
python3 bench/web/halfwords_codegen.py --radii
cmp build/web-bench/radii/tiers.json bench/web/history/radii/tiers.json
python3 bench/web/radii.py --cpu 27 --output build/radii-trial
python3 bench/web/radii_report.py --input build/radii-trial
```

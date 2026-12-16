# Where the cached vector loop stops

**Metal Lang keeps the four-vector loop shipped in [8a276e7](radii.md).** Its portable renderer was slower than a three-vector prototype in five of eight pooled comparisons. Only one of those eight comparisons favored the prototype over both identical controls in all four orders. At 960 × 400 in Firefox, the prototype took longer in 22 blocks, tied in seven and won seven.

## Why move a subtraction

The [paired loop](../../src/wasm_lanes.s) reads four vectors from the column cache and writes 16 pixels. It checks that `end - cursor >= 64` before each group. The [earlier bound study](loop-bounds.md) tried a precomputed limit before the switch to halfword arithmetic. Here the two inner loops use different instructions for the same intensities. Portable SIMD computes a signed distance and relaxed SIMD selects a byte from a table. The [probe](groups.py) starts from each original SDK module.

| Variant | Change |
| --- | --- |
| Prior, Copy | Separate instances of the original bytes. |
| Swap | Put the row operand before the column load in the addition. |
| Exact | Compute the end of complete 16-pixel groups once per frame. Stop when the cursor reaches it. |
| Three, Four, Six, Eight | Subtract one group from the end once per frame. Continue while the cursor is at or below the last valid starting address. The names count vectors per group. |

Exact rounds the computed prefix down to a multiple of 16 pixels before adding the cache base. The base can be unaligned. Rounding the address itself would skip or overrun groups. The other limits subtract 48, 64, 96 or 128 bytes from the exclusive end. A nonempty cached frame has at least eight rows and four columns. Its last row starts at or beyond byte 112 and contains at least 16 initialized bytes, so all four subtractions fit. Each version keeps the one-vector remainder loop. The final row reads each cache word before it overwrites it.

In V8 TurboFan's x86-64 code, Prior updated two pointers, copied the end address to a register, subtracted the cursor and compared the result with 64. Exact used the same two pointer updates and one register comparison. Four also removed the move and subtraction, but its bound was on the stack. Three, Six and Eight used a memory operand too. Six and Eight reduced optimized code size despite increasing the Wasm size. Changing the input order in Swap left the instruction counts for the load and addition unchanged.

## Outcomes against Prior

The first three counts compare the variant with Prior across four engines and two frame sizes. The last three count cases faster than both controls, slower than both, and faster than both in each of the four separate orders. Equal means identical unrounded medians.

| Mode | Variant | Faster | Equal | Slower | Below both | Above both | Below both every order |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| portable | Swap | 2 | 4 | 2 | 2 | 2 | 1 |
| portable | Exact | 3 | 4 | 1 | 3 | 1 | 1 |
| portable | Three | 5 | 2 | 1 | 5 | 1 | 1 |
| portable | Four | 2 | 5 | 1 | 2 | 1 | 1 |
| portable | Six | 1 | 4 | 3 | 1 | 3 | 0 |
| portable | Eight | 2 | 3 | 3 | 1 | 3 | 0 |
| relaxed | Swap | 2 | 3 | 3 | 2 | 0 | 1 |
| relaxed | Exact | 3 | 4 | 1 | 3 | 1 | 2 |
| relaxed | Three | 2 | 3 | 3 | 2 | 1 | 1 |
| relaxed | Four | 1 | 4 | 3 | 0 | 2 | 0 |
| relaxed | Six | 2 | 3 | 3 | 1 | 1 | 1 |
| relaxed | Eight | 2 | 2 | 4 | 1 | 3 | 0 |

Exact lost to Prior on the wide WebKit frame in both modes. In the portable Node runs it beat Prior in 29 of 36 blocks on Scene and 35 on Wide. The eight-vector version saved time on the portable WebKit scene, but it added 176 bytes to the portable Wasm file. None of the changes consistently improved both modes across the tested engines.

## Median milliseconds per frame

| Mode | Frame | Engine | Prior | Swap | Exact | Three | Four | Six | Eight | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| portable | scene | node | 0.072896 | 0.072829 | 0.072648 | 0.072440 | 0.072756 | 0.073217 | 0.072864 | 0.072852 |
| portable | scene | chromium | 0.073000 | 0.073333 | 0.073000 | 0.072667 | 0.073333 | 0.073000 | 0.073333 | 0.073167 |
| portable | scene | firefox | 0.073333 | 0.073333 | 0.073333 | 0.076667 | 0.073333 | 0.073333 | 0.073333 | 0.073333 |
| portable | scene | webkit | 0.103333 | 0.106667 | 0.101667 | 0.103333 | 0.103333 | 0.100000 | 0.100000 | 0.103333 |
| portable | wide | node | 0.053204 | 0.053126 | 0.052810 | 0.053192 | 0.053022 | 0.053234 | 0.053286 | 0.053204 |
| portable | wide | chromium | 0.053000 | 0.053000 | 0.053000 | 0.052833 | 0.053000 | 0.053333 | 0.053333 | 0.053000 |
| portable | wide | firefox | 0.053333 | 0.053333 | 0.053333 | 0.050000 | 0.053333 | 0.053333 | 0.053333 | 0.053333 |
| portable | wide | webkit | 0.066667 | 0.066667 | 0.070000 | 0.066667 | 0.066667 | 0.066667 | 0.066667 | 0.068333 |
| relaxed | scene | node | 0.057379 | 0.057388 | 0.057229 | 0.057207 | 0.057705 | 0.057364 | 0.057357 | 0.057415 |
| relaxed | scene | chromium | 0.057667 | 0.057667 | 0.057667 | 0.057667 | 0.057667 | 0.057667 | 0.058000 | 0.057667 |
| relaxed | scene | firefox | 0.056667 | 0.058333 | 0.056667 | 0.060000 | 0.060000 | 0.058333 | 0.060000 | 0.060000 |
| relaxed | scene | webkit | 0.110000 | 0.110000 | 0.110000 | 0.111667 | 0.110000 | 0.110000 | 0.110000 | 0.110000 |
| relaxed | wide | node | 0.046695 | 0.046678 | 0.046610 | 0.046677 | 0.046773 | 0.046919 | 0.046739 | 0.046707 |
| relaxed | wide | chromium | 0.047000 | 0.046667 | 0.046667 | 0.047000 | 0.047000 | 0.047000 | 0.046833 | 0.046833 |
| relaxed | wide | firefox | 0.046667 | 0.046667 | 0.046667 | 0.046667 | 0.046667 | 0.046667 | 0.046667 | 0.043333 |
| relaxed | wide | webkit | 0.070000 | 0.070000 | 0.076667 | 0.070000 | 0.070000 | 0.070000 | 0.071667 | 0.070000 |

## Paired blocks

Each cell counts faster, equal and slower blocks for the column against Prior. Copy shows the difference between two independent instances of the same bytes.

| Mode | Frame | Engine | Swap | Exact | Three | Four | Six | Eight | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| portable | scene | node | 21/0/15 | 29/0/7 | 31/0/5 | 29/0/7 | 3/0/33 | 19/0/17 | 20/0/16 |
| portable | scene | chromium | 10/7/19 | 16/4/16 | 25/4/7 | 11/5/20 | 18/5/13 | 10/7/19 | 13/6/17 |
| portable | scene | firefox | 13/15/8 | 12/17/7 | 7/7/22 | 9/12/15 | 7/18/11 | 11/22/3 | 10/14/12 |
| portable | scene | webkit | 3/18/15 | 21/11/4 | 7/14/15 | 15/13/8 | 24/11/1 | 15/18/3 | 10/7/19 |
| portable | wide | node | 27/0/9 | 35/0/1 | 23/0/13 | 33/0/3 | 18/0/18 | 11/0/25 | 21/0/15 |
| portable | wide | chromium | 16/5/15 | 21/7/8 | 19/8/9 | 15/9/12 | 8/10/18 | 12/5/19 | 10/8/18 |
| portable | wide | firefox | 5/17/14 | 9/18/9 | 10/20/6 | 6/17/13 | 6/17/13 | 9/18/9 | 12/12/12 |
| portable | wide | webkit | 5/25/6 | 9/6/21 | 10/22/4 | 14/19/3 | 25/10/1 | 20/14/2 | 17/1/18 |
| relaxed | scene | node | 19/0/17 | 28/0/8 | 27/0/9 | 4/0/32 | 23/0/13 | 23/0/13 | 17/0/19 |
| relaxed | scene | chromium | 12/3/21 | 12/6/18 | 14/4/18 | 13/3/20 | 15/6/15 | 12/3/21 | 15/2/19 |
| relaxed | scene | firefox | 9/17/10 | 8/18/10 | 4/21/11 | 11/11/14 | 8/18/10 | 7/15/14 | 8/19/9 |
| relaxed | scene | webkit | 11/16/9 | 7/17/12 | 10/8/18 | 7/20/9 | 19/16/1 | 8/16/12 | 13/9/14 |
| relaxed | wide | node | 19/0/17 | 33/0/3 | 25/0/11 | 7/0/29 | 5/0/31 | 16/0/20 | 19/0/17 |
| relaxed | wide | chromium | 16/12/8 | 17/8/11 | 14/7/15 | 14/10/12 | 16/7/13 | 15/10/11 | 19/8/9 |
| relaxed | wide | firefox | 7/17/12 | 8/14/14 | 7/16/13 | 7/17/12 | 6/18/12 | 6/18/12 | 11/20/5 |
| relaxed | wide | webkit | 7/23/6 | 11/8/17 | 16/12/8 | 15/13/8 | 13/12/11 | 14/7/15 | 14/18/4 |

## Code sizes

| Build | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Prior portable | 2570 | 6544 | 8864 |
| Swap portable | 2570 | 6544 | 8864 |
| Exact portable | 2571 | 6556 | 8992 |
| Three portable | 2518 | 6464 | 9012 |
| Four portable | 2566 | 6552 | 8948 |
| Six portable | 2656 | 6736 | 8628 |
| Eight portable | 2746 | 6924 | 8756 |
| Prior relaxed | 2583 | 6576 | 8880 |
| Swap relaxed | 2583 | 6576 | 8880 |
| Exact relaxed | 2584 | 6588 | 9072 |
| Three relaxed | 2534 | 6496 | 8964 |
| Four relaxed | 2579 | 6584 | 8964 |
| Six relaxed | 2663 | 6760 | 8644 |
| Eight relaxed | 2747 | 6936 | 8772 |

The [code captures](history/groups/tiers.json) measure defined functions separately from timing. The [test](test_groups.mjs) compared 7,641,382 pixels in 11,452 frames with scalar calls across all 14 distinct variants. It checked unused memory after each frame and rejected 42 oversized frames before any store.

## Reproduce

[Scene](history/groups/scene.json) is 960 × 400. [Wide](history/groups/wide.json) is 2,400 × 160. Each uses four schedules that cross module creation order with the direction of the seeded shuffle. Each schedule includes three warmup blocks and nine measured blocks with 300 calls per module. The [driver](pixels.js) checks the last output and unused memory outside timing. There are 288 measured blocks across the four engines and two sizes. All 16 instances ran in each block.

These are local compute times on CPU 27 of one Linux x86-64 host. Both runs recorded CPU pressure, I/O pressure and CPU throttling. They cover Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. They exclude compilation and presentation. No independent acceptance run took place.

Use the [web tools](README.md#reproduce) and choose a free CPU for a fresh output directory. The disassembly stays in `build/web-bench/groups`.

```sh
mkdir -p build
git show 8a276e7:docs/downloads/slop-web.zip > build/radii-reference.zip
python3 bench/web/groups_report.py
node bench/web/test_groups.mjs
python3 bench/web/halfwords_codegen.py --groups
cmp build/web-bench/groups/tiers.json bench/web/history/groups/tiers.json
python3 bench/web/groups.py --cpu 27 --output build/groups-trial
python3 bench/web/groups_report.py --input build/groups-trial
```

# Keeping vector colors on the Wasm stack

The compiler removed **76 bytes** from each ripple renderer. The portable build went from 2,719 to 2,643 bytes and the optional relaxed build from 2,724 to 2,648. The same [pixel function](../../docs/web/ripples.kn) builds both versions. The SDK and demo keep portable SIMD as the default vector path. The smaller modules compress less well. At gzip level 9, the portable file grew from 1,284 to 1,297 bytes and the relaxed file grew from 1,284 to 1,298.

**Frame times did not improve consistently.** Across both sizes and all four engines, each SDK median was within 1.3% of its previous version. At 960 × 400 the AssemblyScript portable control led the new portable renderer on every engine. Against the corresponding relaxed shift, Metal Lang took 3.2% longer on Node, 1.9% longer on Chromium and 1.0% longer on WebKit. Firefox tied at the median but favored AssemblyScript in 22 blocks and Metal Lang in nine, with thirteen ties.

At 2,400 × 160, Metal Lang’s relaxed shift had a lower median than AS shift on Node and Chromium, tied on WebKit and took 5.0% longer on Firefox. On Firefox, Metal Lang also took 5.0% longer than its own identical copy. WebKit still favored the experimental multiply. AS all beat the new relaxed shift in all 44 scene blocks and 40 of the 44 wide blocks.

## What the compiler changes

Each cached vector starts with the same dot product. Previously, the [emitter](../../src/wasm_lanes.s) wrote the dot, cap, multiply and add results to locals and immediately fetched them again. It now checks the expression backwards from the color to the dot product. At most seven operations can follow the dot. Each must be commutative and its other input must already be available for the frame or row. A fork, ordered subtraction or longer expression keeps the original path.

The emitter puts the destination address below the color on the Wasm stack. Only the final vector in a group of four, or the final single vector, can supply the repeated suffix. A `local.tee` keeps that color when the suffix is possible. Across five store sites, removing twenty pairs of two-byte local instructions and adding two two-byte tees saves 76 bytes. The load still precedes the store when the last row doubles as the cache.

The [differential tests](../../tests/wasm.mjs) compare both vector modes with scalar output and check untouched memory after each frame. Cases include a chain of seven operations, shared intermediates, a suffix after a four-vector group and a suffix after a single vector. The frame bounds check, fallback for wide uniforms, cached column addresses and scalar tails are unchanged.

## Compared builds

- Portable and Stack are the new portable and relaxed SDK modules. Halfwords and Relaxed are the corresponding modules extracted from the SDK at `581ba1a`. Copy instantiates Stack again.
- AS shift and AS all are the hand-edited [AssemblyScript controls](hoist.md) with invariant operands outside the loop. AS portable uses an unsigned shift and a standard swizzle in AS shift. AS copy instantiates AS shift again. The [builder](stack_frames.py) checks the earlier digests before timing.
- Stack Q15 and Local apply the same [fixed-point lookup](q15.md) to the new and previous relaxed modules. Compare these with AS all. These three use the rounded multiply and stay outside the SDK.

## Machine code

V8’s baseline compiler, Liftoff, generated **160 fewer instruction bytes** for each new Metal Lang module. In the first relaxed group the dot, minimum, product and sum now stay in `xmm0` through the store. The old listing used four result registers. The optimized V8 loop still uses `vpmaddwd`, `vpminsd`, `vpmulld` and `vpaddd`. The minimum takes its operands in the opposite order. The optimized module sizes stayed the same. WebKit’s optimized shift path still builds the count with `vmovq` before `vpsraw`. AS all uses `vpmulhrsw` there. These captures describe generated code, without isolating the cost of an instruction.

| Build | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Stack | 2648 | 6596 | 9340 |
| Portable | 2643 | 6660 | 9468 |
| Relaxed | 2724 | 6756 | 9340 |
| Halfwords | 2719 | 6820 | 9468 |
| AS shift | 2220 | 4228 | 7192 |
| AS portable | 2215 | 4288 | 7448 |
| Stack Q15 | 2664 | 6660 | 9336 |
| Local | 2740 | 6820 | 9336 |
| AS all | 2234 | 4308 | 7312 |

[V8 instruction sizes](history/stack-frames/tiers.json) cover all functions. Metal Lang includes scalar and batch exports alongside the frame entry. AssemblyScript has one function. Machine code was captured separately from timing on x86-64. REA inspected the rebuilt modules using WABT 1.0.42. The Stack and AS portable artifact IDs were `ev_431273966afa972165f58b918b5fc5e248356aad8368388dad9f895852d52682` and `ev_9bca0f214a73a13be99fd6eefcf1c8b89a38d6eca3c370ac866e2e7dfd1f2ae1`.

## Median milliseconds per frame

Each size covers 384,000 pixels. Scene is 960 × 400. Wide is 2,400 × 160 with a repeated suffix. Four schedules cross the two module creation orders with a seeded shuffle and its reverse. Each schedule keeps all eleven measured blocks after three warmups. Each block uses a new set of inputs and calls each renderer 360 times. The [driver](pixels.js) compares every final pixel with a scalar reference and checks sentinel values outside the expected output in preflight cases. Timings exclude compilation, display and verification.

| Frame | Engine | Stack | Portable | Relaxed | Halfwords | AS shift | AS portable | Stack Q15 | Local | AS all | Copy | AS copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.08794 | 0.10177 | 0.08819 | 0.10124 | 0.08525 | 0.10068 | 0.10505 | 0.10507 | 0.10309 | 0.08809 | 0.08656 |
| scene | chromium | 0.09000 | 0.10403 | 0.09000 | 0.10278 | 0.08833 | 0.10069 | 0.10778 | 0.10694 | 0.10569 | 0.09042 | 0.08847 |
| scene | firefox | 0.08889 | 0.10556 | 0.08889 | 0.10556 | 0.08889 | 0.10278 | 0.10833 | 0.10833 | 0.10833 | 0.09167 | 0.08889 |
| scene | webkit | 0.13750 | 0.12778 | 0.13611 | 0.12778 | 0.13611 | 0.12500 | 0.10833 | 0.10833 | 0.10556 | 0.13611 | 0.13472 |
| wide | node | 0.05624 | 0.06106 | 0.05627 | 0.06115 | 0.05678 | 0.06224 | 0.06271 | 0.06276 | 0.06377 | 0.05668 | 0.05686 |
| wide | chromium | 0.05694 | 0.06222 | 0.05736 | 0.06194 | 0.05806 | 0.06319 | 0.06486 | 0.06486 | 0.06486 | 0.05806 | 0.05819 |
| wide | firefox | 0.05833 | 0.06389 | 0.05833 | 0.06389 | 0.05556 | 0.06389 | 0.06389 | 0.06389 | 0.06389 | 0.05556 | 0.05556 |
| wide | webkit | 0.07500 | 0.07222 | 0.07500 | 0.07222 | 0.07500 | 0.07222 | 0.06389 | 0.06389 | 0.06389 | 0.07500 | 0.07500 |

## Paired blocks

Each cell gives counts of faster, equal and slower blocks for the first build named in the heading. Each engine and size has 44 pairs. Small differences can reflect timer resolution, input order and instance placement.

| Frame | Engine | Portable vs Halfwords | Portable vs AS portable | Stack vs Relaxed | Stack vs AS shift | Stack vs AS all | Stack vs Copy | AS shift vs AS copy | Stack Q15 vs Local | Stack Q15 vs AS all |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 24/0/20 | 15/0/29 | 22/0/22 | 7/0/37 | 44/0/0 | 23/0/21 | 28/0/16 | 21/0/23 | 10/0/34 |
| scene | chromium | 12/1/31 | 7/1/36 | 21/2/21 | 14/0/30 | 44/0/0 | 26/0/18 | 23/2/19 | 14/1/29 | 7/0/37 |
| scene | firefox | 14/14/16 | 11/10/23 | 15/17/12 | 9/13/22 | 43/0/1 | 19/13/12 | 14/14/16 | 14/12/18 | 10/12/22 |
| scene | webkit | 13/17/14 | 14/14/16 | 10/21/13 | 9/12/23 | 0/0/44 | 16/9/19 | 16/12/16 | 13/20/11 | 11/7/26 |
| wide | node | 22/0/22 | 36/0/8 | 26/0/18 | 35/0/9 | 42/0/2 | 22/0/22 | 28/0/16 | 22/0/22 | 36/0/8 |
| wide | chromium | 22/3/19 | 28/2/14 | 24/1/19 | 30/0/14 | 41/1/2 | 22/9/13 | 22/1/21 | 17/6/21 | 24/1/19 |
| wide | firefox | 16/10/18 | 13/14/17 | 15/14/15 | 8/16/20 | 38/1/5 | 8/13/23 | 14/16/14 | 10/17/17 | 15/15/14 |
| wide | webkit | 10/20/14 | 14/18/12 | 14/17/13 | 12/22/10 | 3/1/40 | 15/17/12 | 13/20/11 | 13/17/14 | 14/21/9 |

These exploratory runs used CPU 27 on Linux x86-64, Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Both runs flagged CPU pressure, throttling and I/O pressure. The scene also flagged GPU throttling. Neither run has independent acceptance. The trials do not measure startup or isolate the baseline tier. Firefox machine code, other languages, Safari and other architectures remain untested here.

## Reproduce

Use the [benchmark dependencies](README.md#reproduce) with WABT 1.0.42 and AssemblyScript 0.28.9. Choose an available CPU for measurement and leave another available for observation. Use a new directory for each run.

```sh
make -j1 wasm
git show 581ba1a:docs/downloads/slop-web.zip > build/previous-frames.zip
python3 bench/web/stack_frames_report.py
python3 bench/web/halfwords_codegen.py --stack
cmp build/web-bench/stack-frames/tiers.json bench/web/history/stack-frames/tiers.json
python3 bench/web/stack_frames.py --cpu 27 --output build/stack-run
python3 bench/web/stack_frames_report.py --input build/stack-run
```

The machine code comparison requires the recorded Node, V8 and machine versions. The first report rebuilds the modules and validates the [scene](history/stack-frames/scene.json) and [wide](history/stack-frames/wide.json) trials. Both files include module and source hashes, tool versions, instance order, execution order and every timed sample. The last command checks fresh data. Wasm text, byte disassembly and machine code stay under `build/web-bench/stack-frames`. Host process logs stay in the run directory.

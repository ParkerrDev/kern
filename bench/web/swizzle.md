# Exact lookups with relaxed SIMD

For the 960 × 400 ripple scene, the optional Metal Lang build reduced median frame time by 12.9% on Node, 13.0% on Chromium and 14.7% on Firefox. **WebKit took 7.1% longer.** The [SDK](../../docs/web.md#opt-into-relaxed-simd) keeps portable SIMD as the default. An application can supply the relaxed file after testing its target devices.

Against the matched AssemblyScript build, Metal Lang's relaxed variant had four lower medians, three ties and one higher median. On Firefox the scene medians tied, but Metal Lang lost 17 of 44 paired blocks and won eight. On WebKit it lost 32 scene blocks and won two. On the wider frame its WebKit median tied the matched build and both identical copies. These results cover two compilers on one Linux x86-64 host.

## Why the lookup is exact

The [portable loop](halfwords.md) extracts five bits from each 16-bit sum. A standard byte swizzle returns zero for indices above 15. With a [relaxed swizzle](https://github.com/WebAssembly/relaxed-simd/blob/main/proposals/relaxed-simd/Overview.md#relaxed-swizzle), indices 16 through 127 can also wrap into the table. The [compiler](../../src/wasm_lanes.s) avoids that entire range.

For a period of 32, an arithmetic right shift by 11 keeps indices 0 through 15 and maps 16 through 31 to low bytes 240 through 255. Those bytes always give zero. Each high byte is zero or 255 and also yields zero because the first table entry is zero. For smaller supported periods an unsigned shift keeps every index below 16. Larger periods retain the portable lookup. The [Lean model](../../proofs/WasmDivision.lean) checks both allowed outcomes. The [pixel tests](../../tests/wasm.mjs) cover the shift boundary, radii, signed weights, overflow and fallback cases.

## What the engines emitted

The [builder](swizzle.py) adapts the [AssemblyScript loop](loops.ts) in the same way as the Metal Lang compiler. It checks the entire decoded module in each language. Only the shifts and swizzles change at five sites. WABT shows the first pair at 0x63b and 0x63e in Metal Lang and 0x2ae and 0x2b1 in AssemblyScript. REA 6.9.0 identified the two relaxed modules as `ev_30ce62a171be57a221c6c08d7fbe26216fc13d9ecf07b3a653f30fc8d9108843` and `ev_933b6634582311c782217723396eb5543466bd517ed5fb2d13c8d189ff3f6093` respectively.

In separate x86-64 captures, V8 and WebKit both removed the saturating byte add (`vpaddusb`) before `vpshufb`. The relaxed loop uses `vpaddw`, `vpsraw`, `vpshufb` and `vpmaddwd`. WebKit still sets up the shift count in a vector register. V8 uses an immediate and materializes the AssemblyScript weights inside the observed loop. These differences alone cannot explain WebKit's regression. Firefox machine code was not captured.

The change added five Wasm bytes per module, taking Metal Lang to 2,724 and AssemblyScript to 2,520. The optimized V8 instruction regions fell from 9,468 to 9,340 bytes and from 6,908 to 6,844 bytes respectively. Metal Lang also exports scalar and batch entry points.

## Median milliseconds per frame

Halfwords and Relaxed are Metal Lang builds. AS marks the corresponding AssemblyScript build. Each copy instantiates its language's relaxed bytes again. The last five columns count faster, equal and slower blocks. The first three comparisons cover all 44 blocks per cell. The last two split Relaxed versus AS relaxed by forward or reversed module creation order, 22 blocks each.

| Frame | Engine | Halfwords | AS halfwords | Relaxed | AS relaxed | AS copy | Copy | Relaxed vs Halfwords | Relaxed vs AS relaxed | Halfwords vs AS halfwords | Forward creation | Reversed creation |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.09359 | 0.23677 | 0.08149 | 0.23671 | 0.23669 | 0.08150 | 44/0/0 | 44/0/0 | 44/0/0 | 22/0/0 | 22/0/0 |
| scene | chromium | 0.09389 | 0.12778 | 0.08167 | 0.12056 | 0.12056 | 0.08167 | 43/0/1 | 44/0/0 | 44/0/0 | 22/0/0 | 22/0/0 |
| scene | firefox | 0.09444 | 0.09167 | 0.08056 | 0.08056 | 0.08056 | 0.08056 | 44/0/0 | 8/19/17 | 3/8/33 | 5/7/10 | 3/12/7 |
| scene | webkit | 0.11667 | 0.11389 | 0.12500 | 0.12222 | 0.12222 | 0.12500 | 2/0/42 | 2/10/32 | 6/19/19 | 0/6/16 | 2/4/16 |
| wide | node | 0.06440 | 0.12969 | 0.05874 | 0.12614 | 0.12935 | 0.05705 | 42/0/2 | 44/0/0 | 44/0/0 | 22/0/0 | 22/0/0 |
| wide | chromium | 0.06222 | 0.07792 | 0.05708 | 0.07556 | 0.07500 | 0.05750 | 42/0/2 | 44/0/0 | 44/0/0 | 22/0/0 | 22/0/0 |
| wide | firefox | 0.06667 | 0.06389 | 0.05833 | 0.05833 | 0.05833 | 0.05833 | 40/1/3 | 22/12/10 | 7/12/25 | 8/9/5 | 14/3/5 |
| wide | webkit | 0.07500 | 0.07500 | 0.07778 | 0.07778 | 0.07778 | 0.07778 | 9/5/30 | 22/13/9 | 16/14/14 | 11/9/2 | 11/4/7 |

[Scene](history/swizzle/scene.json) is 960 × 400 and [wide](history/swizzle/wide.json) is 2,400 × 160. Each file records module and source hashes, tools, host conditions and four schedules. Each schedule records engine versions, module creation and execution orders, verification counts and elapsed milliseconds per 360 calls in `engines[order][runtime].samples[label]`. Each engine runs three warmups and eleven measured blocks per schedule. The schedules cross two creation orders with two directions of a seeded shuffle. The [runner](pixels.js) changes inputs between blocks and checks each final output against an independent formula outside timing. Compilation, display and input generation are excluded.

The runs used CPU 27, Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Both runs recorded CPU pressure, throttling and I/O pressure. The wide run also flagged memory pressure and GPU throttling. Duplicate builds can differ in time. These exploratory measurements lack independent acceptance. Other languages, architectures and Safari remain untested here.

## Reproduce

Install the [benchmark tools](README.md#reproduce), WABT 1.0.42 and AssemblyScript 0.28.9. Choose an available CPU and leave a second CPU for observation. Use a fresh output directory for each timing run.

```sh
make -j1 wasm
python3 bench/web/swizzle_report.py
python3 bench/web/halfwords_codegen.py --swizzle
python3 bench/web/swizzle.py --cpu 27 --output build/swizzle-trial
python3 bench/web/swizzle_report.py --input build/swizzle-trial
```

The first check rebuilds the four binaries and compares them with the timed digests. The original command-line strings predate the Metal Lang rename. The checker pins that driver hash for the archived runs only. Fresh runs check the current sources. Generated AssemblyScript, Wasm text, instruction offsets and optimized code go under `build/web-bench/swizzle`.

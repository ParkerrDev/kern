# Moving constant vectors outside the ripple loop

**AssemblyScript's improved shift loop led Metal Lang's relaxed SIMD renderer at 960 × 400 on all four engines.** Metal Lang took 1.0% longer on Node, 3.0% longer on Chromium, 3.4% longer on Firefox and 2.3% longer on WebKit. At 2,400 × 160 Metal Lang had the lower median on Node, Chromium and WebKit and tied on Firefox. These comparisons use the same shift and lookup in each language.

The largest change came from moving five repeated constants in the AssemblyScript Wasm. Against the unchanged AssemblyScript relaxed loop, the new scene median fell by 66.1% in Node and 34.0% in Chromium. Firefox and WebKit medians tied. The altered module is a hand-edited control. It sets a stronger comparison target for Metal Lang than the compiler output alone.

Moving Metal Lang's Q15 multiplier saved 2.1% on Node and 3.0% on Chromium for the scene. Firefox tied and WebKit took 2.9% longer. The original relaxed shift was still faster on the first three engines. WebKit favored the multiply, but AssemblyScript's best multiply prototype had a lower scene median than either Metal Lang multiply. The SDK retains the portable and relaxed shift builds.

## How to read the builds

[Metal Lang](../../docs/web/ripples.kn) and the [AssemblyScript loop](loops.ts) compute identical 32-bit colors. Halfwords is the portable Metal Lang renderer. Relaxed uses a signed shift before a relaxed byte lookup. Q15 uses the experimental [rounded multiply](q15.md) instead. The AS prefix marks the same calculations in AssemblyScript.

The [builder](hoist.py) reproduces and checks the six earlier digests before changing any Wasm. It appends vector locals and moves only constant expressions. All five reads of each moved value now refer to the same local. The original row guard, cache addresses, handling of tails and the clamp remain in place.

- Local and AS local set the Q15 multiplier once before filling the column cache. The previous Q15 builds create it at each use.
- AS all moves the multiplier, lookup table, dot weights, intensity cap, color scale and color offset. Metal Lang already sets the last five before entering the row loop.
- AS shift moves those five constants in the AssemblyScript relaxed shift loop. The shift count remains an immediate in Wasm.
- Copy and AS copy instantiate Local and AS all again. The four patched binaries are experimental controls. The table distinguishes them from the releases and the earlier prototypes.

## What changed in the machine code

In a separate optimized x86-64 capture, V8 had used `vmovd` and `vpbroadcastw` inside Metal Lang's four-vector loop to set up the multiplier. Local holds it in a vector register. Both Local and AS all now go directly from `vpaddw` to `vpmulhrsw`, `vpshufb` and `vpmaddwd`. AS local still constructs the dot weights inside the loop. AS shift uses `vpsraw` with an immediate and has no weight setup between the shuffle and dot product. WebKit already kept the multiplier in a register before this change. Its shift loop still constructs a count vector. These captures do not establish the cost of any instruction in isolation.

| Build | Wasm bytes | V8 optimized bytes |
| --- | ---: | ---: |
| Q15 | 2742 | 9440 |
| Local | 2740 | 9336 |
| AS q15 | 2538 | 6860 |
| AS local | 2534 | 6932 |
| AS all | 2234 | 7312 |
| AS relaxed | 2520 | 6844 |
| AS shift | 2220 | 7192 |

Wasm and optimized sizes cover the whole module. Metal Lang also provides scalar and batch entry points. REA 6.9.0 inspected the four changed modules. The Local and AS shift artifact IDs were `ev_b3f68c3973e20700c8f380a1c6bc24a5279310b4ed34ad0c60d06129a0176aa7` and `ev_93a52ae31a1005083fc49d7676175844690f7d9626ac27da50c68602062aa9eb`. The [scene](history/hoist/scene.json) and [wide](history/hoist/wide.json) records include SHA-256 digests for every timed binary.

## Median milliseconds per frame

The scene uses 960 × 400 pixels and wide uses 2,400 × 160 with a repeated suffix. The four schedules cross forward and reverse module instantiation with two directions of a seeded shuffle. Each schedule runs three warmups followed by eleven retained 360-call blocks. The [pixel oracle](pixels.js) checks the final output after each block. Inputs change between blocks. Timings exclude display, compilation, input generation and verification.

| Frame | Engine | Local | AS local | AS all | AS shift | Q15 | AS q15 | Relaxed | AS relaxed | Halfwords | AS halfwords | AS copy | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 0.09933 | 0.26065 | 0.09926 | 0.08077 | 0.10146 | 0.26815 | 0.08161 | 0.23844 | 0.09373 | 0.24172 | 0.09624 | 0.09795 |
| scene | chromium | 0.09806 | 0.13722 | 0.09583 | 0.08000 | 0.10111 | 0.14944 | 0.08236 | 0.12125 | 0.09444 | 0.12819 | 0.09625 | 0.09806 |
| scene | firefox | 0.09722 | 0.09722 | 0.09722 | 0.08056 | 0.09722 | 0.09722 | 0.08333 | 0.08056 | 0.09444 | 0.09167 | 0.09722 | 0.09722 |
| scene | webkit | 0.10000 | 0.09722 | 0.09583 | 0.12222 | 0.09722 | 0.09722 | 0.12500 | 0.12222 | 0.11667 | 0.11389 | 0.09722 | 0.09722 |
| wide | node | 0.06382 | 0.12703 | 0.06421 | 0.05833 | 0.06540 | 0.13477 | 0.05656 | 0.12486 | 0.06140 | 0.12312 | 0.06400 | 0.06355 |
| wide | chromium | 0.06319 | 0.08125 | 0.06375 | 0.05722 | 0.06556 | 0.08639 | 0.05667 | 0.07444 | 0.06181 | 0.07792 | 0.06417 | 0.06389 |
| wide | firefox | 0.06528 | 0.06389 | 0.06389 | 0.05833 | 0.06389 | 0.06389 | 0.05833 | 0.05833 | 0.06389 | 0.06389 | 0.06389 | 0.06389 |
| wide | webkit | 0.06667 | 0.06667 | 0.06667 | 0.07778 | 0.06667 | 0.06667 | 0.07639 | 0.07778 | 0.07500 | 0.07222 | 0.06667 | 0.06667 |

## Paired blocks

Counts give faster, equal and slower blocks for the first build in each heading. Each engine and size has 44 pairs. Even when medians tie, results may differ within blocks. Metal Lang's relaxed shift beat AS shift nine times on Firefox at the wider size, tied thirteen times and lost twenty-two times.

| Frame | Engine | Local vs Q15 | Local vs AS local | Local vs AS all | Local vs Copy | AS all vs AS q15 | AS all vs AS copy | AS shift vs AS relaxed | Relaxed vs AS shift | Halfwords vs AS halfwords |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| scene | node | 38/0/6 | 44/0/0 | 11/0/33 | 16/0/28 | 44/0/0 | 24/0/20 | 44/0/0 | 8/0/36 | 44/0/0 |
| scene | chromium | 38/0/6 | 44/0/0 | 6/0/38 | 21/3/20 | 44/0/0 | 25/6/13 | 44/0/0 | 7/0/37 | 43/0/1 |
| scene | firefox | 15/10/19 | 7/13/24 | 9/11/24 | 13/13/18 | 19/11/14 | 17/12/15 | 21/17/6 | 5/15/24 | 9/7/28 |
| scene | webkit | 6/22/16 | 1/14/29 | 4/5/35 | 6/22/16 | 16/21/7 | 11/23/10 | 15/20/9 | 4/8/32 | 5/19/20 |
| wide | node | 39/0/5 | 44/0/0 | 30/0/14 | 26/0/18 | 44/0/0 | 24/0/20 | 44/0/0 | 31/0/13 | 44/0/0 |
| wide | chromium | 39/0/5 | 44/0/0 | 28/5/11 | 24/6/14 | 43/0/1 | 21/3/20 | 44/0/0 | 31/0/13 | 44/0/0 |
| wide | firefox | 13/16/15 | 8/16/20 | 11/15/18 | 11/14/19 | 16/14/14 | 13/20/11 | 19/12/13 | 9/13/22 | 11/14/19 |
| wide | webkit | 12/15/17 | 24/11/9 | 13/20/11 | 13/17/14 | 14/17/13 | 15/18/11 | 17/13/14 | 20/19/5 | 10/12/22 |

These are exploratory results from CPU 27 on Linux x86-64, Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Both runs flagged CPU and I/O pressure, CPU throttling and GPU throttling. Copies vary even with identical code. In Node the AS all copy had a 3.0% lower scene median than AS all. The observations lack independent acceptance. Firefox machine code, Safari, other architectures and other languages remain untested here.

## Reproduce

Use the [benchmark dependencies](README.md#reproduce), WABT 1.0.42 and AssemblyScript 0.28.9. Select an available CPU with another available for observation. Use a new directory per timing run.

```sh
make -j1 wasm
python3 bench/web/hoist_report.py
python3 bench/web/halfwords_codegen.py --hoist
python3 bench/web/hoist.py --cpu 27 --output build/hoist-run
python3 bench/web/hoist_report.py --input build/hoist-run
```

The first report rebuilds the binaries and verifies both archived schedules and tables. The second checks the fresh measurements against the current sources. Generated Wasm, assembly and disassembly are under `build/web-bench/hoist`. Host logs stay in the trial directory.

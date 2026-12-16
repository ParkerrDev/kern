# Scalar rows and copy sizes

The [previous renderer](repeated.md) computed four identical vertical terms in every vector. Its output also provided a way to test copy sizes. On the 8 × 48,000 strip, 46,976 rows come from memory copies. The 8 × 1,024 frame has exactly the same number of computed rows and no copies. The 160 × 2,400 case gives each vertical term more pixels to serve.

The scalar calculation beat both instances of the previous renderer in every order on the short frame in all four engines. On the long strip it won 30 of 36 paired blocks in WebKit and lost 28 of 36 in Node. Metal Lang adopted the [scalar calculation](broadcast.md) for eligible expressions. The short frame also shows a cost to that choice. Just removing the vertical clamp ran faster than the scalar calculation in Node and Chromium.

## What changed

The [builder](tiles.py) disassembles the portable SDK module from bd3e111, changes the cached path or final copy loop, reassembles it and validates each variant. The unchanged round trip must reproduce the published hash.

* **Clamp** drops the signed minimum in the cached row loop. The loop already stops at row 1,023.
* **Scalar** extracts the center and phase once. It computes the two vertical squares, reciprocal, phase shifts and packed word with i32 operations. A single splat supplies the four lanes.
* **Double** keeps the source fixed and tracks its initialized length in a local. It doubles the length after each copy and clips the last copy to the space remaining.
* **2 through 128 KiB** stop doubling when the source span first reaches or exceeds that threshold. For a stride of 640 bytes, the 8 KiB choice uses 16 rows, or 10,240 bytes.
* **Combined** uses Scalar and the 8 KiB threshold together.
* **Copy** and **Scalar copy** instantiate the exact bytes of Prior and Scalar again.

The 32 KiB threshold beat both controls in every schedule on the strip in Node and Chromium. The gains were about 0.4% and 2.1%. Firefox and WebKit tied the original median there. The 2 KiB threshold lost 35 of 36 Node blocks at that size. Combined performed well, but on the strip it still trailed Prior in Node. With different engines favoring different sizes and no independent rerun, the compiler keeps the original copy loop.

## Results

Each row compares 12 medians with Prior. Below both and Above both also require the same outcome against Copy. The last column requires a lead over both in each of the four orders separately.

| Variant | Faster | Equal | Slower | Below both | Above both | Below both every order |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Clamp | 6 | 3 | 3 | 6 | 3 | 4 |
| Scalar | 10 | 1 | 1 | 10 | 1 | 7 |
| Double | 4 | 6 | 2 | 3 | 2 | 0 |
| 2 KiB | 5 | 4 | 3 | 4 | 3 | 0 |
| 8 KiB | 5 | 7 | 0 | 4 | 0 | 2 |
| 32 KiB | 5 | 6 | 1 | 4 | 1 | 2 |
| 128 KiB | 3 | 7 | 2 | 3 | 2 | 0 |
| Combined | 10 | 1 | 1 | 10 | 1 | 9 |

### Median milliseconds per frame

| Frame | Engine | Prior | Clamp | Scalar | Double | 2 KiB | 8 KiB | 32 KiB | 128 KiB | Combined | Copy | Scalar copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 0.005466 | 0.005106 | 0.005346 | 0.005463 | 0.005462 | 0.005463 | 0.005464 | 0.005460 | 0.005340 | 0.005461 | 0.005342 |
| short | chromium | 0.005493 | 0.005151 | 0.005371 | 0.005493 | 0.005493 | 0.005493 | 0.005493 | 0.005493 | 0.005347 | 0.005493 | 0.005371 |
| short | firefox | 0.005615 | 0.005859 | 0.004883 | 0.005615 | 0.005615 | 0.005615 | 0.005615 | 0.005615 | 0.004883 | 0.005615 | 0.004883 |
| short | webkit | 0.007080 | 0.006714 | 0.004639 | 0.007080 | 0.007080 | 0.007080 | 0.007080 | 0.007080 | 0.004761 | 0.007080 | 0.004883 |
| strip | node | 0.047205 | 0.046935 | 0.047422 | 0.047436 | 0.048763 | 0.046866 | 0.047027 | 0.047490 | 0.047484 | 0.047251 | 0.047423 |
| strip | chromium | 0.048000 | 0.047667 | 0.047667 | 0.047667 | 0.047500 | 0.047333 | 0.047000 | 0.048000 | 0.047333 | 0.048000 | 0.047667 |
| strip | firefox | 0.046667 | 0.046667 | 0.046667 | 0.046667 | 0.050000 | 0.046667 | 0.046667 | 0.050000 | 0.046667 | 0.048333 | 0.046667 |
| strip | webkit | 0.050000 | 0.050000 | 0.046667 | 0.050000 | 0.046667 | 0.050000 | 0.050000 | 0.050000 | 0.046667 | 0.050000 | 0.046667 |
| tall | node | 0.062047 | 0.061890 | 0.057195 | 0.061881 | 0.061758 | 0.061478 | 0.061924 | 0.061904 | 0.056876 | 0.062018 | 0.057046 |
| tall | chromium | 0.061333 | 0.061333 | 0.056667 | 0.061000 | 0.061000 | 0.061000 | 0.061000 | 0.061000 | 0.056667 | 0.061333 | 0.056667 |
| tall | firefox | 0.060000 | 0.063333 | 0.056667 | 0.061667 | 0.063333 | 0.060000 | 0.063333 | 0.060000 | 0.056667 | 0.060000 | 0.060000 |
| tall | webkit | 0.073333 | 0.073333 | 0.070000 | 0.073333 | 0.073333 | 0.073333 | 0.073333 | 0.073333 | 0.070000 | 0.073333 | 0.070000 |

### Paired blocks against Prior

Each cell gives faster, equal and slower counts in that order. The two extra instances show how much the same bytes varied.

| Frame | Engine | Clamp | Scalar | Double | 2 KiB | 8 KiB | 32 KiB | 128 KiB | Combined | Copy | Scalar copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | node | 36/0/0 | 34/0/2 | 15/0/21 | 18/0/18 | 22/0/14 | 19/0/17 | 22/0/14 | 33/0/3 | 21/0/15 | 33/0/3 |
| short | chromium | 36/0/0 | 33/0/3 | 16/8/12 | 14/7/15 | 7/12/17 | 15/7/14 | 14/6/16 | 32/0/4 | 13/9/14 | 31/0/5 |
| short | firefox | 5/6/25 | 34/1/1 | 9/16/11 | 15/11/10 | 12/15/9 | 13/15/8 | 12/14/10 | 34/0/2 | 11/14/11 | 35/0/1 |
| short | webkit | 27/4/5 | 36/0/0 | 10/16/10 | 10/17/9 | 11/13/12 | 11/13/12 | 14/14/8 | 36/0/0 | 6/14/16 | 36/0/0 |
| strip | node | 30/0/6 | 8/0/28 | 11/0/25 | 1/0/35 | 29/0/7 | 29/0/7 | 5/0/31 | 16/0/20 | 16/0/20 | 7/0/29 |
| strip | chromium | 24/2/10 | 15/5/16 | 14/8/14 | 19/2/15 | 20/4/12 | 29/3/4 | 13/4/19 | 26/2/8 | 17/1/18 | 16/7/13 |
| strip | firefox | 8/21/7 | 14/15/7 | 9/18/9 | 9/13/14 | 12/16/8 | 16/16/4 | 9/14/13 | 16/16/4 | 10/13/13 | 17/15/4 |
| strip | webkit | 9/20/7 | 30/4/2 | 12/16/8 | 22/11/3 | 14/18/4 | 15/15/6 | 7/21/8 | 31/5/0 | 7/21/8 | 28/6/2 |
| tall | node | 13/0/23 | 36/0/0 | 19/0/17 | 13/0/23 | 23/0/13 | 10/0/26 | 15/0/21 | 36/0/0 | 16/0/20 | 36/0/0 |
| tall | chromium | 14/2/20 | 36/0/0 | 21/3/12 | 21/6/9 | 25/3/8 | 21/3/12 | 21/7/8 | 36/0/0 | 14/6/16 | 36/0/0 |
| tall | firefox | 11/15/10 | 28/7/1 | 10/16/10 | 12/10/14 | 11/16/9 | 10/14/12 | 16/13/7 | 25/7/4 | 11/18/7 | 25/8/3 |
| tall | webkit | 17/14/5 | 26/6/4 | 17/12/7 | 20/13/3 | 16/13/7 | 19/11/6 | 17/12/7 | 27/6/3 | 14/11/11 | 23/13/0 |

### Code sizes

| Module | Wasm bytes | V8 Liftoff bytes | V8 TurboFan bytes |
| --- | ---: | ---: | ---: |
| Prior | 2666 | 6904 | 9320 |
| Clamp | 2661 | 6900 | 9260 |
| Scalar | 2613 | 6768 | 8876 |
| Double | 2682 | 6944 | 9344 |
| 2 KiB | 2679 | 6944 | 9344 |
| 8 KiB | 2680 | 6944 | 9344 |
| 32 KiB | 2680 | 6944 | 9344 |
| 128 KiB | 2680 | 6944 | 9344 |
| Combined | 2627 | 6804 | 8936 |

The [code captures](history/tiles/tiers.json) use separate runs. The [boundary test](test_tiles.mjs) compares every output with scalar calls at heights on both sides of a clipped final copy. It also checks unused memory and oversized frames. The nine distinct modules matched 73,122,543 pixels in 855 frames and trapped 27 invalid requests before writing.

## Reproduce

The [short](history/tiles/short.json) block uses 4,096 calls per instance. The [strip](history/tiles/strip.json) and [tall](history/tiles/tall.json) blocks use 300. Each of four schedules crosses module creation order with forward or reverse execution of a seeded shuffle. There are three warmup and nine measured blocks per schedule. All 11 instances ran in each of the 432 measured blocks. The driver verifies 22 boundary cases before timing and checks the entire output buffer after each timed block.

This was a local run on CPU 27 of a Linux x86-64 machine with Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Every run recorded CPU pressure and throttling. Short and Strip also recorded I/O pressure. Timer resolution limits the comparison of small gaps. Independent acceptance remains open.

Use the [web toolchain](README.md#reproduce), an available CPU and a new output directory. Disassembly stays in `build/web-bench/tiles`.

```sh
mkdir -p build
git show bd3e111:docs/downloads/slop-web.zip > build/repeated-reference.zip
python3 bench/web/tiles_report.py
node bench/web/test_tiles.mjs
python3 bench/web/halfwords_codegen.py --tiles
cmp build/web-bench/tiles/tiers.json bench/web/history/tiles/tiers.json
python3 bench/web/tiles.py --cpu 27 --output build/tiles-run
python3 bench/web/tiles_report.py --input build/tiles-run
```

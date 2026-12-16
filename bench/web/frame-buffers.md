# Returning the same RGBA buffer to a worker

A 960 × 400 RGBA frame occupies 1,536,000 bytes. With [Metal Lang's worker API](../../docs/web.md#reuse-an-rgba-buffer-across-worker-calls), an application can give a worker the previous frame's buffer to overwrite. The worker still copies the result from Wasm memory. It avoids allocating a fresh output buffer on each call.

Across two runs the new method reduced median frame time by **30.3% to 30.9% in Chromium**, **49.3% to 51.6% in Firefox** and **20.8% to 23.1% in WebKit** relative to the existing worker byte method. It was faster in 130 of 132 paired blocks. The prepared main-thread frame was faster than the reused worker buffer in 131 of 132 blocks. A worker leaves the main thread available during computation. We did not measure responsiveness or presentation latency.

## Median milliseconds per frame

The [driver](frame_buffers.py) loads the same portable SIMD binary and bindings from the Metal Lang archive for every route. The [first](history/frame-buffers/first.json) and [repeat](history/frame-buffers/repeat.json) records contain the identities of those files, the generated driver hash, host conditions, engine versions, construction and execution orders, verification counts and all samples.

- Main keeps a prepared view and one ImageData on the main thread.
- Fresh uses `worker.render`, then displays the independently owned bytes with `putImageData`. Copy runs the identical method in a separate worker.
- Reuse uses `worker.renderTransferred` and feeds the returned buffer into the next call. Fresh, Copy and Reuse construct an ImageData each frame.
- Bitmap uses `worker.renderBitmap`, draws the transferred image and closes it.

Each row pools eleven blocks from each of two schedules. The next two columns show reuse times separately by schedule. Savings compare pooled Reuse and Fresh medians. The last four columns count faster, equal and slower blocks for Reuse relative to the named route.

| Trial | Engine | Main | Fresh | Reuse | Bitmap | Copy | Reuse forward | Reuse reverse | Saved | vs Fresh | vs Copy | vs Bitmap | vs Main |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| first | chromium | 0.31250 | 1.17188 | 0.80937 | 1.11719 | 1.25000 | 0.52188 | 0.81562 | 30.9% | 21/0/1 | 22/0/0 | 22/0/0 | 1/0/21 |
| first | firefox | 0.29688 | 1.04688 | 0.53125 | 1.95312 | 1.06250 | 0.56250 | 0.50000 | 49.3% | 22/0/0 | 22/0/0 | 22/0/0 | 0/0/22 |
| first | webkit | 0.37500 | 0.81250 | 0.62500 | 0.87500 | 0.78125 | 0.65625 | 0.59375 | 23.1% | 21/0/1 | 21/1/0 | 22/0/0 | 0/0/22 |
| repeat | chromium | 0.29062 | 1.17031 | 0.81562 | 0.98281 | 1.10469 | 0.46250 | 0.81875 | 30.3% | 22/0/0 | 21/0/1 | 21/0/1 | 0/0/22 |
| repeat | firefox | 0.28125 | 0.96875 | 0.46875 | 1.78125 | 0.98438 | 0.46875 | 0.50000 | 51.6% | 22/0/0 | 22/0/0 | 22/0/0 | 0/0/22 |
| repeat | webkit | 0.34375 | 0.75000 | 0.59375 | 0.81250 | 0.75000 | 0.59375 | 0.59375 | 20.8% | 22/0/0 | 22/0/0 | 22/0/0 | 0/0/22 |

The [canvas harness](canvas.mjs) shuffles route order with a fixed seed. The reverse run reverses browser, creation and execution orders together. Each route gets its own canvas and at most one outstanding request. A timed block includes 32 renders with changing inputs, drawing them to a detached 2D canvas and reading back the final frame. The context requests frequent reads. Three warmup blocks precede timing. Clearing, input generation, compilation and comparison of all final pixels against a separate JavaScript formula are outside timing.

Chromium showed substantial order sensitivity. In the repeat the forward and reverse Reuse medians were 0.46250 and 0.81875 ms. Even the two fresh workers differed. These are exploratory measurements on Linux x86-64, CPU 27, with Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Both runs recorded CPU and I/O pressure and CPU throttling. The repeat also flagged GPU throttling. These results lack independent acceptance. Safari, other hardware, concurrent requests and translucent images remain untested in this comparison.

## Reproduce

Use this revision and the [browser benchmark dependencies](README.md#reproduce). Choose an available CPU and leave another available for observation. Use a fresh output directory per trial.

```sh
python3 tools/web_sdk.py --check
python3 bench/web/frame_buffer_report.py
python3 bench/web/frame_buffers.py --cpu 27 --output build/worker-frames
python3 bench/web/frame_buffer_report.py --input build/worker-frames/frames.json
python3 bench/web/frame_buffers.py --cpu 27 --output build/worker-repeat
python3 bench/web/frame_buffer_report.py --input build/worker-repeat/frames.json
```

The standalone checker compares all timed SDK members with the current archive. The full [benchmark report](report.py) verifies the archived trials by digest so later changes to the example page cannot relabel them.

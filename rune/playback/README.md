# Reuse animated frames in Paint

A single Metal program reads a GIF, animated PNG or lossless WebP. It scans the timeline, marks the frames needed by all requested times, then decodes the image sequence once in order. It stores each marked frame once, along with every smaller mip level. Request times can repeat or run backwards.

## Try four draws

On x86-64 Linux, run these commands in the repository root. The final command creates a new file.

```sh
make -j1 kern-cross
python3 -B -m rune.playback.build -o build/playback
python3 -B -m rune.playback rune/webp/fixtures/simple.webp \
  --decoder build/playback --plays 1 --at 0.2 0 0.21 2 -o build/example.kab
```

The sample selects frames 2, 0, 2 and 2. Only frames 0 and 2 occupy cache space. Each needs eight bytes at full size and four bytes for the 1 by 1 level. The final draw holds frame 2 indefinitely. Omit `--at` to retain every frame. Use `--plays 0` for unlimited repeats.

The [reader](protocol.py) exposes read-only views of the returned bytes. Keep the cache while drawing. The selected levels are already premultiplied in linear light, so Paint can use them without launching the [mip task](../mips) again.

```python
from pathlib import Path
from rune.playback.protocol import unpack
from rune.mips.scene import prepare

cache = unpack(Path("build/example.kab").read_bytes())

def draw(scene, sample):
    frame, deadline = cache.samples[sample]
    textures = {"clip": cache.texture(frame)}
    return prepare(dict(scene, textures=textures), None, pages=True), deadline
```

Use an image primitive with `texture="clip"` and the usual straight-alpha input flags. The scene builder sets the premultiplied flag and packs the chosen level into a Paint page. For a scene that also contains raw textures, pass a mip command in place of `None`. A sparse cache raises `KeyError` for a frame it did not retain.

## Read a cache in JavaScript

Build the [WebAssembly stream](build.py) with `make -j1 kern` and `python3 -B -m rune.playback.build --target wasm32 -o build/playback.wasm`. From a JavaScript module at the repository root, pass the bytes of the same WebP example to the [reader](cache.mjs).

```js
import {loadPlayback} from './rune/playback/cache.mjs'

const decode = await loadPlayback('./build/playback.wasm')
const response = await fetch('./rune/webp/fixtures/simple.webp')
if (!response.ok) throw new Error('Could not read the animation')
const image = new Uint8Array(await response.arrayBuffer())
const cache = decode(image, {plays:1, times:[0.2, 0, 0.21, 2]})
const {frame, deadline} = cache.samples[0]
const {width, height, pixels} = cache.texture(frame, 1)
```

`decode` runs synchronously. For large inputs, run it in a worker. The level above is 1 by 1. Omit the level for full resolution. A null deadline holds the last frame. Omit the times to retain every frame. The reader validates the entire reply before exposing it. Invalid images, missing frames and out-of-range levels raise `RangeError`. The pixel arrays share the returned packet and remain valid after another decode. Treat them as read-only. Their RGB values already include alpha in linear light, so a consumer expecting straight alpha needs a conversion.

## Draw a cached frame on a canvas

Build the playback stream above, then run `python3 -B -m rune.playback.canvas -o build/canvas.wasm`. The example uses the same `image` bytes as above and a page with a `<canvas>` element. Serve the module files and both Wasm builds from the same origin.

```js
import {createPlaybackWorker} from './rune/playback/cache.mjs'
import {createFramePainter} from './rune/playback/canvas.mjs'

const decoder = await createPlaybackWorker('./build/playback.wasm')
let painter
try {
  const clip = await decoder.decode(image, {plays:1, times:[0.2, 0, 0.21, 2]})
  painter = await createFramePainter('./build/canvas.wasm')
  const canvas = document.querySelector('canvas')
  canvas.width = 320
  canvas.height = 160
  const pixels = await painter.draw(clip, clip.samples[0].frame, {
    width:canvas.width, height:canvas.height, nearest:true,
  })
  canvas.getContext('2d').putImageData(pixels, 0, 0)
} finally {
  painter?.close()
  decoder.close()
}
```

Keep the painter open to draw other samples. The [decoder](cache.mjs) transfers a private request to a worker and returns the complete cache. The [painter](canvas.mjs) copies only the selected mip into a single-image [Paint scene](../paint#rgba-images). It sends that scene to a second worker. The original image and cache stay usable. Await each draw before requesting the next to bound the queue. The caller chooses when to present each frame.

The output defaults to the original dimensions. Pass smaller dimensions for images above 1,024 pixels on either side. Bilinear filtering chooses the smallest level that still covers the requested size. Nearest sampling starts at full resolution. Both must first fit the 512 by 512 compact image page, so very large sources can lose detail. The [Canvas build](canvas.py) uses the regular compact renderer and [converts the result](canvas.kn) from premultiplied linear color to straight sRGB. Its reply starts with `KAC1` and contains four bytes per pixel. The painter rejects untagged output from ordinary Paint. Transparent pixels become transparent black. Quantizing premultiplied channels to bytes loses precision at low alpha.

## Cache limits

The image and timing limits match [the animation tasks](../animated#wire-format-and-bounds). Images are at most 16 MiB and 2,048 pixels per side. A request can contain 65,536 times. Decoded rectangles total at most 16,777,216 pixels. The cache holds up to 48 MiB of mip bytes. Two 2,048 by 2,048 chains fit. A third exceeds the limit. The task returns status 64 without a partial reply if it encounters a decoding error or runs out of cache space. Host stream limits apply separately.

The native task reserves 146,140,368 bytes including the cache and codec buffers. This excludes host streams and any Paint pages. Resident memory depends on the pages touched. The codecs share a scratch buffer for GIF indices, APNG payloads and VP8L pixels. [The reducer](cache.kn) builds each chain in its final slot while the separate canvas keeps straight-alpha pixels for later blends and disposal.

The decoder follows Rune's [APNG behavior](../apng#color-and-interlacing), including overlapping restores and narrow interlaced updates. The GIF scanner is permissive about trailing data. A successful draw does not certify file integrity. This is a bounded eager cache. The [playback controls](../transport) let multiple views step through a complete cache independently. Incremental decoding, eviction, lossy WebP, 16-bit PNG and color profiles remain open.

## Wire format

Input is [KAT1](../animated/protocol.py). All output fields are little-endian. [KAB1](protocol.py) starts with the four magic bytes followed by five u32 values for width, height, frame count, sample count and retained frame count.

1. One binary64 end time per frame. A still WebP has a single zero end time.
2. One record per requested time in input order. Each record holds a u32 frame index, a u32 deadline flag and a binary64 deadline in seconds. A zero flag carries a zero deadline.
3. One u32 per retained frame, in increasing frame order.
4. One chain per retained frame in the same order. Each chain starts at full size. Halve both dimensions with integer division and clamp each to at least one, stopping at 1 by 1. Each level is tightly packed sRGB RGBA8 with linear-light premultiplication.

## Check against Rune

The [reference capture](capture.py) uses the [pinned Rune source](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086), its locked image decoders, its timeline selection and its mip generator. Each decoded RGBA frame must first match the existing single-frame reference. The [reference hashes](reference.json) then cover every byte of the expected reply, including unselected frame times, sample order, deadlines, IDs and mip pixels.

| Format | Animations | Displayed frames |
| --- | ---: | ---: |
| GIF | 6 | 12 |
| APNG | 48 | 141 |
| Lossless WebP | 8 | 23 |
| Total | 62 | 176 |

A [Node replay](test_web.mjs) reconstructs every WebAssembly reply from the JavaScript views and checks its hash against the same reference. It also checks still images, 65,536 samples, malformed cache metadata and late PNG checksum failures.

The [browser replay](browser.py) ran locally on Linux in Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. Each engine matched 186 cache hashes and rejected 46 invalid requests. The [worker checks](browser.mjs) compared 848 scene packets and straight-alpha `ImageData` results against the Python scene encoder, native x86-64 Paint and a separate Python conversion. These cover 176 original frames, 548 timed draws and 124 resizes. Eight extra draws exercise the compact page limit with strips up to 2,048 pixels. Readback from Canvas checks every alpha value and opaque RGB. Translucent RGB can change during Canvas storage.

The [channel test](test_canvas.py) covers all 65,536 combinations of a color byte and an alpha byte. The three engines, native Linux x86-64 and emulated Linux Arm64 matched the binary32 conversion. Its output was within one byte value of the binary64 sRGB equations. The image comparisons test compatibility with Metal's Paint implementation. Physical devices, Safari, hardware presentation and performance remain unverified. These local checks are unscored.

To replay with Playwright and the selected engines installed, run `METALLANG_WEB_ENGINES=chromium,firefox,webkit python3 -B -m rune.playback.browser` after `make -j1 kern kern-cross`. The test intercepts requests locally. It uses system Chromium when available and defaults to Chromium alone.

The full cache requests cover 801 mip levels. Reverse and sparse requests add 548 samples. Each target matched 186 replies and rejected 46 malformed or unsupported inputs with zero output. Linux x86-64 ran locally. Linux Arm64 ran under QEMU. Unicorn ran the actual stream entries embedded in four macOS and Windows executables, excluding platform startup and file handling. Native runs on those five targets are still needed.

```sh
python3 -B -m unittest rune.playback.test_cache rune.playback.test_web rune.playback.test_canvas
python3 -B tests/animation_proofs.py
python3 -B -m rune.playback.kits -o build/playback-kits --archive build/playback.zip
python3 -B build/playback-kits/replay.py
python3 -B build/playback-kits/replay.py --qemu
python3 -B tests/playback_bridges.py build/playback-kits
```

The builder links every target twice and checks the embedded module against the CPU build. See [offline replay](offline.md) for the archive. To regenerate the references, use a clean checkout of the pinned revision, Rust 1.99.1 and a Cargo build of image 0.25.10 with GIF, WebP and PNG enabled.

```sh
python3 -B -m rune.playback.capture --check --upstream path/to/rune --image path/to/libimage-HASH.rlib
```

[Playback.lean](../../proofs/Playback.lean) models a forward scan over marked frames and fixed-stride chain storage. It proves exact membership, unique ordered IDs, bounds on the index table, disjoint slots, the capacity check and the maximum chain size. It also bounds the reductions needed to fit the compact page, the scene packet size and the four-byte output cursor. It assumes correctly marked samples and valid dimensions. It leaves parsing, pixel arithmetic, the compiler and the correspondence between the model and the implementation outside the proof.

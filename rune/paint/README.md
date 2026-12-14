# Paint

[Paint](paint.kn) checks rounded rectangle containment and blends a single premultiplied channel. [Triangle](triangle.kn) computes hard-edge coverage at a pixel center. The [panel](panel.kn) takes its triangles from a Kern solid.

## Render a frame

Compile a polygon to an executable on x86-64 Linux. The [arrow](arrow.kn) is a 9 by 8 canvas. The program writes 288 bytes of row-major RGBA8 with no header. It needs no Python or Rust at run time.

```sh
make cross
python3 -B -m rune.paint.build --outline rune/paint/arrow.kn -o build/arrow
build/arrow > build/arrow.rgba
python3 -B -m rune.paint.build -o build/triangles
```

Add `--target aarch64` to build either program for Linux ARM64. The [builder](build.py) sizes the compiled icon's frame buffer to the canvas. Give it one polygon icon named `outline`. Kern extrudes the polygon, reads the top faces from immutable mesh columns and [smooths only the perimeter](outline.kn). The output is a white silhouette. Stroke, fill color, curves and multiple contours are outside this mode.

Omit `--outline` to build the stream renderer. Send one frame to `build/triangles` on standard input and close the stream. Begin with three little-endian unsigned 32-bit integers giving width, height and instance count. Each [Rune instance](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-paint/src/instance.rs#L283-L301) occupies 128 bytes. The [reader](instances.kn) accepts kind 6 triangles in draw order. It starts from transparent black.

| Byte offset | Four little-endian words per field |
| --- | --- |
| 0 | Rectangle x, y, width, height |
| 16 | Vertex A and B coordinates |
| 32 | Premultiplied linear red, green, blue, alpha |
| 48 | Premultiplied border color, unused for triangles |
| 64 | Edge mask, kind 6, nonnegative sigma, unused exponent |
| 80 | Vertex C coordinates and two unused words |
| 96 | Rectangular clip left, top, right, bottom |
| 112 | Four zero words. Fades and rounded clips are unsupported |

All fields before offset 112 use finite binary32 values of magnitude at most 1,000,000. Set bits 1, 2 and 4 of the mask to smooth AB, BC and CA respectively. The [rasterizer](raster.kn) samples pixel centers, applies the clip, blends in linear space and stores sRGB color with linear alpha after each triangle.

Each canvas side must be 1 through 4,096 pixels. The stream renderer reserves 64 MiB for pixels and accepts up to 65,536 instances with a combined budget of 67,108,864 canvas pixels times instances. Invalid records, truncated input or extra bytes return 64 before writing a frame. I/O failures follow [task error rules](../../docs/tasks.md).

### Check the pixels

```sh
python3 -B rune/paint/test_coverage.py
lean -j1 -DwarningAsError=true proofs/Coverage.lean
```

On x86-64 Linux and QEMU ARM64 Linux the [71 reference scenes](coverage.json) matched all 20,448 output bytes per target. Cases include every edge mask, fractional clipping, coincident vertices, short edges, overlapping colors and reversed draw order. Another 4,248 comparisons check binary32 coverage before byte rounding. The channel checks cover all 256 sRGB input bytes and three neighboring float values at each of 255 sRGB and 255 alpha transitions. The [table generator](srgb.py) uses the pinned renderer’s binary32 power calculation.

All seven [single-polygon icons](../../forms/icons) matched [reference hashes](outlines.json) at 24 by 24 pixels. The comparison uses the Python solid builder to supply Rune with triangles. Edges belonging to only one top face are exterior. The Kern executable derives the same mask from neighboring vertex indices. This checks the same triangulated silhouettes in two renderers. It does not establish SVG styling equivalence.

[Lean](../../proofs/Coverage.lean) checks exact hard-edge ownership, determinant bounds, normalized opacity products, source-over bounds and the half-byte correction assuming nearest rounding. It also checks that the midpoint search finds the cut in a monotone range, every channel of an in-bounds pixel lies inside the frame, and the maximum work calculation fits a signed word. The proofs leave floating-point evaluation, the sRGB tables, emitted instructions and the frame loop to testing. GPU rendering, layers and general scene replay remain open.

Rebuild the fixtures from the pinned checkout with the following commands. The capture checks the bytes from individual pixel reports against the BLAKE3 digest of each complete Rune frame. It also sends decoded colors and values around each channel transition through Rune’s clear pass. The offline tests need only the committed fixtures.

```sh
uv run --with blake3==1.0.8 python -B -m rune.paint.capture_coverage .research/rune --verify-frames > build/coverage.json
cmp rune/paint/coverage.json build/coverage.json
uv run --with blake3==1.0.8 python -B -m rune.paint.capture_outlines .research/rune > build/outlines.json
cmp rune/paint/outlines.json build/outlines.json
```

For a separate comparison, [generate 120 scenes](compare_frames.py) with a fixed seed. Each has one to twenty triangles. The test varies canvas dimensions, bounds, clipping, colors, opacity and edge masks. It compares each native frame with the digest printed directly by the upstream renderer. Both Linux targets matched all 120 frames, covering 233,592 pixels each.

```sh
uv run --with blake3==1.0.8 python -B -m rune.paint.compare_frames .research/rune
```

## Draw the panel

From the Kern root on Linux, build the two files as one compilation unit.

```sh
make solver cross
cat rune/paint/triangle.kn rune/paint/panel.kn > build/panel-mask.kn
./kern-cross build build/panel-mask.kn --spec rune/paint/panel.spec.kn -o build/panel-mask
build/panel-mask 4 4
build/panel-mask 5 4
```

The first call prints 1. The second prints 0 because the point lies in the cutout. The [specification](panel.spec.kn) describes the panel as the union of two rectangles. The program sums contributions from the four top triangles. The proof therefore rejects gaps and double coverage, including on shared edges. It covers every signed input, with -1 for an out-of-range request.

## Which triangle owns a pixel?

The port follows Rune's [scalar triangle shader](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/shader/sdf.rs#L145-L187) with all three antialiasing bits clear. Each edge has a canonical direction from the lexicographically smaller endpoint. The positive side includes points exactly on the line. When adjacent triangles share a diagonal, only one includes the centers on it. The [external laws](triangle.laws.kn) check the oriented edge calculation, output range, invalid inputs and the two halves of a square.

Use integer vertices from 0 through 2,048 and pixel indices from 0 through 2,047. Kern doubles pixel centers to keep half units exact. Each doubled determinant has magnitude at most 2 × 2,048 × 4,095, below 2²⁴. Rune's single-precision edge arithmetic can represent these integral and half-integral values exactly. The calculation excludes transforms, antialiasing, clipping and blending. The caller sets the raster bounds. The reference scenes use opaque white across the whole viewport.

A collinear triangle can cover pixels in Rune. Its opposite vertex has side zero, so each edge selects its strictly negative side. The [degenerate case](triangles.json) preserves that behavior. Kern rejects zero-area profiles when constructing a solid.

## Reproduce the comparison

```sh
python3 -B rune/paint/test_triangle.py
make desktop-test
```

The [fixture](triangles.json) contains the per-triangle masks and final visible owner of every pixel in five 9 by 8 scenes. A dot means clear. The isolated masks catch double coverage even when the later triangle hides it. The test replays 864 samples and 68 boundary cases per Linux CPU, including all six vertex orders of a large triangle. ARM64 Linux runs under QEMU. The [desktop tests](../../tests/desktop_abi.py) exercise the linked Windows and macOS bridges under Unicorn. They cover the same panel pixels, three boundary requests and three damaged modules per target.

To refresh the fixture, use an unmodified [Rune checkout](../upstream.json) at `6310d14246e7dc3955f74990ef5604388c18e086` with Rust 1.99.1. The capture command builds the CPU renderer with its locked dependencies and reads its per-pixel attribution through `--blame`.

```sh
python3 -B rune/paint/capture.py .research/rune > build/triangles.json
cmp rune/paint/triangles.json build/triangles.json
```

At this revision, `cargo +1.99.1 test --locked -p rune-ref --lib` passed 14 of 15 tests on Linux x86-64, including all seven shader tests. The [blurred-layer attribution test](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/blame_tests.rs#L291-L298) also failed in isolation. `Scene::blame_pixel` marked (10, 10) as affected by a distant blurred layer. The triangle scenes contain no layers. The hard-edge fixtures use `Frame::blame` after rendering.

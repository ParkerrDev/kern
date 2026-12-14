# Paint

[Paint](paint.kn) checks rounded rectangle containment and blends a single premultiplied channel. [Triangle](triangle.kn) computes hard-edge coverage at a pixel center. The [panel](panel.kn) takes its triangles from a Kern solid.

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

At this revision, `cargo +1.99.1 test --locked -p rune-ref --lib` passed 14 of 15 tests on Linux x86-64, including all seven shader tests. The [blurred-layer attribution test](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-ref/src/blame_tests.rs#L291-L298) also failed in isolation. `Scene::blame_pixel` marked (10, 10) as affected by a distant blurred layer. The triangle scenes contain no layers. They use `Frame::blame` after rendering.

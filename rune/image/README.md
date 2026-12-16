# Rune image placement

[image.kn](image.kn) places an image inside a whole-pixel frame. It follows
Rune's [SurfaceFit placement at rest](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/place.rs#L29-L55)
and [fit_in_exact](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/place.rs#L326-L412)
with the frame itself as the exact layout size. The caller supplies device
pixels after display scaling. Fractional frames, animated snapping, decoding
and rendering remain with the host.

```metallang
fn main(field) = image_axis(0, 100, 100, 100, 300, 1, field)
```

This queries the vertical axis of a centered 300 by 100 image in a 100 by
100 frame. Fit rounds the height to 33 pixels, then rounds the top margin
to 34. The image occupies rows 34 through 66. Query the horizontal axis
with `image_axis(0, 100, 100, 300, 100, 1, field)`.

## Calling the library

`image_axis(mode, frame, cross, source, other, anchor, field)` returns one
field per call. For the horizontal axis pass frame width and height, then
image width and height. For the vertical axis reverse each pair. Choose
each axis's anchor independently.

| Argument | Values |
| --- | --- |
| `mode` | 0 Fit, 1 Fill, 2 Stretch, 3 unscaled |
| `frame`, `cross` | Device pixel counts from 1 to 65536 |
| `source`, `other` | Source texel counts from 1 to 65536 |
| `anchor` | 0 Start, 1 Center, 2 End |
| `field` | 0 local offset, 1 drawn length, 2 source start, 3 source end |

Invalid inputs return `-1`. Offset and length are whole device pixels.
Source endpoints are in units of 1/65536 texel. Divide each by
`65536 * source` to recover Rune's normalized crop coordinates.
For example, Fill centers an 80 by 20 image in a 40 by 40 frame by
showing the horizontal interval [30, 50) in source texels. Fields 2 and 3
of `image_axis(1, 40, 40, 80, 20, 1, field)` return 1966080 and 3276800.

Fit shows the whole image. It removes gaps smaller than one pixel and
preserves at least one pixel on each axis. Fill covers the frame and crops
the source. Stretch uses the entire source and frame. Unscaled draws one
texel per pixel, cropping or leaving space on each axis independently.

The implementation uses integer ratios. Round the visible size first,
then the anchored offset, both to nearest with ties upward. This can
differ from floating-point placement near a rounding threshold. The
dimension limit makes even the thinnest possible Fill crop representable
and keeps the largest scaled product at or below 2^48.

## Checks

Run `python3 -B rune/image/test_image.py` from the repository root with
`metallang-cross`, Z3 and `qemu-aarch64-static` available. The test adds
[main.kn](main.kn), checks the [external laws](image.laws.kn) in strict
mode and runs the resulting x86-64 and AArch64 binaries. It checks
[Rune's placement examples](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/place_tests.rs#L11-L189),
[one-pixel gap cases](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/place_tests.rs#L455-L472),
rational reference results and invalid requests.

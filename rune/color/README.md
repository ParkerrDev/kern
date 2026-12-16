# Rune color

This port covers channel decoding and operations from [rune-core color.rs](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-core/src/color.rs).

[color_hex](hex.kn) takes a byte count and nine UTF-8 byte slots. The count includes the leading `#`. Only `#rgb`, `#rrggbb` and `#rrggbbaa` are accepted. The result is a packed straight-alpha sRGB word in `0xRRGGBBAA` order, or `-1` on failure. The [laws](hex.laws.kn) relate all three lengths and compare the eight digits with a separate ASCII decoder. The return value stops at the byte representation used by Rune's `Color::srgba`. Gamut mapping and general floating-point color conversion remain open.

[srgb8.kn](srgb8.kn) provides `srgb_linear`, an inverse sRGB lookup for
8-bit channel values. Each entry is the linear value multiplied by
100,000,000 and rounded to the nearest integer. The color test checks
all 256 entries with decimal arithmetic. Use this table separately from
[paint/srgb.kn](../paint/srgb.kn), which uses the same name for binary32 bits.

[color_mix_premul](mix.kn) takes two pairs of linear-light channel and alpha values, an interpolation parameter and an output lane. Pass values scaled by 1000. Request lane 0 for the straight channel or lane 1 for alpha, supplying the same inputs for each call. Invalid channels, alphas or lanes return `-1`. Time clamps to either endpoint, including an endpoint's hidden color at zero alpha. Interior samples use Rune's transparency threshold before the final rounding. For a normal opaque mix, supply 1000 for both alphas.

The [mixing laws](mix.laws.kn) specify the exact rational result rounded to the nearest thousandth with ties up. Rune uses floating-point math. Precision near thresholds and rounding boundaries can differ. Encoded sRGB bytes need conversion to linear light before mixing.

## Text contrast

[legible.kn](legible.kn) implements the single-surface contrast calculation
from [Rune Kit](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-kit-core/src/tokens/legible.rs). Include `paint/srgb.kn` at file scope, then
`color/legible_storage.kn`, `color/contrast.kn` and `color/legible.kn` inside the task.
Call `lc_surface(rgb, tint)` with an opaque RGB base and a packed RGBA tint.
It returns packed RGB and retains the unquantized linear surface for
`lc_legible(rgba, minimum)`. The latter takes a binary32 contrast target
and returns packed opaque RGB. Both calls share scratch storage. A new
surface replaces the old one.
Run `python3 -B -m rune.color.test_legible` from the repository root.
The [test](test_legible.py) compares 18 row fills and 36 text colors at
standard and increased contrast on x86-64 Linux and emulated Arm64 Linux.
A nonfinite minimum or one at or below 1 leaves the blended text unchanged.

[multi.kn](multi.kn) implements Rune Kit's `legible_on_all`. Supply
`words lc_fills[N]` and `words lc_sorted:f32[N]` for the input and scratch.
Include the same sRGB table and shared storage, add `multi_storage.kn`
and then include `contrast.kn` and `multi.kn`. See [multi_test.kn](multi_test.kn)
for a complete example. Fill the first `count` entries with packed RGBA
colors and call `lc_on_all(ink, count, minimum)`. The result is packed RGBA.
The first fill supplies an opaque base for the remaining surfaces.
If the original ink already passes everywhere, it keeps its alpha.
Otherwise the search returns an opaque color and tries to maximize the
lowest contrast when the requested minimum is out of reach.

Run `python3 -B -m rune.color.test_multi` to replay 5,220 pinned results
on both targets. The [test](test_multi.py) includes empty and duplicate fills, translucent
inputs, nonfinite floors and ordered lists of 4,096 surfaces.

Run `python3 -B -m rune.color.test_color` from the repository root after `make solver kern-cross`. Tests use the shared Linux harness and require `qemu-aarch64-static` for ARM64.

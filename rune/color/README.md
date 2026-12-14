# Rune color

This port covers two operations from [rune-core color.rs](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-core/src/color.rs).

[color_hex](hex.kn) takes a byte count and nine UTF-8 byte slots. The count includes the leading `#`. Only `#rgb`, `#rrggbb` and `#rrggbbaa` are accepted. The result is a packed straight-alpha sRGB word in `0xRRGGBBAA` order, or `-1` on failure. The [laws](hex.laws.kn) relate all three lengths and compare the eight digits with a separate ASCII decoder. The return value stops at the byte representation used by Rune's `Color::srgba`. Gamma decoding, gamut mapping and conversion to a floating-point color remain open.

[color_mix_premul](mix.kn) takes two pairs of linear-light channel and alpha values, an interpolation parameter and an output lane. Pass values scaled by 1000. Request lane 0 for the straight channel or lane 1 for alpha, supplying the same inputs for each call. Invalid channels, alphas or lanes return `-1`. Time clamps to either endpoint, including an endpoint's hidden color at zero alpha. Interior samples use Rune's transparency threshold before the final rounding. For a normal opaque mix, supply 1000 for both alphas.

The [mixing laws](mix.laws.kn) specify the exact rational result rounded to the nearest thousandth with ties up. Rune uses floating-point math. Precision near thresholds and rounding boundaries can differ. Encoded sRGB bytes need conversion to linear light before mixing.

Run `python3 -B -m rune.color.test_color` from the repository root after `make solver kern-cross`. Tests use the shared Linux harness and require `qemu-aarch64-static` for ARM64.

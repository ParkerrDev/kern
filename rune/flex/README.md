# Flex sizing

[flex.kn](flex.kn) resolves a row or column with two children. Use
`flex_pair(parent, gap, a, amin, amax, ag, ash, b, bmin, bmax, bg, bsh, index)`.
The parent size excludes padding and borders. Give each child its basis,
minimum, maximum, grow factor and shrink factor. The basis must lie between
the bounds. Index 0 selects the first size and 1 the second. Pass both sizes
to [pair_start](../layout/layout.kn) for centered placement.

Growth uses each grow factor. Shrinkage uses each shrink factor times its
basis. A bound on one child sends the remaining change to the other. The
first size rounds to the nearest unit with ties up. The second gets the
remainder. If neither can move far enough, the line keeps the surplus or
overflows. The [laws](flex.laws.kn) constrain the signed error of the
weighted split and require both children to exhaust their options before
leaving space unused or overflowing.

[aspect.kn](aspect.kn) sizes an inflexible child with a resolved cross
dimension and automatic main dimension. Call
`flex_aspect(row, content, cross, cross_min, cross_max, cross_inset, main_min, main_max, main_inset, rw, rh, basis, scrollable, axis)`.

* Set row to 1 for a row or 0 for a column. Axis 0 returns the outer width
  and 1 the outer height.
* Set content to 1 for content-box sizing or 0 for border-box sizing. Each
  inset sums both edges of the padding and border on that axis.
* Express the width to height ratio as two integers from 1 through 65,535.
  The transferred length rounds to the nearest unit with ties up.
* Use -1 for an automatic minimum or basis. Set scrollable to 0 for visible
  or clipped overflow and 1 for hidden or scroll overflow. This controls
  whether the transferred size supplies an automatic minimum.

Use one length unit throughout, such as 1/10,000 point. Lengths range from
0 through 16,777,215 and integer flex factors from 0 through 2,047 so scaled
products fit signed 64-bit arithmetic. Invalid requests return -1. The two
functions work independently. They omit tree traversal, percentage
resolution, wrapping, fractional flex factors, margin handling and text
measurement. Their fixed-point rounding can differ from floating-point Rune.

Run `python3 -B rune/flex/test_flex.py` after building `metallang-cross`. It
checks both CPUs against exact rational allocation with iterative freezing
and [Rune’s aspect examples](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-taffy/src/aspect_tests.rs).
The transfer follows [Rune’s resolved flex child](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-taffy/src/aspect/flex.rs).
The two-item fixture uses the icon and label from
[the layout cache test](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-taffy/src/tests.rs).

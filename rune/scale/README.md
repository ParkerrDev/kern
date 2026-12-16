# Display scale and pixel snapping

The checked functions adapt [Rune's translation policies](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-present/src/types.rs#L279-L308)
and [two-edge snapping](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-motion/src/snap.rs)
to the fixed-point coordinates used by Lights. Apply each function independently to x and y.

- `display_translation(p, scale, policy, moving)` scales a displacement. Policy 0 rounds to whole device pixels at rest and to 1/64 pixel in motion. Policy 1 always uses 1/64 pixel. Policy 2 preserves the exact displacement. Set `moving` to 0 at rest or 1 in motion.
- `display_axis(first, last, scale, field)` snaps both edges to 1/64 pixel before computing the extent. Fields 0, 1 and 2 select start, extent and end. Inverted intervals collapse at the start, as in [PresentRect](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-present/src/geom.rs#L35-L49).

Positions are signed 32-bit integers in units of 1/10,000 point.
A scale of 480 means 1x, 600 means 1.25x and 960 means 2x.
Using 480 ticks per 1x represents both 1/96 and 1/120 increments exactly.
Nonpositive scales fall back to 1x. Scales above 16x, out-of-range positions
and unknown selectors return the minimum signed 64-bit integer.

Results use 4,800,000 units per device pixel so even unsnapped displacements
remain exact. Divide by 75,000 for a count of 1/64 pixels after snapping.
Halfway values round away from zero. Rune's floating-point implementation
can differ near ties or at large magnitudes. Nonfinite inputs have no encoding here.

Run `python3 -B rune/scale/test_scale.py` after building `metallang-cross`. The
external laws check nearest rounding, policy changes, invalid inputs and
adjacent intervals. The tests compare both CPUs with exact rational
calculations and sample Rune's stationary bottom-edge regression.

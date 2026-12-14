# One flex line

Three ten-point leaves with equal grow and shrink factors and two two-point
gaps fill 34 points. Give the line 64 points and each leaf becomes 20 points
wide, at 0, 22 and 44. A minimum or maximum freezes a leaf when the net
adjustment points toward its bound. The next pass redistributes space across
the remaining leaves. Shrink weights include the original basis.

## Host interface

Join [layout](layout.kn) and [rules](rules.kn) before the task. Put
[storage](storage.kn) with its globals and [solve](solve.kn) with its
procedures. Fill the first n entries of line_items and call
`line_solve(n,width,gap)`. Read line_boxes in the same order. The standalone
[driver](main.kn) reads a stream of little-endian Line records, each followed
by count Child records. Each response has exactly count Box records.

| Record | Fields in order |
| --- | --- |
| Line | count (1 to 4096), inner main size, gap |
| Child | basis, minimum, maximum, grow, shrink, leading margin, trailing margin |
| Box | final main size, origin relative to the inner start |

Inputs are nonnegative signed 32-bit words. Lengths use 64 units per point,
factors use 1024 units per one. A minimum of -1 means zero for an empty
leaf, a maximum of -1 means unbounded. Supply resolved intrinsic minima for
measured content. Output fields are IEEE binary32 bits in points. The driver
accepts up to 65536 lines. Invalid or incomplete records exit 2 before the
bad line emits any boxes. Already completed lines stand.

The line runs forward with start alignment and fixed margins. It keeps
Taffy 0.15.0's second gap subtraction for factor sums below one. Parents
handle insets, automatic measurements, wrapping, cross-axis alignment,
reverse order and pixel snapping. Storage is linear. Each pass freezes at
least one child, with at most n passes.

## Replay

Run `PYTHONPATH=. python3 -B rune/line/test_line.py` from the repository root.
The [test](test_line.py) builds the pure decisions with [strict laws](rules.laws.kn)
for clamping, initial eligibility and freeze direction. Floating-point
arithmetic and the task loop are checked by replay on x86-64 and emulated
ARM64. The frozen SHA-256 covers both binary32 fields of all 13563 children
in [3000 rows](cases.py). Four extra rows include the capacity limit, and
14 malformed inputs check rejection.

To reproduce the digest, install [oracle.rs](oracle.rs) as the kern_line
example of rune-taffy in the [pinned workspace](../upstream.json).
Pipe the output of `python3 rune/line/cases.py` to
`cargo run --offline --locked -p rune-taffy --example kern_line` there
and hash stdout. The example mounts each row in Rune's LayoutStore with
zero intrinsic leaf size. No window or renderer is involved.

# Anchored overlays

These kernels place a popover, menu or tooltip beside the element it
belongs to, the way Rune's `anchored` and `anchored_fit` overlays do. The
host measures the target and the overlay, asks Metal Lang where the overlay goes,
and draws it there. When the overlay is too long for either side,
`anchor_fit` gives the length to bound it to.

A 200 by 120 point menu hangs below a button at (100, 40) to (180, 64) in a
400 by 300 point window, end-aligned, with a 4 point gap and an 8 point
margin.

```metallang
fn main(field) = anchor_place(1,2,256,512,1, 6400,2560,11520,4096, 12800,7680, 0,0,25600,19200, field)
```

End alignment would put its left edge at -20 points, past the margin,
while start alignment fits. Fields 0 to 3 give x 6400 and y 4352 (100 and
68 points), side 1 (still below) and alignment 0 (flipped to start). A
250 point list in the same place gets `anchor_fit` field 0 of 14272: 223
points, the room below less half a point, rounded down.

## Interface

Lengths are 1/64 point. Coordinates, sizes, the gap and the margin must lie
within 2^40 units, and sizes must not be negative. Invalid requests return
-2^62 (`-4611686018427387904`), which no placement reaches, because a placed
coordinate may be -1. Read every field of one call from the same arguments.

| Function | Arguments | Fields |
| --- | --- | --- |
| [`anchor_place`](anchor.kn) | side, alignment, gap, margin, round, target x0 y0 x1 y1, width, height, bounds x0 y0 x1 y1 | 0 x, 1 y, 2 resolved side, 3 resolved alignment |
| [`anchor_fit`](anchor.kn) | side, gap, margin, target x0 y0 x1 y1, length along the side's axis, length across it, bounds x0 y0 x1 y1 | 0 longest length along, 1 longest length across; -1 when it already fits |

Sides 0 to 3 are top, bottom, left and right. Alignments 0 to 2 are start,
center and end. Round 1 snaps x and y to whole points with halves going up,
as Rune's `round` does. A negative margin counts as 0. Along a top or bottom
side the length is the overlay's height and the cross length its width;
along a left or right side they swap.

Placement follows Rune's `anchor_position`:

1. Inset the bounds by the margin, at most half the bounds on each axis.
2. Put the overlay on its side, gap away from the target, and at its
   alignment along the target.
3. Flip to the opposite side when it overflows its own side and the other
   side fits (Floating UI's `flip`).
4. Flip end alignment to start, or start to end, when it overflows and the
   other end fits. Center never flips.
5. Clamp across the side into the inset bounds. Along the side only the
   start edge is kept inside, so a long list may run off the far end until
   the host bounds it with `anchor_fit`.

Coordinates that are multiples of 1/32 point (two units) give exactly
Rune's `f32` answers. Odd units halve toward negative infinity where Rune
would keep a half unit.

## Host

Call `anchor_place` four times per frame for a shown overlay, or once for
the field you need. For `anchored_fit`, call `anchor_fit` first. A field
that is not -1 is the overlay's maximum length on that axis. Lay the
overlay out at that length, then call `anchor_place` with the bounded
size. Rune's `backdrop` overlays skip placement and cover the bounds;
hosts handle them without these kernels.

## Checks

`make rune-test` runs [test_anchor.py](test_anchor.py). It builds
[anchor.kn](anchor.kn) with [main.kn](main.kn) for x86-64 and ARM64 with
the strict [laws](anchor.laws.kn): rejection, a resolved side and
alignment that stay the same or flip, inside the bounds across the side,
the start edge inside along it, exact placement below and flipped above,
rounding, and when each fit bound is -1. The test then replays
[reference.txt](reference.txt): 4,200 placements and fit bounds from
[replay.rs](replay.rs), which carries Rune's `anchor_position`,
`fit_bound` and `cross_fit_bound` verbatim from the pinned revision. The
last 1,200 put each flip, alignment and fit test exactly on its edge.
x86-64 checks every placement and ARM64 every eighth.

To rebuild the reference, compile replay.rs with `rustc --edition 2024 -O`
and run it. The three functions are the same at Rune 30b9bd6 and 6310d14.

## Limits

- Hosts measure text and the target. These kernels see rectangles only.
- Rune's default margin is 8 points (512 units); pass it explicitly.
- For `anchored_in`, pass the boundary element's rectangle intersected
  with the window as the bounds.
- For an overlay drawn at its anchor's zoom, pass the drawn size and the
  zoomed gap, as Rune does. The kernels do not scale.

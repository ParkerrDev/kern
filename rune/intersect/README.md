# Intersection reports

Rune's `El::on_intersection` reports how much of an element shows, as a web
page's `IntersectionObserver` does: against the window (or a named ancestor)
grown or shrunk by a root margin, within the clipping ancestors, with a
report each time the element crosses one of its ratio thresholds. These
kernels port Rune's
[`compute_intersection` and `threshold_bucket`](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/visible.rs).

A 200 by 100 point element at (100, 250) in a 400 by 300 point window:

```metal
fn main(field) = isect(6400, 16000, 12800, 6400, 0, 0, 25600, 19200, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, field)
```

It hits (field 0 is 1). The visible part is (100, 250, 200, 50) and the
ratio is 40,960,000 over 81,920,000, one half: it meets the thresholds 0,
0.25 and 0.5 but not 0.75, so its bucket is 3.

## Interface

Lengths are 1/64 point. Invalid arguments return -2^62.

`isect(tx, ty, tw, th, vx, vy, vw, vh, mt, mr, mb, ml, clipped, cx0, cy0, cx1, cy1, opaque, field)`
measures the target (tx, ty, tw, th) against the root (vx, vy, vw, vh), grown
by the margins top, right, bottom and left (negative shrinks it). When
clipped is 1, the clip (cx0, cy0, cx1, cy1) bounds it too. opaque is 0 for an
element whose effective opacity is 0, which never hits. Points, sizes,
margins and the clip lie within 2^30.

| Field | Result |
| ---: | --- |
| 0 | 1 when the target hits |
| 1 to 4 | The visible part (x, y, w, h), or 0 |
| 5, 6 | The ratio as numerator and denominator: 1 over 1 for a whole or zero-area target, 0 over 1 for a miss |
| 7 to 10 | The root rect after the margins (x, y, w, h), or 0 when there is no root or the margins close it |

A zero-width or zero-height target hits when its line or point lies within
the root, edges included, and then reports a ratio of 1.

`isect_meets(hit, num, den, t)` is 1 when a report meets threshold t, in
units of 2^-16: any hit meets a threshold of 0 or less, and others need
num/den of at least t/65536. A report's bucket is how many of its sorted
thresholds it meets before the first it misses; Rune reports when the bucket
changes and starts every element in bucket 0.

## Host

Pass the window (or the named ancestor's drawn rect) as the root, and the
clip of the clipping ancestors between it and the element. Each frame,
compute each observing element's bucket, and call its handler with the
fields when the bucket changed.

## Checks

`make rune-test` runs [test_intersect.py](test_intersect.py). It builds
[intersect.kn](intersect.kn) with [main.kn](main.kn) for x86-64 and ARM64
with the strict [laws](intersect.laws.kn): rejection, the ratio and hit
ranges, transparent and rootless targets, a target inside the root showing
whole, one left of it missing, and the threshold rules at 0, at a full
ratio and at one half.

The test then replays [reference.txt](reference.txt), which
[replay.rs](replay.rs) prints by running Rune's own runtime as an example of
the `rune` crate at the pinned revision. 500 scenes pin two to six elements
of random sizes, zero widths and heights among them, across and beyond the
edges of a 400 by 300 point window, with random root margins and thresholds
0, 0.25, 0.5, 0.75 and 1, and in 228 of them inside a 280 by 200 point
clipping box. Elements move at once each step, and some scenes make one
transparent. Metal reports exactly when Rune does, all 3,387 reports with
the same rects and a ratio that rounds to Rune's f32 (1,821 of them
partial), over 17,344 element steps. ARM64 replays every eighth scene.

Letting a zero-width target need positive width, adding the left margin
instead of subtracting it, ignoring the clip's left edge or the opacity,
calling a target whole when it fits on one axis or making the thresholds
strict fails the replay. Rounding the threshold boundary down fails the law
at one half.

## Limits

- Rune compares an f32 ratio, rounded from an f64 quotient, with f32
  thresholds; Metal compares the exact ratio with thresholds in units of
  2^-16. They differ only for a ratio within half an f32 step of a
  threshold, which the replay's quarter-point sizes can't produce.
- Rune's arithmetic is f32. Inputs whose sums need more than 24 bits round
  there and not here.
- Which clip applies is the host's: Rune takes it from the parent's drawn
  clip, as the clipping box shows. Custom roots (`IntersectionSpec::root`)
  are not replayed; the host passes the ancestor's rect as the root.

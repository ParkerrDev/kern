# Scroll damage

Rune moves a rectangle between two frames and copies up to four stationary
strips around its destination. [blit.kn](blit.kn) ports the
[validation and strip geometry](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-render/src/damaged/scroll_blit.rs#L65-L166)
and [copy omission rule](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-render/src/damaged/scroll_blit.rs#L391-L426).
The host still chooses which shifts are safe, allocates the textures, issues
copies and repaints dirty pixels.

```metallang
fn main(field) = scroll_strip(64, 48, 0, 8, 0, 0, 64, 40, 0, field)
```

This moves the bottom 40 rows up by eight pixels. The sole stationary strip
is `(0, 40, 64, 8)`. If the host will repaint that entire strip, it can skip
the stationary copy.

* `scroll_strip(w, h, sx, sy, x, y, width, height, slot, field)` moves from
  `(sx, sy)` to `(x, y)` within a `w` by `h` viewport. Both rectangles must fit,
  be nonempty and differ in origin. Slots 0 through 3 hold nonempty strips
  in top, bottom, left, right order, followed by zeros. Fields 0 through 3
  give x, y, width and height. Field 4 gives the active strip count.
* `strip_covered(sx, sy, sw, sh, dx, dy, dw, dh)` takes a nonempty strip and
  one dirty rectangle. Skip a copy only if at least one dirty rectangle
  returns 1. Partial coverage returns 0, even if several rectangles together
  cover the strip. Dirty rectangles can extend beyond the texture.

Use unsigned 32-bit device pixels with exclusive right and bottom edges.
Invalid input returns `-1`. For invalid shifts this replaces Rune's
zero-strip result so callers can tell they need a fallback.

Run `python3 -B rune/damage/test_damage.py` with `metallang-cross`, Z3 and
`qemu-aarch64-static`. The [strip laws](blit.laws.kn) require that exactly
one region owns each pixel before any copy is skipped. The
[coverage law](covered.laws.kn) checks containment using the strip's first
and last pixel. Tests compare both targets with pixel sets and include
[Rune's fixtures](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-render/src/damaged/scroll_blit_tests.rs#L39-L93)
and coordinates near the unsigned limit.

# Reveal a measured row

[scroll.kn](scroll.kn) returns the next vertical scroll offset for one row.
A 600-point viewport with a keyboard covering its bottom half can show 300
points. To reveal a row spanning 400 to 440, scroll by 140 points. Centering
it instead takes 270 points.

```metallang
fn main(mode, offset) =
  scroll_reveal(mode, offset, 400, 40, 1200, 600, 0, 0, 300, 0)
```

| Mode | With offset 0 | With offset 140 |
| --- | ---: | ---: |
| 0, reveal | 140 | 140 |
| 1, center | 270 | 270 |
| 2, center unless already visible | 270 | 140 |

## Coordinates

Use whole view points after scaling. Measure the row in content coordinates
before subtracting the scroll offset. Supply the following arguments in order.

| Arguments | Meaning |
| --- | --- |
| `mode` | A code from the table above |
| `offset` | Current offset from 0 through `max(0, content - viewport)` |
| `top, height` | Nonnegative row start and positive height, wholly within the content |
| `content, viewport` | Positive content height and full layout height, each at most 2,147,483,647 |
| `margin` | Desired clearance on both edges, from 0 through 2,147,483,647 |
| `visible_top, visible_end` | Signed 64-bit bounds of the unobstructed band relative to the viewport. Use `0, viewport` for the full height. |
| `cover` | Height covered by a sticky header at the top, from 0 through `viewport` |

Invalid requests return `-1`. The band is intersected with the viewport. An
empty intersection falls back to its full height. A sticky header only takes
up the portion below the visible top. The scroll limit uses the full layout
height, so a keyboard can still obscure a row at the end of the content.

Reveal keeps the requested margin when possible and splits any smaller
amount of spare room evenly. A row too tall to fit stays put if it already
covers the band. Otherwise Rune reveals its end when scrolling down and its
start when scrolling up. Centering a tall row aligns its start. Mode 2
preserves the offset when a clamped reveal would move at most half a point.
The calculation retains half points until it rounds the final offset down.

## Scope and checks

The reference is Rune's [edge placement and tests](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/scroll/edge.rs),
[viewport clipping and centering](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/scroll/reveal.rs#L140-L195)
and [initial mounted placement](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/scroll/reveal.rs#L566-L632).
This port assumes measured geometry and ordinary vertical overflow. The host
resolves keys, measures sticky cover, converts the keyboard or visual
viewport to local coordinates and applies the result. Virtual estimates,
snapping, bottom pinning, animation and horizontal scrolling are outside
this calculation.

Run `python3 -B rune/scroll/test_scroll.py` from the repository root with
`metallang-cross`, Z3 and `qemu-aarch64-static` available. The test joins the
library with [main.kn](main.kn) and checks [strict laws](scroll.laws.kn)
on each target. Those laws specify motion in terms of the gaps above and
below the row. They also specify rejected inputs and the overflow limits.

The test runs 33 fixed requests twice, feeding back the first result,
compares 192 placements to a floating-point reference, and checks 32 invalid
requests on each of x86-64 and emulated AArch64. The fixed cases include
Rune's [keyboard and sticky header fixtures](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/scroll/reveal_tests.rs#L631-L830).
No Rust checkout is needed.

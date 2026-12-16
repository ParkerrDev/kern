# Visual carets in bidirectional fields

A press can refer to two different bytes. In `aאב1` with each glyph ten
pixels wide, x = 11 is over the digit at byte 5. The primary caret lands
at byte 1, x = 10. Use the caret for insertion and the clicked cluster
for word selection. With the same layout, selecting bytes [0,3) paints
two intervals, [0,10) and [30,40).

[hit.kn](hit.kn) is an opt-in task over [bidi](../bidi). Supply the
original UTF-8, logical advances and measured line metrics. Metal Lang computes
the directions, visual order, primary stops, hits and selection fragments.
The caller does not supply visual edges or an answer table.

## Embed

Use the includes in [hit.kn](hit.kn) once. Keep the grapheme and bidi
buffers and procedures, add [storage.kn](storage.kn), [prepare.kn](prepare.kn),
[cursor.kn](cursor.kn) and [selection.kn](selection.kn). Omit the three
stream layouts, the request, query and reply buffers, and the driver
procedures. Record fields marked u32 in [layout.kn](layout.kn) are
binary32 pixel **bits**, including signed origins and coordinates.
The arguments typed f32 take pixel values directly.

1. Copy the current text to `gb_text`. Fill `bh_atoms` in logical order
   with one exclusive byte `stop` and measured `width` per grapheme.
   Use each grapheme's share of a ligature. Give a hard break zero width.
2. Fill `bh_lines` in row order. The exclusive `stop` includes trailing
   whitespace and any hard break. `origin` is the visual left edge in
   layout coordinates, `advance` the full width. Use the block band
   [top,bottom) for presses. Use the enclosing [y0,y1] for painting,
   including content outside that band. Set `newline` to
   `(ascent+descent)/4` from the newline font on explicit breaks, zero
   elsewhere. A terminal hard break needs another empty row. Empty
   text has one empty row.
3. Call `bh_prepare(size,mode,version,atoms,lines)` after measurement.
   Modes 0, 1 and 2 mean auto, LTR and RTL. Versions 17 and 18 select
   the matching grapheme and bracket data. Like Rune's plain layout,
   shape a tab as one space. Preparation substitutes it for analysis
   only and restores the original bytes. Rebuild after changing text,
   shaping, direction, wraps or shared layout buffers.
4. Use these procedures on the prepared layout.

| Call | Result |
| --- | --- |
| `bh_caret(at,side,stroke)` | Place the primary caret at a logical grapheme boundary. Side 0 is downstream, 1 upstream. |
| `bh_hit(x,y,stroke)` | Press in layout pixels. Read `at`, `side` and `before` from `bh_result[0]`. |
| `bh_select(anchor,focus)` | Return the number of `bh_boxes` rectangles for either selection direction. A collapsed selection returns zero. |

Both caret calls set `bh_result[0]` with a zero-based row and rectangle
(x0, y0, x1, y1). `prev,pside` and `next,nside` are same-row visual
neighbors to the left and right. Both fields are -1 at a missing neighbor.
For a mixed row, `before` is the physical cluster's start under the press.
Otherwise an upstream hit can supply the preceding non-break cluster.
It is -1 when absent and for direct caret placement. A selection box has
a row and rectangle. Consume the returned count only. For example, a
drag can keep its original anchor and update the focus as follows.

```metallang
  bh_hit(x,y,f32(1));
  let focus = bh_result[0].at;
  let count = bh_select(anchor,focus);
```

## Geometry and limits

At an opposite-direction boundary the enclosing run determines the
primary x. Affinity selects a row at a soft wrap. It does not choose a
second caret at a bidi seam. Equal x sorts by byte ascending in an LTR
paragraph and descending in RTL. A mixed-row midpoint chooses the left
stop. Single-direction rows use cluster halves. Stops are merge-sorted
once per layout and queried by binary search. Highlights merge intervals
within half a pixel and clip vertical overlap at the next block start.

Use one plain paragraph layout, at most 65536 bytes and 65537 rows,
with the [bidi limits](../bidi/README.md). Independent paragraph bases
require separate calls. CR, LF, CRLF, U+2028 and U+2029 must end rows.
Press bands must have positive height and cannot overlap. Coordinates
must be finite with absolute value at most 2^24 pixels. Widths and stroke
must be nonnegative. The sum of advances must reach the measured right
edge within half a pixel. Cluster ends must match the analysis exactly.
An incompatible shaping split is refused, even when a Rust hit would
expose a byte inside an extended grapheme.

This path assumes contiguous advances, one horizontal origin per row,
no inline objects, no justification or per-run offsets. It does not
shape Arabic, mirror glyphs, choose fonts or synthesize IME positions.
The host owns clipping, scrolling, cross-row keyboard policy, word
motion and selection state. The [LTR editor](../visual) is unchanged.

## Stream driver

All fields occupy four little-endian bytes. Send up to 4096 layouts.
Each header contains size, mode, version, atom count, line count and
query count (1 through 65536). Follow it with the UTF-8 bytes, HitLine
records, HitAtom records and queries. Each query has four fields.

| Operation | First argument | Second argument | Last argument | Reply |
| --- | --- | --- | --- | --- |
| 0 | byte | side | stroke bits | HitCaret |
| 1 | x bits | y bits | stroke bits | HitCaret |
| 2 | anchor | focus | zero | count then HitBox records |

Use [layout.kn](layout.kn) for field order. An invalid request exits 2
before writing its answer. Replies to earlier queries remain available.

## Verification

Run `PYTHONPATH=. python3 -B rune/bidi_hit/test_hit.py` from the root
with kern-cross, its strict solver and qemu-aarch64-static. Build
[oracle.rs](oracle.rs) in a disposable Rune export as
`crates/rune-text/examples/kern_bidi_hit.rs` with the same pins as
[bidi](../bidi/README.md).

```sh
cargo build --locked --offline -p rune-text --no-default-features \
  --features embedded-fonts --example kern_bidi_hit
```

Give the test either or both probe paths via `--rust17` and `--rust18`.
The probe's measurement pass freezes only [logical inputs](measured.kn).
The answer pass calls TextFlow::caret, visual_line, hit, visual_step
and range_boxes with embedded Inter at 16 px, scale one, pretty wrapping
and system fonts off. Compare rectangle coordinates rounded to binary32
and all indices and affinities exactly. The two pinned builds agreed on
134 layouts, 213 rows, 2624 caret placements, 24707 presses and 15456
directed selections per CPU and profile.

Add `--stress` with fresh probes for 400 seeded layouts per profile.
398 compare exactly. Two deliberately refuse a shaping split between
a space and a trailing U+200C. The default suite also checks synthetic
ties, split highlights, row gaps, overlap, empty text and maximum size,
49 refusals and four E34 mutations per CPU. Nine strict laws cover the
primary edge, byte tie order, soft affinity and cluster half decisions.
The loops and floating-point geometry rely on replay.

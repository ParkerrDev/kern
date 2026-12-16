# Visual line navigation

When a field wraps after byte 6, that byte can mean the end of row 0 or
the start of row 1. Affinity chooses the row. Up and Down also remember a
horizontal position so a short intermediate line need not lose the column.

[visual.kn](visual.kn) accepts measured clusters and line ends from the
caller. [native.kn](native.kn) measures a font and wraps the text with
[linebreak](../linebreak) first. Both drivers use the same navigation
procedures. No changes to [field](../field) or [grapheme](../grapheme)
are required.

## Embed in a field

Use the field and grapheme imports from [visual.kn](visual.kn), plus
[rules](rules.kn) and [layout](layout.kn). In the task declare `gb_text`,
`gb_stops` and the [visual buffers](storage.kn). Include the grapheme
scanner, [prepare](prepare.kn), [geometry](geometry.kn) and [move](move.kn)
in order. Include [strict](strict.kn) only for the optional neighbor
query. Omit the packet declarations and stream drivers.

1. Copy the current UTF-8 bytes to `gb_text`. Set each
   `vl_atoms[i].stop` to the exclusive byte end of a shaped cluster.
   Set `.advance` to the binary32 **bits** of its width in pixels.
   For [native fonts](../font) use `font_clusters[i].width`. The
   similarly named `.advance` in that structure is fixed point for
   the wrapping pass.
2. Give each `vl_lines[j]` the untrimmed exclusive byte `.stop` and
   binary32 bits of its horizontal `.origin` in the same coordinate
   space. Keep all trailing spaces and include a hard break in the
   line it terminates. After a final newline repeat the last byte
   end for the empty row. Empty text has one row ending at zero.
3. Call `vl_prepare(size,atoms,lines)` once per reflow. It validates
   the layout, computes the cluster positions and resets the caret.
   Restore with `vl_set(anchor,focus,side,goal)`. Positions are byte
   offsets at UTF-8 scalar boundaries. Side 0 means downstream and
   1 upstream. Goal -1 means free. Any other goal is the binary32
   encoding of the preferred x. Preserve all four values per field.
4. Call `vl_move(motion,extend,version)` with action 1's motion and
   extension bit from `field_key`. Read `vl_caret[0]` after the call.
   For example this extends the selection down one line.

```metallang
  vl_set(anchor,focus,side,goal);
  vl_move(11,1,17);
  let at = vl_caret[0].focus;
  let row = vl_row(at,vl_caret[0].side);
  let x = vl_x(at,vl_caret[0].side);
```

Use the returned zero-based row and actual x bits for painting. Keep
`vl_caret[0].goal` for the next vertical key. Clear the goal on pointer
placement, text changes and other nonvertical input. Rebuild after
changes to text, font, scale, width or the shared scratch buffers.

| Motion | Result |
| --- | --- |
| 0, 1 | Left or Right by grapheme. A nonextended selection collapses toward the arrow. |
| 4, 5 | Arrow to line start or end, with the same collapse rule. |
| 6, 7 | Home or End on the visual line of the focus. End stops before a hard break. |
| 8, 9 | Document Home or End, including Linux Ctrl+Home and Ctrl+End. |
| 10, 11 | Up or Down at the retained x. The nearest edge wins, with midpoint ties at the leading edge. |
| 12, 13 | Up or Down to the document boundary. |

Motions 2 and 3 stay with [word editing](../word). Shift holds the anchor.
The editor resolves ordinary vertical moves from downstream geometry.
Up from the top goes to byte zero and keeps the column. Down past the
bottom goes to the end and releases the column. A vertical hit at the
unchanged focus moves to the corresponding document edge. Shift with a
vertical move preserves the old side. An unextended move resets it.

The version selects both the grapheme tables and the tested editor
behavior. Version 17 matches Rune 6310d142 with unicode-segmentation
1.13.3. A soft End keeps upstream affinity. Home from there returns to
the start of the same row. The second captured profile, version 18
with unicode-segmentation 1.14.0, computes line edges from downstream
geometry and resets affinity. These are editor policies, not Unicode rules.

For callers moving between text objects, `vl_strict(down)` leaves the
editor unchanged. Pass 0 for up or 1 for down. It uses the actual side,
including upstream at soft wraps. Read `vl_hit[0].at`, `.side`, `.goal`.
All three are -1 when the adjacent row is absent.

## Bounds

This covers plain single-caret Linux fields in a single left-to-right
flow with measured clusters in logical order. The host supplies truthful
shaping and vertical row order. The validator checks structure, byte
boundaries and metrics. It cannot certify the supplied font, direction
or wrap policy. Bidirectional runs, overlapping rows, columns, inline
objects, transformed text, IME and page navigation remain outside this
path. No pointer or scroll events are synthesized.

The stock buffers hold 65536 bytes, 65536 atoms and 65537 lines. Each
cluster ends after its predecessor. A CR, LF, CRLF, U+2028 or U+2029
must be a separate zero-advance cluster at line end. Line ends must
coincide with cluster ends. Origins, advances, total x and goals are
nonnegative finite binary32 values up to 16777216 px, excluding negative
zero. Call the prepared geometry helpers only on validated offsets.
The native font driver accepts up to 4096 bytes per request and inherits
the shaping limits from
[Unicode measurement](../font/unicode.md) and [paragraphs](../linebreak).

## Replay format

All fields are little-endian i32. The measured driver reads up to 4096
layouts. Each starts with size, atom count, line count, version and trace
count, then the text bytes, atom pairs (stop, advance) and line pairs
(stop, origin). The native driver instead starts with the font bank from
[linebreak/shape.kn](../linebreak/shape.kn). Each request has a FontRequest,
width in 1/16384 px, wrap-anywhere flag, version, trace count and the text.

Each layout has 1 to 65536 traces. Each trace starts with anchor, focus,
side and a count of 1 to 64 key and modifier pairs. It starts without a
retained x. Keys 0 through 5 are Left, Right, Up, Down, Home and End.
Raw modifier bits are Shift 1, cmd 2 and ctrl 8. Ctrl+Left and Ctrl+Right
use the word interface. For each key the reply gives anchor, focus, side,
goal, row, actual x, then strict Up and Down triples. A rejected trace
exits 2 without writing a partial trace. Earlier replies remain visible.

## Checks

Run `PYTHONPATH=. python3 -B rune/visual/test_visual.py` from the root
with kern-cross, its strict solver and qemu-aarch64-static available.
Set `RUNE_ROOT` to a local Rune source tree to exercise native Inter
measurement. The test includes both versions on both CPU targets.

Build [oracle.rs](oracle.rs) as a rune-edit example with the locked
dependencies and embedded fonts in a disposable Rune source export.
Use `cargo build --locked --offline -p rune-edit --example kern_visual`
after placing the probe in `crates/rune-edit/examples/kern_visual.rs`.
Pass the resulting executable as `--rust17` or the second profile's as
`--rust18`. The probe uses Inter at 16 px, scale one, Parley 0.12,
system fonts off and pretty wrapping off. It independently calls
`TextEdit::key_in_on`, `TextFlow::caret`, `visual_line` and
`move_line_strict`. The editor's preferred x is private. The probe
tracks it using `TextFlow::move_line` and compares subsequent real
editor movements. The two profiles have identical [measurements](reference.kn).
The test maps the empty layout's single placeholder byte to zero.

For each version and CPU, 26302 sequences cover 78012 transitions on
31 layouts. Each record checks the full selection, affinity, preferred
column, rendered row and x and both strict neighbors. The native driver
checks 62664 of those transitions on 23 layouts and rejects eight with
unsupported shaping. Coverage includes short lines between long lines,
hard and soft breaks, hanging spaces, reversed selections, combining
marks, emoji, flags and non-Latin text. Eleven strict laws check pure
decisions. Byte scanning, floating point, I/O and state transitions
are tested by replay. Eight additional controls cover
midpoint ties, line origins, simultaneous limits, wrap affinity and the
empty last row. Forty negative cases include truncated records, invalid
UTF-8, broken line and cluster ranges, invalid metrics, unsupported keys
and count limits. The suite changes four rules in disposable copies and
requires each proof to fail with E34.

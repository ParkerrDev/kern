# Field scrolling

Use [offset.kn](offset.kn) with a shaped caret. All inputs use 64 units per
device pixel, except the focus, direction and centering bits. Convert the
previous offset from logical points at the current scale. Invalid geometry
or flag values return the minimum signed 64-bit integer.

* `field_shift(focus,rtl,previous,full,cursor,visible,stroke,centered)`
  returns the signed horizontal shift in the same units. Subtract it from
  the text origin. Pass the downstream caret x from the left, even for RTL.
  Supply Rune's pixel-rounded stroke, with centered set for a nondefault
  custom caret width. Stroke must be even in these units. A blur returns
  zero and the host discards its saved shift.
* `field_reveal(at,extent,viewport,margin)` returns a signed delta in
  128ths of a pixel. Pass the caret's leading edge relative to the clipped
  viewport, on one axis. A tall caret already covering the viewport stays
  still. Hosts apply the flow direction, clamp to the scroll range and
  recompute geometry for each enclosing viewport.

Unsigned geometry fits 0 through 2147483647, with cursor at most full.
The relative leading edge permits either sign up to that magnitude.
Previous shifts permit either sign through 4294967296.

Run `PYTHONPATH=. python3 -B rune/field_scroll/test_offset.py`. The
[strict laws](offset.laws.kn) check invalid input, bounds, direction, focus
and how much the caret moves. Both targets replay the same 240 shifts,
120 reveal deltas and 11 invalid cases. To regenerate the [tables](reference.kn)
run `python3 rune/field_scroll/capture.py RUNE_ROOT` at the pinned revision.
The [probe](oracle.rs) supplies synthetic geometry at scale one to Rune's
actual single_line_scroll, single_line_offset, caret_center_offset_px and
scroll edge reveal. It exercises both flows, three caret styles, exact fits,
narrow fields, blur and refocus. Shaping, IME indices, pixel snapping,
animation and ownership of nested viewports stay with the host.

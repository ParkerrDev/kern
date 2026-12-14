# Variable-height list windows

Supply one nonnegative height per row, using the current estimate for
unmeasured rows. The prefix index keeps gaps between rows and omits the
last gap. After one linear pass, each window needs four binary searches.
A row ending at the viewport start is gone. A row beginning at the
viewport end has yet to enter. A viewport entirely inside a gap can
therefore produce an empty range.

## Host interface

Join [window.kn](window.kn) and [index.kn](index.kn) for a standalone
task. A host can retain the rows and starts arrays, call
`index_rows(n,gap)` on a geometry change and reuse the index with
`select_window(n,leading,trailing,viewport,offset,pinned,extra)` on
each scroll. Keep n and the indexed rows unchanged between those calls.

All fields are signed little-endian 64-bit integers. Use one length unit
throughout, such as 1/64 point. The driver accepts up to 65536 requests.

| Record | Fields in order |
| --- | --- |
| ListView | row count, gap, leading padding, trailing padding, viewport length, requested offset, pin bit, overscan in quarter viewports per side |
| Row, repeated count times | height |
| Window, one per request | settled offset, visible start and exclusive end, overscan start and exclusive end, space before and after the overscan rows, total row extent |

The pin bit selects the maximum offset. Otherwise clamp the signed offset
to the padded extent less the viewport, with a floor of zero. Overscan is
0 to 32 quarters. Counts are 0 to 262144. Other dimensions are 0 to
2147483647 and the viewport must be positive. The spacer sizes and total
exclude outer padding. Each spacer includes the gap adjacent to the
mounted rows. For an empty window split the total at the insertion point.
Invalid dimensions or short records fail before that response.

## Replay and scope

Run `PYTHONPATH=. python3 -B rune/virtual/test_virtual.py`. Both CPU
targets check the [strict laws](window.laws.kn) for clamping and partition
comparisons, then replay 240 [windows](reference.kn), four extra boundary
cases and 14 rejections. The largest case uses every slot with maximum
heights, gaps and padding. Task storage, iteration and search are tested
by replay.

Run `python3 rune/virtual/capture.py RUNE_ROOT` at the pinned revision
to regenerate the table. The [probe](oracle.rs) compiles Rune's extent
index, visible_range, overscan and max_offset functions. It uses flat
lists, measured and estimated heights, pinned and detached views, empty
and single-row lists, fractional overscan and offsets beyond binary32's
exact integer range. The result is the geometric window. Sticky headers,
grouped items, retained keys, deferred mounting budgets, animation and
incremental tree edits remain host work.

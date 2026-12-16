# Stick to bottom and scroll anchoring

These kernels settle a vertical scroll viewport after its content changes,
the way Rune's `ScrollSpec::stick_bottom` and `El::scroll_anchor` do. A
transcript that follows its end keeps following as rows arrive. A reader
scrolled up keeps the row at the top of the view where it is when rows
above it grow, shrink, arrive or go. The host owns the rows and the
offset. Metal Lang decides which row anchors the view, where the view settles
and whether it follows its end afterwards.

A reader stands 500 points down a transcript, not following its end, with
the anchor on. A message above the view grows by 40 points and the content
end moves to 703.125 points.

```metallang
fn main(field) = stick_settle(1,1,0, 32000,45000, 1,2560, field)
```

Fields 0 to 2 give 34560 (540 points: the anchor row stays put on screen),
0 (not following) and 0 (no spring decision). Had the reader been
following, `stick_settle(1,1,1, 44800,46720, 1,0, field)` gives 46720 and
1: the new end, still following.

## Interface

Lengths are 1/64 point within 2^40. Invalid requests return -1.

| Function | Arguments | Result |
| --- | --- | --- |
| [`stick_candidate`](stick.kn) | row top, row height, offset, viewport height | 1 when the row can anchor the view |
| [`stick_follows`](stick.kn) | stick, offset, max | 1 when a viewport at rest follows its end |
| [`stick_settle`](stick.kn) | stick, anchor, follows, offset, new max, found, shift | 0 offset, 1 follows afterwards, 2 spring decision |
| [`stick_far`](stick.kn) | offset, max, margin | 1 when the offset stands more than margin above the end |

Max is the content height less the viewport height, never below 0. Stick
and anchor are 1 for `stick_bottom` and `scroll_anchor`.

## Host

Keep a follow bit beside each viewport's offset. Rune's "let down" rule
means a viewport can sit exactly at its end without following it, so the
bit is state, not something to recompute from the offset.

1. On mount, a `stick_bottom` viewport opens at its end and follows it.
2. After the reader or the app scrolls a viewport, set the bit from
   `stick_follows`. Within half a point of the end it follows.
3. Before a commit, scan the rows in order and ask `stick_candidate` with
   the old offset. Rows wholly above the view can be skipped. Keep up to
   eight candidates. The anchor is the first candidate that survives the
   commit; its shift is its new top less its old top. Pass found 0 and
   shift 0 when none survives.
4. After the commit, call `stick_settle` with the old offset, the new max
   and the follow bit, and store fields 0 and 1.
5. For `on_scroll_tail_gap` and `on_scroll_tail_gap_if`, call `stick_far`
   after every settle and report when it changes. Rune reports once after
   the first layout, then only on changes.

`stick_settle` follows Rune's settled answers:

- A following viewport goes to the new end and keeps following.
- Otherwise the anchor holds when the viewport is scrolled more than half
  a point off its top and a candidate survived. The offset moves by the
  shift and is clamped to the content.
- An anchored `stick_bottom` viewport that lands within half a point of
  the new end, without the content shrinking past it, snaps to the end and
  follows.
- When the content shrinks past the old offset, the offset clamps to the
  new end. A plain viewport stays detached there. An anchored one follows
  again when the shrink moved it more than half a point.
- When the content shrinks past the old offset and the anchor moved,
  Rune's layout springs decide frame by frame between the anchored offset
  (detached) and the new end (following). Field 2 is 1 and field 0 gives
  the anchored offset. In the replay, larger overshoots re-pin: a 50 point
  row removed above the anchor stays anchored up to 2.875 points of
  overshoot and re-pins at 3. Field 2 is also 1, without replay evidence,
  when the clamp lands at the end with a nonzero shift.

## Checks

`make rune-test` runs [test_stick.py](test_stick.py). It builds
[stick.kn](stick.kn) with [main.kn](main.kn) for x86-64 and ARM64 with the
strict [laws](stick.laws.kn): rejection, following, plain viewports, staying
inside the content, the let-down and re-pin rules, the half-point snap, the
anchor edges and the tail gap edge. The test then plays a host over
[reference.txt](reference.txt): 2,200 commits replayed through Rune's own
runtime by [replay.rs](replay.rs), run as an example of the `rune` crate at
the pinned revision. Each case is a column of rows in a 400 point
viewport, with or without each spec, scrolled to a target and changed once
(rows appended, prepended, grown, shrunk or removed), then settled frame by
frame until nothing animates. A second commit appends a 30 point row to
show whether the viewport follows. The last 800 cases sit on edges: a row
bottom exactly half a point below the view top, a row top at the view
bottom, the 56 point tail gap, and removals that leave the offset at, just
short of or just past the new end. x86-64 checks every kernel call the
host makes and ARM64 every eighth. [reference.py](reference.py) compacts
the replay's output.

Mutating each threshold in the host's mirror (the half-point anchor and
candidate edges, the view's bottom edge, the follow window, the re-pin
overshoot, the snap window, the tail gap comparison and the eight
candidates) fails the replay.

## Limits

- Settled positions only. Rune animates the offset with its layout
  springs and glides; hosts that animate should ease toward field 0.
- Flat rows. Rune also descends into a row that starts above the view and
  takes its first visible child, and skips sticky rows and rows marked
  `no_scroll_anchor`. Hosts do the same when they build their candidate
  scan.
- `Tx::keep_on_screen`, `Tx::scroll_to_bottom` glides, growth stack slack
  and virtual lists are not covered.

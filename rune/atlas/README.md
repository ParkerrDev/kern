# Rune texture atlas

[atlas.kn](atlas.kn) decides which image slots to keep and when to resize
a 1024-pixel-wide texture page. Both calls use flags 0 and 1 and return
`-1` for malformed inputs.

## Slot retention

`atlas_slot(event, web, page, age, live, touched, shown, busy)` returns 1
to keep a slot or 0 to evict it. Pass the zero-based page index and the
number of frames since the last touch, clamped to the nonnegative i64
range. A live slot still has an owner. A touched slot was drawn or held
this frame. A shown slot was touched last frame. A busy page was touched
this frame.

| Event | Keep when |
| --- | --- |
| 0, end frame | Touched, or live and younger than 600 frames. On overflow pages replace the age test with the busy flag. |
| 1, periodic trim | Shown or touched |
| 2, rest | Shown and live |

Overflow starts at page 10 on desktop and page 4 with `web=1`. These are
Rune's [per-slot decisions](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/atlas/lifecycle.rs)
before enforcing global limits.

## Shelf page

`atlas_page(event, rows, used, sparse, held, cpu, lost, patch, field)`
takes the current height (64, 128, 256, 512 or 1024 rows), occupied row
extent after placement or removal, and the previous sparse flag. Set
`held` for a deferred rectangle, `cpu` for a CPU copy, `lost` for a retained
slot without an owner and `patch` for a pending incremental update.

| Event | Action |
| --- | --- |
| 0, successful allocation | Grow to fit 1 to 1024 used rows. Clear sparse above half capacity. |
| 1, periodic trim | Defer if held. Keep a nonempty GPU page intact if its CPU copy is absent and a patch or lost owner prevents rebuilding. |
| 2, rest | Pass usage after deferred frees and compaction. Resize to fit immediately. |
| 3, reset shelves | Pass zero used rows. Clear sparse and keep the allocation. |

Read fields 0 (next height), 1 (next sparse flag) and 2 (rows dirtied by
resizing, starting at row zero) from the same snapshot. A zero height
releases the page. For example, trimming 100 occupied rows in a 256-row
page returns `(256, 1, 0)`. A second trim returns `(128, 0, 128)`.
A pending GPU patch between trims preserves the first result until the
patch drains. At four times the rounded target, a single trim suffices.

Run `PYTHONPATH=. python3 -B rune/atlas/test_atlas.py` after building
`metallang-cross`. The [slot](slot.laws.kn) and [page](page.laws.kn) laws check
retention, resize limits and state transitions. Tests replay decisions
from [Rune's trim fixtures](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/atlas/trim_tests.rs)
on x86-64 and emulated ARM64 and require five incorrect variants to fail.
The host still owns placement, byte and slot budgets, relocation, GPU
uploads and actual resource release.

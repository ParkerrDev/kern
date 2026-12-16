# Two-caret editing

Select the two occurrences of `foo` in `foo bar foo`, with the second
selection primary and reversed. Replacing both with `🙂` produces
`🙂 bar 🙂`. The primary caret lands at byte 13 and the secondary at 4.

```metallang
fn main(field) = edit_pair(11,11,8,0,3,4,field)
```

[`edit_pair(size,anchor,focus,other_anchor,other_focus,inserted,field)`](pair.kn)
plans a plain text replacement at both selections. Pass the original UTF-8
byte length and the byte length of one copy of the replacement. Use zero
for deletion. Read every field from the same input.

| Field | Result |
| --- | --- |
| 0 | Selection count after normalization |
| 1, 2 | Normalized primary anchor and focus, in that order |
| 3 | Document byte length after the edit |
| 4, 5 | Final primary and secondary byte positions, equal for a single caret |
| 6 | Final caret count |

Overlapping selections merge in the primary direction. A collapsed caret
at either edge joins the selection. Two nonempty selections sharing only
an edge stay distinct. Deleting both collapses them to one caret. An
offset past the end clamps to the end. Negative inputs, unknown fields
and resulting lengths above the signed 64-bit limit return `-1`.

For a single concealed or replaced span, combine [snap.kn](snap.kn) with
[display_offset](../text/offsets.kn). Call
`edit_snap(size,start,stop,anchor,focus)` and again with focus and anchor
exchanged before planning the edit. A selection expands around the
atomic span. A collapsed caret chooses the nearer model edge, with
ties going to the end. Reversed or out-of-bounds spans and negative inputs
return `-1`.

These functions compute byte positions. The caller supplies valid UTF-8
boundaries, applies changes in descending document order and owns the
text buffer and undo history. This slice covers two carets and identical
insertions. Per-caret paste, length budgets and rich text remain separate.

## Checks

Run `python3 -B rune/edit/test_edit.py` with `metallang-cross`, Z3 and
`qemu-aarch64-static`. The [edit laws](pair.laws.kn) compute removed
bytes by set union and check both primary orderings. The
[snapping laws](snap.laws.kn) include stability under repeated snapping.
The tests read expected byte positions from text marked with carets.

The reference is Rune's [overlap rule](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret.rs#L96-L106),
[normalization](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/normalize.rs),
[replacement](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L21-L128)
and [display snapping](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display_map/edit/nav.rs#L172-L192).

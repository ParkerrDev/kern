# Editing with multiple carets

## Plan a two-caret edit

Select the two occurrences of `foo` in `foo bar foo`, with the second
selection primary and reversed. Replacing both with `🙂` produces
`🙂 bar 🙂`. The primary caret lands at byte 13 and the secondary at 4.

```metal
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
text buffer and undo history. The clipboard operation below applies edits
to a text buffer.

## Copy, cut and paste at multiple selections

Select the three words `foo` in `foo bar foo baz foo`, with the middle
one primary. Paste `one\ntwo\nthree`. The result is `one bar two baz three`.
The carets are at bytes 3, 11 and 21, with byte 11 still primary.

[edit_clipboard](clipboard.kn) reads a UTF-8 snapshot.
Declare buffers in the task before including the procedures. For example,
these capacities allow 64 input selections.

```metal
task {
  buf edit_text[256];
  buf edit_clip[256];
  buf edit_clean[256];
  buf edit_result[512];
  words edit_ranges[128];
  words edit_work[192];
  words edit_stops[67];
  include "rune/edit/clipboard.kn"

  proc main() {
    let n=put(edit_text,0,"foo bar foo baz foo");
    let m=put(edit_clip,0,"one");
    edit_clip[m]=10;
    let next=put(edit_clip,m+1,"two");
    edit_clip[next]=10;
    let end=put(edit_clip,next+1,"three");
    edit_ranges[0]=11;
    edit_ranges[1]=8;
    edit_ranges[2]=0;
    edit_ranges[3]=3;
    edit_ranges[4]=16;
    edit_ranges[5]=19;
    let size=edit_clipboard(0,n,end,3,0,0,0);
    if size<0 { return 1; }
    if edit_stops[1]!=3 || edit_stops[3+edit_stops[2]]!=11 { return 2; }
    write(1,edit_result,0,size);
    return 0;
  }
}
```

Call `edit_clipboard(op,n,m,count,single,readonly,secure)`. Pass the document
length `n` in bytes, the clipboard length `m` in bytes for paste (ignored
otherwise), the number of anchor/focus pairs and three flags. Use 1 for
a single line, a read-only field or a secure field, respectively. A
read-only field allows only copy. This procedure rejects all three
commands on secure fields.

| Operation | Return on success | Buffers written |
| --- | --- | --- |
| 0 paste | New document length | `edit_result`, `edit_stops` |
| 1 copy | New clipboard length | `edit_clip` |
| 2 cut | New clipboard length | `edit_clip`, `edit_result`, `edit_stops` |

Supply the primary pair first. Endpoints past the document clamp to its
end. Endpoints inside a UTF-8 scalar move back to its start. The procedure
sorts and merges the ranges before distributing lines. It follows the
[clipboard rules](../clipboard) for ordinary fields. A trailing LF counts
as an empty line. If the number of lines differs from the normalized
range count, each range receives the entire cleaned clipboard.

Copy and cut join nonempty selections in document order with one LF
between them. After a successful cut or paste, read the new document
from `edit_result` and these words from `edit_stops`.

| Index | Meaning |
| --- | --- |
| 0 | New document length in bytes |
| 1 | Count of distinct final carets |
| 2 | Zero-based index of the primary caret in document order |
| 3 onward | Ascending byte offsets, one per distinct caret |

The primary byte position is `edit_stops[3+edit_stops[2]]`. Multiple
deletions can collapse to the same position. The source document and
input ranges stay unchanged. Provide `m` bytes of paste scratch in
`edit_clean`, three words per input pair in `edit_work` and three header
words plus one word per merged range in `edit_stops`. A return value of
`-1` leaves all outputs unchanged. This covers denied permissions, invalid
UTF-8, negative offsets, invalid flags, missing selections and insufficient
capacity. Scratch may change. Sorting is quadratic for reversed input and
linear for ordered ranges.

This implements [copy and cut](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/input.rs#L240-L244)
and [plain paste](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L126-L145)
for ordinary text. The host controls permissions, clipboard access and
undo. Rich marks, pills, display transforms and Rune's optional length
budgets remain open.

## Checks

Run `python3 -B -m rune.edit.test_multi --wasm` to compare the native
builds with and without optimization on Linux x86-64 and emulated Arm64
and the Wasm stream in Node. The [test](test_multi.py) checks 7,887
transactions per build against descending string edits, including
[upstream examples](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret_tests.rs#L98-L120),
the strict scalar clipboard rules and rejected writes.

Run `lean -j1 -DwarningAsError=true proofs/MultiEdit.lean` to check the
[output model](../../proofs/MultiEdit.lean). Given ordered, disjoint
ranges and routed insertions, it proves the document and clipboard
lengths, signed size bound, limits on caret positions and the condition
for consecutive positions to coincide.
Normalization, UTF-8 validation and generated code are tested separately.

Run `python3 -B rune/edit/test_edit.py` with `metallang-cross`, Z3 and
`qemu-aarch64-static`. The [edit laws](pair.laws.kn) compute removed
bytes by set union and check both primary orderings. The
[snapping laws](snap.laws.kn) include stability under repeated snapping.
The tests read expected byte positions from text marked with carets.

The reference is Rune's [overlap rule](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret.rs#L96-L106),
[normalization](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/normalize.rs),
[replacement](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L21-L128)
and [display snapping](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display_map/edit/nav.rs#L172-L192).

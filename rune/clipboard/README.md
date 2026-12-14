# Plain text clipboard

Rune copies three selected occurrences of `foo` as `foo\nfoo\nfoo`. Paste
`one\ntwo\nthree` back into those selections and each gets one word.
Paste `!` and all three get `!`.

## Copy and cut

Pass each normalized selection in document order to
[`clip_copy(cut,readonly,secure,written,anchor,focus,field)`](copy.kn).
The first three arguments are flags. Start `written` at zero. Supply
anchor and focus as UTF-8 byte offsets. Read all fields for a selection
with the same inputs.

| Field | Meaning |
| --- | --- |
| 0 | Next value of `written` |
| 1 | Destination byte offset for this selection |
| 2 | Source bytes to delete on cut, zero for copy |

Write an LF if field 1 exceeds `written`, then append the selected bytes.
Empty selections contribute nothing. A result of `-1` blocks the command
for a secure field or a read-only cut. A result of `-2` rejects malformed
inputs or overflow. Check the whole plan before writing the clipboard
and apply deletions in descending document order.

## Paste

1. Run [`clip_clean(single,secure,ch,following)`](paste.kn) on each
   Unicode scalar. Pass `-1` for absent lookahead. Discard results of
   `-1`. Count LF in the remaining text. Single-line fields drop CR, LF,
   U+2028 and U+2029. Multi-line fields normalize CRLF to LF. A lone CR
   becomes LF in a secure multi-line field.
2. Start one empty replacement per caret, ordered by document position.
   Run [`clip_route(ch,breaks,line,carets,secure)`](paste.kn) for each
   remaining scalar. `breaks` is the total LF count. `line` counts only
   LF before this scalar. Append to the returned zero-based caret,
   append to all for `-1`, or skip the separator for `-3`. A final LF
   counts even when the last replacement stays empty.

Both functions return `-2` for invalid input. Secure fields require one
caret. The caller checks edit permissions, supplies valid text and
normalized boundaries, owns buffers and their erasure, and performs OS
clipboard operations. This library covers plain text. Rich paste, length
budgets, undo and platform clipboard adapters remain separate.

## Checks

Run `python3 -B rune/clipboard/test_clipboard.py` from the repository root.
The harness checks [copy](copy.laws.kn), [sanitization](clean.laws.kn)
and [routing](route.laws.kn) laws with strict builds for x86-64 and ARM64.
The tests reconstruct clipboard contents, cut documents and per-caret
replacements from those results.

Reference behavior comes from Rune's [copy and cut commands](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/input.rs#L240-L244),
[selection joining](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret.rs#L164-L197),
[plain paste](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/input/paste.rs#L6-L15),
[sanitization](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/replace.rs#L128-L151)
and [multi-caret distribution](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L126-L145).

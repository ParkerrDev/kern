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
undo unless it uses the history library below. See [input length limits](#input-length-limits)
for bounded edits. Rich marks, pills and display transforms remain open.

## Undo and redo

Type `X` and `Y` at two carets. One undo restores both original positions
and the text. Redo reinstates both insertions. This example prints
`aXY|bXY`. The first pair in `edit_ranges` is primary, even when it is
last in the document.

```metal
task {
  buf edit_text[64];
  buf edit_clip[64];
  buf edit_clean[64];
  buf edit_result[64];
  words edit_ranges[4];
  words edit_work[6];
  words edit_stops[5];
  buf history_shadow[64];
  buf history_data[1024];
  include "rune/edit/history.kn"

  proc main() {
    edit_text[0]=97;
    edit_text[1]=124;
    edit_text[2]=98;
    let n=3;
    edit_ranges[0]=3;
    edit_ranges[1]=3;
    edit_ranges[2]=1;
    edit_ranges[3]=1;
    if history_open(n,2,0)<0 { return 1; }
    edit_clip[0]=88;
    if history_edit(3,n,1,2,0,0,0)!=5 { return 2; }
    edit_clip[0]=89;
    if history_edit(3,5,1,2,0,0,0)!=7 { return 3; }
    if history_move(0,7,0,0)!=n { return 4; }
    if edit_ranges[0]!=3 || edit_ranges[2]!=1 { return 5; }
    if history_move(1,n,0,0)!=7 { return 6; }
    write(1,edit_text,0,history_size);
    return 0;
  }
}
```

[The history library](history.kn) includes the clipboard helpers. Supply a
valid UTF-8 document and at least one anchor/focus pair at scalar boundaries.
The editor preserves the direction of selections. Undo restores the original
pairs, including any that collapsed together after cutting adjacent spans.

- `history_open(n,count,secure)` starts a new document and returns its byte
  length. Keep `history_shadow` at least as large as `edit_text`.
- `history_edit(op,n,m,count,single,readonly,secure)` uses the same arguments
  and returns as the clipboard operation. Pass 3 for typing. A typed LF goes
  to every caret. Paste alone distributes lines. Copy leaves history alone.
  Cut returns the clipboard size. Paste and typing return the new text size.
- After a successful text operation, read `history_size` bytes from
  `edit_text` and `history_count` pairs from `edit_ranges`. For a selection
  change, supply new pairs and their count on the next edit. Call
  `history_break()` on focus changes and pointer selection to end a typing
  run. Consecutive typing joins only when all prior positions match.
- `history_move(redo,n,readonly,secure)` uses 0 for undo or 1 for redo
  and returns the restored size. The counts available in each direction
  are `history_cursor` and `history_depth - history_cursor`. A change to
  text after undo discards redo. A selection change alone preserves it.
- `history_clear()` zeros the log and shadow and closes the document.
  The caller retains the live text, clipboard and scratch. Clear history
  before switching to a secure field. This library rejects secure fields
  and permits only copy on a read-only field.

Failure returns `-1`. This includes an empty stack, invalid boundaries or
a step too large for the supplied buffers. No failed edit publishes text,
selections or clipboard bytes. The work buffers, including `edit_result`
and `edit_stops`, are scratch. If the live document length or bytes no
longer match the shadow, the editor drops stale history and requires
another `history_open`. Only the library writes the log, offsets and shadow.

Each step stores 20 header bytes, eight bytes per original pair, the
final positions and both changed byte spans. Collapsed carets take four
bytes each. If any selection remains open, bit 30 of the final count
marks eight bytes per final pair instead. The spans exclude a common
prefix and suffix cut at scalar boundaries. A change far apart at two
carets can therefore store unchanged bytes between them. Reserve space
for the largest step in `history_data`. The editor trims oldest steps to
128 entries and 1 MiB, keeping a larger newest step if it fits the buffer.
A smaller buffer lowers the byte limit. Compaction moves the retained
records. Checking the shadow and finding the changed span take linear time
in the document length.

The upstream references cover [plain-text history](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/history.rs#L312-L353),
[restoration](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/history/edit.rs#L278-L303)
and [multi-caret examples](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret_tests.rs#L37-L131).
The packed byte budget differs from Rune's allocation accounting. Rich
attributes, visual line deletion, explicit groups,
display transforms and persistent history remain open.

## Input length limits

Select `a` and `c` in `abcde`. Paste two lines, `x` and a crab emoji, with
a limit of five UTF-16 units. The first line takes one unit. The crab
needs two and only one remains, so `c` stays selected. This example
prints `xbcde` after undo and redo.

```metal
include "rune/grapheme/properties.kn"
task {
  buf edit_text[64];
  buf edit_result[64];
  buf edit_clip[64];
  buf edit_clean[64];
  words edit_ranges[4];
  words edit_work[6];
  words edit_stops[7];
  buf history_shadow[64];
  buf history_data[1024];
  buf gb_text[64];
  include "rune/edit/history.kn"
  include "rune/grapheme/boundary.kn"
  include "rune/edit/budget.kn"
  proc main() {
    let n=5;
    var i=0;
    while i<n { edit_text[i]=97+i; i+=1; }
    edit_clip[0]=120;
    edit_clip[1]=10;
    # U+1F980 in UTF-8
    edit_clip[2]=240;
    edit_clip[3]=159;
    edit_clip[4]=166;
    edit_clip[5]=128;
    let m=6;
    edit_ranges[1]=1;
    edit_ranges[2]=2;
    edit_ranges[3]=3;
    if history_open(n,2,0)!=n { return 1; }
    if history_budget(0,n,m,2,0,0,0,5,1,1,17)!=5 { return 2; }
    if history_move(0,5,0,0)!=5 || history_move(1,5,0,0)!=5 { return 3; }
    if edit_ranges[2]!=2 || edit_ranges[3]!=3 { return 4; }
    write(1,edit_text,0,history_size);
    return 0;
  }
}
```

Use [budget.kn](budget.kn) after history and the grapheme scanner.
If the task also calls Backspace or Delete, include
[task.kn](../grapheme/task.kn) in place of [boundary.kn](../grapheme/boundary.kn).
Allow two words per merged range after the three header words in
`edit_stops`. Size `gb_text` for the complete input after cleaning, even
when only a prefix will fit. The other buffers follow the history rules.

Call `history_budget(op,n,m,count,single,readonly,secure,limit,unit,user_only,version)`.
The first seven arguments and return values follow `history_edit`.
Use a nonnegative limit, unit 0 for Unicode scalar values or 1 for
UTF-16 code units, and version 17 for the pinned Rune tables or 18
for the newer tables. Use `history_edit` for unlimited editing.

- Paste (0) cleans line breaks and routes one line per range when
  the counts match. Typing (3) cleans the same way and can join a run.
  Copy (1) and cut (2) use the existing clipboard rules.
- Programmatic insertion (4) and host user input (5) use the supplied
  UTF-8 verbatim, including line endings, at every range. Each starts
  a separate step. With `user_only=1`, only programmatic insertion
  bypasses the limit. Use 0 to limit both.
- An insertion returns the resulting byte length. When no grapheme fits
  and there is no intentional deletion, it returns the original length
  and preserves the selection directions and both history stacks.
  Invalid settings and insufficient storage return `-1`.

The editor counts the text outside the merged selections first. In
document order each range takes the longest prefix of whole graphemes
that fits the remaining allowance. Each repeated input may need another
scan. A selection whose replacement was entirely rejected stays selected
if earlier allocations left enough room for it. When only deletions
succeed, all rejected selections survive. Existing overlong text is
never trimmed just to meet a limit. Undo and redo restore snapshots
without applying the current limit.

See Rune's [prefix and shared limit rules](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/budget.rs#L155-L312),
[multi-caret edits](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L61-L145)
and [selection examples](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/budget_tests.rs#L210-L305).
This operation covers plain replacements. For preedit and commit use
[input method composition](#input-method-composition). Rich attributes,
pill boundaries and secure input remain open.

## Input method composition

An input method can show several characters while the user is still
choosing a conversion. With `ab` in a three-scalar field, the full
preedit `かな` stays visible outside the document. Finishing inserts
only `か`. The example writes the preedit followed by the final document,
`かなabか`.

```metal
include "rune/grapheme/properties.kn"
task {
  buf edit_text[64];
  buf edit_result[64];
  buf edit_clip[64];
  buf edit_clean[64];
  words edit_ranges[2];
  words edit_work[3];
  words edit_stops[5];
  buf history_shadow[64];
  buf history_data[256];
  buf gb_text[64];
  buf ime_mark[64];
  var ime_size;
  var ime_start;
  var ime_end;
  var ime_effect;
  include "rune/edit/history.kn"
  include "rune/grapheme/boundary.kn"
  include "rune/edit/budget.kn"
  include "rune/edit/compose.kn"

  proc main() {
    edit_text[0]=97;
    edit_text[1]=98;
    edit_ranges[0]=2;
    edit_ranges[1]=2;
    if history_ime(9,2,0,1,-1,-1,0,0,0,3,0,17)!=2 { return 1; }
    # The input method marks two Japanese characters, U+304B and U+306A.
    edit_clip[0]=227;
    edit_clip[1]=129;
    edit_clip[2]=139;
    edit_clip[3]=227;
    edit_clip[4]=129;
    edit_clip[5]=170;
    if history_ime(0,2,6,1,5,1,0,0,0,3,0,17)!=2 { return 2; }
    if ime_size!=6 || ime_start!=0 || ime_end!=3 { return 3; }
    write(1,ime_mark,0,ime_size);
    if history_ime(5,2,0,1,-1,-1,0,0,0,3,0,17)!=5 { return 4; }
    if ime_size!=0 || ime_effect!=2 || history_depth!=1 { return 5; }
    write(1,edit_text,0,history_size);
    return 0;
  }
}
```

Use [compose.kn](compose.kn) after the bounded editor. Call
`history_ime(event,n,m,count,a,b,single,readonly,secure,limit,unit,version)`.
Supply the current document length `n` in bytes, the selection count,
and the same flags, units and Unicode version as for
[bounded typing](#input-length-limits). The limit always applies to
commits. For an effectively unlimited field, use the byte capacity of
`edit_text` as the limit. Every Unicode scalar and UTF-16 unit needs at
least one UTF-8 byte.

For events 0 and 1 put `m` incoming UTF-8 bytes in `edit_clip`.
For all other events pass `m=0`. Use `a,b` for byte offsets, or
`-1,-1` when unused. Success returns the new document length in bytes,
including when nothing fits. Read `history_count` before the next call.

| Event | Behavior |
| --- | --- |
| 9 | Open the document and reset the preedit and history. Call this first. |
| 0 | Replace the preedit. Empty input clears it. Floor both cursor offsets to scalar boundaries, clamp to the end and put them in ascending order. |
| 1 | Commit the incoming text in place of the preedit, even if the two differ. |
| 2 | When idle, select the document range from `a` to `b`, clamping each endpoint and dropping other carets. During composition, ignore this event. |
| 3, 4 | Enable or disable notifications leave the composition intact. |
| 5 | Commit the current preedit once. An idle finish does nothing. |
| 6 | Cancel without editing the document. |
| 7, 8 | Undo or redo. With an active preedit, only cancel it and close the typing run. Repeat the command to move the history stack. |
| 10 | Wipe the preedit, shadow and history. Close the document and return zero. |

The library owns `ime_mark`, `ime_size`, `ime_start`, `ime_end` and
`ime_effect`. Read all four status variables in the task. Metal rejects
unused bindings. Read the first `ime_size` bytes for display. A missing
cursor has both endpoints at `-1`. The [event effects](../ime/step.kn)
are 0 for none, 1 for incoming commit, 2 for finishing a preedit and
3 for selecting a range. These are notifications of work already handled.
An effect alone does not imply a text change.

Reserve space for the complete preedit in `ime_mark` and `edit_clip`.
Commit uses the same cleaning, grapheme limits and shared history as
typing. An empty cleaned commit preserves selections. Finishing borrows
`edit_clip` and restores it before returning. A rejected insertion ends
composition, while a storage failure returns `-1` with the marked input
available for retry. Invalid settings and malformed UTF-8 also return
`-1`. Read-only fields allow open, cancel and clear. Setting `secure=1`
clears history and preedit and returns `-1`. The host owns live text,
input and scratch. This library does not implement secure fields.

Use these events for open, clear, undo and redo when composing. Finish
or cancel before other document edits. A stale document detected by the
history shadow drops both history and preedit. See Rune's
[composition events](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/ime.rs#L213-L272),
[commit rules](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/input.rs#L467-L509)
and [undo behavior](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/history/edit.rs#L277-L302).
The host supplies platform events and clauses. Rich formatting,
automatic substitutions and native input methods remain open.

## Display pending input

If the user selects the middle letter of `axb` and starts composing
`日本`, the display reads `a日本b`. The document still reads `axb`.
A highlight over the whole document now covers display bytes 0 to 1
and 7 to 8. It leaves the pending characters for the input method
to underline. Cancelling restores the original view without an undo step.

Use the [composition example](#input-method-composition) with two additions
before the history include and one after the composition include.

```metal
  buf ime_view[128];
  include "rune/edit/view_storage.kn"
  include "rune/edit/history.kn"
  include "rune/grapheme/boundary.kn"
  include "rune/edit/budget.kn"
  include "rune/edit/compose.kn"
  include "rune/edit/display.kn"
```

Replace the example's main procedure with this one. It writes
`a日本b` followed by `axb`.

```metal
  proc main() {
    let n=3;
    edit_text[0]=97; edit_text[1]=120; edit_text[2]=98;
    edit_ranges[0]=2;
    edit_ranges[1]=1;
    if history_ime(9,n,0,1,-1,-1,0,0,0,3,0,17)!=3 { return 1; }
    let m=6;
    edit_clip[0]=230; edit_clip[1]=151; edit_clip[2]=165;
    edit_clip[3]=230; edit_clip[4]=156; edit_clip[5]=172;
    if history_ime(0,n,m,1,5,1,0,0,0,3,0,17)!=3 { return 2; }
    if ime_display(n,0)!=8 || ime_effect!=0 { return 3; }
    if view_cursor!=1 || view_focus!=4 { return 4; }
    if view_offset(4,4)!=2 || view_range(0,n)!=2 { return 5; }
    if view_pieces[1]!=1 || view_pieces[2]!=7 { return 6; }
    write(1,ime_view,0,view_size);
    if history_ime(6,n,0,1,-1,-1,0,0,0,3,0,17)!=3 { return 7; }
    if ime_display(n,0)!=3 || history_depth!=0 { return 8; }
    write(1,ime_view,0,view_size);
    return view_reset(0);
  }
```

Call [ime_display(n,secure)](display.kn) after an event or selection
change. Supply the current document size in bytes and zero for an
ordinary field. Only the primary selection is replaced, even when a
later commit may affect several carets. The result is the number of
UTF-8 bytes in `ime_view`, or `-1` on failure. Give this buffer room for
the document plus the longest preedit to accommodate every insertion.
A short buffer invalidates the view without changing the pending text,
document or history. A stale document drops history and preedit. A
secure request (`secure=1`) clears both and refuses to draw. For a separate masked
field, use [the secret model](#mask-a-secret-field).

The [snapshot](view_storage.kn) is independent of subsequent edits.
Rebuild before using it for another frame. `view_left` and `view_stop`
delimit the pending text, and `view_cursor` and `view_focus` delimit its
ordered cursor range in display bytes. Missing ranges use `-1` for both
endpoints. Refreshing clears the unused tail of the previous frame.
Call `view_reset(0)` to wipe the view on close or before changing fields.
Only the display writer uses a nonzero argument. The host remains
responsible for its other buffers and copies.

- `view_offset(position,mode)` clamps a byte position to the source
  length. Modes 0 and 1 map document to display, choosing the leading
  or trailing edge. Modes 2 and 3 map back with the same biases. Mode
  4 chooses the nearer document edge, breaking ties toward the end.
  Mode 5 steps backward. Byte mapping alone can land inside a scalar.
- `view_range(start,stop)` maps a half-open document decoration. It
  floors endpoints to scalar boundaries and returns zero, one or two
  display ranges in successive pairs of `view_pieces`. Empty or reversed
  input returns zero. Unused words are `-1`. Query errors, negative
  offsets and an absent snapshot return `-1`.

These rules cover [ordinary displayed text](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display.rs#L466-L484),
[span splitting](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display.rs#L34-L68)
and [byte offsets](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display_map/offsets.rs#L12-L99).
Other replacement spans, concealment, shaping and drawing are separate.

## Mask a secret field

For a single-line field containing `aé`, Rune draws two bullets. A click
at display byte 4 falls inside the second bullet and lands at model byte
1, the beginning of `é`. A hidden multiline field shows twelve bullets
for any nonempty value. The empty field shows none in either mode.

Use [secure.kn](secure.kn) in a separate task. The field has one selection
and no history, clipboard export, rich attributes or preedit. This
example draws `••` using synthetic data. The last operation closes the
field and clears its buffers.

```metal
task {
  buf secret_text[64];
  buf secret_input[64];
  buf screen[6];
  include "rune/edit/secure.kn"

  proc main() {
    secret_input[0]=97;
    secret_input[1]=195;
    secret_input[2]=169;
    if secret_step(0,3,1,0)!=6 { return 1; }
    if secret_offset(4,1)!=1 { return 2; }
    if secret_step(1,0,1,3)!=6 { return 3; }
    if secret_selection(0)!=3 || secret_selection(1)!=6 { return 4; }
    if secret_step(7,0,0,0)!=6 { return 5; }
    var i=0;
    while i<6 { screen[i]=secret_byte(i); i+=1; }
    write(1,screen,0,6);
    return secret_step(8,0,0,0);
  }
}
```

Call `secret_step(op,n,a,b)`. Supply input in the first `n` bytes of
`secret_input`. Use zero for unused arguments. Success returns the
number of UTF-8 bytes to draw. Read them with `secret_byte(i)` before
another operation. A negative result means no frame should be drawn.
The field clears the entire input buffer after every call, including
rejection. Use one field per storage instance.

| op | Action |
| ---: | --- |
| 0 | Open the supplied UTF-8 value, hidden, with the caret at the end. Set `a=1` for one line or `a=0` for multiline. Preserve existing line breaks. |
| 1 | Set anchor `a` and focus `b`. Clamp to the end and floor each byte position to a scalar boundary. |
| 2 | Set `a=1` to reveal the text or `a=0` to hide it. |
| 3, 4 | Paste or insert the supplied UTF-8 text at the selection. Both use the same byte capacity. |
| 5 | Change line mode using the same flag as open. Keep the current text and visibility. |
| 6 | Clear the text and hide the field. Keep the line mode. |
| 7 | Conceal for exit. Clear the model and retain the mask length. Only open and close may follow. |
| 8 | Close and clear all field storage. |
| 9 | Discard input method text. Leave the live field unchanged. |

On an edit, single-line mode removes CR, LF, U+2028 and U+2029.
Multiline mode folds CRLF and lone CR to LF. A hidden multiline field
replaces its initial nonempty value on the first edit. Subsequent edits
replace the entire value if anything is selected, otherwise they append.
Revealing restores ordinary directed selection behavior. An invalid edit
or insufficient space leaves the prior model and selection intact and
hides the field. Opening always discards the old model first, even if
the new input is invalid.

Call `secret_offset(p,0)` to map a model position to the display and
`secret_offset(p,1)` for a hit in the other direction. In single-line
hidden mode one bullet represents one scalar, including each combining
mark. In hidden multiline mode both maps return the respective end.
Revealed mode clamps the byte offset without snapping. Use
`secret_selection(0)` and `secret_selection(1)` for the displayed
anchor and focus. Hidden multiline selections cover the whole mask or
return two zeroes. The maps reject negative positions and unavailable
fields with `-1`.

The model uses the caller's `secret_text` buffer and compacts input in
place. The component clears the unused model tail after each edit.
Reveal reads model bytes directly. Keep the model private and clear
any copies the host makes, including rendered text. These are ordinary
Metal buffers. The checks cover their observable contents on return.
They do not establish volatile erasure, constant-time processing,
protection from the host or cleanup of registers, stacks, OS buffers
or a terminated task. Input budgets beyond capacity, keyboard commands,
accessibility integration and native platform widgets remain open.

The reference is Rune's [SecretInput](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/secret.rs#L299-L319),
[masking and cursor rules](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/secure.rs#L144-L241)
and [secure replacement](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/replace.rs#L298-L326).
Rune keeps the bullet string after concealment. Metal stores its byte
length and generates the same display on demand.

## Backspace and Delete

In the text `á|b́`, place one caret just after each accent. A single
Backspace removes both accents. Undo restores both accents and both
carets. Starting instead just before each letter, forward Delete removes
each letter together with its accent, leaving the separator.

To add [history_erase](erase.kn), put this include before the task
shown in [Undo and redo](#undo-and-redo).

```metal
include "rune/grapheme/properties.kn"
```

Replace the `history.kn` include inside the task with these lines. Size
`gb_text` for the largest document and clear this extra scratch buffer
alongside the others when dropping sensitive data.

```metal
  buf gb_text[64];
  include "rune/edit/history.kn"
  include "rune/grapheme/task.kn"
  include "rune/edit/erase.kn"
```

Call `history_erase(n,count,forward,version,readonly,secure)`. Pass 0
for Backspace or 1 for Delete, and 17 or 18 for the [Unicode
version](../grapheme). A nonempty selection deletes exactly its selected
bytes. A collapsed caret uses the preceding Backspace boundary or the
next grapheme boundary. The editor sorts the expanded ranges again,
merges overlaps, and applies them in one step. It preserves the clipboard.
It returns the new document length, or the unchanged length if there is
nothing to erase. Invalid input, insufficient storage, secure fields and
read-only fields return `-1`.

Consecutive deletions join when the carets still match. Typing can join
a deletion, but a deletion after typing starts a new step. The grouping
follows the [plain-text run rules](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/history.rs#L435-L498)
and [multi-caret erase](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L146-L180).
Scanning a prefix independently for each Backspace can take time
proportional to the number of carets times the document length. Insertion
sorting can take quadratic time in the number of carets.

## Delete words and hard lines

Place one caret at the start of each line in `one 123` and `two 456`.
Ctrl+Delete removes the two words and their following spaces. Deleting
to the line ends then leaves only the LF. One undo restores the numbers.
Typing `#` produces `#123` and `#456`. Supply the 15 input bytes with
`printf 'one 123\ntwo 456'` on standard input.

```metal
include "rune/word/data.kn"
include "rune/word/layout.kn"
task {
  buf edit_text[64];
  buf edit_clip[64];
  buf edit_clean[64];
  buf edit_result[64];
  words edit_ranges[4];
  words edit_work[6];
  words edit_stops[5];
  buf history_shadow[64];
  buf history_data[1024];
  include "rune/word/buffers.kn"
  include "rune/edit/history.kn"
  include "rune/word/task.kn"
  include "rune/edit/word.kn"
  include "rune/edit/line.kn"

  proc main() {
    if wd_try_index(0)<0 { return 1; }
    var n=0;
    while n<15 {
      let got=read(0,edit_text,n,15-n);
      if got==0 { return 1; }
      n+=got;
    }
    edit_ranges[2]=8;
    edit_ranges[3]=8;
    if history_open(n,2,0)!=15 { return 2; }
    let left=history_word(n,2,1,18,0,0);
    if left<0 { return 3; }
    if history_line(left,2,1,0,0)!=1 { return 4; }
    if history_move(0,1,0,0)!=left { return 5; }
    edit_clip[0]=35;
    if history_edit(3,left,1,2,0,0,0)!=left+2 { return 6; }
    write(1,edit_text,0,history_size);
    return 0;
  }
}
```

Use [history_word](word.kn) with arguments
`n,count,forward,version,readonly,secure`. Pass 0 for Ctrl+Backspace
and 1 for Ctrl+Delete. The [word scanner](../word/task.kn) uses Linux
word stops under version 17 or 18. A period inside a decimal stays in
the word. A colon splits it. The scanner segments the field once per
command and advances a shared cursor through the sorted carets.
Backward searches may revisit earlier runs. Sorting the ranges can
take quadratic time in the number of carets.

To select the platform, include [word_on.kn](word_on.kn) in place of
`rune/edit/word.kn` and call `history_word_on` with one more argument.
Pass 0 for Linux, 1 for macOS or 2 for Windows. Other values return
`-1` before any edit. In the example above,
`history_word_on(n,2,1,18,0,0,1)` applies Option+Delete. Both spaces
survive, so the example prints `# 123` and `# 456`. The macOS forward
scan skips leading spaces and line breaks, then stops at the end of
the next word or punctuation run. Windows follows Linux for these keys.
See [the three key conventions](../word/README.md#platform-keys).

Call `wd_try_index(0)` for an empty dictionary. To support text that
needs a [dictionary](../word/README.md#limits-and-dictionary), load its
verified bytes into `wd_lexicon` and pass the length instead. A rejected
index returns a negative result and disables any previous dictionary.
The stock buffers reserve 8 MiB for dictionary bytes, 2 MiB for their
offsets and about 2.4 MiB for text, character and run data. Motion needs
the whole document to fit in 65,536 UTF-8 bytes. Missing dictionary data
for a required script rejects the command. An explicit selection can
still be erased without computing a word stop.

Use [history_line](line.kn) with `n,count,forward,readonly,secure`.
Pass 0 to erase back to the byte after the last LF or 1 to erase up
to the next LF. At an LF the forward command consumes it. At a line
start the backward command leaves the previous LF alone. This follows
Rune's [hard line edges](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/input.rs#L12-L18).
A CR is ordinary text. Line deletion needs only `history.kn` and
`line.kn`, with no word or grapheme tables.

Both commands delete nonempty selections exactly. They merge expanded
ranges before editing and leave the clipboard alone. A change always
starts a [new undo step](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/history.rs#L484-L498).
A following grapheme deletion or typing at matching carets may join it.
A no-op preserves the current run and redo. Success returns the new byte
length. Failure returns `-1` under the same conditions as Backspace.
The [upstream commands](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/multi_caret/edit.rs#L146-L224)
also support display transforms and visual line ends. Those remain open.
These checks cover logical key behavior on Linux and Wasm. They do
not exercise the native macOS or Windows event systems.

## Checks

Run `python3 -B -m rune.edit.test_compose --wasm` to check the example,
a mixed typing and Backspace run, and 25,572 operations per build.
The [test](test_compose.py) covers 18,464 local operations with two log sizes and 7,108 events
compared with [pinned Rune](../inventory.py) using Unicode 17. Each
paired snapshot records document bytes, preedit bytes and cursor,
directed selections and both stack depths. The replay checks the
snapshot digest offline. It also checks Metal's effects, packed history
sizes, restored input buffer and cleared preedit tails separately.

To compare with a fresh upstream run, set `rune` to a clean Rune checkout
at `6310d14246e7dc3955f74990ef5604388c18e086` and `out` to an absolute
scratch directory. From the Metal root, build the [test adapter](compose_probe.rs)
with the same Rust toolchain as the library.

```sh
mkdir -p "$out"
cargo +1.99.1 build --locked -j1 --manifest-path "$rune/Cargo.toml" \
  --target-dir "$out" -p rune-edit --lib
rustc +1.99.1 --edition=2024 -L "dependency=$out/debug/deps" \
  --extern "rune_edit=$out/debug/librune_edit.rlib" \
  rune/edit/compose_probe.rs -o "$out/compose_probe"
python3 -B -m rune.edit.test_compose --wasm --oracle "$out/compose_probe"
```

Run `python3 -B -m rune.edit.test_display --wasm` for the
[display example](#display-pending-input) and 43,967 snapshots per
build. The [display test](test_display.py) checks all visible bytes,
the cleared tail, cursor and marked ranges, six position queries,
decoration fragments and the editor state after each request. It
includes short buffers, cancellation, stale text and secure refusal.
The native builds run with and without optimization on Linux x86-64
and emulated AArch64. The fifth build runs the Wasm stream in Node.
Four x86-64 negative controls change the midpoint bias, highlight end,
tail wipe and insertion bias. Each must fail at the expected frame.

Use the same adapter with
`python3 -B -m rune.edit.test_display --wasm --oracle "$out/compose_probe"`
to compare 16,283 snapshots against live Rune. The first 7,108 follow
the composition events above. The other 9,175 cover both selection
directions, all scalar cuts in `a日🦀b`, three preedits and every ordered
pair of range endpoints from 0 through 10, including reversed ranges.
The offline digest covers the displayed bytes, marked and cursor
ranges, five public position queries and split ranges. The backward
step is private in Rune and uses the scalar reference here.

Run `lean -j1 -DwarningAsError=true proofs/EditDisplay.lean` to check
[the display model](../../proofs/EditDisplay.lean). It covers extraction
of the marked bytes, storage bounds, round trips outside the splice,
insertion bias, nearest-edge selection and the lengths of visible
decoration fragments. Clipping assumes a monotone scalar floor and
valid cuts. The proofs use propositional extensionality, quotient
soundness and classical choice. The executable comparisons check UTF-8
handling and generated code separately.

Run `python3 -B -m rune.edit.test_secure --wasm` to replay
[the secret field](#mask-a-secret-field) on five builds. The
[fixture driver](test_secure.py) and [Rune adapter](secure_probe.rs)
read back the model for comparison. **Use synthetic samples only.**
The offline test compares a digest of 27,810 reference states,
including the displayed bytes, model bytes, selection direction and
both maps. Exit frames compare only visible bytes. The other 40,737
cases per build include rejected operations, invalid UTF-8, capacity
failures and overlapping moves. The driver checks the model tail and
the whole input buffer after each operation. Five wrong implementations
must fail on the expected field and step.

For live replay, use the same pinned Rune build and `out` directory
as the composition adapter above.

```sh
rustc +1.99.1 --edition=2024 -L "dependency=$out/debug/deps" \
  --extern "rune_edit=$out/debug/librune_edit.rlib" \
  rune/edit/secure_probe.rs -o "$out/secure_probe"
python3 -B -m rune.edit.test_secure --wasm --oracle "$out/secure_probe"
```

Run `lean -j1 -DwarningAsError=true proofs/SecureField.lean` to check
[the field model](../../proofs/SecureField.lean). The theorems cover
mask lengths, the same display for any two nonempty hidden multiline
values, scalar and bullet offsets, splice bounds, hidden edit placement
and zero-filled tails in the storage model. They assume valid scalar
widths and correct buffer operations. They use propositional extensionality,
quotient soundness and classical choice. The executable tests cover
decoding, generated instructions and observable buffer contents.

Run `lean -j1 -DwarningAsError=true proofs/EditCompose.lean` to check the
[composition model](../../proofs/EditCompose.lean). Given a transactional
writer, finishing an active composition consumes the preedit on
success and preserves it on failure. The model also checks cancellation
before history movement, selection during composition, the temporary
buffer exchange and flooring to the last valid boundary. The proofs
assume correct byte classification and history operations. The executable
checks exercise those assumptions.

Run `python3 -B -m rune.edit.test_budget --wasm` to check the example,
integration with Backspace, short scratch space, the
[16,384-unit prompt](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/budget_tests.rs#L309-L323)
and 31,521 operations per build. The [replay](test_budget.py) covers Unicode 17 and 18
grapheme break cases at every limit in both units, plus multi-caret
histories with two log sizes. The reference uses character-indexed
splices and full snapshots. The fixtures provide the Unicode boundaries.
These are local comparisons with the model and pinned examples,
without a live Rune process.

Run `python3 -B -m rune.edit.test_run_erase --wasm` to check the word and
line example, 103,920 word position cases and 101,645 editor operations per
build. With the [optional lexicon and ICU corpus](../word/README.md),
pass `--lexicon PATH --corpus FOLDER`. The full replay checks 232,956
position cases and 140,957 operations per build across three key
conventions. The [test](test_run_erase.py)
requires the scalar adapter to reproduce the [frozen Rune word captures](../word/cases.py)
before comparing previous and next stops. The multi-caret checks use
a Python snapshot stack and reverse-order string splices. They cover
overlapping edits, clipboard preservation, new undo steps, subsequent
typing, redo, missing dictionaries and rejected requests. Full upstream editor
parity remains open.

The [Lean model](../../proofs/EditHistory.lean) checks that continuing a
word or line scan at the next ordered caret gives the same cursor as
starting over. For Option+Right it checks that the scanner skips only
runs ending at or before the caret and whitespace or line breaks, then
takes the first eligible run if one exists. It also bounds forward
stops and checks when deleting to a hard line end consumes the LF.
These lemmas assume valid run positions and line delimiters. Segmentation
and generated code are tested separately.

Run `python3 -B -m rune.edit.test_history --wasm` to replay both history
examples and 10,277 operations per build on the five configurations below.
The [snapshot oracle](test_history.py) compares text, directed selections,
clipboard bytes, typing runs, undo and redo counts and packed sizes. It
also checks capacity failures, stale documents and a newest step over 1 MiB.

Run `python3 -B -m rune.edit.test_erase --wasm` to compare single and paired
carets against the [pinned key observations](../grapheme/cases.py) for
both Unicode versions. The [stream procedures](../grapheme/task.kn)
use the same property lookup and segment scans as the native library.
Their boundary decisions run inside the task on both Linux targets
and Wasm. Each build replays 57,789 positions against the frozen
digests. The 11,643 editing checks per build cover document and
clipboard bytes, caret positions, deletion runs, undo, redo and
rejected operations. Omit `--wasm` for native builds without Node.

Run `lean -j1 -DwarningAsError=true proofs/EditHistory.lean` to check
[the splice and storage model](../../proofs/EditHistory.lean). Given valid
splits and recorded positions, it proves undo and redo recover each state,
including the initial and final states of a joined run. It also checks
caret order, offsets, room for restoration and compaction bounds. It
assumes correct split discovery, encoding and metadata. The replay tests
exercise those assumptions and the generated code. Given valid boundaries,
the deletion lemmas bound expanded ranges, preserve selected spans and
check coverage and length after merging overlaps. The length model proves
prefix maximality for supplied grapheme costs, bounds both allocation
passes when any insertion succeeds and checks the count tag and pair
offsets. It assumes correct segmentation and unit costs. The count tag
and five navigation theorems use classical choice. The other history
theorems depend only on propositional extensionality and quotient
soundness.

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

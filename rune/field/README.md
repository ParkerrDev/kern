# Text field keys

These kernels give a plain text field Rune's keyboard behavior: caret and
selection motion, word stops, Backspace and Delete, Control-K, select all,
copy, cut and typing. The host owns the UTF-8 buffer and its layout. Metal
decides what each key does and where the caret lands.

On Linux, `Ctrl+Shift+Left` at the end of `ab cd` extends the selection to
the start of `cd`. One key takes three calls.

```metal
fn main(field) = field_key(0,0,9,0,field)
```

Fields 0, 1 and 2 give action 1 (move), motion 2 (word left) and extend 1.
The host asks [field_word_back](word.kn) for the stop, 3, with the run
`cd` from 3 to 5, then calls `field_move(5,5,5,2,1,3,field)` for anchor 5
and focus 3.

## Interface

All positions are UTF-8 byte offsets on scalar boundaries. Invalid input
returns -1. Read every field of one call from the same arguments.

| Function | Arguments | Fields |
| --- | --- | --- |
| [`field_key`](key.kn) | key, character, modifiers, platform | 0 action, 1 motion or unit, 2 extend, 3 all three as `1000*action + 10*motion + extend` |
| [`field_move`](move.kn) | size, anchor, focus, motion, extend, target | 0 anchor, 1 focus |
| [`field_edit`](move.kn) | size, anchor, focus, action, target, newline | 0 start, 1 removed bytes, 2 inserted bytes, 3 caret |
| [`field_word_back`](word.kn) | position, pill, run start, run class, newline, covered, last pill end | 0 done, 1 position |
| [`field_word_next`](word.kn) | mac, phase, size, position, pill, run end, run class, clip, next class | 0 next phase or 2 when done, 1 position |
| [`field_cluster`](cluster.kn), [`field_backspace`](cluster.kn) | state and scalar; state, cluster start, last scalar start | the next state; where Backspace deletes back to |

Keys 0 to 10 are Left, Right, Up, Down, Home, End, Backspace, Delete,
Escape, PageUp and PageDown with character 0. Key 11 is a primary-modifier
command (`Key::Command`) and 12 typed text, each with one ASCII character
from 33 to 126. Modifiers use Rune's raw flags: shift 1, cmd 2, alt 4,
ctrl 8 and logo 16. Platforms are 0 for Linux, 1 for macOS and 2 for
Windows.

| Action | Effect | Motion or unit |
| --- | --- | --- |
| 0 | Nothing | 0 |
| 1 | Move the caret | 0 Left, 1 Right, 2 word left, 3 word right, 4 and 5 line edges by arrow, 6 and 7 Home and End at the line, 8 and 9 at the text's ends, 10 Up, 11 Down, 12 and 13 Up and Down to the text's ends |
| 2, 3 | Backspace, Delete | 0 grapheme, 1 word, 2 line (Backspace only) |
| 4 | Delete to the line's end (macOS Control-K) | 0 |
| 5, 6, 7 | Select all, undo, redo | 0 |
| 8, 9 | Copy, cut the selection | 0 |
| 10 | Blur the field | 0 |
| 11 | Insert the typed text | 0 |
| 12 | Toggle bold, italic or underline | 0 |

For a motion, compute the target and pass it to `field_move`. Left and
Right use the previous and next grapheme boundary of the focus. Word
motions run the word kernels from the focus. Motions 4 to 7 use the focus
line's start or end: the visual line with a layout, the hard line
without. Up and Down take the layout's landing at the kept column, -1
without a layout and -2 when the layout has no line that way. Pass -1 for
motions 8, 9, 12 and 13. An arrow with a selection and no Shift collapses
it toward the arrow.

For actions 2, 3, 4, 9 and 11 call `field_edit`. With an empty selection,
Backspace's target comes from `field_backspace`, the word kernels or the
hard line's start for units 0, 1 and 2. Delete's target is the next
grapheme boundary or the next word stop. Control-K takes the focus line's
end and the newline flag for the byte at the caret. Typed text takes its
byte length. Replace the removed bytes with the typed text and put both
ends of the selection at the caret. Copy and cut put the selected bytes on
the clipboard. Undo, redo, paste and formatting stay with the host.

For plain UTF-8 fields, [grapheme stops](../grapheme) supply the
Left, Right, Delete and Backspace targets directly. Pass the Unicode
version that Rune links. The manual Backspace fold below uses Unicode 17.

### Visual lines

For a plain left-to-right field with measured soft wraps, [visual
navigation](../visual) takes motion and extend directly from `field_key`.
It tracks the selection, side of a wrap and preferred horizontal position.
Use its strict neighbor query when the caller needs to detect the first or
last visual line without changing the selection.

### Word stops

For plain fields, [word stops](../word#platform-keys) apply Linux,
Windows or macOS conventions. They scan the UTF-8 bytes and
return both movement targets and the independent Select Word range. The
following steps also support hosts that supply their own runs and pills.

Split each hard line into runs with a UAX #29 word segmenter: class 0 for
a segment with a letter, digit or underscore, 1 for other symbols (one run
for adjacent symbols) and 2 for whitespace (merged). A line feed is a run
of class 3. Call `field_word_back` with the run that ends at the position
until field 0 is 1. Call `field_word_next` with the run that starts at the
position until field 0 is 2, passing the returned phase back. A pill (an
atomic inline token) counts as one word. Pass -1 for absent runs and
pills.

### Backspace

Feed each scalar of the grapheme cluster before the caret, in order, to
`field_cluster` from state 0. `field_backspace` returns the cluster's
start for CR LF and emoji sequences and the last scalar's start otherwise,
so a typist can remove one combining mark at a time. The
[Extended_Pictographic table](cluster.kn) is a Metal table declaration of
156 ranges generated from the ICU data Rune links.

## Checks

Run `python3 -B rune/field/test_field.py` with `metallang-cross`, Z3 and
`qemu-aarch64-static`. Each library builds with strict laws:
[keys](key.laws.kn), [motion](move.laws.kn), [edits](edit.laws.kn),
[word stops](word.laws.kn) and [clusters](cluster.laws.kn).

The test plays a host against [reference.txt](reference.txt), produced by
[replay.rs](replay.rs) from Rune's own `rune-edit` at the pinned revision.
On five fields it replays 93,600 keys: 39 keys, all 32 modifier sets and
three platforms from five selections each. The test applies every result
to the buffer and compares the caret, selection, changed bytes, clipboard
length and blur with Rune. It also checks 106 word stops on each
platform, with and without a pill, 48 Backspace starts and the
pictographic table's edges. AArch64 repeats every sixteenth distinct
call. To regenerate the reference, follow [reference.py](reference.py).

The reference is Rune's
[key dispatch](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/input.rs),
[modifier chords](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/keys.rs),
[word motion](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/caret_motion.rs)
and [Backspace](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/replace.rs).

## Limits

The modifier chord follows a Linux or Windows build of Rune. A macOS build
reads `cmd` as the logo key, which these kernels do not model. The
reference fields have no layout, so the visual line edges, vertical moves
and right-to-left visual stepping rely on the host's layout. Multiple
carets, rich blocks, display transforms, secure fields, input methods,
Enter, Tab and paste are separate. See [edit](../edit), [ime](../ime) and
[clipboard](../clipboard).

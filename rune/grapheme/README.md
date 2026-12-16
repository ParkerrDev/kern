# Grapheme stops for text fields

For `a` followed by a combining acute accent and `b`, put the caret at
byte 3, just before `b`. Left lands at 0, Right at 4 and Backspace removes
only the accent, bytes 1 through 2. Delete removes `b`. Rune needs three
different byte offsets for these four actions.

## Calling from Metal

[grapheme.kn](grapheme.kn) shows the includes and buffer declarations.
Copy the UTF-8 bytes into `gb_text`, then call `gb_seek(size,caret,version)`.
On success it returns 0 and fills `gb_stops[0]`. Read the results before
the next call. The caller owns the text and selection.

| Field | Rune function | Use with a collapsed caret |
| --- | --- | --- |
| `previous` | `prev_char` | Left or Shift+Left target |
| `following` | `next_char` | Right or Shift+Right target, or delete [caret, following) |
| `backspace` | `prev_backspace` | Remove [backspace, caret) |

[keys.kn](keys.kn) passes these targets to [field_move and field_edit](../field).
For example, after `gb_seek(4,3,18)` on the text above, the call
`field_edit(4,3,3,2,gb_stops[0].backspace,0,1)` returns 2 bytes to remove.
The example runs six independent actions at the same caret.

Rune takes the last extended grapheme of the prefix and the first of
the suffix. Any scalar boundary is a valid caret, even inside a cluster.
For three regional indicators with the caret after the first, Right
pairs the last two and lands at byte 12. At either end of the field,
motion past the end stays put.

Backspace uses [the field rules](../field/cluster.kn). CRLF, flags,
keycaps, emoji modifiers, tags, U+FE0F and pictographic sequences with
a zero width joiner can cause whole-cluster deletion. Otherwise it
removes one scalar, even in a Hangul or Indic cluster.

Choose the Unicode version from the dependencies linked into Rune.

| Version | unicode-segmentation | icu_properties | Left from byte 6 after U+094D U+0915 |
| --- | --- | --- | --- |
| 17 | 1.13.3 | 2.3.0 | 3 |
| 18 | 1.14.0 | 2.4.0 | 0 |

Unicode 18 lets an Indic linker join a following consonant without a
preceding consonant. It also drops 18 pictographs from the set used for
Backspace. For U+1F1AE followed by U+200D, Backspace lands at 0 under
17 and at 4 under 18.

## Stream and limits

Build from the repository root with
`./metal-cross build rune/grapheme/grapheme.kn --include rune --io --target x86_64 -o grapheme`.
All records use little-endian signed 32-bit fields.

* Each request is `size, caret, version` followed by exactly `size` bytes.
  Send up to 131072 requests. EOF between requests ends the stream.
* Each answer is `previous, following, backspace`. The optional `keys.kn`
  task instead returns six `anchor, focus, removed_bytes` triples in order
  for Left, Right, Shift+Left, Shift+Right, Backspace and Delete.
* The size must be 0 through 65536 bytes and the caret 0 through size.
  Truncation, invalid UTF-8 anywhere, a caret inside a scalar, unsupported
  versions and exceeded limits exit 2 before emitting the offending
  answer. Earlier answers remain valid.

A query validates the whole buffer and scans the prefix. Repeated
queries at every caret can take quadratic time. This is logical plain
text movement. The host handles visual bidi, word segmentation, rich
tokens, multiple carets, input methods and edits to the buffer. Glyph
and line layout are independent of these stops.

## Stream tasks and multiple carets

The [multi-caret editor](../edit#backspace-and-delete) runs Backspace
and Delete inside native and Wasm tasks. For that interface build with
`--include .` at the repository root. Include `rune/grapheme/properties.kn`
before the task and [rune/grapheme/task.kn](task.kn) inside it after
declaring the byte buffer `gb_text`. The native `gb_seek` example above
continues to use `--include rune`.

For [input length limits](../edit#input-length-limits) without deletion,
include [boundary.kn](boundary.kn) inside the task in place of
[task.kn](task.kn). The latter adds the field rules and
[previous deletion stop](delete.kn) to the same scanner.

Both implementations share [property lookup](lookup.kn) and
[segment scanning](segments.kn). Stream tasks cannot call the scalar
helpers, so the task includes equivalent procedures for the boundary
decisions. The caller must validate UTF-8, the buffer size, the version
and every scalar boundary before using the low-level scans. The editor
does those checks. Run `python3 -B -m rune.edit.test_erase --wasm`.
The [stream replay](../edit/test_erase.py) compares
all three stops at 57,789 positions against the frozen digests for the
two Unicode versions on Linux x86-64, emulated AArch64 and Wasm.

## Verification

Run `PYTHONPATH=. python3 -B rune/grapheme/test_grapheme.py` from the root
with kern-cross, Z3 and qemu-aarch64-static. Each Linux target runs ten
[strict laws](rules.laws.kn) for the pure decisions. The scan, UTF-8
validation and stream rely on executable tests.

* [cases.py](cases.py) checks 28742 positions for Unicode 17 and 29047
  for 18 against frozen SHA-256 digests of Rune's byte targets. Inputs
  include every scalar boundary of 766 and 853 Unicode break examples,
  property transitions, triples of representative scalars and mixed
  scripts. The break examples also check movement directly at the
  expected cluster boundaries.
* At 228 carets per version, [oracle.rs](oracle.rs) runs the six Linux
  keys on a fresh Rune `TextEdit` with no layout. It checks the changed
  text and emits anchor, focus and removed length for comparison.
* Thirteen boundary cases include maximum-size ASCII, accents and flags.
  Twenty rejections cover broken records, invalid input and limits.

For a fresh Rust comparison, build [oracle.rs](oracle.rs) as an example
of `rune-edit` in a Rune source tree with the matching lockfile.
Rune 6310d14246e7dc3955f74990ef5604388c18e086 uses version 17.
Run `python3 -B rune/grapheme/cases.py 17 path/to/example`, or use 18
with the second dependency pair. This also compares the pictographic
ranges to `rune_text::is_pictographic` over every Unicode scalar.

[generate.py](generate.py) takes local unicode-segmentation 1.13.3 and
1.14.0 source directories in that order, then an existing output directory.
It checks source hashes before generating the [property table](properties.kn)
and extended break examples. Each change point stores
`scalar * 4096 + property17 * 64 + property18`. Hangul syllable types use
arithmetic. Each test stores a scalar count, a boundary bit mask and
the scalars. See [NOTICE](NOTICE) for the data sources and licenses.

# Word stops for plain fields

A caret at byte 2 of `foo.bar` has previous and next word stops 0 and 3.
Select Word covers 0 through 7. In `1.25` the period joins the digits for
both operations. [word.kn](word.kn) is a runnable Linux field adapter.
It combines the existing [field](../field) decisions with two native UTF-8
scans. The field API remains available independently.

For multi-caret Ctrl+Backspace or Ctrl+Delete on Linux and Wasm, use
[the history adapter](../edit/README.md#delete-words-and-hard-lines).
Its [stream helpers](task.kn) share this scanner and dictionary. They
return movement boundaries for the editor. Select Word and the complete
key adapter below remain separate.

## Calling from a task

Follow the includes in [word.kn](word.kn), leaving out the request, result
and stream driver. Optionally load a checked dictionary into `wd_lexicon`
at startup and call `wd_index(length)` once. The initial empty index works
for fields without adjacent complex-script letters or marks.

Copy the entire field to `wd_text`. Use the same version for all operations
in the field. Version 17 matches Rune 6310d142 with unicode-segmentation
1.13.3 and ICU4X 2.3. Version 18 uses 1.14.0 and ICU4X 2.4. The following
procedure returns the new focus after Ctrl+Shift+Right. The anchor stays
where it was. Check both offsets against the original UTF-8 before editing.

```metal
  proc extend_word(size,anchor,focus,version) {
    if wd_seek(size,focus,version) < 0 { return -1; }
    wd_boundary(size,anchor);
    return field_move(size,anchor,focus,3,1,wd_stops[0].following,1);
  }
```

`wd_seek` returns 0 on success. The four fields of `wd_stops[0]` are
byte offsets. The half-open range `start..stop` is Select Word at focus.
Use `previous` for Ctrl+Left and Ctrl+Backspace and `following` for
Ctrl+Right and Ctrl+Delete. [stream.kn](stream.kn) shows all eight chords,
including Shift. A nonempty selection collapses toward the arrow unless
Shift holds the anchor. Either delete key removes the selection first.
With a collapsed caret the deletion spans the caret and its word stop.
The host applies the range and owns history, layout and scrolling.

Movement follows logical order. The task splits lines at LF, applies ICU
word boundaries, separates internal colons and nonnumeric full stops,
and merges neighboring punctuation or whitespace segments of like kind.
Ctrl+Right crosses trailing spaces only if another word or punctuation
follows on that line. Select Word uses the independent forward Unicode
word iterator, including the previous nonspace segment at the leading
edge of whitespace. Its emoji rules differ between versions.

## Limits and dictionary

The stock buffers take 65536 UTF-8 bytes. Each call validates and scans
the field. A caret must lie on a scalar boundary. The task rejects malformed
text, invalid offsets, oversized fields and unknown versions. Adjacent
ICU complex properties without a dictionary return -1 and set both
motion stops to -1. The Select Word range remains valid. A caller that
only needs Select Word may call `wd_decode` and pass its scalar count to
`wd_select(count,focus,version)` directly.

The optional vocabulary is sorted by UTF-8 bytes, one NUL after each
nonempty entry, strictly increasing, at most 256 bytes per entry excluding
NUL, 524288 entries and 8388608 bytes in all. The index checks structure.
Validate the digest before loading to ensure the intended vocabulary.
The two tested releases have the same 495045 entries after conversion.
The task searches the sorted prefixes separately per script and keeps
the longest eligible match. ICU 2.3 may stop on a scalar after a miss or
a terminal match. ICU 2.4 extends to a cluster boundary. The grapheme
logic here is limited to the properties encountered inside those scripts.
No vocabulary is bundled. See [NOTICE](NOTICE) for the property and rule
data. Check distribution terms separately before shipping a dictionary.

Plain, unmasked, single-caret Linux fields only. No inline objects, display
transforms, visual layout, macOS word conventions, IME or dictionary
learning. The tests compare sampled outcomes to Rune. They do not prove
full Unicode conformance or all possible dictionary lookaheads.

## Reproduce

From the repository root with kern-cross, the strict solver, Python 3.11
or later and qemu-aarch64-static available, run
`PYTHONPATH=. python3 -B rune/word/test_word.py`. It replays frozen
SHA-256 captures from [oracle.rs](oracle.rs) for both versions on both
targets. The oracle calls Rune's own word motion, Select Word and
`TextEdit::key_in_on`, checking the retained text on each edit. The task
takes a little-endian i32 dictionary byte length and those bytes, then up
to 131072 requests. Each request is five i32 values (size, anchor, focus,
version, full) and the field bytes. Each response is four i32 offsets in
the order above, previous, following, start, stop. With full set to 1 it
also returns eight triples (anchor, focus, removed bytes) in Left, Right,
Backspace, Delete order, first with Ctrl, then with Ctrl+Shift. A missing
dictionary for a required script fails the stream before that response.

For fresh captures, build the oracle as a rune-edit example in a disposable
source export with its locked dependencies. Build [properties.rs](properties.rs)
against that same icu_segmenter. The two tested exports are identical.
Build [dictionary.rs](dictionary.rs) against ICU4X 2.4 using icu_segmenter
and icu_provider from that build. The probes can also be built with
`rustc --edition=2024 -L dependency=DEPS --extern NAME=RLIB` for each
direct dependency. Use the toolchain that built the libraries.

```sh
export PYTHONPATH=.
"$properties" > "$out/properties"
python3 -B rune/word/generate.py "$out/properties" "$seg17" "$seg18" "$out/data.kn" "$out/lookup.kn"
cmp "$out/data.kn" rune/word/data.kn
cmp "$out/lookup.kn" rune/word/lookup.kn
python3 -B rune/word/lexicon.py "$dictionary" "$out/lexicon"
python3 -B rune/word/test_word.py --rust17 "$ref17" --rust18 "$ref18" \
  --lexicon "$out/lexicon" --corpus "$icu24/tests/testdata"
```

Here `seg17` and `seg18` are the two unicode-segmentation crate roots,
`icu24` is the icu_segmenter 2.4.0 source and `out` is a scratch directory.
The default corpus has 17320 positions per version. The optional lexicon
adds 347 positions and 7500 seeded combinations of incomplete words,
marks and mixed scripts. The ICU corpus adds 13659 more, including 8487
positions from WordBreakTest, all positions in the dictionary examples
and four positions per randomized sample. Expected results come from
Rune on those strings. The full replay checks 77652 positions and 39728
key outcomes per CPU across both versions, with 10 boundary controls and
26 rejected inputs per CPU. Eleven strict laws cover the pure joins, punctuation,
quotes and affinity. Three mutations must fail with E34. Task scanning,
dictionary lookup and record I/O are checked by replay and negative cases.

# Keyboard movement in wrapped bidirectional fields

Use [nav.kn](nav.kn) for a plain single-caret Linux field. It shapes
the text and resolves visual runs once, then reuses those positions
for keys, strict vertical queries and selection rectangles. It accepts
the same two read-only faces, UTF-8, sizes, directions and wrap modes
as [rtl_wrap](../rtl_wrap/README.md). The 4096-byte field and
512-grapheme Inter run limits still apply. Hebrew, isolates, tabs,
unsupported substitutions and stacked marks require whole-field fallback.
Other faces are outside the contract.

## Hard paragraph breaks

Set flag 4 to accept empty fields and split on CRLF, CR, LF, U+2028
or U+2029. Without it, empty text and CRLF require fallback. With
the reference fonts available through `RUNE_ROOT`, run
`python3 -B -m rune.rtl_nav.test_hard`. It checks 441 layouts, 8,106
caret placements, 68,577 pointer hits, 49,431 directed selections and
315,534 key transitions per profile on Linux x86-64 and emulated AArch64.
The replay checks the [counts](paragraphs.kn) against the actual records.
The default run compares against SHA-256 digests captured from Rune.

To compare the complete records directly, build the
[hit probe](../bidi_hit/README.md#verification) and
[visual probe](../visual/README.md#checks) in disposable source exports.
Use the original editor revision for each profile. Updating Unicode
dependencies alone leaves the soft End behavior unchanged.

| Profile | Rune revision | unicode-segmentation | ICU4X |
| --- | --- | --- | --- |
| 17 | [6310d142](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086) | 1.13.3 | 2.3 |
| 18 | [30b9bd61](https://github.com/anomalyco/rune/tree/30b9bd61eef04f10d510a97c65446ed38aa895b8) | 1.14.0 | 2.4 |

Pass the hit executable first for each revision.

```sh
python3 -B -m rune.rtl_nav.test_hard \
  --rust17 "$HIT17" "$VISUAL17" --rust18 "$HIT18" "$VISUAL18"
```

Rune receives the original UTF-8 and emergency wrap setting. Only Metal Lang
needs flag 4. The comparison maps the synthetic space in an empty Rune
field to byte zero, keeps its metrics and checks both selection orders.
In particular a line separator between Arabic letters can highlight
the left edge even when the paragraph flows from left to right.

## Latin accents

Add 8 to the wrap flags in `nv_prepare` or the stream to opt into
[accented Latin clusters](../rtl_wrap/README.md#latin-accents).
For `ب e\u0301\r\nx\u0301` with flags 13, size 16 and width 70,
valid byte positions are 0, 2, 3, 6, 8 and 11. Keep both CRLF bytes
and the original combining sequences. The following caret and
selection calls work without a normalized copy or a byte map.

Run `python3 -B -m rune.rtl_nav.test_accents` with the same fonts
and environment as the hard break check. Supply the same two
`--rust17` and `--rust18` probe pairs for direct comparison. Add
`--pairs` to check 11960 additional layouts per supplied profile.

The default replay checks 872 isolated and mixed layouts, then
340 fields with 713 rows, 4928 carets, 37464 pointer hits, 18776
directed selections and 184140 keys per profile on both targets.
It compares complete glyph records and byte ranges as well as
all post-key rectangles and strict neighbors. The two editors keep
separate digests. Five changes must fail the [strict laws](../rtl_wrap/rules.laws.kn)
and two task mutations must change the glyph records. Thirteen
fallback cases and 24 refusals cover stale state and invalid positions
within UTF-8 scalars, combining sequences and CRLF.

## Two positions at a wrap

With `سَلام AV.txt` at 17 px and width 72, byte 11 is both the end
of the Arabic row and the start of the filename. Start at byte zero
in auto direction with wrap-anywhere enabled. Keep the same version
for layout, grapheme stops and key handling.

| Version | End | Then Home |
| --- | --- | --- |
| 17 | Byte 11 upstream on row 0 at x about 35.841 | Byte 0 |
| 18 | Byte 11 downstream on row 1 at x = 72 | Byte 11 |

Profile 17 uses the incoming side for line edges and sets upstream
at a soft End. Profile 18 uses downstream geometry and resets the side
on both keys. Saving just a byte offset loses this distinction.

## Embed

Start with [the wrapped field](../rtl_wrap/wrap.kn). Keep one copy
of its font, grapheme, bidi, line break, hit and selection procedures
and buffers. Add `field/key.kn`, `field/move.kn`, `visual/rules.kn`,
[the navigation rules](rules.kn) and [state layouts](layout.kn).
Inside the task add [storage](storage.kn) with the buffers and
[motion](motion.kn) after paragraph preparation. Omit stream records
and driver procedures in an embedded caller.

1. Load the reviewed bank once, copy the entire field to `gb_text`
   and call `nv_prepare(size,mode,version,pixels,width,anywhere)`.
   This prepares the same painting and pointer buffers as `rw_prepare`
   and starts with a collapsed selection at byte zero. On a nonzero
   status discard all geometry and use a whole-field fallback. Reflow
   after changing text, width, face, scale, mode or wrap policy and
   after any other use of the shared scratch buffers.
2. Restore with `nv_set(anchor,focus,side,goal)`. Both byte positions
   must be grapheme boundaries. Side 0 means downstream, 1 upstream.
   Goal is the unsigned binary32 bit pattern of a signed pixel x or
   4294967295 for a free column. Negative positions can occur when
   right-aligned content overflows its box. Store all four fields of
   `nv_state[0]` per editor. Clear the goal on pointer placement,
   text edits and nonvertical input.
3. Pass the motion and Shift extension bit from `field_key` to
   `nv_move(motion,extend)`. Only action 1 applies. The table below
   gives motion IDs. Word motion, multiple carets, transforms, page
   navigation, IME and selection changes outside key events belong
   to the caller.
4. To paint, call `bh_caret(focus,side,stroke)` with the new state.
   Use its row and actual x, which can differ from the retained goal.
   Use `bh_select(anchor,focus)` and draw all returned boxes. A click
   supplies the new focus and side via `bh_hit`. Copy the results
   before another geometry query overwrites them.

| Motion | Behavior |
| --- | --- |
| 0, 1 | Left or Right. Follow the visual stops when any RTL run or an RTL paragraph is present. Step one grapheme in the paragraph direction at the forward edge and in reverse at the other edge. |
| 4, 5 | Arrow to line start or end. Like Left and Right, collapse an unextended selection toward the arrow. |
| 6, 7 | Home or End on the focus line. End stops before an LF. |
| 8, 9 | Document Home or End. |
| 10, 11 | Up or Down with retained x. |
| 12, 13 | Vertical key to document start or end. |

A plain horizontal arrow collapses a selection to the endpoint drawn
farther in that direction on one row. Compare the lower byte downstream
and the higher byte upstream. Across rows use paragraph direction.
Shift keeps the anchor. Ordinary Up and Down start from the downstream
caret and aim at the middle of the neighboring line at the retained x.
Up past the top keeps the goal at byte zero. Down past the bottom
releases it at the end. Landing on the same byte moves to the document
edge in that direction. Shift with vertical movement keeps the old side.

For an affinity-aware neighbor without changing the editor, call
`nv_strict(0)` for up or `nv_strict(1)` for down. Read
`nv_landing[0].at,side,goal`. Missing neighbors have byte and side
-1 and a free goal. This query uses the hit buffer as scratch.

## Stream

Build from the repository root with
`./metallang-cross build rune/rtl_nav/nav.kn --include rune --target x86_64 --io -o "$DIR/nav"`.
All fields are four little-endian bytes. Send the [face bank](../rtl/README.md)
once, then up to 256 requests. Each request contains size in bytes,
direction, version, pixels, width, wrap-anywhere bit and trace count
(1 through 4096), followed by the original bytes and the traces.

A trace contains anchor, focus, side, goal bits and key count (1 through
64), then key and modifier pairs. Keys 0 through 5 mean Left, Right,
Up, Down, Home and End. Modifier bits 1, 2 and 8 mean Shift, Cmd and
Ctrl. Ctrl with horizontal arrows belongs to the word path and fails
here. The driver returns the [wrapped layout](../rtl_wrap/README.md#stream-and-fallback)
once before the traces. For each key read a [NavResult](nav.kn)
with state, row, actual x and strict Up and Down triples, followed by
a count and that many [HitBox](../bidi_hit/layout.kn) records.
Interpret x and goal words as raw bits, including the free sentinel.
Fallback returns a nonzero layout status with zero counts, consumes
the trace bodies and emits no steps. Invalid input exits 2. Earlier
layouts and complete traces can already be visible.

## Checks

Use the [reviewed fonts](../rtl/README.md) and set `RUNE_ROOT` to
the Rune sources containing Inter. From the Metal Lang root,
`python3 -B -m rune.rtl_nav.test_nav` compares both frozen profiles
on x86-64 and emulated ARM64. For a fresh comparison build
[the visual probe](../visual/README.md#checks) at each revision.
Pass both executable paths with `--rust17 EXE17 --rust18 EXE18 --stress`.
The test uses the probe's optional `--rtl` mode, supplying both fonts.
System fonts and pretty wrapping are disabled.

The reference calls Linux `TextEdit::key_in_on` on a single rich layout.
The editor keeps its preferred x private, so the probe independently
tracks it with `TextFlow::move_line` and compares the editor's later
landings. It queries `visual_line`, `caret`, both `move_line_strict`
directions and `range_boxes` after every key. Compare coordinates as
binary32 bits. No native line or caret positions feed the reference.

The fixed suite sends 103 layout requests including a repeat for
all 40 accepted chords at byte 11. Per profile it checks 41318 traces
and 125740 transitions. Profile 17 emits 53086 selection boxes and
profile 18 emits 53413. The two references differ in selection or
affinity after 8672 keys. The seeded suite adds 300 mixed layouts,
51520 traces and 110269 transitions per profile.

[18 strict laws](rules.laws.kn) cover pure decisions about selection
collapse, adjacent stops, affinity and valid goal bits. Six single
rule changes must fail with E34. Replay catches three task mutations
to visual movement, goal retention and soft End. State, floating
point geometry, font reads and I/O rely on executable comparisons.
The tests include 28 refusals, five whole-field fallbacks, restoring
a signed goal and limits of 4096 line feeds, 4096 traces and 64 keys.

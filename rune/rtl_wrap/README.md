# Wrapped Arabic and Latin text in plain fields

At 16 px in a 40 px field, `بب بب بب` wraps at UTF-8 bytes 5 and 10.
Byte 5 has two positions. The upstream caret is near x = 14.048 on
row 0. The downstream caret is at x = 40 on row 1. Pressing (16,23)
selects byte 10 upstream on row 1. Highlighting [0,10) paints two
rectangles from x = 14.048 to 40. The first spans y = -7 to 20 and
the second spans y = 20 to 47. Clip them to the viewport after layout.

[wrap.kn](wrap.kn) prepares one plain field from UTF-8 and two fonts.
It combines [joining and mirroring](../rtl), [break opportunities](../linebreak),
[greedy wrapping](../greedy), [visual runs](../bidi) and
[editing geometry](../bidi_hit). It shapes the text before taking soft
breaks, preserving joining and marks across a wrap. LF stops joining
and adds a zero-advance cluster. A final LF creates an empty row.

## Mixed runs

For `سَلام AV.txt` at 17 px in a 72 px auto-direction field with
emergency wrapping enabled, the first row ends at byte 11. The second
contains the filename. Inter supplies the letters, including the
kerned AV pair. Noto supplies the period. Byte positions refer to
the original UTF-8, so the mark on the first letter adds no caret stop.

| Query | Result in layout pixels |
| --- | --- |
| `bh_caret(11,1,f32(1))` | Row 0, x about 35.841 |
| `bh_caret(11,0,f32(1))` | Row 1, x = 72 |
| `bh_hit(f32(45),f32(30),f32(1))` | Row 1, byte 13 downstream, clicked cluster starts at 12 |
| `bh_select(0,13)` | Two boxes, x about 35.841 to 72 above y = 21 and 24.413 to 46.709 below it |

[Run preparation](runs.kn) groups by face, script and resolved bidi
level. Common punctuation inherits the preceding script or the first
available script at the start. Inter substitutions and pair adjustments
follow native script order. This matters when a slash or bracket is
in an opposite-direction run. Only spaces at the paragraph base level
can hang past the end. Keep the whole string together for measurement,
including separators and decimal digits.

## Latin accents

Use flags 8 or 9 for normal or emergency wrapping with accents. Use
12 or 13 to also accept all hard breaks and empty fields. Keep the
same flags for [keyboard movement](../rtl_nav/README.md#latin-accents),
hit testing and paint. Existing flag values retain their results.

The reviewed Inter face supplies 189 letters in U+00C0 through U+017F.
Multiplication and division fall outside this letter set. U+0149 has
no glyph in either face. The other 16 precomposed letters formed by
adding a grave or acute to ASCII are accepted too.

The [composition table](layout.kn) maps 177 canonical pairs from
[the font library](../font/compositions.py). Its [generator](accents.py)
selects ASCII bases whose result lies in that letter set or whose
mark is grave or acute. The lookup changes the glyph before kerning.
It leaves the original UTF-8 byte range in the cluster. For example,
`é` and `e` followed by U+0301 give Inter glyph 618 at the same
advance. The first occupies two bytes and the second three.

A grave or acute that does not compose uses the Latin mark anchors
in the font. The lowercase j takes its dotless form first. Draw the
base, advance the pen, then draw the zero-advance mark at its offset.
For `x` followed by U+0301 at 16 px the base advances 8.734375 px
and the mark is offset by -6.296875 px. Both glyphs share a stop.
The next cluster uses its measured pen as usual.

This covers one mark on an ASCII letter. Stacked marks, accents
on already accented letters and other uncomposed marks still need
fallback. The original Arabic joining rules and font limits apply.

## Embed

Use the includes in [wrap.kn](wrap.kn) once. Keep the shared scratch
buffers. Omit the stream driver, query and request records if calling
the procedures directly. Initialize the [two-face bank](../rtl/bank.kn)
once with `rt_load()` or the same steps on trusted bytes. Use the exact
Noto Sans Arabic Regular and Inter Regular faces from the [font
instructions](../rtl/README.md). Validate their hashes in the host.

1. Copy up to 4096 valid UTF-8 bytes into `gb_text`. Call
   `rw_prepare(size,mode,version,pixels,width,anywhere)`.
   Modes 0, 1 and 2 mean auto, LTR and RTL. Choose profile 17 or 18.
   Use integral pixels 1 through 128 and width 1 through 65535.
   Use 0 for ordinary breaks or 1 to allow emergency grapheme breaks.
   Add 4 to accept empty text, CR, CRLF, U+2028 and U+2029 as well
   as LF. CRLF occupies one cluster with no interior caret stop.
   Add 8 for [Latin accents](#latin-accents). An overwide first
   cluster still occupies a row.
2. Check the return value. Zero makes `rw_reply[0]` and the geometry
   valid until the next preparation or reuse of scratch storage. Reflow
   on any change to these inputs or the fonts. On fallback discard the
   entire layout, including any previous caret index.
3. For each row use `bh_lines[row]` for its UTF-8 stop, aligned origin,
   full advance, block band, enclosing paint bounds and newline width.
   `rw_rows[row]` gives the baseline and half-open range [first,last)
   of slots. In that range iterate `rw_order` from left to right. Each
   slot gives the logical `atom`, first `glyph` and starting pen `x`.
   Read the face and count from `rt_clusters[atom]`. Draw that many
   successive `rt_glyphs` at (pen+x offset, baseline+y offset), adding
   the glyph advance after each. Start the next slot at its own x.
   Both cluster and glyph arrays are grouped in **logical** order.
   Never reverse the glyphs within a cluster.
4. Use the prepared [caret, hit and selection calls](../bidi_hit/README.md)
   directly. Pass layout-local f32 pixels and original grapheme byte
   boundaries. Save both `at` and `side` when changing focus. A mixed
   row can yield multiple selection rectangles. Paint every returned
   box. The result buffers are reused on subsequent calls.

For the example above, with the font bank loaded and the 14 original
bytes in `gb_text`, the following calls resolve both sides of the wrap.

```metallang
  let status = rw_prepare(14,0,18,16,40,0);
  if status != 0 { return status; }
  bh_caret(5,1,f32(1));
  let upstream = bh_result[0].row;
  bh_caret(5,0,f32(1));
  let downstream = bh_result[0].row;
  bh_hit(f32(16),f32(23),f32(1));
  let count = bh_select(0,bh_result[0].at);
```

The default line height is 1.25 times the size. Cumulative tops and
individual heights round separately. This can leave a one-pixel gap
or overlap. Use the prepared index directly, without passing the
bands through the external measured-line reader. Run origins round
in binary32, and selection widths accumulate in binary64 within each
run. The newline highlight uses the original font metrics. Its position
follows the separator's own run. For example, select UTF-8 bytes [2,5)
in `ب\u2028ب` with LTR direction, flags 5, 17 px and width 24. The
selection reaches from x about -8.976 to zero. Replace U+2028 with
U+2029 and the selection starts at the opposite edge, x about 16.881.

## Stream and fallback

Build with `./metallang-cross build rune/rtl_wrap/wrap.kn --include rune --io --target x86_64 -o "$DIR/wrap"`
in a disposable directory specified by `DIR`. All record fields are
four little-endian bytes. Pixel fields in results use binary32 bits.
Send the face count 2 followed by each byte count and its font bytes
(up to 8 MiB combined). Then send up to 4096 requests. Each contains
a [WrapRequest](layout.kn), the original text and 0 through 65536
[HitQuery](../bidi_hit/README.md#stream-driver) records. On success
read the following in order.

| Records | Count |
| --- | --- |
| [WrapReply](layout.kn) | 1 |
| [HitLine](../bidi_hit/layout.kn) | lines |
| WrapRow | lines |
| WrapOrder | atoms |
| [RtlCluster](../rtl/layout.kn) | atoms |
| RtlGlyph | glyphs |
| HitCaret or count followed by HitBox records | one reply per query |

A nonzero status returns only WrapReply with all counts zero. The
driver consumes the query bytes and skips their replies. Status 1
means unsupported text, 2 missing glyph or mirror, 3 unsupported
cluster, 4 unsupported font layout, 5 empty text or unavailable
line geometry. With flag 4 an empty field measures a synthetic space
and exposes one caret at byte zero without an editable cluster.
Bad headers, invalid UTF-8, invalid query coordinates or boundaries,
truncation, invalid font reads and exhausted budgets exit 2.
Already emitted layouts and earlier answers remain in the stream.

Coverage includes the [Arabic repertoire](../rtl/README.md), printable
ASCII, Arabic-Indic digits, U+060C, U+061B, U+061F, U+066A through
U+066C, selected mirrored symbols and LF. An Arabic letter may have
one supported mark and an optional joining control. Unsupported fields
include Hebrew, isolates, tabs and stacked marks. Latin accents require flag 8.
CRLF requires flag 4. Use the [hard break replay](../rtl_nav/README.md#hard-paragraph-breaks)
to check empty paragraphs and all five separator forms.
Both reviewed fonts lack Hebrew letters. The probe checks all 27
letters U+05D0 through U+05EA for missing glyphs.

Status 4 also covers an Inter substitution that combines editing
atoms, such as the arrow in `a=>b`, or an Inter run longer than 512
graphemes. The run limit bounds the font reader's compaction work
before wrapping. The field still has a 4096 byte limit. Other fonts
require a separate review. One paragraph base applies across all rows.
The path assumes weight 400, scale one, start alignment and ordinary
horizontal text. It leaves styling, independent paragraph bases,
justification, cross-row keyboard policy and rasterization to callers.

## Replay

Set `RUNE_ROOT` to the Rune source export with Inter Regular. Set
`RUNE_RTL_FACE` if the checked Arabic face is outside its default
location. From the repository root run the frozen tests with
`PYTHONPATH=. python3 -B -m rune.rtl_wrap.test_wrap`. For live
offline comparisons build the [bidi hit probe](../bidi_hit/README.md#verification)
at each pin with the updated [source](../bidi_hit/oracle.rs), then run

```sh
PYTHONPATH=. python3 -B -m rune.rtl_wrap.test_wrap \
  --rust17 "$REF17" --rust18 "$REF18" --stress
```

The probe measures Rune layouts, visual cluster origins, glyphs and
line metrics independently, then queries TextFlow, visual_step and
range_boxes. [cases.py](cases.py) repacks the Rust records and sends
only fonts, text, options and questions to Metal Lang. Exact checks include
signed zero, both wrap affinities, mixed runs, empty rows, overflowing
spaces, hits outside rows and both selection directions.

Both pins matched on x86-64 and emulated ARM64. Counts below apply
to each pin and CPU.

| Batch | Layouts | Rows | Carets | Hits | Directed selections |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original frozen | 260 | 750 | 4552 | 37177 | 22236 |
| Mixed frozen | 454 | 873 | 7176 | 51851 | 30072 |
| Original seeded | 300 | 819 | 6140 | 43352 | 36976 |
| Mixed seeded | 300 | 710 | 7360 | 46660 | 46868 |

Stress also compares all 10201 pairs from printable ASCII and six
Arabic separators after an Arabic prefix, then 3800 seeded fields.
13985 layouts match exactly. For one pair and 15 seeded fields Rune
assigned a nonzero advance to a grapheme without a separate glyph.
The test derives these cases from Rust and requires status 4 with
zero output counts.

Twenty-three strict laws cover repertoire, script inheritance, native
order, breaks, rounding and row bounds. Ten mutations fail with E34.
Removing Inter kerning or changing the aligned origin or content top
changes both layout and answers. Additional controls cover 20 malformed
requests, 19 fallback cases between valid calls, Hebrew, a truncated
skipped query, 4096 LFs, 2048 wrapped Arabic letters and the Inter
run bound. Font parsing, loops and floating-point geometry rely on replay.

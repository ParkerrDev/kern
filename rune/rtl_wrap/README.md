# Wrapped Arabic text and field geometry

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
   An overwide first cluster still occupies a row.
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

```kern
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
run. The newline highlight uses the original font metrics.

## Stream and fallback

Build with `./kern-cross build rune/rtl_wrap/wrap.kn --include rune --io --target x86_64 -o "$DIR/wrap"`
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
line geometry. Empty Rune text would require a synthetic space.
Bad headers, invalid UTF-8, invalid query coordinates or boundaries,
truncation, invalid font reads and exhausted budgets exit 2.
Already emitted layouts and earlier answers remain in the stream.

Coverage follows the [Arabic repertoire](../rtl/README.md), with
Western and Arabic-Indic digits, spaces, selected mirrored symbols,
one supported mark and an optional joining control. Use another
layout for Latin or Hebrew letters, isolates, CRLF, tabs, arbitrary
marks or other fonts. One paragraph base applies across all rows.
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
only fonts, text, options and questions to Kern. Exact checks include
signed zero, both wrap affinities, mixed runs, empty rows, overflowing
spaces, hits outside rows and both selection directions.

Per pin and CPU the frozen 260 layouts have 750 rows and 63965 queries.
The 300 seeded cases add 819 rows and 86468 queries. Both x86-64 and
emulated ARM64 matched. Thirteen strict laws cover the integer break,
rounding and slot decisions. Five mutations fail with E34. Changing
the aligned origin or content top changes both layout and answers.
Tests also cover 20 malformed requests, nine fallback cases, a short
skipped query, 4096 LFs and 2048 separately wrapped letters. Font
parsing, loops and floating-point geometry rely on differential tests.

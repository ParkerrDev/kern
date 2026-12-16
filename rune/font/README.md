# Font measurement

[font.kn](font.kn) measures left-to-right Latin text directly from static
TrueType files. The caller chooses which faces make up each family. The
task returns the selected face, unscaled vertical metrics, glyph IDs,
UTF-8 byte ranges and advances. It needs no font service or rasterizer.
Use [unicode.kn](unicode.kn) for [combining marks and ordered fallback](unicode.md).
It adds per-cluster face information and per-glyph positions in a separate
stream format. The interface below still describes font.kn.

## Shape and wrap

From the repository root, point RUNE_ROOT at the [pinned Rune checkout](../README.md).
The [example](wrap.py) builds both native tasks, measures a string and
prints exclusive byte ends for lines 40 pixels wide.

```sh
export RUNE_ROOT=$PWD/.research/rune
PYTHONPATH=. python3 -B rune/font/wrap.py \
  "$RUNE_ROOT/crates/rune/assets/Inter-Regular.ttf" 16 40 "a red kite"
# 6 10
```

Pass `--anywhere` to allow emergency breaks. Use `--arch aarch64` on a
native ARM64 host. For a persistent process build just the shaper with
`./metallang-cross build rune/font/font.kn --include rune/font --io --target x86_64 -o font`.
See [fixture.py](fixture.py) for record encoding and decoding.

## Native interface

The [layouts](layout.kn) use little-endian 32-bit words. Sizes and widths
in pixels are IEEE binary32 bits. All other fields are signed integers.

1. Send a face count from 1 to 8, then a byte length and the raw file bytes
   for each face. The combined limit is 8 MiB. Supply a fresh bank to a new
   process when the face set changes.
2. Send up to 131072 requests, each followed by 0 to 4096 UTF-8 bytes.
   In order the fields are zero-based first face, family face count,
   requested weight (1 to 1000), pixel size (1 to 1024), mono bit and
   text byte length. Weight selection follows CSS order using OS/2
   usWeightClass. Ties keep the first supplied face. Use a separate
   family range for each slant. Use mono only for fixed-cell faces.
3. Read seven words per response giving the selected index, units per em,
   hhea ascent, signed descent, line gap, sum of advances and cluster count.
   Multiply each vertical metric by pixels divided by units per em to scale it.
   The sum includes hanging spaces and spans hard breaks. It measures a run,
   not the maximum line width.
4. Read seven words per cluster giving start byte, exclusive end byte,
   glyph ID, pixel width, fixed-point advance, kind and soft break bit.
   The final three fields feed [greedy](../greedy) directly. Scale the line
   width by 16384 and round to nearest, ties to even. A positive atom end
   maps to the stop byte of the preceding cluster. Zero maps to byte zero.
   A ligature occupies one cluster. LF has glyph and advance zero and kind 2.
   ASCII spaces hang with kind 1. Ordinary clusters use kind 0 and allow
   a soft break after a space run or ASCII hyphen.

To embed this in another task, use the same includes as [font.kn](font.kn)
with your own stream driver. Load each face once in the order shown by
`font_load`. Fill `font_request[0]` and `font_text`, then call
`font_measure(faces)` with the loaded count. Read `font_metrics[0]` and
the first `count` entries of `font_clusters` before measuring again.
Bound the length before copying or calling.

## Coverage and limits

* The reader uses head, maxp, hhea, hmtx, OS/2 and Unicode cmap formats
  4 and 12. It checks reads against the current table. It does not validate
  outlines, checksums or unused OpenType records.
* The Latin default language, or DFLT, supplies calt and liga single
  substitutions, ligatures and format 3 chaining with one action at the
  first glyph. GPOS kern supports pair sets, class matrices and extensions
  with an x advance on the first glyph. Adjustments precede pixel scaling.
  Mono mode uses the primary cell for non-ASCII characters with Rune's
  fixed-point rounding and 0.001 pixel threshold.
* The accepted repertoire is printable ASCII, LF, U+00A0 through U+00FF
  except soft hyphen, and U+2013, U+2014, U+2018, U+2019, U+201C, U+201D,
  U+2022 and U+2026. Missing mappings fail with `missing glyph`.
  Unsupported text and malformed UTF-8 have separate errors. No system
  fallback, variable fonts, collections, legacy-only kern, bidi, combining
  marks, general script shaping, tracking, hinting or Unicode line breaking.
  Other optional OpenType features are ignored.
* Each face allows 128 tables and 16 lookups per selected layout table.
  Each run has a budget of two million lookup, matching and compaction
  steps. Invalid records, unsupported lookups and exhausted limits stop
  the stream with exit 2 before the current response. Previously completed
  responses remain valid.

## Verification

Run `PYTHONPATH=. python3 -B rune/font/test_font.py`. The [strict laws](rules.laws.kn)
cover table reads, repeated final horizontal metrics and weight selection.
The native tasks run on x86-64 and emulated ARM64. Seven synthetic requests
and 37 rejections per target need no external font. Set RUNE_ROOT to require
the hash-checked Inter files. Without it the test uses .research/rune when
present and reports skipped font comparisons otherwise.

The [Rust example](oracle.rs) records 32 shaped runs with four styles in
[reference.kn](reference.kn). Replay compares total width, glyph ID,
cluster end and advance bits. Ligature continuations are grouped with
their first glyph. The integration check sends 13 supported strings from
the greedy reference through both tasks at 11 widths and two wrap modes,
checking all 286 lists of line ends. The combining-mark case is a rejection.

To refresh, run the example as kern_font in crates/rune-text/examples at
Rune revision 6310d14246e7dc3955f74990ef5604388c18e086 with
`cargo run --locked --offline -p rune-text --no-default-features --features embedded-fonts --example kern_font`.
Compare stdout with reference.kn. No font binaries are distributed here.

# Combining marks and font fallback

[unicode.kn](unicode.kn) keeps a base and its marks together when choosing
a font. It emits one [greedy](../greedy) atom for the whole cluster, plus
the face, glyphs and offsets needed to draw it. The original
[font.kn](README.md) interface still rejects marks and missing glyphs.

## Example

From the repository root, set RUNE_ROOT to the pinned Rune checkout.
This example uses IBM Plex Mono first and Inter second. Plex covers
the marked x. Inter supplies the Greek letter. Neither covers the Han
character, so the task emits the primary face's missing glyph.

```sh
export RUNE_ROOT=$PWD/.research/rune
export example_dir=$(mktemp -d /var/tmp/rune-unicode.XXXXXXXX)
./metallang-cross build rune/font/unicode.kn --include rune/font --io \
  --target x86_64 -o "$example_dir/shape"
PYTHONPATH=. python3 -B - <<'PY'
import os
from pathlib import Path
from rune.font.unicode_fixture import bank, fonts, request, responses

faces = fonts(Path(os.environ["RUNE_ROOT"]))
data = bank(faces) + request("x\u0301Ω中", ((0, 1), (1, 3)))
(_, clusters, sources, glyphs), = responses([Path(os.environ["example_dir"]) / "shape"], data)
for cluster, source in zip(clusters, sources, strict=True):
    face, first, count, missing = source
    print(cluster[:2], face, [g[0] for g in glyphs[first:first+count]], missing)
PY
rm "$example_dir/shape"
rmdir "$example_dir"
```

The byte ranges are [0, 3), [3, 5) and [5, 8). The first cluster has two
glyphs, the second has one and only the third sets the missing flag.
Use `strict=1` to reject that request before emitting a response.

## Records

Use the same bank of one to eight faces and the same six-word request
header as [font.kn](README.md). The first face and count describe the
primary family. Insert the following signed little-endian 32-bit words
between that header and the text bytes.

| Field | Meaning |
| --- | --- |
| strict | 0 permits glyph zero for a missing unmarked scalar, 1 rejects it |
| extra | Number of additional families, from 0 through 7 |
| extra pairs | First face and count for each family in priority order |

Weight selection runs independently within each family. The task tries
those faces in order and takes the first covering the complete cluster.
It rejects an unresolved base with marks even in permissive mode. A missing
unmarked scalar uses glyph zero's own hmtx advance in the primary face.
A hard break has no glyphs and never sets the missing flag.

Read the primary [FontMetrics](layout.kn), including the sum of the shaped
advances and cluster count. Then read three consecutive arrays.

1. One FontCluster per cluster. The glyph field holds the first glyph.
   Pass the final three words to greedy at 16384 units per pixel.
2. One FontSource per cluster, with absolute face index, zero-based first
   glyph index, glyph count and missing bit. Sum the counts for the final
   array length.
3. One FontGlyph per glyph, with ID and three binary32 fields for advance,
   x offset and y offset. At the current pen draw at the offset, with
   positive y down, then add the advance to the pen. Attached marks have
   zero advance. The ranges in FontCluster always refer to the original
   UTF-8 bytes, even after composition.

The task accepts 4096 input bytes and up to seven marks per base. It
bounds glyph storage at 4096 entries and uses the original layout budget.
More than 16 selected mark lookups per face fails. Malformed data, invalid
family ranges and unsupported text stop the stream with exit 2.

## Embed in a task

Keep the original font includes through measure.kn. Add unicode_rules.kn
and compositions.kn to the pure prefix, the FontSource and FontGlyph
layouts from unicode.kn before the task, and unicode_storage.kn among
the task declarations. Include normalize.kn, marks.kn and runs.kn after
measure.kn. The stream drivers are unnecessary for an in-memory caller.

After loading a bank, set `font_face` to each valid index in turn and call
`unicode_mark_features()` once per face. For each request, select the
weight within each family using `font_select(bank_count)` and save the
resulting `font_face` in `unicode_faces[i]` in priority order. Select the
primary family last so font_request and font_metrics describe it.
Copy the run bytes to font_text, set the length, then call
`unicode_measure(bank_count, family_count, strict)`. As with the original
entry, read `font_metrics[0].count` clusters from font_clusters. The
parallel unicode_sources records and first unicode_used entries of
unicode_glyphs remain valid until the next request.

## What shapes

[normalize.kn](normalize.kn) orders the supported marks by combining
class and tries canonical composition when the face maps the result.
[compositions.py](compositions.py) derives 781 pairs from the Python
Unicode database for Latin, Greek and Cyrillic. The code handles
U+0300 through U+0314, U+031B, U+0323 through U+0333, U+0342 and U+0345.
A single leading mark is a zero-advance cluster. [marks.kn](marks.kn)
uses GPOS mark-to-base and mark-to-mark format 1 with coordinate anchors.
An unmapped attachment in a covered cluster leaves the mark at zero offset.

This is a bounded left-to-right subset. It also accepts selected punctuation
and Han scalars, including Extension B, for direct cmap lookup. It does
not implement general Unicode normalization, extended grapheme segmentation,
bidi, joining, Indic shaping, variation selectors, emoji sequences or
language-specific substitutions. The font reader uses the Latin default
or DFLT feature set. Greek and Cyrillic runs use cmap, composition and
the shared pair lookups. Runs split on face and script changes and around
uncomposed marks. Kerning and ligatures across those boundaries, general
mark filtering, mark-to-ligature attachment and wide mono cells remain
open. The host still supplies Unicode line opportunities beyond the
original space, hyphen and LF rules.

## Checks

Run `PYTHONPATH=. python3 -B rune/font/test_unicode.py`. Set RUNE_ROOT
to require hash-checked Inter and IBM Plex Mono assets. Synthetic checks
need no installed fonts. Each target runs the [strict laws](unicode_rules.laws.kn),
12 synthetic cases and 18 rejections. The full test also compares 48
[Rust runs](unicode_reference.kn) with both family orders, removes the
only complete face in a negative control and wraps the combining-mark
paragraph at 11 widths in both modes. Comparisons check face, glyph IDs,
cluster ends, advances and offsets, treating signed zeros as equal.
The laws cover fallback decisions and composition blocking, not the
entire parser or attachment algorithm.

To recapture at the [pinned revision](../README.md), use
[unicode_oracle.rs](unicode_oracle.rs) as the kern_unicode example in
rune-text, set RUNE_ASSETS to the absolute path of crates/rune/assets,
and run `cargo run --locked --offline -p rune-text --no-default-features --features embedded-fonts --example kern_unicode`.
Compare stdout with unicode_reference.kn. System font discovery is disabled.

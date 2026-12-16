# Unicode line breaks

[Linebreak](linebreak.kn) finds the soft wrap opportunities in UTF-8 text
and feeds them to [greedy](../greedy). The caller supplies the shaped atom
ends and widths. [Shape](shape.kn) is a runnable example that also measures
the text using [Rune's Unicode font task](../font/unicode.md). Both return
exclusive UTF-8 byte ends.

For example, give each character in `漢字、` a width of 1, with room for 2.
The byte ends of the atoms are 3, 6 and 9. Regular wrapping returns 3 and
9, keeping the comma with the second character. With `a-1`, the hyphen
allows a break. With `-1`, it acts as a minus sign.

## Embed in a task

Follow the includes in [linebreak.kn](linebreak.kn), omitting the stream
driver and its request and count buffers. Use the Rune directory as the
include root. Load the whole paragraph into `lb_text`, including spaces
and line separators. Run analysis across style changes.

* `lb_analyze(size)` returns the scalar count. At scalar index `i`,
  `lb_chars[i].start` is the byte offset and `lb_flags[i]` is 1 for a
  soft opportunity **before** this scalar. The first flag is always 0.
  The result is -1 for adjacent complex-context classes requiring a
  dictionary. In that case discard the scratch buffers and use a host
  segmenter. Invalid UTF-8 and excessive size fail the task.
* To wrap, set each `lb_atoms[i].end` to its exclusive byte end and
  `.advance` to its nonnegative width. Call
  `lb_paragraph(size,count,width,anywhere)` once. Read that many
  `lb_ends[i].stop` fields. An empty paragraph returns one zero.
  A final hard break repeats the last byte end for the empty line.
  This entry rejects dictionary runs.
* To reuse the opportunities, call `lb_analyze` once. On success call
  `lb_project(size,scalar_count,atom_count)` using that same text and
  the populated atoms. Each atom now has a greedy `lb_softs[i]` and
  `lb_kinds[i]`. Pass them to `greedy_mark` and `greedy_break` or call
  `lb_wrap(atom_count,width,anywhere,size)` for each new width.
  Keep the buffers unchanged until all widths have been resolved.

The caller groups graphemes and ligatures that must stay intact. Only
the flag at an atom's first scalar can permit a regular break. Emergency
wrapping (`anywhere = 1`) may break between supplied atoms. It still
prefers a regular break. Scalar-aligned ends alone cannot ensure that
grapheme clusters are intact.

## Stream

Build from the repository root with
`./metallang-cross build rune/linebreak/linebreak.kn --include rune --io --target x86_64 -o linebreak`.
All integers are little-endian signed 32-bit words.

1. Send `size, count, width, anywhere`, then exactly `size` UTF-8 bytes.
2. For analysis only use `count = -1` and zero width and mode. Read
   the scalar count followed by one **byte** per soft flag.
3. For wrapping send `count` pairs of `end, advance` after the text.
   Read the line count followed by one integer byte end per line.

Each stream accepts up to 65536 requests, each with at most 65536 bytes
and 65536 atoms. Ends must strictly increase on scalar boundaries and
cover all bytes. CRLF must be a single atom. Every other hard break must
occupy its own atom. Width and advances use the same units. Widths must
be nonnegative and the emergency flag must be 0 or 1. Invalid input,
truncation, excessive counts and dictionary runs exit 2 before the
current answer. Prior answers remain valid.

For [shape.kn](shape.kn), build with the same flags. Start with the
[font bank](../font), then send a FontRequest, the width in 16384ths of a
pixel, the emergency flag and the UTF-8 bytes. This example uses one family,
the glyph-zero policy and the font task's 4096-byte shaping limit.
Shaping support is narrower than segmentation. Externally shaped atoms
can use the full linebreak task.

## What determines a break

The [scanner](scan.kn) uses ICU4X's strict V1 line data and lookahead,
including combining marks, joiners, spaces, punctuation, regional
indicators and emoji modifiers. The [overrides](rules.kn) apply Rune's
Parley Chromium behavior for ASCII pairs, spaces before punctuation and
hyphen-digit context. CR, LF, CRLF, U+2028 and U+2029 force a line.
VT, FF and NEL suppress neighboring soft breaks but Rune lays them out
as controls. Space, tab and U+3000 hang. NBSP does not.

This covers plain greedy paragraphs. Dictionary segmentation, language
tailoring, discretionary hyphen insertion, partial hanging within an atom,
mixed wrapping policies, inline objects, bidi layout, pretty wrapping
and ellipsis remain with the host. The task uses integer advances. A
host rounding fractional glyphs differently may move a close fit.

## Checks and sources

Run `PYTHONPATH=. python3 -B rune/linebreak/test_linebreak.py` from the
root with kern-cross, Z3 and qemu-aarch64-static. Set `RUNE_ROOT` to a
local [pinned Rune tree](../upstream.json) for the additional Inter
comparison. Each Linux target checks the following.

* Nine [strict laws](rules.laws.kn) cover the pure decisions. Task loops,
  table lookup and I/O use differential checks.
* 122867 scalar flags across 43581 strings match a frozen digest from
  Rune's Parley analyzer. Cases include every ASCII pair, property edges,
  combinations of classes, punctuation, spaces, hyphens, zero width
  characters, combining sequences, CJK, Hangul, flags and emoji.
* [Frozen layouts](reference.kn) compare 58 paragraphs at nine widths
  in each wrap mode with Rune's actual line ends. The fixture uses Inter
  at 16 pixels and scale one, system fonts and pretty wrapping off.
  Advances are exact in 1024ths of a pixel. Empty text maps Rune's one
  placeholder byte to zero. Eight extra cases and 26 rejections cover
  the limits and invalid streams.
* With the local fonts, 450 of those layouts also go through native
  measurement. A marked Han glyph missing from Inter and an unsupported
  emoji are checked as shaping errors.

Build [oracle.rs](oracle.rs) as a rune-text example at the pin with
`--locked --offline --no-default-features --features embedded-fonts`.
Run `PYTHONPATH=. python3 -B rune/linebreak/cases.py path/to/example`.
It checks [the data](data.kn), flags and layouts. The V1 properties,
transitions and mandatory classes are identical with icu_segmenter
2.3.0 and 2.4.0. [generate.py](generate.py) takes the example and an
output path. It verifies the data hash, stores scalar change points
as `64 * scalar + class`, handles Hangul syllables arithmetically and
packs seven transition bytes per word. See [NOTICE](NOTICE).

For longer sequences run
`PYTHONPATH=. python3 -B rune/linebreak/corpus.py path/to/icu_segmenter-2.4.0/tests/testdata path/to/example`.
This compares 533027 flags using 29602 local ICU test strings and
24576 seeded mixtures. The expected answers are Rune's tailored flags.
The test reads the input strings only and makes no claim of untailored
Unicode conformance.

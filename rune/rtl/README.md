# Mirroring and Arabic joining

A beh followed by a second beh has an initial and a final form. In
Noto Sans Arabic each has a base and a separately positioned dot. Add
a kasra and it can attach to the dot. Keep all those glyphs on one
grapheme for editing. A zero width non-joiner stops the connection
without adding a visible space.

[rtl.kn](rtl.kn) shapes one unwrapped plain paragraph. It shares the
[grapheme scanner](../grapheme), [visual runs](../bidi), and TrueType
readers from [font](../font). All existing entry points stay unchanged.
The driver reads the caller's font bytes. It never scans installed faces.

## Use the result

Load two static regular TrueType faces in order, Arabic then symbol
fallback. The checked pair is Noto Sans Arabic Regular and Inter Regular.
Use the exact digests in [capture.py](capture.py) and
[fixture.py](../font/fixture.py) for reproducible results. Validate the
faces before embedding. The Arabic script check compares lookup kinds,
flags and counts. It cannot certify a different font with matching
structure. Treat new or updated faces as unverified until replayed.

Follow the includes in [rtl.kn](rtl.kn). Load the bank once with
`rt_load()` or use the equivalent initialization on caller-owned bytes.
Reuse each shared font and bidi buffer once. Keep the two face slots
and their tables valid for the entire batch. Copy the original bytes
to `gb_text`, then call `rt_shape(size,mode,version,pixels)`. Modes
0, 1 and 2 mean auto, LTR and RTL. Use Unicode profile 17 or 18.
Check the returned status before reading any output.

| Status | Meaning |
| --- | --- |
| 0 | Consume the two counts in `rt_result[0]`. |
| 1 | Outside the supported paragraph repertoire. |
| 2 | Missing scalar or mirror, or the symbol requires font-specific mirroring. |
| 3 | Unsupported mark or control sequence. |
| 4 | Unsupported Arabic layout profile, substitution or attachment. |

On a nonzero status both counts are zero. Reshape the whole paragraph
with a fuller shaper. Joining context can cross a fallback seam.
Malformed input, invalid table reads and exhausted budgets stop the
task with exit 2. This reader is for trusted, reviewed fonts.

`rt_clusters` is in visual order. Each entry gives the original UTF-8
[start,stop), direction parity, face index, advance and glyph count.
Consume that many consecutive `rt_glyphs` at the current pen. Draw the
face-local glyph at (pen+x, baseline+y), then add its width to the pen.
Positive y is down. Widths and offsets are IEEE binary32 bits. Use the
cluster advance only once. The byte ranges preserve graphemes even
when the font decomposes a letter or substitutes a joining form.

To reuse [bidi_hit](../bidi_hit), sort clusters by start and copy each
`stop,width` to the corresponding `bh_atoms` record. Supply one measured
line with the full advance and the caller's vertical metrics. Then call
`bh_prepare(size,mode,version,rt_result[0].clusters,1)` before any hits.
The [integration test](test_rtl.py) exercises this path. Keep the
original text. Never offset a caret by the number of glyphs.

## Wire example

Build from the repository root and run the example with both faces
available locally.

```sh
export DIR=$(mktemp -d)
./metallang-cross build rune/rtl/rtl.kn --target x86_64 --include rune --io -o "$DIR/rtl"
export PYTHONPATH=$PWD
export RUNE_RTL_FACE=/usr/share/fonts/noto/NotoSansArabic-Regular.ttf
export RUNE_ROOT=/path/to/rune
python3 - <<'PY'
import os, struct
from rune.rtl.capture import replay
row, = replay([os.path.join(os.environ["DIR"], "rtl")], [("(سَلام) ١٢", 0, 16)], 17)
status, count, glyphs = struct.unpack_from("<3I", row)
assert status == 0
for start, end, rtl, face, width, n in struct.iter_unpack("<4IfI", row[12:12+24*count]):
    print(start, end, rtl, face, width, n)
PY
```

All headers are little-endian 32-bit words. Send 2, then the byte size
and bytes of each face, up to 8 MiB combined. Each request has
`size,mode,version,pixels` and 1 to 4096 UTF-8 bytes. Integer sizes
range from 1 to 1024 pixels. Read `status,clusters,glyphs` followed by
the two arrays in [layout.kn](layout.kn). Limits are 65536 requests,
4096 clusters, 16384 glyphs and 524288 lookup steps per paragraph.

## Coverage

* [mirror.kn](mirror.kn) searches 554 mirrored scalars from the common
  ICU data. For an ordinary scalar `rt_target` returns zero. There are
  428 replacements and 126 entries returning -1 for font-specific
  handling. Use `rt_symbol(c,rt_target(c),level%2)` after resolving
  levels. Choose a face for the original character first, then require
  the mirrored scalar in that face. The extra Unicode 18 mappings are
  outside this profile. Data attribution is in [NOTICE](NOTICE).
* Accept U+0621 through U+063A and U+0641 through U+064A, one optional
  U+064B through U+0652 mark, then one optional U+200C or U+200D.
  A single leading control can precede a letter. Join in logical order
  across the mark. Also accept ordinary spaces, ASCII and Arabic-Indic
  digits and covered mirror symbols. Mathematical operators U+2200
  through U+22FF can require extra spacing and are restricted to single
  graphemes.
* The [Arabic script reader](script.kn) selects the default language.
  [Glyph processing](glyph.kn) handles the relevant single and double
  outputs of ccmp and positional forms, adjacent context in rlig
  including lam with alef, pair positioning, base and mark anchors.
  The shaper skips lookup branches outside this repertoire. It does
  not implement general OpenType shaping, arbitrary mark stacks,
  tatweel, language alternates, Hebrew or Latin shaping, other Arabic
  alphabets, variable fonts, arbitrary ligatures, normalization,
  multiline shaping, line metrics, rasterization or fallback itemization.

## Reproduce

With the environment above run `python3 -m rune.rtl.test_rtl`.
The frozen results are digests of records captured by
[oracle.rs](oracle.rs). For a new capture, copy the probe to
`crates/rune-text/examples/kern_rtl.rs` in a disposable export of the
locked Rune source at 6310d14246e7dc3955f74990ef5604388c18e086.
Set `RUNE_ASSETS` to its absolute `crates/rune/assets` directory and
`RUNE_RTL_FACE` to the absolute Arabic font path. From that export run

```sh
cargo build --locked --offline -p rune-text --no-default-features --features embedded-fonts --example kern_rtl
```

Back in Metal Lang, pass `--rust17 /path/to/kern_rtl --stress`. The optional
`--rust18` accepts an independently built probe with the newer ICU
properties. Both probes disable system discovery. Each checks its
own property digest and reproduces [data.kn](data.kn). The layout
oracle uses Rune's rich layout and reads actual visual clusters,
face bytes, glyph IDs, advances and offsets. It receives no Metal Lang data.

Per profile and CPU the default comparison covers 36 singletons, 1296
pairs, 10368 marked pairs, 2592 internal controls, 432 edge controls,
252 layouts and 48 supported single-symbol cases. Of 1108 directional
symbol requests 1060 require fallback with these faces. The stress
comparison adds all 46656 letter triples and 3000 seeded mixed layouts.
The suite runs x86-64 and emulated ARM64. It checks 338 caret and hit
queries per profile, 15 malformed or truncated cases, 21 explicit
fallback examples, two missing-table controls and both maximum lengths.
Twelve strict laws cover integer decisions. Four mutants must fail with
E34. Two more change a mark offset and a joining form in the task.
The OpenType loops, I/O and binary32 results rely on replay.

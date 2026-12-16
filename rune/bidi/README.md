# Bidirectional paragraphs

Use this opt-in path to get **logical UTF-8 ranges in visual order**. For
example, the bytes of `abc אבג 123` stay in the original buffer. With
automatic direction the runs on one line are as follows.

| Visual slot | Atom indices | Byte range | Level | Walk |
| --- | --- | --- | --- | --- |
| 0 | [0,4) | [0,4) | 0 | forward |
| 1 | [8,11) | [11,14) | 2 | forward |
| 2 | [4,8) | [4,11) | 1 | backward |

The number stays in reading order. An odd level reverses the **order of
atoms**. Never reverse bytes or scalars within an atom.

## Integrate

Follow [bidi.kn](bidi.kn) for include order. Keep the [grapheme](../grapheme)
imports, scanner and scratch buffers once per task. Omit `BidiRequest`,
`bd_req` and the stream main. Add [storage.kn](storage.kn) and the four
procedure files after the scanner's dependencies.

1. Put up to 65536 valid UTF-8 bytes in `gb_text`. Call
   `bd_analyze(size,mode,version)`. Mode 0 infers the base from the first
   strong character outside isolates. Mode 1 forces LTR, 2 forces RTL.
   Version 17 or 18 selects the pinned grapheme and bracket data.
2. Read `bd_size[0].base`, `.scalars` and `.atoms`. Each
   `bd_levels[i].level` describes one logical scalar. Each `bd_atoms[i]`
   has inclusive byte `start`, exclusive byte `stop` and the first
   scalar's resolved `level`. These are extended graphemes, independent
   of the font. Supply the scalar levels to a direction-aware shaper
   before measuring and breaking lines.
3. Fill `bd_lines[row].stop` with each measured, untrimmed byte end.
   Call `bd_order(lines)`. Reuse the analysis when only the wraps
   change. Call it again after changing text, direction, version or
   reusing the shared buffers.
4. Read `bd_size[0].runs` entries of `bd_runs` in increasing order. Each
   `row` is zero-based. `first` and `last` delimit a half-open logical
   atom range. `bd_index` maps a visual offset to a logical atom or
   returns -1 for invalid arguments.

For example, to get the first cluster on the left of a nonempty,
unwrapped paragraph after copying its bytes, use this inside the task.

```metallang
  bd_analyze(size,0,17);
  bd_lines[0].stop = size;
  bd_order(1);
  let i = bd_index(bd_runs[0].first,bd_runs[0].last,bd_runs[0].level,0);
  let start = bd_atoms[i].start;
  let stop = bd_atoms[i].stop;
```

**One call has one paragraph base**, as in one Parley analysis. A
paragraph separator resets the embedding stack. To infer independent
bases, submit separate slices and add their starting offsets back.
Keep the whole paragraph together across soft wraps. The resolver
applies L1 to separators and trailing paragraph whitespace. Parley
0.12 does not reset whitespace again at each soft end.

Use one line ending at zero for empty text. Ends must increase, land
between graphemes and cover the input. CR, LF, CRLF, U+2028 and U+2029
end a line. An optional repeated final end represents the empty row
after such a break. Empty rows contribute no runs. Other break policy
belongs to the caller. The limits are 65536 atoms and 65537 lines.
Explicit levels above 125 fail. The highest implicit level is 126.
Stack depth 63 stops further bracket pairing in that sequence, as in
Parley. Unmatched controls are accepted. Across separators they can
make isolating sequences share suffixes. Reject more than 262144
sequence visits per analysis.

The runs group adjacent equal levels on one line. Font, style and
script changes can subdivide them. A grapheme can contain several
levels. All scalar levels remain available, and this walk keeps such
a grapheme whole. Align shaping clusters with the runs before painting.
This path does not join Arabic letters, select mirrored glyphs, apply
OpenType features, position marks, resolve ligatures, or compute bidi
caret affinity, hit testing or selection rectangles. The separate
[visual navigation](../visual) path still assumes increasing logical x.

## Replay

The stream driver accepts up to 65536 requests. Integers are signed
little-endian i32. Send byte count, mode, version, line count, the
original bytes and the line ends. The reply has base, scalar count,
atom count and run count, then scalar levels, atom triples
(start, stop, level) and run tuples (row, first, last, level).
A rejected request exits 2 before its reply. Earlier replies remain.

Run `PYTHONPATH=. python3 -B rune/bidi/test_bidi.py` with kern-cross,
the strict solver and qemu-aarch64-static available. Build
[oracle.rs](oracle.rs) as `crates/rune-text/examples/kern_bidi.rs` in a
disposable export of Rune 6310d14246e7dc3955f74990ef5604388c18e086
using the locked dependencies.

```sh
cargo build --locked --offline -p rune-text --no-default-features \
  --features embedded-fonts --example kern_bidi
```

Pass that executable as `--rust17` and the corresponding build with
unicode-segmentation 1.14.0 and ICU4X 2.4.0 as `--rust18`. The first
profile uses 1.13.3 and 2.3.0. Both use parley_data 0.12.0 for classes.
The probe's `--data` reads all Unicode scalars. With both executables
the suite also regenerates and compares [data.kn](data.kn) in memory.
See [NOTICE](NOTICE) for sources.

The independent capture reads Parley Analyzer levels and
unicode-segmentation grapheme starts. For 35 samples, three directions
and three widths, it also walks Rune TextSystem's actual line runs and
visual clusters with embedded Inter at 16 px, scale one, system fonts
and pretty wrapping off. [wraps.kn](wraps.kn) freezes the measured ends.
The test compares each visual cluster's byte interval and direction
across 315 layouts and 534 lines per profile. It validates full coverage,
maximal logical runs and grapheme integrity on all inputs. Ten strict
laws cover embedding increments, neutral direction, implicit levels and
visual indices. Four deliberate mutations must fail with E34. The laws
do not prove the task loops, Unicode data or layout engine.

The default replay checks 7601 paragraphs per profile plus 12 controls
and 27 rejections per CPU. Add `--stress` with either or both probes
to compare 20000 additional paragraphs per supplied profile. These mix
separators, isolates, overrides, embeddings, marks, numbers and neutrals.
A regression with an unmatched isolate before a newline checks the
next same-level run beginning with a pop directional isolate (PDI).
The original stack-only pairing missed this case.

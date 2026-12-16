# Rune caret and selection offsets

[display_offset](offsets.kn) maps a byte position through one change between
stored and displayed text. The four literal bytes `\x00` in `a\x00b` can
appear as `NUL` in `aNULb`. A click at display byte 2 lands at model byte 1,
while a click at display byte 3 lands at model byte 5.

```metal
fn main(position) = display_offset(6, 1, 5, 3, position, 4)
```

Call `display_offset(size, start, stop, shown, position, mode)` with the
model length, a half-open model span `start..stop`, and the number of bytes
drawn for it. Use `shown = 0` to conceal a range or `start = stop` to insert
composition text. Positions past the input length clamp to its end.
Negative inputs, invalid spans, unknown modes and display lengths exceeding
signed 64-bit range return `-1`.

| Mode | Input | Result at an ambiguous position |
| --- | --- | --- |
| 0 | Model | Leading display edge |
| 1 | Model | Trailing display edge |
| 2 | Display | Leading model edge |
| 3 | Display | Trailing model edge, also used for a forward step |
| 4 | Display | Nearest edge by byte distance, ties trailing |
| 5 | Display | Backward step to the leading edge inside a replacement, trailing at a hidden boundary |

Use modes 0 and 1 on the lower and upper endpoints of a nonempty selection.
For example, selecting bytes `2..4` in the model above highlights `1..4`
in the display. The motion modes map a proposed position after a step.
The caller finds the next or previous grapheme.

## Scope and checks

This ports the single-span rules from Rune's
[DisplayMap](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display_map/offsets.rs).
All offsets count UTF-8 bytes. The caller validates text, normalizes spans and
supplies scalar boundaries for slicing. A byte inside a literal multibyte
character can remain inside it. UTF-16 conversion, grapheme segmentation,
shaping, bidirectional layout and multi-span lookup are outside this function.

Run `python3 -B rune/text/test_text.py` from the repository root with
`metallang-cross`, Z3 and `qemu-aarch64-static`. The test appends [main.kn](main.kn),
checks six [strict laws](offsets.laws.kn) and runs 284 checks per architecture.
The vectors cover Rune's [concealed and replacement offsets](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display_map/tests.rs#L46-L116)
and [nearest and directional stepping](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/display_map/tests.rs#L308-L375).
The harness also chains individual calls for separated hidden markers and
touching replacements. The laws cover one normalized span per call.

## Hits in displayed text

Include `hit_rules.kn` before the task and `hit.kn` after the task buffers.
The caller supplies validated UTF-8 in `ar` and a `hit_ranges` byte buffer.
Positions are relative to the displayed run, including any inline padding.

* `text_edge(s,n,at)` checks whether the offset lies on a scalar boundary
  in the run starting at `s` with length `n`. The end is a valid caret.
* `text_caret(s,n,at,trailing)` advances by the number of scalars reported
  by a shaping engine. It returns one plus the byte offset, clamped at
  the end, or zero for an invalid starting boundary or negative count.
* `text_span(count,at)` finds a glyph's link. Store sorted, nonempty,
  disjoint ranges as pairs of little-endian u32 values. Each end is
  exclusive. Check the glyph boundary with `text_edge` first. The search
  returns a one-based ordinal or zero in a gap.

Run `python3 -B -m rune.text.test_hit` from the repository root. The strict
laws check UTF-8 leading widths and the shrinking interval at each search
step. The executable tests cover gaps, split scalars, oversize counts and
the full index on both targets. Layout, clipping and glyph selection are
the caller's responsibility.

[TextHit.lean](../../proofs/TextHit.lean) proves that the search preserves
any matching interval, returns its ordinal and returns zero exactly in
gaps. The proof assumes valid ranges and exact integer loads. Run
`lean -j1 -DwarningAsError=true proofs/TextHit.lean` to check the model.

[TextCaret.lean](../../proofs/TextCaret.lean) proves that the boundary
check accepts exactly the scalar starts and the end of a validated run.
From any such position, moving by a nonnegative scalar count reaches the
requested boundary or stops at the end. The model assumes valid storage,
natural offsets and exact byte reads. Check it with
`lean -j1 -DwarningAsError=true proofs/TextCaret.lean`.

The [executable replay](test_hit.py) compares 288,099 replies per build
with independent byte offsets and interval lookups. It covers every legal
UTF-8 leading byte, split scalars, empty slices, signed argument limits,
touching ranges and endpoints across the high bit of a 32-bit word.

For Wasm, include [hit_stream.kn](hit_stream.kn) inside the task before
[hit.kn](hit.kn) in place of the two file-level functions. Wasm streams
require standalone procedures. Run `python3 -B -m rune.text.test_hit --wasm`
to compare the same replies in Node through the Metal SDK, alongside the
direct and optimized builds on x86-64 Linux and emulated Arm64 Linux.
The strict laws apply to the pure functions. The caret proof shows that
both width formulas agree. The tests exercise the compiled procedures,
which are outside the Lean model.

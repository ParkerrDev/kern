# Rune caret and selection offsets

[display_offset](offsets.kn) maps a byte position through one change between
stored and displayed text. The four literal bytes `\x00` in `a\x00b` can
appear as `NUL` in `aNULb`. A click at display byte 2 lands at model byte 1,
while a click at display byte 3 lands at model byte 5.

```metallang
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

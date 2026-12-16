# Place the start of a window within a cache line

Six [losses to Clang C](split_results.md#all-slower-results) share an alignment. Metal Lang starts its two buffers 16 bytes into a 64-byte line. Starting a record at index 25 or 32 puts its third word in the next line. Clang's original buffers begin on a line boundary. The [original loop](window_comparisons.py) applies the same index to both.

## What to compare

The [source variants](window_padding.py) reserve up to 64 extra bytes per operand. Choose a multiple of 16 before the existing input copies so the first active window starts at the requested offset modulo 16 within a 64-byte line. For an operand at byte 16, Metal Lang uses `48-bit(start,48)`. A start of 1 still produces an unaligned load. All programs copy the entire original operands once, including bytes before the first active window. The two operands remain separate. The legal input lengths and wire format are unchanged.

On this build the Metal Lang buffers start at byte 16. C requests 64-byte storage alignment. Rust accounts for the actual allocation address using `align_offset`. For strides divisible by 64 every window starts in the first 16 positions. Other strides rotate through the line. Verify the emitted addresses separately.

This is a source placement experiment. Keep the compiler fixed at `d9ff6b2` for both Metal Lang programs. Build all four original programs plus all four adjusted programs. Keep the [original executable pins](split_hints.py) and the existing compiler flags. Compare the padded Metal Lang implementation against its original, each original external program and each padded external program. Also report the before and after change for each external toolchain. A joint win requires beating all six external programs. A loss to any of them counts as a joint loss. Everything else stays unresolved.

## Controls

Exploratory measurements on this host included changes to buffer placement, prefetch distance, unrolling and placement based on the start. Aligning both bases alone can shift losses to other starts. Separating the bases can hurt previously fast layouts. Unrolling and changing the distance did not close the gap in those pilots. An exploratory padding rule changed the requested alignment modulo 16 and was discarded. Pilots inform this design and do not count toward the decisions below.

The [runner](padding_runs.py) fixes the seeds and input groups. The [checks](test_padding.py) compare the earlier packets, the answer bytes, the arithmetic and the launch schedules. Use 200 inputs.

| Group | Inputs | Work |
| --- | ---: | --- |
| small, medium, large, long | 64 | All earlier short and long records, grouped by width |
| records | 16 | Earlier stride and placement cases from the input study |
| windows | 16 | Earlier windows, including overlap and full equality |
| low, high | 40 | All eight operations from the input study, five sizes each |
| line0 through line3 | 64 | One fresh record sequence at all 64 starts |

Use width 279 and stride 320 for the new sequence. Every first mismatch is in bytes 16 through 23. Balance the sign and lane, reverse the order on the next byte, and use the same input length with complementary trailing padding at all starts. The four groups partition starts by residue modulo four. The [preflight](test_padding.py) also covers the other 216 previous layouts, full buffers and malformed inputs.

## Decision rule

**Launch through exit is primary.** Input placement is part of preparation. Report the marker clock on the same observations, including the start handshake. Keep both timings even when they disagree. Each of two schedules per group uses five warmup blocks and 240 measured blocks for each input. Each block includes all eight programs once. Check status, markers and the full reply on every launch. Keep every sample and the host warnings.

For measured blocks, randomly label the eight columns of a balanced Latin square, repeat with 30 independently drawn labelings and shuffle the 240 rows per input. Each program appears 30 times in each position. Each program comes before every peer 120 times and immediately before it 30 times. This balances positions and adjacent pairs within a block. It does not enumerate all 40,320 orders or balance neighbors across block boundaries.

Use the existing [paired estimator](two_fields.py) independently for each group, clock and schedule. All ten comparisons per input belong to the same family. Take the envelope of simultaneous 95% bootstrap intervals over resampling single blocks and groups of six. A win requires both upper limits and both order medians in each schedule below one. A loss requires both lower limits and the order medians above one. Report all losses, ties and open results. Shared-host observations carry no independent acceptance score.

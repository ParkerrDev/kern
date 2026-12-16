# How far ahead should Metal Lang prefetch?

The [previous experiment](prefix_hints.md) found a regression on 981-byte records spaced 1,024 bytes apart. Short exploratory runs varied width, stride, position, hint instruction and lookahead. We selected 16 strides for a full comparison against 24. The new [compiler change](history/lookahead.patch) changes the multiplier in one x86-64 instruction. Both versions keep the same loop layout, bounds check and four hints for bytes 0 and 23. No stride or benchmark receives special handling.

This protocol fixes the new cases, seeds, builds and estimator before timing the two new groups. Measurement on familiar inputs may already be in progress. The new cases are local checks on a machine used for exploration. They cannot establish independent acceptance.

## Builds

Use Metal Lang `52b1895` for both builds, applying the patch only to the candidate. Use the same [generated comparison sources](window_comparisons.py) as the previous study. The [runner](lookahead.py) checks these five prepared executable SHA-256 digests before timing.

| Program | SHA-256 |
| --- | --- |
| Slop, 16 strides | `fd10c49671bc589a35da0f497424cd4001e01df2e67cf4c03f36f9f13bad63fb` |
| Slop, 24 strides | `1a3bd41c7ceade139d7b38dd08bd38e5cb91b4310135071dcc1698c8815ff909` |
| GCC C | `c5dd31f7bdc18bf52eac59a993759fdb4a5dbf27ade9cf3c62031889722bd552` |
| Clang C | `fdaf5b41fc9bd92f702dc80827d8a4acd75fe314a7f2ca0b87701fd7de7e849f` |
| Rust | `6865447949adb8e667c705316bd789bc225d2e30cd671a1e48338fb393b5d054` |

## Inputs

Use every existing input that entered the compact loop in the local instruction traces. Check coverage by tracing all 400 record inputs again on both versions. Keep the other 280 and the separate field controls outside these timing counts. Include every case from each of the two new groups, whatever the results.

| Group | Cases | Contents | Seeds |
| --- | ---: | --- | --- |
| stride | 32 | [Fixed and rotating starts](stride_lines.md), including the regression | 56411563, 86248289 |
| early | 24 | 16 packed cases and eight alternating positions | 90148057, 81990301 |
| sweep | 64 | [Every starting position](line_sweep.md) at stride 640 | 25912151, 15675901 |
| near | 48 | Strides 1,008, 1,024, 1,040 and 1,088 | 73040831, 98565059 |
| far | 48 | Strides 2,032, 2,048, 2,064 and 2,112 | 30343547, 12346549 |

Each new group crosses four record widths (151, 437, 701 and 989), three starts (5, 27 and 41) and four strides. The starts place the first Metal Lang prefix wholly within one 64-byte line, across two lines only if it needs the third word, or across two lines on the first load. Steps 16 bytes either side of the center rotate that placement. The center and the stride 64 bytes above it keep it fixed.

Hold the ordered record pairs and replies constant for each width within a group. There are 960 pairs per near case and 384 per far case. In each of four interleaved groups all 24 first mismatch positions and both signs occur equally often. The next byte favors the other side. The [tests](test_lookahead.py) decode the packets and compute every reply. Packet sizes and the memory footprint vary across strides. Estimate ratios within each input.

## Decision rule

The clock between markers, including the start handshake, is primary. Report process launch through exit separately for the same runs. Each seed has five warmup blocks and 240 measured blocks per input. Each permutation of the five programs appears twice after warmup. Check status and every reply and retain all host observations.

The [paired estimator](two_fields.py) takes the geometric mean of ratios. Form simultaneous 95% bootstrap intervals across the cases and four peers within each group, clock and schedule. Use the envelope of intervals from single blocks and groups of six consecutive blocks. Faster requires both upper limits and both launch-order medians below one in both schedules. Slower requires the corresponding lower limits and medians above one. Leave the rest unresolved. Report every regression against the 24-stride build, each external loss and the result on the original regression. A joint win requires beating all three external builds.

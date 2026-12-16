# Moving between cache lines in consecutive comparisons

This protocol fixes 32 additional cases and the executable hashes before collecting their timings. The [earlier offset sweep](line_sweep.md) moves a complete input by one byte at a time. Within any one of those inputs, the stride is always a multiple of 64. A real scan can instead visit two or four different positions within a line. We want to know whether the new hints help in that setting.

We chose the candidate after exploratory timings on the earlier layouts. The new comparisons supplement the original 304 inputs, the 64 starting offsets and the field controls. They are a local follow-up on the same laptop. They provide no independent acceptance verdict.

## Work

The [generator](stride_lines.py) uses widths 143, 246, 341, 460, 599, 694, 849 and 981 bytes. For each width, round up to a multiple of 64 and add 0, 16, 32 or 48 bytes to get the stride. The first record starts at (7 + 13 times the width index) modulo 64, numbering the widths from zero.

All four layouts of one width use identical ordered records and require identical answers. Each of four interleaved groups contains equal counts for each combination of first mismatch at byte 0 through 23 and either comparison sign. The very next byte favors the other side. The [tests](test_stride_lines.py) decode every request, reconstruct the ordered records, compute the answer independently and check the launch balance.

The number of records is the largest multiple of 192 fitting complete strides at the largest spacing after reserving the start offset in a 1 MiB buffer. We omit the trailing gap after the last record. Packet length and working set therefore vary with stride. Compare programs **within each input**. A difference between two strides cannot isolate the cost of line crossings.

## Fixed programs

Start from Metal Lang `1e39d92`. The [candidate change](history/stride_lines.patch) touches only the x86-64 comparison loop. Metal Lang 1e39d92 hints the start of each operand 16 strides ahead. The candidate issues `prefetchnta` for bytes 0 and 23 on both sides 24 strides ahead. The guard excludes a future record past the last permitted start. The hint need not fetch anything. The actual loads, selection and comparison stay the same.

| Prepared program | SHA-256 |
| --- | --- |
| Slop candidate | `1a3bd41c7ceade139d7b38dd08bd38e5cb91b4310135071dcc1698c8815ff909` |
| Slop 1e39d92 | `efbd3daf35610263852d829c26d45111447c47a26012eccb26f842f4699eee5c` |
| GCC C | `c5dd31f7bdc18bf52eac59a993759fdb4a5dbf27ade9cf3c62031889722bd552` |
| Clang C | `fdaf5b41fc9bd92f702dc80827d8a4acd75fe314a7f2ca0b87701fd7de7e849f` |
| Rust | `6865447949adb8e667c705316bd789bc225d2e30cd671a1e48338fb393b5d054` |

Use the five prepared executables from the [window study](argument_windows.py) without rebuilding them between studies. From the candidate tree with the generator present, run `python3 -B -m evaluation.micro.stride_lines "$out" --collect "$CPU"` where `$out/windows-run` contains those builds. Omit the collection flag to verify the observations on the measurement host.

## Decision rule

The primary clock runs between the ready and done markers, including the start handshake. Also report time from process launch through exit on the same runs. The two seeds are 68051639 and 24137987. Each schedule has five warmups and 240 measured blocks per input. Each of the 120 launch orders occurs twice after warmup. Check status and every reply, retain the host observations and report both schedules even if conditions change.

Use the [paired estimator](two_fields.py) unchanged. For each schedule and clock, take the envelope of the simultaneous 95% bootstrap intervals from single blocks and consecutive groups of six. Adjust across all 128 case and peer comparisons within that schedule and clock. Faster requires both upper limits and the two order-specific median ratios in each schedule below one. Slower requires the corresponding lower limits and medians above one. Leave other comparisons unresolved. A joint win needs all three external programs to lose. Any external win counts as a joint loss. Report prior Metal Lang separately, including regressions.

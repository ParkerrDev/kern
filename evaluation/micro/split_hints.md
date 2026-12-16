# When should Metal Lang fetch a second cache line?

The [input layout study](input_results.md) left one clear loss to Clang between markers. On 211-byte records at offset 29, Metal Lang's first 16 bytes fit in one line. Reading its third word can require a second line. Clang's two buffers put the first 32 bytes in a single line. The earlier Metal Lang loop requested both lines 16 strides ahead, even when the first 16 bytes differed.

The [candidate](history/split_hints.patch) keeps the first hint 16 strides ahead. It looks five strides ahead to choose the second hint when all of these conditions hold.

* The existing compact loop selected short prefixes and at least one of the first 32 pairs differed within the first 16 bytes.
* Both operands have the same starting offset modulo 64. The stride is divisible by 64.
* The offset is 41 through 48 inclusive. The first 16 bytes fit and the full 24 bytes span two lines.

At that nearer position a mismatch redirects the second hint to the start of the prefix. Otherwise the hint targets byte 23. The actual comparison still reloads both inputs after each previous output. At the last 16 starts the loop skips both hints and both extra reads. The five-step distance and guard were selected using short local pilots on familiar and exploratory records. In those pilots an unconditional extra check could slow other alignments and records with equal first 16 bytes.

## Sampling plan

Use Metal Lang at `6d22436` and apply the patch only to the candidate. The [runner](split_hints.py) checks all five executable hashes before collecting samples. Keep the [window sources](window_comparisons.py), input format, compiler flags and external programs fixed. The new Metal Lang executable is 14,410 bytes, 64 more than the previous build. Code placement within it has changed. The comparison measures the entire patch.

| Group | Cases | Seeds |
| --- | ---: | --- |
| early | 24 | 70438039, 61983317 |
| near | 48 | 30697277, 12088309 |
| far | 48 | 14280143, 96943663 |
| stride | 32 | 66890809, 29834779 |
| sweep | 64 | 92815153, 55361557 |
| short | 32 | 53985047, 49209643 |
| long | 32 | 33572153, 25732361 |

The first five groups repeat the [earlier 216 inputs](lookahead.md). Collection on them may already be running. Publish these definitions before timing the final two groups. Keep all results, including all losses to prior Metal Lang and to external builds.

The short group uses width and stride pairs (153, 192) and (283, 320). The long group uses (451, 512) and (937, 1152). For each pair, vary the share of differences in the third word from zero through one third and two thirds to all. Within each part of the prefix balance the first different byte and sign. The next byte favors the other operand. Use input seed 8160563 plus the width. Place the same records at starts 24, 25, 32 and 33, adjusting the trailing padding to keep the input size fixed. Metal Lang's operands begin 16 bytes into a line. These four starts cover both edges of the guard and their immediate neighbors. The [tests](test_split_hints.py) check the lane frequencies, orders, replies and earlier packet hashes.

The primary clock runs between the markers and includes the start handshake. Report launch through exit on the same observations. Use the [paired estimator](two_fields.py) with five warmup blocks and 240 measured blocks per input and schedule. Each of the 120 launch orders appears twice after warmup. Check every status and reply. For each group, clock and schedule, take the envelope of simultaneous 95% bootstrap intervals over all cases and peers, resampling single blocks and groups of six. Faster requires the upper limit and both order medians below one in both schedules. Slower requires the lower limit and both medians above one in both. Leave the rest unresolved. A joint win requires beating GCC C, Clang C and Rust. A loss to any of the three is a joint loss.

Check the selected hint addresses separately with instruction traces. Retain host warnings and measurement gaps. New layouts on a shared exploration host do not count as independent acceptance.

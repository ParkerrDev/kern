# Longest increasing subsequence of decimal digits

The task is to sum the lengths of the strictly increasing subsequences
of maximum length, one per argument. The field generates ASCII decimal
digits. All six programs accept that comparison domain through 256 bytes
per argument. The mask algorithm relies on the ten-symbol alphabet.
Do not use the C shift on arbitrary bytes. Validation of malformed
arguments is outside this comparison.

The scan versions are the field C and Go programs and the compact
Metal control. Each compares all ordered positions. The mask versions
use the same one-pass algorithm in all three languages. Nothing in the
frozen field or compiler changes.

## Why one word suffices

After a prefix, keep the least possible final digit for each attainable
positive length. These digits strictly increase with length. Removing
the last digit from any increasing sequence witnesses a smaller ending
digit at the preceding length. So the sorted occupied bits of a ten-bit
word represent the entire list.

For the next digit d, let k be the number of these tails below d.
A subsequence of length k can extend to k+1 with d (including k = 0).
Longer extensions are impossible and shorter lengths already have
smaller tails. Replace the first tail at least d, or append if none
exists. Equality replaces a digit with itself, preserving strictness.

For p = 2^d, subtracting p from the mask clears the first set bit at
or above d and fills any intervening zeros. AND with the original mask
removes those fills and keeps the lower bits. If no such bit exists the
subtraction is negative, and the low bits of the two's complement result
still preserve the entire original mask. Adding p now inserts d. The
length increases exactly when the original mask is less than p.
All shifts are by 0 through 9 and all signed arithmetic fits in 64 bits.

The Lean model in proofs/DigitTails.lean checks all 10,240 transitions
against an explicit search, including the mask bound and the population
count update. It models subtraction with 64-bit representation. The
argument connecting the tails to subsequences above is informal.
Separate instrumented Metal builds compute both the new mask and the
length for every transition, with and without optimization on native
x86-64 and emulated Arm64. Sorted prefixes realize every mask.

## Results

Each time is median wall microseconds per argument including launch and
I/O, session one then two. Size is the executable file without external
dependencies. Tokens cover the full formatted source with o200k_base.
They exclude development effort.

| Program | Tokens | Bytes | 256 inputs | 4,096 inputs |
| --- | ---: | ---: | ---: | ---: |
| Metal scan | 188 | 1,532 | 3.2745 / 3.3803 | 2.5520 / 2.6247 |
| C scan | 198 | 16,112 | 2.7362 / 2.8952 | 1.6241 / 1.6267 |
| Go scan | 166 | 2,393,113 | 3.6945 / 4.0687 | 1.6585 / 1.7626 |
| Metal mask | 154 | 1,446 | 0.6921 / 0.7336 | 0.1789 / 0.1953 |
| C mask | 162 | 16,016 | 1.1512 / 1.2665 | 0.1898 / 0.1973 |
| Go mask | 129 | 2,393,078 | 2.0507 / 2.3749 | 0.2642 / 0.2906 |

The mask improved on the scan in every paired block in each language.
At 4,096 inputs the paired Metal mask/scan medians were 0.070 and 0.072.
For the mask alone the Metal/C ratios were 0.966 and 0.951 with 12 and
8 lower blocks out of 12. The second through eleventh ordered ratios
spanned 0.883 to 0.992 and 0.912 to 1.061. Metal/Go medians were 0.687
and 0.645 with all 24 blocks lower. At 256 inputs the Metal/C ratios
were 0.609 and 0.598, also lower in all 24 blocks.

Both sessions recorded pressure and CPU throttling. The first also
recorded memory and I/O pressure. These results describe one task and
one host. The original scan still loses to GCC. This study measures
neither build time nor standalone startup and has no acceptance verdict.

## Replay

Use Metal 140199fa, GCC 16.2.1, Go 1.26.11, tiktoken 0.14.0 and the
repository Lean toolchain on Linux x86-64 with qemu-aarch64-static.
Select an available core and fresh output names.

```sh
make metal metal-cross
python3 -m evaluation.tails.check
python3 -m unittest evaluation.tails.test_tails
python3 -m evaluation.tails.summary
nice -n 15 python3 -m evaluation.tails.run --cpu 10 --session 1 build/tails1.json
nice -n 15 python3 -m evaluation.tails.run --cpu 10 --session 2 build/tails2.json
```

The check exercises all six programs on batches covering every mask
transition. Each run checks an empty launch, 40 individual field
fixtures, grouped totals over all strings on 0, 5 and 9 through length
eight and four 256-byte controls. Each size uses the field schedule with
one excluded warmup and 12 blocks balancing position and ordered neighbors.
Every timed total must match. The reports include all launches, counters,
hashes and sensor gaps. Detailed host traces stay private.

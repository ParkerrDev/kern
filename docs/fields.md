# Select and aggregate fields with lfields

Run `make lfields` on Linux x86-64. Each command reads standard input.
The field delimiter and output separator default to a tab. Field numbers
start at one. The same executable accepts every operation.

```sh
printf 'blue,12,up\nred,-2,down\n' | build/lfields -d , -o : pick 3 1
# up:blue
# down:red
printf '  west   ok\t12\n east\t ok  7' | build/lfields -w sum 3
# 19
printf 'blue,12\nred,-2\n' | build/lfields -d , sum 2
# 10
```

| Invocation | Result |
| --- | --- |
| `pick 3 1 3` | Print columns in the requested order, keeping duplicates. |
| `sum 2` | Print the checked signed 64-bit sum. Empty input sums to zero. |
| `count 1` | Print each distinct byte string and its count in first-seen order. |
| `eq 4 WARN` | Print records whose fourth field equals the literal bytes `WARN`. |
| `like 2 '5##'` | Match the whole field. Each `#` matches an ASCII digit, each `?` any one byte. Other bytes are literal. |
| `sub api web` | Replace every nonoverlapping literal `api` in the whole record, scanning left to right. |
| `pad 12 1 5` | Print two right-aligned fields, each at least 12 bytes wide. |
| `freq` | Count every nonempty field, preserving first-seen order. |
| `sums 2 5` | Print one checked sum per requested column. |
| `above 4 0.000024 16 0.3` | Print a record when both fields exceed their thresholds. Accepts one or more column and threshold pairs. |
| `sumgt 3 2 400` | Add column 3 for records where column 2 exceeds 400. |
| `mean 6 2` | Group by column 6 and print the mean of column 2 for each key. |
| `blend 1 3 5 2000 8 GS` | For rows where column 8 equals `GS`, add the value of column 1 plus the larger of columns 3 and 5, divided by 2,000. |
| `stats 5 6` | Read a header, then summarize a signed integer column and a byte string column. |

Choose one input rule before the operation. With `-d BYTE`, every occurrence
of the delimiter starts a new field, including empty fields. With `-w` or
`--whitespace`, runs of spaces and tabs separate nonempty words. Leading and
trailing separators disappear and a blank record has zero words. Use
`-o BYTE` to override the output separator, which defaults to one space
with `-w` and the input delimiter otherwise. Whole-record filters preserve
the original spacing. Substitution always works on the original bytes.

Quotes, carriage returns and backslashes in the input are data. For projection, counting and matching, a missing column is empty.
Numeric operations require each selected column. The sum requires each field to pass [parse64](tasks.md)
and every running total to fit. Keys compare byte for byte, so `01`
and `1` are distinct.

## Numeric rules

`above` compares exact billionths. Each operand accepts an optional
minus sign, one to nine ASCII digits and optionally a decimal point
followed by one to nine digits. Conditions run in order and stop on
the first false result. All requested columns must exist. Only values
that contribute to a filtered sum need to parse as numbers.

`sums`, `sumgt` and `mean` use checked signed 64-bit totals. `blend`
uses a positive signed divisor and binary64 throughout the accumulation.
`stats` needs at least two samples. It reports sum, extrema, byte lengths,
mean and sample standard deviation, with `NA` for inapplicable entries.
The variance uses a running mean. The two selected headers together
and each text value may occupy up to 65,536 bytes. The text extrema
use unsigned byte order.

Means, blends and sample deviations use binary64. The utility prints
integral magnitudes below 2^63 exactly. Otherwise it expands the binary
fraction and rounds once to six significant digits, with ties to even.
Decimal exponents below -4 or at least 6 use scientific notation.

## Streaming limits

LF ends a record. The last record may omit LF. Every output record
ends in LF. Arguments cannot contain LF and a substitution needs a
nonempty search string. The stream may exceed memory. Limits are
16 MiB per input record excluding LF, 64 selected columns numbered
1 through 4,096, 16,384 distinct keys and 8 MiB of distinct key bytes.
Padded fields accept a minimum width from 1 to 65,536.
Invalid requests, malformed numbers, overflow and limit failures exit
with status 2. Earlier output may already have been written.

[Source](../utilities/lfields.kn) and [differential tests](../tests/fields.py)
cover the native build and emulated AArch64. Run `make fields-test`
to exercise both, including inputs larger than the record buffer.

## Thresholds in argument order

`above 1 45 4 4` requires four columns. If column 1 is 45 or lower,
column 4 may contain arbitrary bytes. If column 4 is missing, the
operation fails even when column 1 is zero.

Adjacent tests of the same column reduce to the highest threshold.
For example, `above 4 40 4 20 1 -10` runs like `above 4 40 1 -10`.
The utility checks all arguments and the 64-column limit first.
It keeps nonadjacent repeats in place. For `above 1 0 2 0 1 2`, a
row containing `1` and `bad` must fail on the second test.

After combining adjacent tests, a filter on one or two literal fields
uses [direct lookups](../utilities/lfields.kn). It locates the first
operand and checks for the other column before converting either.
The first comparison decides whether to look for the second field's
end and parse its value. Whitespace and longer lists still use the
general projection code.

The [Lean model](../proofs/FieldScan.lean) proves that combining tests
preserves the required column count and the decision, including a
conversion error. It bounds the length of the combined list.
[Executable tests](../tests/fields.py) check the in-place updates and
decimal parser on both targets. See the [timings](blood-architecture.md#threshold-filters).

## Two columns with a literal separator

For `sumgt 1 12 0`, the utility looks for column 12 first. It reads
column 1 as an integer only when column 12 is positive. Reversing the
columns still requires both to exist, even if the condition is false.
Using the same column twice requires one conversion. Missing columns,
invalid numbers that the operation needs and overflowing sums fail.

Two-column `sums` and `mean` locate the fields in file order
and restore the argument order before using them. A repeated column
shares one byte range. Whole values in `above` can use one signed parse
followed by exact scaling. The nine-digit limit still applies.

The [Lean model](../proofs/FieldScan.lean) checks the search bounds
for earlier and later fields and the order of optional operands.
The [executable tests](../tests/fields.py) separately check conversion,
short circuiting, overflow and rows split across reads. See the
[comparison with bawk](blood-architecture.md#two-column-operations).

## How whitespace scanning works

The [wordspans operation](tasks.md) records pairs of byte offsets through
the last requested field. Repeated or reversed columns share one scan.
Frequency counting resumes from the preceding batch’s last end offset,
so a record can contain more than 4,096 words.

The x86-64 implementation classifies 16 bytes at a time with SSE2.
For slices of 128 bytes or more, it combines two 16-byte masks before
extracting word boundaries. The first bit of the upper half compares
with the last bit of the lower half. Bit 31 carries into the next pair.
A remaining full block uses the original 16-byte loop. See the
[paired trials](blood-architecture.md#scanning-long-records-in-pairs).
A change from the preceding bit marks a word boundary. For a partial final
block the scanner reloads the last 16 bytes and shifts away the overlap.
Short slices and AArch64 use a byte loop.

The [Lean model](../proofs/WordFields.lean) checks the edge mask, block
composition, order, closing edge, output bound and overlap arithmetic.
[Native tests](../tests/word_spans.py) compare both code paths with a byte
regular expression. The proof covers the algorithm and its bounds. It
does not certify the emitted machine code.

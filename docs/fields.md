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

## A portable field processor

The [stream program](../utilities/stream_fields.kn) reads one request
from a byte stream. Put the operation and its arguments on the first
line, separated by tabs. By default, tabs separate the data fields too.
Prefix the header with `W` and a tab to split records on runs of spaces
and tabs. Alternatively, prefix it with `D`, a tab, a decimal byte
value and another tab to use one literal separator. Add `O` and a
decimal byte after the input option to set the output separator.
Either option may stand alone. Both accept 0 to 255 except LF (10).
The output separator defaults to the input delimiter, or space for
words. Literal space keeps empty fields between consecutive spaces.

```sh
make -j1 cross
./metal-cross check utilities/stream_fields.kn --io --stream --target x86_64
python3 -B -m native.stream.build utilities/stream_fields.kn --target x86_64-linux -o build/fields
printf 'P\t3\t1\nblue\t12\tup\nred\t-2\tdown' | build/fields
printf 'W\tP\t3\t1\n  blue 12  up\nred\t-2 down' | build/fields
./metal-cross build utilities/stream_fields.kn --io --stream --target wasm32 -o build/fields.wasm
```

Each command prints `up` and `blue` on the first line, then `down` and
`red` on the second. The first command separates the pair with a tab.
The second uses a single space. For Wasm, use
[loadKernStream](web.md) and pass the same request bytes to `run`.
Add `--simd` when building for a host with SIMD support.

| First line (spaces stand for tabs) | Equivalent lfields command |
| --- | --- |
| `P 3 1 3` | `pick 3 1 3` |
| `S 2 5` | `sums 2 5` |
| `A 4 0.25 16 -0.3` | `above 4 0.25 16 -0.3` |
| `G 3 2 400` | `sumgt 3 2 400` |
| `M 6 2` | `mean 6 2` |
| `W C 2` | `-w count 2` |
| `W E 3 WARN` | `-w eq 3 WARN` |
| `W L 4 5##` | `-w like 4 5##` |
| `R 3 apiweb` | `sub api web` |
| `D 44 O 58 J 6 3 1` | `-d , -o : pad 6 3 1` |
| `W F` | `-w freq` |
| `B 1 3 5 2000 8 GS` | `blend 1 3 5 2000 8 GS` |
| `T 5 6` | `stats 5 6` |

All operations accept either separator mode. `J` pads on the left to a
minimum width of 1 through 65,536 bytes without truncation. `F` counts
every nonempty field. It processes up to 4,096 words per pass and
resumes after the last word for longer rows. `B` uses a positive divisor
and treats the rest of the header after the filter column and tab as
a literal of at most 4,096 bytes. `T` expects a row of labels followed
by at least two samples. See the [numeric rules](#numeric-rules) for
rounding, sample deviation and size limits.

```sh
printf 'D\t44\tO\t58\tJ\t3\t2\t1\nx,y' | build/fields
#   y:  x
printf 'W\tF\ncat dog cat' | build/fields
# cat 2
# dog 1
```

The filters `E` and
`L` compare a whole field and preserve the original row spacing. After
the column and a tab, the rest of the header is the pattern (0 to 4,096
bytes). `E` compares literal bytes. In `L`, `#` matches one ASCII digit
and `?` matches any one byte. A missing field compares as empty.

`R` replaces nonoverlapping literal occurrences in each original record,
from left to right. After the length and a tab, put the search bytes
immediately followed by the replacement. The length counts the search
bytes only (1 to 4,096). The replacement may contain 0 to 4,096 bytes.
Both may include tabs and zero bytes. Neither may include LF.

```sh
printf 'R\t3\tapiweb\n/api/v1/api' | build/fields
# /web/v1/web
```

The header requires LF. The last data record may omit it. Field numbers
start at one and stop at 4,096. A request can name up to 64 columns,
including repeats. Projection treats missing fields as empty. Numeric
operations require all requested columns, even if a false condition
skips conversion of a later value. The [numeric rules](#numeric-rules)
above apply. Counts and means keep groups in first appearance order. The processor
checks the full key after a hash match and clears occupied slots before
a successful request returns.

The processor holds one incomplete record between 64 KiB reads. A record
may contain up to 16 MiB before LF. Grouping allows 131,072 distinct
keys and 8 MiB of key bytes. Its table and the record buffer reserve
about 29 MiB of task storage even for a small request. The
[default host](../native/stream) buffers the request and response
separately. The input limit includes the header. The buffered replay
uses a 48 MiB input limit and a 32 MiB output limit.

For larger tables use [chunked input](../native/stream#chunked-input).
The program keeps incomplete lines, including a split header, until
the next read. At EOF it processes a final record without LF.

```sh
python3 -B -m native.stream.build utilities/stream_fields.kn --target x86_64-linux --chunks --input-limit 1048576 -o build/blocks
printf 'S\t2\nx\t12\ny\t-4' | build/blocks
# 8
```

The native host returns 2 without publishing bytes on an invalid
request, overflow or exhausted capacity. The [Wasm replay](../tests/stream_blocks.mjs)
also holds output until success. A regular [Wasm pipe](web.md#choose-the-chunk-entry)
can publish earlier steps before a later step fails.

### Checking the results

The [18-job replay](../tests/stream_awk.py) regenerated the [archived
bawk inputs](../bench/cli-awk.json) and checked the SHA-256 digests of
the files and GNU awk results. It verified the pinned Blood bawk 0.1.1
binary, ran the recorded commands and checked each result before using
it as a reference. Metal matched all 18 outputs on Linux x86-64,
AArch64 under QEMU and scalar Wasm in Node.

* The same field processor handled all 16 table jobs, including a
  27,296,152-byte padded report, frequencies, a comma-separated filter,
  a weighted sum and statistics. SIMD Wasm also matched all 16.
* The other two jobs read empty input. The [integer loop](../examples/streams/progression.metl)
  summed twice each index from 0 through 9,999,999. The [Mandelbrot
  program](../examples/streams/mandelbrot.metl) produced all 180,300
  bytes of the 600 by 300 plot. Both use scalar arithmetic. The runner
  also splits optional little-endian 32-bit parameters across three-byte
  blocks and checks invalid lengths and values.

The [field runner](../tests/stream_fields.py) checks five other archives.
Across the six studies, chunked input matched 101 field jobs on all four
targets. That gives **74 distinct field cases** when counting the input
digest, bawk command and Metal command together. The table excludes
the two arithmetic programs.

| Archive | Field jobs | Repeated from earlier rows |
| --- | ---: | ---: |
| [Sparse columns](../bench/cli-sparse-fields.json) | 12 | 0 |
| [Two columns](../bench/cli-field-pairs.json) | 20 | 0 |
| [Spaces and tabs](../bench/cli-words.json) | 15 | 0 |
| [Thresholds](../bench/cli-thresholds.json) | 28 | 20 |
| [Original field jobs](../bench/cli-fields.json) | 10 | 0 |
| [Public bawk categories](../bench/cli-awk.json) | 16 | 7 |

Buffered builds matched the first four rows too. The last two rows
used chunked input with at most 1 MiB per block and 64 MiB of total
output. The largest request summed column six across 12,890,265
records in a 1,132,000,000-byte table. Where the archive permits
unordered groups, the runners check the keys and results and then
require Metal to retain first appearance order.

Each of the eight field builds passed 529 cases including 142 errors.
The tests split headers and records at 1, 3, 17 and 127 bytes on
x86-64 and both Wasm profiles. They also switch operations in a single
native session, including statistics followed by grouping.
[Linked entry points](../tests/stream_abi.py) passed 14 valid requests
and seven errors per CPU and OS in Unicorn for Linux, macOS and Windows.
Native macOS and Windows runs remain open.

The [Lean model](../proofs/StreamFields.lean) checks record framing,
carry bounds, required columns, decimal magnitude, table insertion
and clearing, padding, word batches and statistics storage ranges.
It assumes correct byte searches, word spans, copies and host transfers.
The parser, hash function, numerical accuracy and emitted instructions
remain outside the proof.

The extra operations reuse the grouping buffer for padding or statistics.
Compared with [431dbba6](https://github.com/ParkerrDev/metal-lang/blob/431dbba6/utilities/stream_fields.kn),
native task storage grew by 384 bytes. The x86-64 modules grew by
8,626 bytes to 31,933 buffered and 31,953 chunked. AArch64 modules grew
by 13,436 bytes to 44,820 and 44,840. A larger module adds bytes to
the checksum pass on every block.

These are local, unscored correctness checks. Request headers and
buffering change the work at launch. CLI timings do not apply to these
programs. General AWK expressions and quoted CSV remain open. To
repeat the checks, use Lean 4.34.0, Node, WABT, QEMU and the [native
build tools](../native/stream). The archived runs also need GNU awk,
bubblewrap and the pinned bawk binary. Set `TMPDIR` to a directory
on disk with at least 2 GiB free.

```sh
make -j1 stream-test
python3 -B tests/stream_fields.py
python3 -B tests/stream_fields.py --chunks --blood /path/to/bawk
python3 -B tests/stream_fields.py --large --blood /path/to/bawk
python3 -B tests/stream_awk.py --blood /path/to/bawk
```

## Streaming limits

LF ends a record. The last record may omit LF. Every output record
ends in LF. Arguments cannot contain LF and a substitution needs a
nonempty search string. The stream may exceed memory. Limits are
16 MiB per input record excluding LF, 64 selected columns numbered
1 through 4,096, 131,072 distinct keys and 8 MiB of distinct key bytes.
Padded fields accept a minimum width from 1 to 65,536.
Invalid requests, malformed numbers, overflow and limit failures exit
with status 2. Earlier output may already have been written.

[Source](../utilities/lfields.kn) and [differential tests](../tests/fields.py)
cover the native build and emulated AArch64. Run `make fields-test`
to exercise both, including inputs larger than the record buffer.

## Grouping by key

Each of `count`, `freq` and `mean` uses one 1 MiB index. It starts with
1,024 active slots. Each four-byte slot holds a 14-bit tag and an 18-bit
one-based key number. Zero means vacant. A tag match still requires equal
lengths and equal bytes. The key numbers preserve first-seen order.

When a new key would take the index past half full, the utility clears
the active slots and doubles the active range. The new half is still zero.
Each key's starting offset holds its full 18-bit hash above the low 24
bits. Rebuilding uses those hashes without copying keys, counts or sums.
Repeated keys still work at either limit.

The [Lean model](../proofs/FieldIndex.lean) proves that each key remains
reachable after rebuilding the model table, including when hashes tie.
The [executable checks](../tests/fields.py) cover wraparound collisions,
different hashes sharing a tag, repeated keys at capacity and the empty
key at exactly 8 MiB.

In [two local sessions](../evaluation/field_index/compact.md) the compact
index reduced median peak RSS by 200 to 444 KiB at 16,384 keys compared
with the [previous growing index](../evaluation/field_index/README.md).
At 65,536 keys it saved 1,440 KiB on each operation. At 128 keys all
elapsed medians rose slightly and the intervals included parity. Metal
had lower median elapsed time, CPU time and peak RSS than Blood bawk on
all nine workloads in both sessions. The runs were unscored.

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

## Sparse columns

For a row with 257 columns, `pick 257 130 8 8` needs only three spans.
[Metal](../utilities/lfields.kn) sorts the requested column numbers once,
drops duplicates from the scan and skips to columns 8, 130 and 257.
The original list still controls output, checked addition and the order
of filter tests. A short record leaves later columns missing, even if
the preceding record filled those slots.

This path handles literal separators after the existing special cases.
It runs when the highest one-based field number exceeds twice the
request count. Each distinct field needs at most two searches, one for
the gap and one for its end. Dense requests and whitespace keep their
existing scans.

On [x86-64](../native/task/runtime.s), a search with at least 16 matches
to skip and 128 bytes left can count eight 16-byte comparisons together.
Each byte lane holds at most eight hits. If the total exceeds the skip,
the mask loop finds the exact byte from the start of that group. Otherwise
the scan consumes all 128 bytes and subtracts the count. A match exactly
at the next group's start remains available.

The [plan model](../proofs/SparseFields.lean) proves ordering, capacity
and fresh reads for all requested columns given correct span lookups.
The [search model](../proofs/FieldScan.lean) proves the count and skip
rule assuming the lanes contain a permutation of the group. Neither
proof verifies machine instructions. [Guard-page checks](../tests/slices.c)
exercise both edges up to 513 bytes. The [field tests](../tests/fields.py)
include missing columns, repeated fields, overflow, short-circuit errors,
a split across reads and column 4,096. Run `make -j1 fields-test` for
476 checks per target on native x86-64 and emulated AArch64. Run
`make -j1 metal cross`, then `PYTHONPATH=. python3 -B tests/slices.py`
for the helper checks and search proofs.

### Arm64 column search

The [Arm64 runtime](../native/task/arm.s) counts four 16-byte vectors
when at least 64 bytes remain and the caller wants to skip at least
16 matches. Equality produces bytes of all ones or all zeros. Adding
the four masks and negating each byte gives a count from zero to four
per lane. The sum fits in one byte even if every position matches.

A group with more hits than the remaining skip contains the requested
match. The helper examines 16 bytes at a time from the start of that
group. With a positive skip it can discard a whole vector by its count.
To select a position it packs each matching byte into a four-bit
field, keeps the low bit of each field and clears the lowest set bit
once per skip. The number of trailing zeros divided by four gives the
byte offset. A tail shorter than 16 bytes uses the scalar loop.

The [Lean model](../proofs/FieldScan.lean) checks the byte sums, mask
packing, repeated bit clearing, position and group selection. It assumes
the loads and lane order are correct. [Protected-page tests](../tests/slices.c)
check all 65,536 match patterns for a 16-byte vector against both
boundaries and test groups up to 513 bytes. [Packet tests](../tests/find_skip.mjs)
compare 36,927 valid and invalid searches per build with a byte loop
on x86-64, emulated Arm64 and scalar and SIMD WebAssembly.

Across [25 traced searches](../evaluation/arm_skip/counts.csv), the
new helper executed fewer guest instructions in 19, more in four and
the same number in two. Finding column 257 took 419 instructions,
down from 7,271. A first-byte hit rose from 17 to 31. The Arm64
executable grew by 236 bytes. [Reproduce the traces](../evaluation/arm_skip/README.md).
These local counts are unscored. Native timings remain open.

### Results for 12 commands

The [first run](../bench/cli-sparse-fields.csv) paired the column plan
with the old runtime. It lost to Blood bawk on both elapsed and CPU
time for `above 1 0 111 0 255 0` on 257-column rows. Median elapsed
time was 9.48 ms against 6.56 ms. The previous Metal build took 24.56 ms.
The other 34 comparisons favored the plan.

The next two sessions kept all commands and inputs. Each added the
128-byte counter and kept the exact first candidate as a control.
Cells give median elapsed milliseconds in session order. The first four
commands read 65,536 rows of 64 columns, the next four read 49,152 rows
of 97 columns and the last four read 12,288 rows of 257 columns.

| Command | Previous Metal | Plan only | Plan and counter | Blood bawk |
| --- | ---: | ---: | ---: | ---: |
| `reverse` | 34.16 / 35.50 | 12.17 / 12.38 | 12.03 / 12.10 | 18.78 / 18.68 |
| `totals` | 32.69 / 36.66 | 11.41 / 11.94 | 11.29 / 11.20 | 20.06 / 20.85 |
| `filter` | 33.68 / 33.06 | 12.35 / 11.94 | 11.89 / 12.00 | 14.42 / 13.86 |
| `dense` | 7.69 / 7.72 | 7.52 / 7.50 | 7.54 / 7.53 | 8.22 / 8.22 |
| `repeat` | 35.31 / 35.38 | 15.93 / 15.50 | 13.09 / 13.02 | 20.91 / 20.01 |
| `four` | 39.16 / 38.48 | 15.57 / 15.30 | 12.83 / 13.24 | 21.11 / 20.03 |
| `backward` | 34.24 / 35.15 | 14.72 / 14.75 | 10.29 / 10.46 | 16.21 / 16.31 |
| `prefix` | 12.14 / 12.37 | 12.54 / 12.76 | 7.68 / 7.81 | 19.21 / 19.28 |
| `tail` | 23.46 / 23.78 | 9.05 / 9.18 | 5.15 / 5.23 | 10.89 / 10.86 |
| `interior` | 21.92 / 20.71 | 7.87 / 7.48 | 4.62 / 4.59 | 10.06 / 9.39 |
| `forward` | 24.73 / 23.97 | 9.44 / 9.68 | 5.79 / 6.07 | 6.41 / 6.49 |
| `pair` | 7.28 / 7.52 | 7.62 / 7.74 | 3.75 / 3.87 | 10.25 / 10.21 |

Metal finished sooner than Blood in 712 of 720 measured pairs. All
72 simultaneous intervals against Blood favored Metal across elapsed
time, CPU time and peak resident memory in these two sessions. The
elapsed-time ratio intervals for the earlier loss (`forward`) were
0.771 to 0.908 and 0.848 to 0.947. Blood implements a broader AWK
language. This study covers tab-separated signed integers only.

Against the [previous Metal build](https://github.com/ParkerrDev/metal-lang/commit/d25e4c4050d46d5c9a37ea783499736c302e904f),
11 of 12 elapsed and CPU intervals favored the new build per session.
Both dense runs were inconclusive. Median peak memory rose in 11 of 24
comparisons. Only `reverse` in the first session showed a clear increase,
from 552 to 764 KiB. The executable grew from 42,552 to 43,776 bytes
with the plan and to 44,008 bytes with the counter. The plan reserves
64 word slots and one length.

Against the plan alone, the counter improved eight elapsed and eight
CPU intervals per session. That includes `prefix` and `pair`, which
already used skip searches. All eight elapsed comparisons on 64-column
inputs were inconclusive. Three elapsed medians rose there. All 24
peak memory comparisons with the plan alone were inconclusive.

Each session had two warmups and 30 measured blocks in a seeded order.
Python and GNU awk agreed on the expected output. All 4,224 launches
matched the line counts and complete output hashes. Each session uses
its own simultaneous 95% intervals for paired geometric ratios, covering
72 comparisons initially and 108 in each later session. These are
local, unscored Linux x86-64 observations on one shared host. CPU and
I/O pressure and throttling affected all three sessions. The first
grouped run also showed memory pressure. The 64-column inputs repeat
a pilot pattern. The later sessions reuse the inputs that exposed the
loss. Independent inputs, cold files and native AArch64 timings remain
open.

[Commands and reproduction](../evaluation/cli/README.md#sparse-columns) ·
[Initial samples](../bench/cli-sparse-fields.json) ·
[First comparison](../bench/cli-grouped-fields.csv) and [samples](../bench/cli-grouped-fields.json) ·
[Repeat](../bench/cli-grouped-fields-repeat.csv) and [samples](../bench/cli-grouped-fields-repeat.json)

## Shared decimal loop

The [x86-64 parser](../native/task/runtime.s) now uses 392 bytes of machine
code, down from 455. In [lfields](../utilities/lfields.kn) the complete
executable shrank from 41,776 to 41,712 bytes.

After an optional sign, one loop reads all of a short field or the first
one to three digits of a 17 to 19 digit field. Subtracting the cursor from
the saved end leaves zero or sixteen bytes. Fields of 8 to 16 digits go
straight to two overlapping loads. The parser widens the last eight digits
before shifting the first group, so it never needs to copy the last group
back. Every digit must pass validation before the signed limit applies.

The [Lean model](../proofs/Decimal.lean) proves the remaining widths and
the conversion of valid digits. [Protected-page checks](../tests/slices.c)
exercise both field edges, nonzero offsets and malformed digits in
otherwise overflowing values. [Decimal tests](../tests/decimal_fields.py)
cover 113,820 inputs per profile on x86-64 and emulated AArch64.

### Results for 28 commands

Each run compared the same five generated files with Blood bawk 0.1.1 and
[the previous compiler](https://github.com/ParkerrDev/metal-lang/commit/fe48345cbc7312fb71718f0c0d660533d2397d64).
All 84 adjusted comparisons with Blood favored Metal in each run.
The table counts adjusted comparisons with the previous compiler across
elapsed time, CPU time and peak RSS.

| Build | Executable bytes | Lower | Higher | Inconclusive |
| --- | ---: | ---: | ---: | ---: |
| [First](../bench/cli-shared-decimal-first.csv) | 41,732 | 0 | 8 | 76 |
| [Final](../bench/cli-shared-decimal.csv) | 41,712 | 2 | 0 | 82 |

The first build took more elapsed and CPU time on `two-early`, `two-late`,
`four-early` and `apart`. The second run left those comparisons open.
The final build had higher medians on 13 elapsed, ten CPU and 13 memory
comparisons. Separate runs cannot isolate which change affected timing.

Only `sumgt 1 12 0` showed a supported timing improvement over the previous
compiler. The paired geometric ratios were 0.974 for elapsed time
(0.949 to 0.996) and 0.975 for CPU time (0.950 to 0.995). The separate
elapsed medians went the other way, 18.490 ms versus 18.417 ms.

These local, unscored runs used a shared Linux x86-64 laptop. Pilots used
the same inputs. Each run checked 2,688 outputs, including two warmup
blocks and 30 measured blocks. The 95% intervals use 10,000 paired
bootstrap draws and Bonferroni correction over 168 comparisons per run.
General AWK, native AArch64 performance and independent replication remain
open. See the [first samples](../bench/cli-shared-decimal-first.json),
[final samples](../bench/cli-shared-decimal.json) and
[reproduction instructions](../evaluation/cli/README.md#shared-decimal-loop).

## Short separator searches

The `above 1 45 4 4` filter checks the first column before converting
the fourth. It must still establish that the fourth column exists on
every row. In the [decimal study](#short-decimal-fields), elapsed time
against Blood was inconclusive. With the new search, median elapsed
time for 393,216 rows was **14.01 ms**. The previous runtime took
16.94 ms and Blood bawk 0.1.1 took 18.74 ms in the same blocks.

| Measure for this filter | Metal | Previous runtime | Blood | Paired ratio to Blood, simultaneous 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Elapsed, ms | 14.01 | 16.94 | 18.74 | 0.773 [0.737, 0.933] |
| CPU, ms | 12.80 | 15.92 | 18.27 | 0.729 [0.714, 0.744] |
| Peak RSS, KiB | 756 | 756 | 3,384 | 0.195 [0.174, 0.220] |

### Counting a separator once

For a 10-byte slice, the x86-64 [skip helper](../native/task/runtime.s)
reads bytes 0 through 7 and 2 through 9. A separator at offset 5 appears
in both comparisons. Shifting the second mask to begin at bit 2 and
taking the bitwise union leaves one bit at position 5. Clearing one set
bit per skipped separator then finds the requested field. Both reads
stay inside the slice. This path covers lengths 8 through 15. Shorter
slices use the scalar loop, and longer ones use full 16-byte blocks
and a scalar tail. The four-argument first-match search is unchanged.

The [Lean model](../proofs/FieldScan.lean) proves the mask identity and
that the shift fits in 32 bits, assuming the two comparisons produced
the correct masks. The [guard-page tests](../tests/slices.c) exercise
every match pattern for lengths 0 through 15 at both boundaries. They
check every hit and the first miss. The [test driver](../tests/slices.py)
checks that the helper bytes occur in the compiled programs.
[Packet tests](../tests/find_skip.mjs) compare native and Wasm output
with a bytewise oracle.

### Results across 28 commands

Both runs used the [same utility source](../utilities/lfields.kn) and
the same [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/4daffc583e4547066e4800ecded8004d7edc742a).
Each compared three programs on five generated files. In each run all
84 adjusted intervals favored Metal over Blood across elapsed time,
CPU time and peak RSS. Against the previous runtime, the final build
improved elapsed time on seven commands and CPU time on eight.
The other 69 comparisons were inconclusive. Twelve elapsed medians,
16 CPU medians and 12 peak memory medians rose.

The [first version](../bench/cli-short-skip-first.csv) increased the
executable from 41,712 to 41,792 bytes. Both two-column conditional
sums took more elapsed and CPU time than the previous runtime. The
dense conditional sum took more elapsed time too. The [final version](../bench/cli-short-skip.csv)
sends slices below eight bytes directly to the scalar loop and shares
the repeated-byte setup across vector paths. It occupies 41,776 bytes.
Those five comparisons were inconclusive in the second run. For example,
the two-column sum testing the second field used 10.698 ms of CPU versus
10.667 ms previously. The two candidates ran in separate studies, so
these results cannot isolate the effect of the second change.

These local, unscored runs used a shared Linux x86-64 machine with
other jobs active. Pilots used the same inputs. Each study checked
2,688 outputs, including two warmup blocks and 30 measured blocks.
Each used 10,000 paired bootstrap draws and Bonferroni correction over
168 comparisons. The adjustment applies within each study. General AWK,
native AArch64 speed and independent replication remain open.
See the [first](../bench/cli-short-skip-first.json) and
[final](../bench/cli-short-skip.json) samples and
[reproduction instructions](../evaluation/cli/README.md#short-separator-searches).

## Short decimal fields

The x86-64 [runtime](../native/task/runtime.s) now reads one to seven
digits in a separate loop. After each digit it checks only how many
remain. A seven-digit magnitude fits either signed limit, so the loop
can apply the sign directly. Longer fields retain the two overlapping
loads and signed range check. The [Lean proof](../proofs/Decimal.lean)
covers the short magnitude and sign. The [byte tests](../tests/decimal_fields.py)
try every byte at each digit position for both signs and all 19 widths.
The [guard page tests](../tests/slices.c) put fields at either end of
accessible memory.

We built [lfields](../utilities/lfields.kn) from the same source using
this runtime and the [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/0bc74042a62dfa6d08173fdf29bb64a5128779f2).
The executable grew from 41,684 to 41,712 bytes. The timed builds
preceded the [Metal rename](https://github.com/ParkerrDev/metal-lang/commit/7385019fb7a3dbbb299c0272e67dbde94cc2312d).
Both rebuilt executables matched their timed counterparts byte for byte. We also ran Blood bawk
0.1.1 on all 28 [threshold commands](../evaluation/cli/thresholds.py).
The table counts comparisons where the simultaneous 95% interval for
the paired ratio lies below one. All remaining intervals included one.

| Baseline | Lower elapsed time | Lower CPU time | Lower peak RSS | Inconclusive |
| --- | ---: | ---: | ---: | ---: |
| Previous compiler | 10 | 16 | 0 | 58 |
| Blood bawk | 27 | 28 | 28 | 1 |

For `above 1 45 4 4`, median elapsed time was 17.46 ms against
19.77 ms for bawk. The interval of 0.868 to 1.031 leaves that comparison
open. The CPU ratio was 0.864 with an interval of 0.841 to 0.882.

### Fractional inputs

These four commands parse fields with one to nine fractional digits.
The table compares median CPU milliseconds with the previous compiler.
The last column uses the geometric mean of paired ratios and its
simultaneous interval. That statistic can favor a different build from
the separate medians, as it does on `run`.

| Command | New | Previous | Paired CPU ratio |
| --- | ---: | ---: | ---: |
| fractions | 14.986 | 15.472 | 0.969 [0.942, 0.988] |
| ascending | 14.386 | 15.236 | 0.964 [0.922, 0.994] |
| negative | 10.664 | 11.606 | 0.966 [0.924, 1.008] |
| run | 10.360 | 10.297 | 0.969 [0.948, 0.998] |

Elapsed and CPU medians also rose on `four-late`, `same` and `interior`.
Median peak RSS rose on 13 commands, including `four-late` from 550 to
764 KiB. All memory comparisons with the previous compiler were
inconclusive.

The [2,688 launches](../bench/cli-short-digits.json) include two warmup
blocks and 30 shuffled measured blocks. Every output matched the
independent answers. The [168 comparisons](../bench/cli-short-digits.csv)
use 10,000 paired bootstrap draws and a Bonferroni adjustment. These are
local, unscored results on a shared x86-64 Linux machine with other jobs
running. We selected the loop after pilots on these inputs. The results
cover the specified commands on five generated files. General AWK,
native AArch64 timing and independent replication remain open.
[Reproduction instructions](../evaluation/cli/README.md#short-decimal-fields)
include the [archive checks](../evaluation/cli/test_short_digits.py).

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

The [Wasm helper](../tools/wasm_ops.py) checks 64-bit slice bounds and
output capacity before scanning. With SIMD it reads complete 16-byte
blocks. Each mask carries its last bit to the next block. Clearing bit
16 prevents a false boundary when the last lane is inside a word.
A byte loop handles the tail and the entire scalar scan. A word still
open at the end closes at the slice limit.

The [Lean model](../proofs/WordFields.lean) checks the edge mask, block
composition, order, closing edge, output bound and address arithmetic.
[Tests](../tests/word_spans.py) compare 173,349 slices per build with a
byte regular expression on both native CPUs and both Wasm profiles.
[Chunk tests](../tests/wasm_word_spans.mjs) cover offsets past 65,535,
unused output slots, rejected ranges and invalid destination types. The proof covers the algorithm and its bounds. It
does not certify the emitted machine code.

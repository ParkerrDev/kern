# Query JSON Lines with ljson

Build once with `make ljson` on Linux x86-64. Supply paths and thresholds
on the command line. Each line contains one JSON value, except for `entries`, which reads a single array.

```sh
printf '%s\n' '{"status":200,"user":{"id":5}}' '{"user":{"id":7},"status":404}' |
  build/ljson pick status 400 user.id status
# {"id":7,"status":404}
```

| Command after `build/ljson` | Output |
| --- | --- |
| `count` | Number of records |
| `count status 400` | Number with integer status at least 400 |
| `sum ms` | Checked signed 64-bit sum of all durations |
| `first id` or `last id` | JSON token in the first or last record |
| `raw user.name` | One value per record, decoding JSON strings to their UTF-8 bytes |
| `uri path` | [Percent-encode one URI component](#encode-a-string) |
| `html title` | [Escape text for HTML](#encode-a-string) |
| `base64 payload` | [Encode the UTF-8 bytes in Base64](#encode-a-string) |
| `pick status 400 user.id path ms` | An object with keys `id`, `path` and `ms` for each qualifying record |
| `csv user.id name status` | [Export selected scalars as CSV](#export-scalar-columns) |
| `tsv user.id name status` | [Export selected scalars as TSV](#export-scalar-columns) |
| `compact` | Re-encode each value without extra whitespace |
| `sorted` | Compact each value and sort keys in every nested object |
| `raw-sorted user` | Like `raw`, with compact, sorted output for objects and arrays |
| `group status` | One array of groups, each containing all records with the same status |
| `order user.name` | One array of records in ascending name order |
| `unique user.id` | First record for each user ID in ascending ID order |
| `histogram method` | Ordered array of objects with `key` and `count` |
| `set`, `default`, `add`, `sub`, `mul`, `del` | [Update one field per record](#update-one-field-per-record) |
| `entries` | Convert one array of key and value records to an object |

A dot alone selects the root. Dots between names descend through objects.
Each path has at most 16 components, each from 1 to 255 UTF-8 bytes.
A leading dot is optional. A repeated member replaces the previous one
even when the replacement lacks a requested child. Arrays can be selected
whole. Array indexing and names containing dots or line feeds are outside
this syntax.

`pick` takes up to 15 output paths. Their final names must be unique and
contain no double quotes, backslashes or ASCII control characters.
The `pick`, `first` and `last` commands preserve the JSON token spelling.
Both raw modes decode strings. Those may contain newlines or NUL bytes after decoding.
Missing values print as `null` in these modes. A threshold ignores missing and null
values. Other comparisons and every summand require signed 64-bit integer
tokens. On empty input, `first` and `last` print `null`, counts and sums
print zero, and `entries` requires an array. The four grouping commands print `[]`. The other commands print nothing.

## Encode a string

Each command takes one path and requires a string in every record.
Missing values, null, numbers, booleans and containers fail. Use `.`
to encode a stream of JSON strings. The commands decode JSON escapes
before encoding, so `"\u00e9"` and `"é"` give identical bytes.

```sh
printf '%s\n' '{"q":"a/b & c"}' | build/ljson uri q
# a%2Fb%20%26%20c
printf '%s\n' '"<b>&"' | build/ljson html .
# &lt;b&gt;&amp;
printf '%s\n' '"f"' '"fo"' '"foo"' | build/ljson base64 .
# Zg==
# Zm8=
# Zm9v
```

* `uri` preserves ASCII letters, digits and `-._~`. Every other byte
  becomes a percent sign and two uppercase hexadecimal digits. Encode
  one component at a time. Slashes and query separators are escaped.
* `html` escapes ampersand, both angle brackets, double quote and
  apostrophe using `&amp;`, `&lt;`, `&gt;`, `&quot;` and `&apos;`.
  Other bytes pass through, including line breaks and NUL. Use this
  for HTML text. Script and URL contexts need different handling.
* `base64` uses the standard alphabet with `+` and `/`, pads each
  record separately with `=` and never wraps a line.

Each output ends with LF. The writer holds one decoded string and
streams the expansion in blocks of at most 128 KiB. For URI and HTML
it scans long runs for a byte that needs escaping. At the first hit
it switches to table lookups for up to 128 bytes, then scans again.
Only the mapped bytes count toward the output, even though the
writer stores a whole word. Base64 uses a pair of symbols per lookup
and pads the last one or two input bytes separately.

The decoder reads adjacent escapes together. It looks up the four hex
digits in each Unicode escape and checks for space once per multibyte
UTF-8 sequence. For a plain run of up to eight bytes, it can copy a
whole word when both buffers have room. Only the plain prefix counts
toward the decoded length.

The [Lean model](../proofs/JsonEncoding.lean) covers hexadecimal and
Base64 indices, byte recovery, padding bits, little-endian packing,
surrogate pairs, UTF-8 byte recovery, the logical output prefix and
space for stores and LF. It assumes a valid scan, correct mask search,
table initialization and I/O.
The [executable tests](../tests/ljson.py) check these paths against
Python, including records that end at the edge of a block.
The [escape decoding study](https://github.com/ParkerrDev/metal-lang/blob/master/evaluation/json_columns/decode.md)
compares this decoder with the previous release and Blood on 29 commands.
See the [original comparison](../evaluation/json_columns/strings.md)
and [packed encoders](../evaluation/json_columns/blocks.md) for the
local timings against Blood, including long strings and dense escapes.

## Export scalar columns

Each command takes one to 16 paths. A column can repeat. Missing paths
and null values produce empty cells. Booleans and numbers keep their
JSON spelling, including negative zero, fractional zeros and exponents.
A selected object or array fails before any bytes from that row are
written. The command checks the entire input record for valid JSON,
including fields outside the selection.

```sh
printf '%s\n' '{"user":{"id":7},"name":"Ada, Jr.","ok":true}' |
  build/ljson csv user.id name ok missing
# 7,"Ada, Jr.",true,
```

CSV strings always have double quotes. Each embedded double quote
becomes two. Commas, carriage returns and line feeds stay inside the
quoted field, so one output record may occupy several lines. TSV uses
literal tabs between cells and no surrounding quotes. Inside strings
it writes tab, LF, CR and backslash as `\t`, `\n`, `\r` and `\\`.
Both modes end each record with LF. They preserve UTF-8 and decoded NUL
bytes. TSV cannot distinguish an empty string from null or a missing
path in the output.

The [scanner](../native/task/json_spans.c) returns byte spans. A valid
JSON string cannot contain an unescaped quote, backslash or ASCII control
byte, so the writer can copy runs between escapes directly. The writer
applies the same output rules to short escapes and Unicode escapes.
The [Lean model](../proofs/JsonColumns.lean) proves recovery of the decoded
string bytes up to the next delimiter, a twofold bound on the escaped
body and the span bound for the 64 KiB input loop. It assumes validation
and decoding. Run `make -j1 ljson-test` for the proofs and executable
checks. See the [local comparison with Blood](../evaluation/json_columns/README.md)
for the timings, output checks and remaining differences.

## Grouping and ordering

```sh
printf '%s\n' '{"status":404,"id":1}' '{"status":200,"id":2}' '{"status":404,"id":3}' |
  build/ljson histogram status
# [{"key":200,"count":1},{"key":404,"count":2}]
```

`group`, `order`, `unique` and `histogram` take one to 15 distinct paths.
The first path that differs decides the order. Use `.` for scalar input.
An optional leading dot does not make two paths distinct. With one path
the histogram key is a scalar. With several it is an array in path order.

```sh
printf '%s\n' '{"s":404,"m":"GET"}' '{"s":404,"m":"POST"}' '{"s":404,"m":"GET"}' |
  build/ljson histogram s m
# [{"key":[404,"GET"],"count":2},{"key":[404,"POST"],"count":1}]
```

Within each column, keys sort from lowest to highest as follows.

1. Null or missing
2. False
3. True
4. Signed 64-bit integers, in numeric order
5. Strings, in decoded Unicode scalar order

Integers and booleans remain distinct. String comparison includes embedded NUL
bytes. Groups retain the input order of equal keys. In the example, `unique status`
returns record 2 followed by record 1. The histogram uses the first key's
number spelling. Fractional and exponent tokens, integers outside the signed
range, objects and arrays are rejected as keys. Non-key values can include
other JSON types. Output uses the compact writer described below.

These commands read the whole batch before selecting records. The limit
is 32 MiB including line separators. Each row needs one span per path
plus one for the whole record. The 524,304 available spans fit 262,152
rows for one path, 174,768 for two, 131,076 for three or 32,769 for
fifteen. The writer allows 32 MiB per compact value with the existing
object scratch limit.

Only row numbers move during sorting. Ordered input needs no passes.
When every column contains only integers and each range spans at most
65,536 values and no more values than rows, the program counts values
and places rows in input order within each bucket. It processes the last
column first, preserving that order on ties in the next column. Otherwise
it merges adjacent ordered runs, taking the earlier row on a tie.

[Eleven Lean theorems](../proofs/JsonGroups.lean) cover merge order,
membership, stable ties, placement within buckets and the bounds on key
and record storage. The model shows why stable passes from right to left
give the same relative order as comparing columns from left to right.
It assumes correct scalar ranks, spans and stable passes. Parsing,
output and compilation are tested separately. Run `make -j1 ljson-test`
to replay the model and exercise x86-64 and emulated AArch64.

## Update one field per record

```sh
printf '%s\n' '{"user":{"n":4}}' '{"user":null}' | build/ljson add user.n 3
# {"user":{"n":7}}
# {"user":{"n":3}}
printf '%s\n' '{"a":1,"b":2,"a":3}' | build/ljson del a
# {"b":2}
```

Each command emits one compact value per input record. Supply one JSON
literal as the final argument except for `del`. Quote strings for JSON
and the shell, as in `build/ljson add name '"!"'`. The literal and path
each have a 4 KiB argument buffer. Arguments are checked even on empty input.

| Command | Effect |
| --- | --- |
| `set PATH JSON` | Replace the value, creating any missing or null parents |
| `default PATH JSON` | Set a missing, null or false value. Keep zero and empty strings |
| `add PATH JSON` | Add signed integers or concatenate two strings or two arrays. A missing or null value takes the operand |
| `sub PATH N` | Subtract a signed integer from an existing integer |
| `mul PATH N` | Multiply an existing integer by a signed integer |
| `del PATH` | Remove a member if present. Deleting the root produces null |

Arithmetic is checked at signed 64-bit precision. Fractional or exponential
numbers, mixed operand types and overflow fail arithmetic. Each intermediate
parent must be an object or null. A missing path grows at the end of its
parent when a value is created. Replacements retain their original position.
The compact writer resolves duplicate keys before the edit, so deleting a
member cannot reveal an earlier occurrence. Updates use the same scratch
space as compact output and a 33,685,568-byte compact batch buffer.

The scanner checks all prefixes in one traversal of that compact batch.
[Seven Lean theorems](../proofs/JsonUpdates.lean) cover replacement,
comma handling and creation of missing parents given valid token spans.
The parser, arithmetic and generated binaries are tested separately.

## Object conversion

```sh
printf '%s\n' '[{"key":"z","value":1},{"name":"a"},{"key":"z","value":[2]}]' |
  build/ljson entries
# {"z":[2],"a":null}
printf '%s\n' '{"z": 0, "a": {"b": 1, "a": 2}}' | build/ljson sorted
# {"a":{"a":2,"b":1},"z":0}
```

Each entry needs a string key. The command checks `key`, `Key`, `name` and
`Name` in order, skipping missing, null and false candidates. It uses
`value` when present, then `Value`, then null. Repeated keys keep their
first position and last value. The array can span lines and contain up to
87,384 entries in 16 MiB. An empty array produces `{}`.

Compact output normalizes JSON strings and preserves number spelling.
Sorted output compares decoded keys in Unicode scalar order. The writer
uses 1,048,608 scratch words and 16 MiB plus one byte for output. Very
wide objects, large sorted values and escape expansion can exhaust those
buffers. See [the writer contract](tasks.md#compact-json-output).

## Streaming limits

For streaming operations, the [program](../utilities/ljson.kn) reads at most 64 KiB at a time,
carries an unfinished line and accepts a final line without LF.
Each line can contain up to 16 MiB before LF. It validates the entire
stream, including fields it never prints and records after the first.
Blank lines, malformed records, oversized inputs and arithmetic overflow
fail the command. Discard any partial output after an error.

See the [task operations](tasks.md#json-field-selection) for the span
format. `make json-test ljson-test` checks the operations, the Lean model
and the command on x86-64 and on AArch64 under QEMU.

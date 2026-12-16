# KTB1 binary tables

Use KTB1 to store a [Metal table](table.md) or [query result](query.md) and
read it back with the same names, column order, row order, types and values.
It distinguishes null from empty text and preserves every signed 64-bit
integer. Text keeps its exact Unicode code points. The binary format also carries byte strings and binary64 values.
The text syntax accepts integers, text and nulls. Both reject booleans.

[Native task helpers](native/README.md) read tables, replay logs and frame transactions in Metal.

## Store and query

Run these commands from the repository root with a fresh output path.

```sh
python3 -B -m forms export forms/examples/panel.kn sales ktb > sales.ktb
python3 -B -m forms query sales.ktb 'data ?region=north sum(qty)' --format json
```

The query reads the stored table as `data` and prints `[{"sum_qty":10}]`.
Use `--format ktb` to store the query result as another table. Write to
a different file from the input. A shell redirection can truncate the
input before the query runs.

## Recover one flipped bit

Keep a SHA-256 digest in a trusted place when you save the table. The digest
must describe the exact file version you want back. For example, the sales
file exported above has this digest. The following exercise damages a copy.

```sh
python3 - <<'PYTHON'
from pathlib import Path
data = bytearray(Path("sales.ktb").read_bytes())
data[0] ^= 1
with Path("damaged.ktb").open("xb") as out:
    out.write(data)
PYTHON
python3 -B -m forms recover damaged.ktb -o restored.ktb \
  --sha256 b67b1e98abf2fbb889d47d9d365b727b3cf9eec4cd8f40c4325be8d633087471
cmp sales.ktb restored.ktb
python3 -B -m forms query restored.ktb 'data ?region=north sum(qty)' --format json
```

The first bit is reported as `"corrected_bit": 0`. Positions start with the
least significant bit of the first byte. An intact file produces a checked
copy with `"corrected_bit": null`. Ordinary reads still reject a bad checksum.

Recovery uses the existing CRC to find a candidate, including damage to the
header or checksum itself. Both the SHA-256 and the normal table checks must
pass. If you lack a trusted digest or more than one bit changed, use a backup.
Computing a new digest from a damaged file cannot identify the original.

The tool writes a private temporary file, flushes it and creates the output
with a hard link. Use a new name on a filesystem that supports hard links.
The source and existing destinations stay untouched. A sudden power loss can
interrupt publication. This command offers no crash durability guarantee.

For in-memory use, `forms.recovery.recover(blob, digest)` returns `(data, bit)`
or raises `ValueError`. The search covers files of up to 11,276,428 bytes
(`forms.recovery.MAX_FILE`), the size the proof covers. A larger file is
checked when intact but never repaired. See the
[proof](../proofs/TableRecovery.md) and [measurements](../bench/recovery)
for the exact limits.

## Python API

```python
from forms.query import evaluate_stored
from forms.storage import decode, encode
from forms.table import parse

sales = parse("region qty\nnorth 3\n^ 7\nsouth ~")
blob = encode(sales)
assert decode(blob) == sales
assert evaluate_stored("data ?region=north sum(qty)", blob).rows == ((10,),)
```

This experimental Python codec consumes one complete table at a time. The
decoder takes immutable bytes and raises `ValueError` for an invalid file.
When reading a stream, read at most `MAX_FILE + 1` bytes so an oversized
file fails before the caller buffers it in full. The codec is outside
Metal's proof boundary.

## File layout

| Part | Encoding |
| --- | --- |
| Version | Four ASCII bytes `KTB1` |
| Column count | One byte |
| Row count | Unsigned varint |
| Columns | One block per column in declaration order |
| Checksum | Four little-endian bytes from Python's `binascii.crc32` over all preceding bytes |

Each varint stores the least significant seven bits first. The high bit
of a byte indicates another byte follows. Use the shortest encoding and
at most 64 value bits. The checksum detects accidental damage. A writer
can recompute it after changing data, so use an independent signature
when provenance matters.

A column begins with a one-byte name length, the ASCII name and a tag.
A column with zero rows or only nulls has tag 0 and ends here.
Set bit 7 only when a column contains both
present and missing cells. In that case a bitmap of `ceil(rows / 8)` bytes
follows the tag. Row 0 uses the low bit of the first byte. A one marks a
present cell. Unused high bits of the last byte must be zero.

Write values in row order, skipping nulls. The low seven bits select the
encoding for the entire column.

### Integers

The writer uses the shortest payload, breaking ties in the order below.
Signed varints use ZigZag. A nonnegative integer `n` becomes `2*n`.
A negative integer becomes `-2*n-1`.

| Tag | Payload |
| --- | --- |
| 1 | A signed varint for each value |
| 3 | Eight little-endian bytes per value in two's complement |
| 4 | First value, then the difference from each preceding present value, all signed varints |
| 5 | First value as a signed varint, then runs of equal differences |

Tags 4 and 5 require at least two present values. Every difference and
reconstructed value must fit a signed 64-bit integer. Each run stores its
length as a positive unsigned varint and the difference as a signed varint.
Adjacent runs must use different steps. The lengths sum to the number of
present cells minus one. For example, the values 10, 7, 4, 1 have three
steps of -3. Tag 5 stores `14 03 05` in hexadecimal.

The reader accepts older tag 1 records even when a shorter representation
exists. Older readers that recognize only tags 0 through 2 cannot read
the new integer tags.

### Text

Tag 2 uses a dictionary that starts empty in each column. The first
occurrence of a string is a varint of twice its UTF-8 byte length followed
by the bytes. Append it to the dictionary, including empty text. Each
later occurrence is a varint of `2*i+1`, where `i` is its zero-based
dictionary index. References can only point to earlier literals.

For example, the column `label` containing `a`, null, `a` and empty text
encodes as `05 6c 61 62 65 6c 82 0d 02 61 01 00`. The bitmap `0d`
selects rows 0, 2 and 3. The final four bytes store the first literal,
its reference and the empty literal.

### Bytes and binary64

Two more kinds hold values that have no [table text](table.md) form, such
as file contents or measurements imported from another database.

| Tag | Payload |
| --- | --- |
| 6 | Bytes, using the text dictionary scheme. A literal is a varint of twice its length followed by the raw bytes. Any byte, including NUL, is allowed. Repeated literals are invalid, as for text |
| 7 | Eight little-endian bytes per value: the IEEE 754 binary64 bits, kept exactly, including the sign of zero, infinities and NaN payloads |

For example, a bytes column `b` holding `00 ff` twice encodes its column
as `01 62 06 04 00 ff 01`. In Python these columns have the types `BYTES`
(`bytes` cells) and `REAL` (`float` cells). Bytes count against the same
8 MiB budget as text. Text, JSON and CSV exports refuse bytes columns, and
JSON refuses infinities and NaN. SQLite exports use `BLOB` and `REAL`.
Queries can project, group, order and test these columns for null, but
cannot sum them or compare them with a literal. Readers that predate these
tags reject them as unknown.

The [Lean model](../proofs/TableStorage.md) proves the signed integer
mapping, canonical varint round trips, plain column reconstruction and
bounds for intermediate values in a delta run. The Python code and the
rest of the file format remain outside that proof.

## Changing stored tables

A [KTL1 change log](log.md) records keyed puts and deletes against KTB1
tables in crash-safe transactions, so a table changes without a rewrite
until the log is compacted.

## Limits and checks

Storage has the native reader's limits for one table: 64 columns,
6,291,456 cells and a file of at most `MAX_FILE` (167,772,160 bytes).
A stored table can therefore have more rows than the
[text forms](table.md) allow. The reader checks the size and the checksum
before parsing the schema and the dimensions before allocating columns.
It rejects unknown versions and tags, duplicate names, invalid bitmaps,
overlong integers, malformed UTF-8, repeated literals and trailing bytes.
The encoder refuses a table whose file would exceed `MAX_FILE`.

The decoder sets `fits_text` when the text forms can hold the table,
counting the bytes of every text and bytes cell, repeats included.
A signed integer needs at most 20 decimal bytes. Each text scalar uses
one or more UTF-8 bytes and at most six bytes after escaping. The table
therefore fits when the header, 21 bytes per cell and six times the
total text bytes fit in 8 MiB. The allowance per cell covers a separator
and either the digits, the null marker or a pair of quotes. When this
estimate exceeds the limit, the decoder counts exact literal sizes.

The [query reader](query.md#query-a-stored-table) validates every column.
It can skip unpacking unneeded fixed-width integers and expanding
unneeded runs after checking their bounds. For one-byte differences, each
step lies between -64 and 63. When the starting value allows that entire
range for every step, the reader can skip reconstructing an unused column.
Closer to the endpoints it checks intermediate values, even when the final
value fits. The [Lean model](../proofs/TableStorage.md) proves the bounds
for packed differences and expanded size. The Python reader remains trusted.

Run `python3 -B -m unittest discover -s tests -p 'forms_*.py'` for wire
fixtures, round trips, corruption tests and malformed files with recomputed
checksums. The [fixtures](../tests/forms_storage.py) include all 12 examples
from the [table benchmark](../bench/form_tables.py), tables past the text
limits and headers at the stored limits.
`PYTHONPATH=. python3 -B tests/forms_native.py` compares the native reader,
replay and encoder with this codec, including tables of 65,537 rows and
350,005 cells.

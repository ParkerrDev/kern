# KTL1 change logs

Use a KTL1 log to change [KTB1 tables](storage.md) in place without
rewriting them. Each table keeps its rows in strictly increasing order of
its first few columns, its key. A log holds transactions of keyed puts and
deletes. A reader replays the log over the stored tables. A crash can
interrupt only the last append, and the reader recognizes and drops it. A
transaction is either fully applied or not applied at all.

[Native task helpers](native/README.md) read tables, replay logs and frame transactions in Metal Lang.

## Python API

```python
from forms.log import MAGIC, Delete, Put, apply, read, record
from forms.table import Table

notes = Table(("id", "text"), ((1, "draft"), (2, "done")))
data = MAGIC + record([Put("notes", 1, (1, "final")), Delete("notes", (2,))])
log = read(data)
assert apply({"notes": notes}, log.transactions, {"notes": 1})["notes"].rows == ((1, "final"),)
```

`record` frames one transaction. `read` returns the committed transactions,
the byte length `valid` that they span and whether a torn tail follows.
It raises `ValueError` for a damaged log. `apply` takes the number of key
columns for each table and returns new tables. This Python code is the
reference for native readers and is outside Metal Lang's proof boundary.

## File layout

A log starts with the four bytes `KTL1`. Records follow back to back.
Integers in headers are little-endian. A varint is LEB128, minimal and at
most 64 bits, as in KTB1.

| Bytes | Field |
| --- | --- |
| 4 | Payload length, 1 through 16,777,216 |
| 4 | CRC-32 (IEEE) of the payload |
| 4 | CRC-32 of the previous eight bytes |
| length | Payload: one transaction |

The payload is a varint change count, 1 through 65,536, then each change:

| Field | Put | Delete |
| --- | --- | --- |
| Kind byte | 1 | 2 |
| Table name | Length byte and ASCII name, as in KTB1 | Same |
| Key count byte | 1 through 64 | 1 through 64 |
| Cells | Varint width, at least the key count and at most 64, then that many cells | Key count cells |

Each cell starts with a tag byte that reuses the KTB1 column tags:

| Tag | Cell |
| --- | --- |
| 0 | Null |
| 1 | Signed 64-bit integer, zigzag varint |
| 2 | Text: varint byte length, UTF-8 without NUL |
| 6 | Bytes: varint length, raw bytes |
| 7 | Binary64: eight bytes, little-endian bits |

Key cells are integers, text or bytes, never null or binary64. A payload
must be consumed exactly. For example `Put("t", 1, (5, "hi", None))`
followed by `Delete("t", (-1,))` is the payload
`02 01 0174 01 03 010a 02026869 00 02 0174 01 0101`.

## Reading

Read from the magic and stop at the first byte that does not start a valid
record: a complete header with a matching header CRC and an in-range
length, a complete payload with a matching CRC, and a payload that parses.
The records before that byte are committed. Their end is `valid`.

- If no valid record starts anywhere after that byte, the log is torn: an
  append was interrupted. The bytes after `valid` are ignored. This covers a
  short file, an unwritten zero-filled tail and a damaged final record.
- If a valid record starts later, committed data follows the damage. The
  log is refused.
- A file shorter than four bytes that is a prefix of the magic is an empty
  torn log with `valid` zero. Any other start is not a KTL1 log.

A torn final record cannot be told apart from damage to the last committed
record. Both are dropped. Damage to any earlier record is always refused.

## Replaying

Replay transactions in order. A put finds the row whose first `key` cells
equal the put's first `key` cells. It replaces that row, or inserts the new
row in key order. A delete removes the row with that key, or does nothing.
Key order compares integers numerically and text and bytes byte by byte.
A change must name a known table, use its key count and, for a put, its
width. Every change carries whole rows, so replaying a log over tables that
already contain some or all of its effects gives the same tables.

## Writing

1. Take an exclusive `lock` on a lock file next to the log. Readers take a
   shared lock while they read the tables and the log.
2. Read the log. If it is torn, `resize` it to `valid` and `sync` it. If
   `valid` is zero, write the magic and `sync`.
3. Append the record with one `write` to a descriptor opened for appending,
   then `sync`. The transaction is committed when `sync` returns.

## Compacting

Holding the exclusive lock, write each changed table to a temporary file,
`sync` it, `rename` it over the table and `sync` the directory. Then write
a temporary log that holds only the magic, `sync` it, rename it over the
log and `sync` the directory. A crash at any point leaves tables that the
old log still replays to the same state, because replay is idempotent.

## Limits and checks

[tests/forms_log.py](../tests/forms_log.py) checks the wire example, round
trips of every cell kind, every truncation of a three-record log, zero and
damaged tails, every single-bit flip in a record followed by committed
data, a checksummed payload that does not parse, replay errors, and for 200
random cases that replaying twice and replaying after a partial compaction
both give the final tables. Native task operations for durable files are
described in [tasks](../docs/tasks.md#file-changes).

# Task JSON ABI

`json`, `jsonmap` and `jsonwrite` move JSON text in and out of record
buffers. The routines are written in freestanding C in [json.c](json.c) and
compiled by [json.py](json.py) into [json-x86_64.s](json-x86_64.s), which is
what the compiler build uses. Building Metal Lang needs no C compiler. The record
forms require x86-64. AArch64 rejects them with E09. See also the
[span forms](#span-forms) available on both targets.

Copy the half-open text range `[json_code_begin, json_code_end)` as a unit.
It starts with three little-endian signed 32-bit offsets relative to
`json_code_begin`. The code has no relocations and refers to nothing
outside the range.

| Index | Operation | Operands pushed, first to last | Result |
| --- | --- | --- | --- |
| 0 | `json` | rows base, rows bytes, text base, text bytes, cursor base, cursor words, source base, source bytes, start, length | Elements decoded |
| 1 | `jsonmap` | the same ten | Members decoded |
| 2 | `jsonwrite` | output base, output bytes, offset, rows base, rows bytes, row, text base, text bytes | End offset in the output |

The caller pushes the operands as 64-bit words, then runs
`mov rdi,rsp`, `lea rsi,[rip+schema]`, `call entry` and
`add rsp,8*count`. Each entry aligns the stack to 16 bytes and calls the C
routine, which keeps rbx, rbp and r12 through r15. A negative result is an
errno with its sign reversed. Allow 48 KiB of stack: the deepest decode uses
about 18 KiB.

## Schema

The compiler emits one schema per call, behind a jump, from the layout of
the record operand. Every layout reachable from it appears once. All
numbers are little-endian u32 unless marked.

| Offset | Field |
| --- | --- |
| 0 | Record size in bytes |
| 4 | Field count, 1 through 64 |
| 8 | Offset of the `present` field, or `0xffffffff` |
| 12 + 16j | Field `j`: name offset from the schema start, `kind << 16` or name length, field offset in the record, and (i32) the nested schema offset relative to this schema |

Names are the field names in bytes, without terminators. They are at most
255 bytes, and the whole schema at most 64 KiB.

| Kind | Field |
| --- | --- |
| 0 to 7 | `u8`, `i8`, `u16`, `i16`, `u32`, `i32`, `u64`, `i64` |
| 8 | Text: a nested layout `{ start: i64, length: i64 }`, exactly these fields in this order |
| 9 | Value: a nested layout `{ start: i64, length: i64, kind: u8 }` |
| 10 | Any other nested layout |
| 11 | A `u64` field named `present` |

## Decoding

The decoder accepts exactly RFC 8259 JSON. It follows `serde_json`: at
most 127 nested arrays and objects, no byte order mark, strings without
raw control characters, escapes with paired surrogates only, and UTF-8
validated by Unicode table 3-7. Like `serde_json`, which reads every
number that is not a 64-bit integer as binary64, it rejects a number whose
magnitude rounds to infinity: at least 2^1024 - 2^970, compared exactly.
`serde_json` computes that rounding approximately, so numbers within a few
units in the last place of the limit can differ. Leading and trailing
space, tab, carriage return and line feed are allowed. Bytes after the
value are an error.

Each record is first reset: integers zero, text and value lengths -1, kind
0, and nested records reset the same way. Then each object member whose
name equals a field name, after escapes, decodes into that field. Other
members, including one named `present`, are validated and skipped. Members
are processed in order, so a later duplicate replaces an earlier one. A
field receives:

* An integer field: a JSON integer that fits its type. A fraction, an
  exponent, `-0`, an out of range number or any other kind leaves it zero.
* A text field: a JSON string, decoded and appended to the text arena.
  Anything else leaves it null.
* A value field: a string decoded into the arena with kind 1, `null` as
  kind 0 with length -1, or any other value as its exact source bytes with
  kind 2 for a number, 3 for `true`, 4 for `false`, 5 for an object and 6
  for an array. Every value counts as received, so `present` tells a
  `null` member from a missing one.
* A nested record: an object, decoded by the same rules into it. Anything
  else leaves it reset.

Bit `j` of the `present` field is set when field `j` received a value and
cleared when a later duplicate did not. Each nested record keeps its own
mask.

The arena fill offset is `cursor[0]`. It must lie within the text buffer.
Text is appended there, and on success the new fill offset is stored back.
On failure the cursor is unchanged and records and arena bytes past it may
hold partial results.

`json` decodes an object into row 0, or an array into consecutive rows, one
element each. An element that is not an object leaves its row reset with an
empty mask. The result counts every element, and elements past the last row
are validated but not stored, so a result above the row count means the
rest were dropped, as `snprintf` reports a truncated length. `jsonmap` decodes each member of an object into a row. The
member name is the row's first field, which must be text, and the member
value, when it is an object, fills the other fields. The first field is not
matched by name inside the value. Members past the last row are counted and
validated in the same way.

| Errno | Meaning |
| --- | --- |
| 22 | Malformed JSON, nesting deeper than 127, an invalid slice or cursor |
| 28 | The text arena is full |
| 34 | A number rounds to infinity as binary64 |
| 74 | Valid JSON of the wrong shape, such as a number, or an array for `jsonmap` |
| 84 | A string holds invalid UTF-8 |

## Encoding

`jsonwrite` writes row `row` as a compact object at `offset` in the output
and returns the offset after it. Fields appear in layout order. With a
`present` field, only fields whose bit is set appear, otherwise all fields
appear. The `present` field itself never appears.

* Integers are written in decimal.
* Text is quoted as `serde_json::to_string` quotes a string: `\"`, `\\`,
  `\b`, `\f`, `\n`, `\r` and `\t`, other bytes below 0x20 as `\u00XX` with
  lowercase hex, everything else unchanged. Length -1 writes `null`.
* A value field writes `null` for kind 0 or length -1, `true` or `false`
  for kinds 3 and 4, a quoted string for kind 1, and its bytes for kinds 2,
  5 and 6 after checking that they hold exactly one number, object or array.
* A nested record writes a nested object by the same rules.

| Errno | Meaning |
| --- | --- |
| 22 | A slice outside the text buffer, an unknown value kind, bytes that are not one value of their kind, or a row outside the buffer |
| 28 | The output is full |
| 84 | Text that is not UTF-8 |

The output may already hold partial bytes when an error is returned.

## Span forms

A writable word array selects a separate [scanner](json_spans.c) with no
layout descriptor. The compiler pushes the spans base and word count,
paths base and capacity in bytes, paths size, source base and capacity
in bytes, start, length and a literal mode (0 for one document, 1 for
JSON Lines, 2 for array elements). The adapter consumes all ten words. The top word holds the
mode. The return register carries the path count, row count or a negative
errno. The compiler budgets 48 KiB for the scanner.

The scanner keeps a bit per active path. A matching key clears its
descendant slots before the replacement is read. A completed match
stores the byte offset and length in row order. Zero-length slots denote
missing values. See [the task contract](../../docs/tasks.md#json-field-selection).
The [Lean model](../../proofs/JsonSpans.lean) covers replacement, slot
bounds and conditional read and capture bounds. Parser correctness and
machine code equivalence remain outside that proof.

## Compact output

The [writer](json_compact.c) takes ten words in push order. They are
the output base and capacity, destination offset, work base and word
count, source base and capacity, start, length and literal mode.
Bit 0 selects JSON Lines. Bit 1 selects sorted keys. The compiler checks
the mode and disjoint buffers and allows 48 KiB for bounded recursion.
The adapter returns the end offset or negative errno.

Each live object stores two words per distinct member at the low end
of the workspace. The first points to the latest occurrence. The second
packs the quoted key width and exclusive field end into 32 bits each.
The task storage limit of 512 MiB bounds both quantities. After 16 members the next lookup reserves an index at
the high end, starting at 64 words and doubling at half occupancy. Each
candidate match checks the complete normalized key. A repeated key
updates the original pair of words. At the closing brace, the writer
gathers the surviving ranges once using the released index space. If
that space is too small, unsorted objects use in-place rotations, which
may take quadratic time. Sorting an object with at least two keys uses
two more words per member and space for the object body including
repeated fields, rounded up to whole words. Arrays retain their order.
The [Lean model](../../proofs/JsonObjects.lean) covers key replacement,
rotation and conditional offset bounds. The parser, hash index, sorting
algorithm and emitted code still need full verification.

Run `python3 native/task/json_spans.py` to generate the relocation-free
selectors and writers for both architectures. The check compares exact assembly with the recorded clang
version. Other versions run the functional tests on the committed code.

## Reproduction

`python3 native/task/json.py` regenerates the assembly with clang and
fails if the result refers to anything it does not define, keeps data
outside the text section or needs a relocation. `--check` compares the
committed file with a fresh build when the clang version matches.
`make json-test` runs [tests/task_json.py](../../tests/task_json.py), which
compares every record byte, arena byte, cursor, row count, output and error
number with a model of these rules and checks the model against Python's
`json` module.

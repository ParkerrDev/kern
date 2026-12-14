# KTB1 integer and size proofs

Run `lean -j1 -DwarningAsError=true proofs/TableStorage.lean` from the repository
root. [The model](TableStorage.lean) uses Lean's standard library. The proofs
cover integer tokens and bounds used for delta runs, one-byte differences
and expanded size in [the Python table codec](../forms/storage.py).

## What a successful read means

For any signed integer `x`, any input and any remaining bytes, `exact_signed`
says the decoder returns exactly `x` and those remaining bytes if and only if
both of these conditions hold.

1. The value lies in the signed 64-bit range, including its endpoints.
2. The input is the canonical encoding of `x` followed by those remaining bytes.

This works even when the suffix starts with another integer. For example,
`80 01 03` in hexadecimal first decodes to 64, leaving `03` to decode to
negative two. A reader accepting `80 00` as a second spelling of zero would
violate the theorem. The model rejects that spelling.

| Python operation | Theorem | Property |
| --- | --- | --- |
| `_signed` and `_Reader.signed` | `signed_shift`, `unsigned_shift`, `range`, `unzig_zig`, `zig_unzig` | The sign mask is zero or all ones. Shifts and conditional complement implement a bijection between i64 and u64. |
| `_put` | `bytes`, `length_iff`, `length64` | Every emitted byte fits in eight bits. At most k bytes are needed exactly when the value is below 128 to the power k, for positive k. Every u64 fits in ten bytes. |
| `_Reader.unsigned` | `canonical`, `tenth`, `exact` | Only minimal spellings fit the decoder. For a canonical ten-byte token the u64 bound holds exactly when its last byte is 1. |
| Plain integer payload | `unique_prefix`, `read_column` | Two accepted prefixes of one stream agree on value and remainder. Reading the given number of non-null integers recovers their sequence and leaves the suffix untouched. |
| Delta runs | `run_bound` | Given a valid base and final value, every intermediate step fits i64, including for negative steps. The argument uses exact integer arithmetic. |
| Packed tokens | `short_column` | For a sequence of bytes below 128, decoding their ZigZag values independently agrees with the canonical reader and consumes exactly that sequence. |
| Packed differences | `short_sum`, `short_prefix` | For a base at least 64 times the count above the minimum and 63 times the count below the maximum, every prefix sum added to the base fits i64. |

## Expanded size

`fits` proves a sufficient condition for a table to fit a byte budget.
The header length is an input to the theorem. The model adds a separator
before every cell and uses the full literal even for repeated values.
`digit_bound` bounds the decimal magnitude of any signed 64-bit integer
by 19 digits. One sign byte brings the maximum to 20. `text_bound` covers
bare UTF-8 and JSON strings with UTF-8, backslash escapes and six-byte
control escapes. The model charges two extra bytes for quotes.

For either count of text units, the number of scalars or the number of
UTF-8 bytes, `cell_bound` and `expansion_bound` establish this inequality.

```text
expanded bytes <= header bytes + 21 * cells + 6 * text units
```

Failing the estimate says nothing about whether the table fits. The
reader then measures the exact size. That fallback and the correspondence
between the model and Python's JSON encoder still need independent checks.

## Proof boundary

Lean models the wire format with natural numbers and integer arithmetic.
The writer uses division and remainder by 128. The reader combines a
seven-bit digit with 128 times the remaining value. Python accumulates
disjoint bit fields and checks overflow as it reads the tenth byte.
The Lean reader caps the read at ten bytes and checks the final value.
The proof establishes the mathematical specification independently.
It does not verify the Python interpreter or translate the implementation
into Lean.

The choice of column encoding, fixed-width payloads, presence bitmaps,
text dictionaries, run grouping, dimension checks and checksum are outside
these theorems. See the [wire format](../forms/storage.md) and
[executable checks](../tests/forms_storage.py) for those behaviors.

# KTB1 integer proofs

Run `lean -j1 -DwarningAsError=true proofs/TableStorage.lean` from the repository
root. [The model](TableStorage.lean) uses Lean's standard library. The proofs
cover integer tokens and one bound used to expand delta runs in
[the Python table codec](../forms/storage.py).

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
text dictionaries, run grouping, file limits and checksum are outside
these theorems. See the [wire format](../forms/storage.md) and
[executable checks](../tests/forms_storage.py) for those behaviors.

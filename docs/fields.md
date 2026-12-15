# Select and aggregate fields with lfields

Run `make lfields` on Linux x86-64. Each command reads standard input.
The field delimiter and output separator default to a tab. Field numbers
start at one. The same executable accepts every operation.

```sh
printf 'blue,12,up\nred,-2,down\n' | build/lfields -d , -o : pick 3 1
# up:blue
# down:red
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

Use `-d BYTE` and `-o BYTE` before the operation. Without `-o`, the
output separator follows `-d`. Fields use literal byte boundaries.
Quotes, carriage returns and backslashes in the input are data. A missing
column is empty. The sum requires each field to pass [parse64](tasks.md)
and every running total to fit. Keys compare byte for byte, so `01`
and `1` are distinct.

LF ends a record. The last record may omit LF. Every output record
ends in LF. Arguments cannot contain LF and a substitution needs a
nonempty search string. The stream may exceed memory. Limits are
16 MiB per input record excluding LF, 64 selected columns numbered
1 through 4,096, 16,384 distinct keys and 8 MiB of distinct key bytes.
Invalid requests, malformed numbers, overflow and limit failures exit
with status 2. Earlier output may already have been written.

[Source](../utilities/lfields.kn) and [differential tests](../tests/fields.py)
cover the native build and emulated AArch64. Run `make fields-test`
to exercise both, including inputs larger than the record buffer.

# Edit distance without a table clearing pass

The [Metal](inline.kn) and [C](inline.c) programs each take 226 tokens.
[Go](inline.go) takes 186. These counts use o200k_base on complete
formatted files including the argument loop, length check and output.
They measure source length only. See the [paired timings](cost.md) for these
forms. The [striped study](../stripes/seed/README.md) uses a different
algorithm and different programs.

Each argument holds two byte strings, split at half its length rounded
down. The program prints the sum of their edit distances. A string
longer than 256 bytes rejects the whole launch with status 2 before
output. The three earlier shared-index sources used 277, 281 and 239
tokens respectively. Those C and Go programs assume valid lengths.
Here the C and Go loops explicitly check length, and Metal checks
capacity when copying the argument.

The [shifted recurrence](../../../proofs/ColumnDistance.lean) stores
distance minus column number. Row zero therefore contains only zeros.
Metal reads no stored value on the first row. Every subsequent row
reads the range just overwritten by the preceding row of the same
argument. C and Go use zero-initialized local arrays. All three keep
the last cell in a scalar. When no row runs, the shorter length is
zero, and adding back the width returns the full input length.

[FirstRow](../../../proofs/FirstRow.lean) checks the first and later
row choices, index bounds, the cell calculation and recovery of the
final score. The update can use `old < diag` because setting the
diagonal to `old + 1` when the two are already equal has no effect.
The proof covers the arithmetic and index facts. The executable tests
check table reuse and control flow.

## Replay

Use the [field environment](../../field/README.md), clang-format,
Go 1.26.11, Lean and QEMU. The [test](test_inline.py) compares each
program with the field oracle on 5,501 inputs individually and in
groups. It includes every string over bytes 1 and 255 through length
ten and alternates full buffers with changing lengths. It checks
empty launches and a 257-byte argument after a valid one. Both Metal
profiles run on x86-64 and emulated Arm64 with map identity checks.

```sh
make metal metal-cross build/metalfmt build/kern-frame
.venv/bin/python -m unittest evaluation.diagonal.shared.test_inline evaluation.diagonal.shared.test_index
```

# Checked sums in edit-distance reads

Both loops first read a row word at `j`, then test the byte at `base + j`.
The successful row read proves that `j` is nonnegative. On optimized
x86-64 the compiler carries that fact into the following if condition.
It replaces the complete register move, addition and overflow branch
with a four-byte LEA. The unsigned comparison and trap still precede
the load. The column image fell from 1,679 to 1,671 bytes and held
from 1,689 to 1,681. The compiler itself grew by 104 bytes.

With either signed operand nonnegative the sum cannot underflow.
Positive overflow gives an unsigned word larger than every buffer.
Two unchecked minimum integers would wrap to zero, so the existing
bound matters. Loop headers discard entry facts and stores keep the
original overflow and access checks on opposite sides of the value
expression. See [the guard and read proofs](../../proofs/CheckedChoice.lean)
and [encoding and trap tests](../../tests/checked_choice.py). The proof
models the arithmetic and read continuation. Register selection and
fact invalidation are tested separately.

## Two sessions on CPU 10

Each cell gives the two session medians of paired Metal time divided
by the named peer. Below one favors Metal. Prior is the same source
built at 6c5b7825. Each size has 12 measured blocks per session.

| Form | Inputs | Prior | GCC | Go |
|---|---:|---:|---:|---:|
| Column | 256 | 0.875 / 0.885 | 0.902 / 0.956 | 0.488 / 0.524 |
| Column | 4,096 | 0.865 / 0.868 | 1.455 / 1.350 | 0.937 / 0.864 |
| Held | 256 | 0.926 / 0.938 | 1.044 / 1.038 | 0.542 / 0.579 |
| Held | 4,096 | 0.921 / 0.910 | 1.589 / 1.469 | 0.964 / 0.950 |

At 4,096 inputs column improved in 12 and 11 pairs versus prior,
held in 12 and 10. The second through eleventh ordered ratios were
0.697 to 0.935 and 0.763 to 0.977 for column, 0.872 to 0.971 and
0.782 to 1.012 for held. Those descriptive ranges crossed one for
Go in all four large runs. GCC won 46 of the 48 large pairs.
The forms solve one task. In a separate comparison of 48 field,
48 compact and 48 renewed optimized images, only renewed edit changed.

Each report also contains 8 measured builds, 12 no-input launches
and 24 single-input blocks per compiler. Block -1 warms each phase.
These short phases show no consistent improvement over prior.
Metal's build medians ranged from 0.241 to 0.299 ms, no-input launches
from 144 to 194 microseconds and single inputs from 162 to 203
microseconds. Every session recorded CPU pressure and throttling.
Some also recorded I/O pressure or GPU throttling. A separate Lean
replay on CPU 26 could overlap the start. These are local observations.
Independent acceptance remains open.

Full source counts with o200k_base are 277 Metal, 287 C and 241 Go
for column, 284 Metal, 294 C and 248 Go for held. The compiler change
leaves source counts unchanged. These counts do not measure total
tokens spent completing a task.

## Reproduction

Build `metal` in a separate export of 6c5b7825 and set PRIOR to its
absolute path. Build this revision with `make metal`. Use the field
environment with tiktoken, GCC 16.2.1 and Go 1.26.11. From the root
run the following with a free logical CPU. The runner checks outputs
before timing and hashes every timed rebuild. Keep raw host observations
local. The four bounded JSON reports include their digests and risk flags.

```sh
set -e
for session in 1 2; do
    forms="column held"
    if test "$session" = 2; then forms="held column"; fi
    for form in $forms; do
        nice -n 15 python3 -m evaluation.diagonal.bounded --cpu 10 \
            --session "$session" --form "$form" --prior "$PRIOR" \
            "build/$form$session.json"
    done
done
python3 -m unittest evaluation.diagonal.test_bounded
python3 -m evaluation.diagonal.check_bounded --prior "$PRIOR"
python3 -m evaluation.renewal.check
```

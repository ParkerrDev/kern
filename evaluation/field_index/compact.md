# A smaller grouping index

[Metal lfields](../../utilities/lfields.kn) handles the same 131,072 keys
and 8 MiB of key bytes as the [growing index](README.md). It now reserves
1,048,576 bytes for slots, down from 4,186,112. The optimized x86-64
executable grew by 208 bytes to 42,608.

In both local sessions, all three queries used less peak memory at 16,384
and 65,536 keys than on [ce9b0605](https://github.com/ParkerrDev/metal-lang/commit/ce9b060538eb8c75b3e480bafa45032d305182c4).
At 65,536 keys the median saving was 1,440 KiB in every case. Count and
frequency also used less elapsed and CPU time at this size. The intervals
for mean included parity.

At 128 keys the separate elapsed medians rose slightly on every query.
All intervals against the previous build included parity at that size.
At 16,384 keys, the peak RSS medians fell by 200 to 444 KiB. The timing
intervals there included parity.

## Matched runs

Each cell gives medians from [session one](compact1.json) and
[session two](compact2.json) in that order. RSS counts resident pages
as reported by the kernel. It can vary even with identical inputs.

| Query | Keys | Compact KiB | Previous KiB | Compact ms | Previous ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| count | 128 | 552 / 556 | 762 / 554 | 7.17 / 7.29 | 7.12 / 7.13 |
| count | 16,384 | 760 / 720 | 960 / 960 | 12.74 / 12.81 | 12.85 / 12.83 |
| count | 65,536 | 2,400 / 2,400 | 3,840 / 3,840 | 17.64 / 16.42 | 19.52 / 17.63 |
| mean | 128 | 760 / 556 | 764 / 758 | 9.76 / 9.75 | 9.72 / 9.72 |
| mean | 16,384 | 758 / 756 | 1,200 / 1,200 | 17.24 / 17.25 | 17.32 / 17.24 |
| mean | 65,536 | 2,880 / 2,880 | 4,320 / 4,320 | 26.84 / 27.09 | 29.28 / 28.47 |
| freq | 128 | 756 / 762 | 760 / 550 | 5.83 / 5.88 | 5.80 / 5.87 |
| freq | 16,384 | 720 / 738 | 960 / 960 | 10.20 / 10.17 | 10.36 / 10.39 |
| freq | 65,536 | 2,400 / 2,400 | 3,840 / 3,840 | 14.34 / 13.53 | 15.45 / 15.40 |

Metal finished sooner than Blood bawk 0.1.1 in 536 of 540 measured pairs.
All 54 [intervals against Blood](compact.csv) favored Metal across
elapsed time, CPU time and peak RSS. These are three operations on six
generated inputs, with repeated fixed-width keys and exact integer means.
Blood has a broader AWK language. These comparisons do not establish a
general speed or memory advantage. Both sessions recorded CPU and I/O
pressure and throttling, with memory pressure in the first. Local results
are unscored.

The [runner](run.py) uses the [same protocol](README.md#scope) with both
Metal executables present for all nine workloads. Every input, expected
output and Blood image matches the previous study. For each query each
tool occupies each position ten times in 30 measured rounds. There are
1,728 launches including two warmup rounds per session. Sorting Blood
output for comparison happens outside the timed interval. The paired
median ratio divides the compact result by the peer result within each
round. The fifth and 26th ordered ratios bound a common median with
family error at most 0.00643 across 108 comparisons under independent
rounds. Host activity can make successive timings dependent.

## How growth works

The index uses four bytes per slot instead of eight. The low 18 bits hold
a one-based key ID. A 14-bit tag can skip a byte comparison on a mismatch.
The full 18-bit hash fits above the key's 24-bit start offset. At growth
the program clears the active slots in pairs, doubles the range into
untouched zeroed memory and inserts IDs in first-seen order. It can
recover every home slot without hashing the keys again. Long collision
chains can still make a rebuild expensive.

The [Lean model](../../proofs/FieldIndex.lean) proves that rebuilding a
table from the packed starts puts every ID on a live probe path. It
counts occupied slots, proves that a vacancy exists for the next ID and
checks that the search stops at the first vacancy. It assumes a clear
destination, bounded offsets, bounded hashes and the stated capacity
invariant. The proof covers an abstract array. It does not verify the
native image or prove the source and model equivalent.

The [field tests](../../tests/fields.py) exercise wrapping probe chains,
different hashes with the same tag, updates to a full index and the
8 MiB offset. The [replay](replay.py) rebuilds both timed utilities,
checks their digests, then compares the real program with six changed
builds on inputs chosen to expose each error.

## Reproduce

Start from this revision and the [field prerequisites](README.md#reproduce).
The compiler sources are unchanged from `ce9b0605`. The two studies used
different build directories embedded in debug information, so their full
compiler hashes differ. The previous utility executable reproduced exactly.
The archive checks bind both sessions to the earlier utility, fixtures,
timer and Blood binary.

```sh
make -j1 kern
python3 -m evaluation.field_index.replay
python3 -m unittest evaluation.field_index.test_index
python3 -m evaluation.field_index.run --compact
make -j1 fields-test
```

For fresh timings on an available CPU, use a new directory and select the
CPU for that machine. The original sessions used CPU 26.

```sh
work=$(mktemp -d /var/tmp/compact.XXXXXXXX)
export TMPDIR="$work"
git show ce9b0605:utilities/lfields.kn > "$work/old.kn"
for i in 1 2
do
  nice -n 15 ionice -c3 taskset -c 26 python3 -m evaluation.observe run \
    -o "$work/observer$i.json" -- python3 -m evaluation.field_index.run \
    --compact --seed $((2612260+i)) --old "$work/old.kn" --output "$work/compact$i.json"
done
```

Pass each decoded session to `evaluation.field_index.run.rows` to compute
fresh comparisons. The command without timing arguments prints the
archived CSV.

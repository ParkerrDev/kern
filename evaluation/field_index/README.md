# Grouping more than 16,384 keys

The [compact index follow-up](compact.md) compares the replacement with
the growing index measured here.

[Metal lfields](https://github.com/ParkerrDev/metal-lang/blob/ce9b060538eb8c75b3e480bafa45032d305182c4/utilities/lfields.kn) accepts up to 131,072 distinct
keys within the existing 8 MiB payload budget. With 16,385 lines from
`key0` through `key16384`, the [old utility](https://github.com/ParkerrDev/metal-lang/blob/d41fe9b3d365cf9c4257fcaa3380b062a012ec73/utilities/lfields.kn)
exited 2 on `count 1`. Blood bawk 0.1.1 and the new utility returned
16,385 counts of one. At 131,072 keys, updates still work but a new
key fails. The [executable checks](../../tests/fields.py) cover both
boundaries, wraparound collisions, first-seen order and checked sums.

## Results

Each query processes 262,144 key occurrences. Times are median elapsed
milliseconds on warm files. The two numbers in each cell come from
separate sessions on the same shared Linux x86-64 host.

| Query | Keys | Metal | Blood bawk | Previous Metal |
| --- | ---: | ---: | ---: | ---: |
| count | 128 | 7.46 / 7.08 | 11.93 / 11.60 | 7.70 / 7.17 |
| count | 16,384 | 12.99 / 12.69 | 23.94 / 22.86 | 14.19 / 13.56 |
| count | 65,536 | 19.51 / 17.79 | 54.25 / 50.61 | over limit |
| mean | 128 | 10.34 / 9.61 | 19.97 / 18.30 | 10.15 / 9.45 |
| mean | 16,384 | 17.63 / 17.45 | 38.78 / 37.76 | 19.00 / 18.07 |
| mean | 65,536 | 28.87 / 28.12 | 88.27 / 86.99 | over limit |
| freq | 128 | 6.57 / 5.72 | 9.43 / 8.80 | 6.13 / 5.67 |
| freq | 16,384 | 10.85 / 10.38 | 20.20 / 19.36 | 11.55 / 10.92 |
| freq | 65,536 | 16.55 / 15.21 | 48.63 / 46.43 | over limit |

Metal finished sooner than Blood in 536 of 540 measured pairs. All 54
[intervals](medians.csv) against Blood favored Metal across elapsed time,
CPU time and peak RSS. At 65,536 keys, median peak RSS was 3,840 to
4,320 KiB for Metal and 11,306 to 14,922 KiB for Blood. Metal implements
a bounded set of operations. Blood implements a much broader AWK language.

Compared with the previous Metal build, the executable grew from 41,564
to 42,400 bytes. At 16,384 keys all six CPU intervals favored the new
build and all six RSS intervals favored the old one. Peak RSS medians
rose by 204 to 240 KiB. Four of six elapsed intervals favored the new
build. At 128 keys the elapsed medians rose for both `mean` and `freq`
in both sessions. All small-case intervals against the old build included
parity. The growing index trades space for capacity. It reserves 523,264
eight-byte slots across nine tables, touching each table only as needed.

## Scope

[Run one](run1.json) and [run two](run2.json) record commands, hashes,
orders and all 1,536 launches including warmups. The [runner](run.py)
shuffles fixed-width keys on every pass. Count and mean use the same
two-column files. Every key sees signed offsets that cancel over a full
input, so the means are exact integers. Frequency uses four nonempty
fields per record. These are nine query and cardinality combinations
on six generated inputs. They do not cover arbitrary programs, variable
key lengths, skew, cold reads or general AWK semantics.

A [small parent process](../distance/measure.c) inside bubblewrap times
fork through wait with regular-file stdin and piped stdout. Python checks
each Metal result in first-seen order and compares sorted complete lines
for Blood outside the timer. Each session has two warmups and 30 measured
rounds. Query order varies and every tool occupies each position equally
often per query. The previous build only enters the six supported cases.

The CSV reports separate medians and the median of the 30 paired ratios
(Metal divided by peer). Bounds are the fifth and 26th ordered ratios.
Under independent pairs with a common median, a two-sided sign bound and
a union bound across 90 comparisons give family error at most 0.00536.
Timing drift can violate independence. Both sessions recorded CPU,
memory and I/O pressure and increased throttling counters. The same host
and inputs served for the pilot. All results are local and unscored.

[Ten Lean theorems](https://github.com/ParkerrDev/metal-lang/blob/ce9b060538eb8c75b3e480bafa45032d305182c4/proofs/FieldIndex.lean) cover the arithmetic of
table growth, entry encoding, addressing and probing. They show that
a linear probe can reach any given vacancy and that filling a vacancy
preserves earlier probe paths. Existence of a vacancy from the actual
table contents, the full rehash loop, input handling and machine code
remain outside this model.

## Reproduce

Use the compiler at [d41fe9b3](https://github.com/ParkerrDev/metal-lang/commit/d41fe9b3d365cf9c4257fcaa3380b062a012ec73)
with the utility at `ce9b0605`. Install bubblewrap, a C compiler and
the [pinned Linux x86-64-v3 bawk](../cli/README.md) under
`.research/blood/bawk-files/bawk`. The runner checks its SHA-256.
The sessions used Python 3.14.10 on one i9-14900HX core at nice 15.
Choose a free CPU and fresh paths on disk. From the repository root run

```sh
make -j1 kern
work=$(mktemp -d /var/tmp/fields.XXXXXXXX)
export TMPDIR="$work"
git show d41fe9b3:utilities/lfields.kn > "$work/old.kn"
for i in 1 2
do
  nice -n 15 ionice -c3 taskset -c 26 python3 -m evaluation.observe run \
    -o "$work/observer$i.json" -- python3 -m evaluation.field_index.run \
    --seed $((2612160+i)) --old "$work/old.kn" --output "$work/run$i.json"
done
python3 -m unittest evaluation.field_index.test_index
python3 -m evaluation.field_index.run
make -j1 fields-test
```

The last three commands replay the archived evidence, print its CSV
and run the native and emulated checks. For a fresh session, pass the
decoded JSON object to `evaluation.field_index.run.rows`. Compare the
compiler, utility and input hashes before comparing timings.

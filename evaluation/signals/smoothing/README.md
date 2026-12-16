# Smoothing with one running total

See the [checked offset study](offset.md) for later compiler measurements on the same helper.

The [shared helper](shared.kn) costs 153 tokens against 155 for
[matched C](shared.c) and 138 for [Go](shared.go). It also fits the
[original C budget](../../field/programs/smoothing/main.c) of 155.
At 4,096 inputs it won 23 of 24 blocks against the earlier 148-token
Metal control and 14 of 24 against the 161-token [local subtotal](candidate.kn).
Matched GCC still had the lower paired median in both sessions.

Each program sums position-weighted three-digit averages. One new byte
and the previous byte form a pair. Adding the preceding pair supplies
the weights 1, 2, 1. The first position has weight zero. Both new forms
add each term directly to the task total. One calls a procedure for
each argument. The [inline form](inline.kn) puts the digit loop inside
the argument loop and costs 142 tokens. On optimized x86-64 the helper
keeps the last byte, pair and index in registers. The inline form
reloads them from the frame. Both read and write the running total in
task storage. All additions, multiplications and indexing remain checked.

## Matched forms

Pairs show session one / two. Build, empty launch and single input use
median microseconds per command. Batches use median microseconds per
input including launch and output. File sizes cover executables alone.
Tokens use o200k_base over complete formatted sources, excluding the
work to develop, test or prove them.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| inline.c | 155 | 16024 | 23753 / 23001 | 268 / 271 | 264 / 263 | 1.125 / 1.160 | 0.189 / 0.191 |
| inline.go | 134 | 2393014 | 79795 / 80554 | 486 / 467 | 466 / 473 | 1.946 / 1.997 | 0.258 / 0.255 |
| inline.kn | 142 | 1527 | 230 / 219 | 143 / 137 | 133 / 138 | 0.700 / 0.725 | 0.212 / 0.215 |
| shared.c | 155 | 16048 | 23612 / 23424 | 265 / 266 | 258 / 265 | 1.133 / 1.164 | 0.192 / 0.191 |
| shared.go | 138 | 2393409 | 80521 / 81596 | 498 / 469 | 467 / 480 | 1.988 / 1.996 | 0.290 / 0.291 |
| shared.kn | 153 | 1484 | 238 / 227 | 136 / 136 | 133 / 136 | 0.683 / 0.680 | 0.194 / 0.191 |

At 256 inputs the helper beat matched C and Go in every block.
At 4,096 it beat matched Go in all 24 and matched C in ten.
Median within-block Metal/C ratios were 1.006 and 1.004. The second
through eleventh observations were 0.952 to 1.112 and 0.958 to 1.071.
That small difference leaves the comparison unresolved. Against
inline Metal the helper ratios were 0.907 and 0.905 with 23 wins.
Inline Metal beat inline Go in all 24 but inline C in only one.

## Prior programs

The separate control sessions retain the two new Metal images. They
also include the [local subtotal](../README.md) as candidate.kn and
the three [renewal sources](../../renewal/cases.py) as control files.
Compare within each group of sessions.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| candidate.kn | 161 | 1494 | 234 / 211 | 134 / 132 | 135 / 133 | 0.705 / 0.682 | 0.195 / 0.194 |
| control.c | 158 | 16024 | 25201 / 24108 | 259 / 258 | 263 / 262 | 1.194 / 1.148 | 0.192 / 0.190 |
| control.go | 126 | 2393126 | 84198 / 80296 | 473 / 465 | 471 / 479 | 2.076 / 1.978 | 0.253 / 0.253 |
| control.kn | 148 | 1514 | 227 / 210 | 133 / 136 | 137 / 136 | 0.723 / 0.711 | 0.211 / 0.207 |
| inline.kn | 142 | 1527 | 230 / 211 | 133 / 133 | 134 / 137 | 0.732 / 0.709 | 0.206 / 0.214 |
| shared.kn | 153 | 1484 | 223 / 229 | 136 / 135 | 136 / 134 | 0.711 / 0.694 | 0.192 / 0.191 |

Against the 148-token control the helper used five more source tokens
and 30 fewer executable bytes. Its paired ratios were 0.968 and 0.976
at 256, then 0.909 and 0.942 at 4,096. At the larger size the second
through eleventh ratios were 0.872 to 0.950 and 0.901 to 0.996.
Against the local subtotal it saved eight tokens and ten bytes.
Its large ratios were 0.991 and 0.992 with both spreads crossing parity.
The inline form saved another eleven tokens against the helper but
lost all 24 large comparisons to the local subtotal.

## Checks and reproduction

[AdjacentSignals](../../../proofs/AdjacentSignals.lean) proves that the
two ways of adding nonnegative terms succeed with the same value or
both exceed the limit. The point of failure can differ. Neither program
prints a partial answer. The proof uses mathematical contributions and
assumes the digit domain. It does not verify the emitted instructions.
The [tests](test_totals.py) exercise the signed maximum, overflow inside
one argument and across arguments, empty inputs after nonempty ones and
257-byte rejection in both modes on native x86-64 and emulated Arm64.
The [executable replay](check.py) checks each measured image against
1,962 individual answers, including every string of up to three digits.

Use Metal at d68c2b56 and the [field toolchains](../../field#host-and-replay)
with this directory. Both studies used the original field inputs, warm
build caches and the [balanced five-phase protocol](../../arithmetic/run.py).
One excluded warmup per phase precedes six builds, twelve empty launches,
24 single inputs and twelve blocks per batch size for each image.
The [matched first](run1.json) and [second](run2.json) sessions and
[prior first](prior1.json) and [second](prior2.json) sessions all
recorded CPU pressure and rising throttle counters. All except the
second matched session recorded I/O pressure. The first matched session
also recorded memory pressure. These are repeated observations on one
task and one host without independent acceptance scoring.

Use an available core and fresh output paths. Keep process traces private.

```sh
make metal metal-cross build/metalfmt
.venv/bin/python -m unittest evaluation.signals.test_signals evaluation.signals.smoothing.test_totals
.venv/bin/python -m evaluation.signals.smoothing.summary
GOMAXPROCS=1 GOFLAGS=-p=1 .venv/bin/python -m evaluation.signals.smoothing.check
for i in 1 2; do
  for study in run prior; do
    nice -n 15 .venv/bin/python -m "evaluation.signals.smoothing.$study" --cpu 10 --session "$i" "build/smooth-$study$i.json"
  done
done
```

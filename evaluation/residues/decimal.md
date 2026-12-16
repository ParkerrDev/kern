# A smaller early-exit decoder

The [previous study](advance.md) found a slowdown for valid pairs and
a source cost of 219 Metal tokens, above the 203-token C decoder without
early rejection. This revision uses 202 tokens, one below both that C
control and the matched C program. Go uses 170. The new Metal image
shrinks by 13 bytes. All source counts use o200k_base and tiktoken 0.14.0
on the complete formatted programs. They do not measure development effort.

## Recurrence

Each language saves the old prefix count, then drops the single-digit
contribution when the byte is 48. A pair is valid when the previous byte
is at least 49 and ten times that byte plus the current byte is at most
554. Subtracting the ASCII bias of 528 gives the two-digit value.
The lower test excludes a leading zero and the initial sentinel.

Only a valid pair needs addition and reduction modulo 1,000,003. Without
a pair, a zero digit forces the answer to zero for every possible suffix.
A nonzero digit simply carries the existing reduced count forward.
The [Lean model](../../proofs/ResidueLoops.lean) proves equivalence to
the original two-count recurrence for any list of ASCII digits and
reduced initial counts. The weighted byte sum is at most 627 and the
unreduced count at most 2,000,004. These are arithmetic results. Native
tests separately check compiler output, map stability and failure behavior.

In the optimized x86-64 Metal image the check multiplies by 10 at file
offset 0x2bb and compares against 554 at 0x2ce. Reduction uses a signed
high product at 0x302 and multiplication by the modulus at 0x316.
The comparison changes the pair test and the reduction together. It
cannot isolate a speedup from either change alone.

## Results on 4414c563

At 4,096 inputs, strings made of 10 and 20 took 0.724 and 0.713 times
the previous Metal time. All 32 blocks favored the new form. On mixed
renewal inputs the ratios were 0.980 and 0.983, with only 12 and 10 of
16 blocks favoring the new form. Dropping one extreme at each end gave
spreads of 0.942 to 1.015 and 0.878 to 1.198. The latter comparison remains
uncertain.

Matched GCC retained the lower median at 4,096 inputs in four groups.
For nonzero digits and late failures GCC won all 32 blocks in each group.
Pomarlang also led in those two groups. At 256 inputs the new Metal
program had lower medians than each matched peer across all six groups.
The difference between sizes limits what can be inferred from short runs.

The table gives paired median wall-time ratios for sessions one and two.
Values below one favor the new Metal program. The prior column uses the
earlier Metal early-exit loop. All peers use the new recurrence.

| Group | Inputs | Prior | GCC | Go | Pomarlang |
|---|---:|---:|---:|---:|---:|
| decode | 256 | 1.005 / 0.979 | 0.582 / 0.569 | 0.321 / 0.318 | 0.530 / 0.511 |
| decode | 4,096 | 0.980 / 0.983 | 0.893 / 0.893 | 0.633 / 0.646 | 0.828 / 0.825 |
| valid | 256 | 0.974 / 0.972 | 0.693 / 0.695 | 0.409 / 0.432 | 0.656 / 0.666 |
| valid | 4,096 | 1.002 / 0.980 | 1.156 / 1.134 | 0.955 / 0.958 | 1.241 / 1.217 |
| early | 256 | 1.007 / 0.986 | 0.586 / 0.574 | 0.330 / 0.326 | 0.532 / 0.520 |
| early | 4,096 | 0.976 / 0.994 | 0.863 / 0.866 | 0.633 / 0.637 | 0.813 / 0.821 |
| late | 256 | 0.953 / 0.945 | 0.701 / 0.675 | 0.422 / 0.382 | 0.648 / 0.630 |
| late | 4,096 | 0.983 / 0.937 | 1.112 / 1.137 | 0.905 / 0.856 | 1.184 / 1.175 |
| pairs | 256 | 0.884 / 0.867 | 0.692 / 0.697 | 0.415 / 0.429 | 0.616 / 0.621 |
| pairs | 4,096 | 1.017 / 0.986 | 1.030 / 1.021 | 0.855 / 0.849 | 0.902 / 0.921 |
| tens | 256 | 0.858 / 0.854 | 0.664 / 0.669 | 0.368 / 0.379 | 0.581 / 0.593 |
| tens | 4,096 | 0.724 / 0.713 | 1.061 / 1.068 | 0.774 / 0.802 | 0.915 / 0.909 |

Decode uses 40 fresh renewal fixtures. Valid uses random nonzero digits.
Early and late replace the first or last two digits of those strings
with 30. Pairs uses only 1 and 2. Tens concatenates 10 and 20. Each
controlled group has ten strings at each of 32, 64, 128 and 256 digits
per session. Sampling and ordering match the previous distribution study.

### Absolute medians on renewal inputs

Build, empty launch and one input are microseconds per process. The last
two columns are microseconds per input including launch. Bytes are on-disk
executable sizes excluding external libraries.

| Form | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| old.kn | 219 | 1574 | 240 / 226 | 142 / 131 | 145 / 134 | 0.765 / 0.674 | 0.188 / 0.171 |
| old.c | 224 | 16016 | 25840 / 26028 | 286 / 259 | 285 / 261 | 1.284 / 1.150 | 0.204 / 0.186 |
| old.go | 193 | 2393113 | 84306 / 82123 | 545 / 508 | 536 / 485 | 2.356 / 2.080 | 0.288 / 0.255 |
| old.pmr | 226 | 17616 | 343922 / 341393 | 316 / 293 | 322 / 292 | 1.449 / 1.301 | 0.225 / 0.206 |
| new.kn | 202 | 1561 | 233 / 237 | 146 / 132 | 144 / 135 | 0.756 / 0.657 | 0.183 / 0.168 |
| new.c | 203 | 16016 | 26408 / 26610 | 284 / 258 | 284 / 260 | 1.288 / 1.148 | 0.206 / 0.189 |
| new.go | 170 | 2393062 | 83712 / 84018 | 550 / 518 | 530 / 487 | 2.427 / 2.073 | 0.292 / 0.256 |
| new.pmr | 206 | 17664 | 339165 / 339668 | 327 / 288 | 323 / 292 | 1.435 / 1.274 | 0.222 / 0.204 |

## Replay

Use the [same prerequisites](README.md#replay) and the compiler at
4414c563. The first command verifies all eight programs on both sets of
280 individual controls and 1,895 cases in groups of up to 47. The test
suite replays each archived schedule and all measured replies. It checks
individual Metal answers on x86-64 and emulated Arm64 with both compiler
profiles. Pomarlang embeds source paths, so its hashes can vary across
temporary directories.

```sh
python3 -m evaluation.residues.decimal
python3 -m unittest evaluation.residues.test_residues
python3 -m evaluation.residues.breakdown
out=$(mktemp -d)
for i in 1 2; do
  nice -n 15 python3 -m evaluation.residues.decimal --cpu 10 \
    --session "$i" "$out/decimal$i.json"
done
```

After a warmup per phase and group, each program has eight builds, 16
empty launches, 24 single inputs and 16 blocks per group at each larger
size per session. Timed builds start with cleared destinations and warm
installed caches. Each final image answers the individual controls before
runtime measurements. Both sessions flagged CPU and I/O pressure and
throttling. Repeated inputs and exploratory source selection on the same
families limit generalization. No independent or acceptance run took place.
Host and process logs stay private.

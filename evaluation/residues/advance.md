# Shifted Josephus and early rejection in digit decoding

The [division comparison](quotient.md) left the Pomarlang comparison
open. Here all four toolchains run both forms on the same inputs, with
Metal fixed at b180c9fb. The [earlier experiment](README.md) and field
results stay frozen.

## What changed

* Josephus starts with the answer for one member. At that point d is 7.
  Carry e = d + 5, initially 12. Each step adds the integer quotient
  e / 6 to e. The loop stops above 6n + 5 and returns 7n + 5 minus e.
  For rings of size 1 through 5,000 the intermediate sum is at most
  35,005. All peers use the same initialization and bias.
* A zero in a digit string must end a pair starting with 1 or 2.
  Otherwise the prefix has no decoding. The next digit cannot pair
  with that zero, so every longer prefix also has count zero. All
  peers stop there. This depends on the ASCII digit input contract.
  A zero residue alone would be insufficient to justify stopping.

[ResidueLoops](../../proofs/ResidueLoops.lean) proves the shift, seed,
survivor equation and bound, and that an invalid zero forces the original
recurrence to return zero for any remaining suffix. This models the
arithmetic. Executable tests cover both targets and optimization modes.

## Matched results

Ratios divide Metal wall time by the control in the same block. Each
entry gives the session medians in order. Below one favors Metal.
The two original forms are the jump and reduced decoder from the earlier
study, both rebuilt with the current compiler.

| Program | Inputs | Original Metal | Matched GCC | Matched Go | Matched Pomarlang |
|---|---:|---:|---:|---:|---:|
| josephus old | 256 | control | 0.604 / 0.595 | 0.350 / 0.303 | 0.535 / 0.528 |
| josephus new | 256 | 0.978 / 0.988 | 0.590 / 0.592 | 0.334 / 0.308 | 0.525 / 0.528 |
| josephus old | 4,096 | control | 0.973 / 0.985 | 0.663 / 0.646 | 0.872 / 0.891 |
| josephus new | 4,096 | 0.954 / 0.939 | 0.961 / 0.964 | 0.687 / 0.683 | 0.889 / 0.878 |
| decode old | 256 | control | 0.636 / 0.633 | 0.366 / 0.350 | 0.580 / 0.560 |
| decode new | 256 | 0.905 / 0.909 | 0.602 / 0.590 | 0.327 / 0.323 | 0.552 / 0.526 |
| decode old | 4,096 | control | 1.048 / 1.054 | 0.792 / 0.787 | 0.979 / 0.979 |
| decode new | 4,096 | 0.765 / 0.759 | 0.914 / 0.897 | 0.663 / 0.649 | 0.838 / 0.830 |

At 4,096 inputs the original jump loop beat matched Pomarlang in all
32 blocks. The shifted loop did too. The latter was faster than GCC
in 30 of 32 blocks. Its second-smallest to second-largest ratios to
GCC were 0.915 to 0.994 and 0.927 to 0.999. These are observed spreads,
without a confidence guarantee. The shorter C subtraction control in the
first study uses 115 tokens, two fewer than shifted Metal, and has a
different cost per ring.

Early rejection saved about 24% at 4,096 inputs and 9% at 256 inputs.
Of 40 fresh strings, 26 contain a zero that allows the shortcut. The
new Metal decoder is five tokens shorter than matching C, but 16 tokens
longer than the 203-token C decoder without early rejection. It does
not meet that tighter source budget. Both new Metal programs are longer
than matched Go.

## Input distribution

Each session generates 40 strings per group, ten at each length of
32, 64, 128 and 256. The valid group draws digits 1 through 9. Early and
late replace the first or last two digits with 30 in those same strings.
Pairs uses only 1 and 2, allowing every adjacent pair. Tens concatenates
10 and 20, forcing every zero into a pair. The first three groups use
the same random base and all five share the same index order per block.

| Group | Inputs | Original Metal | Matched GCC | Matched Go | Matched Pomarlang |
|---|---:|---:|---:|---:|---:|
| valid  | 256 | 1.005 / 1.004 | 0.759 / 0.749 | 0.446 / 0.432 | 0.664 / 0.656 |
| valid  | 4,096 | 1.063 / 1.031 | 1.290 / 1.278 | 0.978 / 1.013 | 1.023 / 1.026 |
| early  | 256 | 0.730 / 0.719 | 0.586 / 0.567 | 0.334 / 0.328 | 0.536 / 0.509 |
| early  | 4,096 | 0.469 / 0.482 | 0.903 / 0.886 | 0.667 / 0.663 | 0.826 / 0.860 |
| late  | 256 | 1.004 / 0.997 | 0.738 / 0.749 | 0.415 / 0.437 | 0.644 / 0.649 |
| late  | 4,096 | 0.999 / 1.032 | 1.266 / 1.253 | 0.972 / 1.000 | 1.017 / 1.047 |
| pairs  | 256 | 1.102 / 1.091 | 0.802 / 0.804 | 0.485 / 0.497 | 0.691 / 0.713 |
| pairs  | 4,096 | 1.276 / 1.304 | 1.370 / 1.328 | 1.092 / 1.113 | 1.150 / 1.159 |
| tens  | 256 | 1.046 / 1.041 | 0.792 / 0.796 | 0.423 / 0.427 | 0.659 / 0.650 |
| tens  | 4,096 | 1.178 / 1.151 | 1.681 / 1.738 | 1.030 / 1.035 | 1.176 / 1.185 |

At 4,096 inputs early rejection more than halved the original Metal
time in the early group. It lost every block against GCC for valid,
late, pairs and tens. In pairs it took 28% and 30% longer than the
original Metal loop even though no zero branch was taken. In the
x86-64 image the pair test at file offsets 0x2d6 through 0x312
materializes comparisons as bytes and tests the resulting booleans.
That is a candidate for investigation. These sessions do not establish
which instruction or layout change caused a slowdown.

## Absolute medians on fresh inputs

Build, empty launch and one input use microseconds per process. The two
larger sizes use microseconds per input including launch. Bytes are file
sizes excluding external libraries. Tokens count complete source with
o200k_base and tiktoken 0.14.0, separate from development effort.

### Josephus

| Form | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| old.kn | 116 | 1828 | 221 / 237 | 132 / 128 | 133 / 130 | 0.700 / 0.725 | 0.206 / 0.209 |
| old.c | 118 | 16024 | 24363 / 24809 | 255 / 254 | 261 / 258 | 1.156 / 1.229 | 0.211 / 0.212 |
| old.go | 105 | 2395420 | 82958 / 85685 | 464 / 478 | 472 / 475 | 1.976 / 2.487 | 0.309 / 0.320 |
| old.pmr | 107 | 17872 | 343118 / 349463 | 290 / 281 | 294 / 286 | 1.306 / 1.425 | 0.234 / 0.235 |
| new.kn | 117 | 1838 | 227 / 222 | 132 / 128 | 135 / 131 | 0.680 / 0.711 | 0.196 / 0.197 |
| new.c | 119 | 16024 | 24812 / 25734 | 260 / 254 | 260 / 260 | 1.161 / 1.247 | 0.203 / 0.205 |
| new.go | 106 | 2395500 | 82602 / 83903 | 465 / 482 | 498 / 481 | 2.006 / 2.426 | 0.284 / 0.288 |
| new.pmr | 108 | 17856 | 340885 / 356241 | 287 / 284 | 294 / 287 | 1.297 / 1.376 | 0.221 / 0.223 |

### Decode

| Form | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| old.kn | 200 | 1516 | 224 / 228 | 135 / 134 | 133 / 133 | 0.771 / 0.805 | 0.220 / 0.220 |
| old.c | 203 | 16016 | 26742 / 27109 | 258 / 258 | 258 / 260 | 1.187 / 1.273 | 0.208 / 0.210 |
| old.go | 173 | 2393118 | 85644 / 87111 | 480 / 484 | 478 / 498 | 2.109 / 2.351 | 0.279 / 0.280 |
| old.pmr | 203 | 17616 | 341251 / 338325 | 291 / 290 | 291 / 286 | 1.327 / 1.458 | 0.226 / 0.225 |
| new.kn | 219 | 1574 | 239 / 228 | 133 / 133 | 134 / 133 | 0.694 / 0.769 | 0.169 / 0.168 |
| new.c | 224 | 16016 | 25917 / 27409 | 258 / 261 | 258 / 257 | 1.160 / 1.253 | 0.183 / 0.186 |
| new.go | 193 | 2393113 | 84025 / 87712 | 480 / 491 | 483 / 493 | 2.081 / 2.337 | 0.257 / 0.258 |
| new.pmr | 226 | 17616 | 340801 / 343078 | 291 / 288 | 291 / 295 | 1.275 / 1.432 | 0.201 / 0.204 |

## Reproduction

Use the [original prerequisites](README.md#replay) with the compiler
built at b180c9fb. The first command builds all 16 programs and checks
80 individual cases per program and groups of up to 47 for 5,000 rings
and 1,895 strings. The unit tests also check individual Metal outputs,
oversized inputs, image identity with maps, all recorded schedules and
replies, and the Lean inventory. Pomarlang embeds source paths, so
rebuild hashes can differ. The distribution study checks every program
on all 200 inputs individually per session before timing. All timing
runs validate answers. Run from the repository root.

```sh
python3 -m evaluation.residues.advance
python3 -m unittest evaluation.residues.test_residues
python3 -m evaluation.residues.breakdown
out=$(mktemp -d)
for runner in advance distribution; do
  for i in 1 2; do
    nice -n 15 python3 -m evaluation.residues.$runner --cpu 10 \
      --session "$i" "$out/$runner$i.json"
  done
done
```

The first study uses the previous balanced schedule with 8 builds, 16
empty launches, 24 single inputs and 16 blocks per larger size in each
session. The distribution study measures only the two larger sizes with
16 blocks each. Each phase excludes one warmup per program. Repeated
blocks reuse inputs and do not count as independent programs. All four
sessions flagged CPU pressure, throttling and I/O pressure. The first
fresh session and both distribution sessions also flagged memory pressure.
There was no acceptance assessment or independent replication. Private
host and process logs stay outside the repository.

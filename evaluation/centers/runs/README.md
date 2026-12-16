# Counting palindromes around equal runs

The [loop guard comparison](cache.md) tests four variants down to
155 tokens. Guard order changed register use and large-batch time.

The [158-token follow-up](start.md) saves five tokens and compares
eight programs on two input pools. The large-batch C lead remains.

The [short program](short.kn) uses 163 o200k_base tokens, the same as
the stepping control. At 4,096 arguments its median paired time fell
14.2% and 12.0% in two sessions. The [C program](short.c) uses 170
tokens and won all 24 large blocks. [Go](short.go) uses 136 and won
three. At 256 arguments Metal won 23 of 24 against each.

## Which substrings count

For a maximal run of equal bytes of length w, there are 1 + 2 + ... + w
nonempty substrings inside the run. Each is a palindrome. Start with
the bytes just outside the run and expand while the two bytes match.
Each successful pair adds one more palindrome. For example, in
`abbbba` the central run contributes ten internal substrings and one
extension. The two single a runs contribute one each, giving 13.

[PalindromeRuns.lean](../../../proofs/PalindromeRuns.lean) proves the
outer pair rule and that every nonuniform palindrome has a unique
maximal constant run at its center. Removing equal outer pairs until
the interior is uniform yields that run. The last pair removed differs
from the interior, so the run cannot extend farther on either side.
The proof also equates the running sum with w(w+1)/2. It covers the
mathematics of the decomposition. It does not verify the machine code.

[Tests](test_runs.py) compare the multiset of generated intervals with
exhaustive substring enumeration on all 2,047 binary strings through
length ten. Each Metal form is checked on 2,387 individual answers and
grouped totals per mode and architecture. These include both sets of
40 fixtures, all lengths through 256, high bytes and three 256-byte
boundaries. A 257-byte argument must fail. Checks cover native x86-64
and emulated Arm64, ordinary and optimized, with and without maps.

## Keeping the stepping token budget

The short form adds the new run length after each equal byte. The
[control](../../renewal/cases.py) steps between even and odd centers
and prints the sum with one integer line operation. The earlier
[division program](../centers.c) uses 160 C tokens, three fewer than
short Metal. The stepping C control uses 167. Source counts include
the complete file and exclude development, testing and proof costs.

Each pair gives medians for the first and second sessions. Builds use
warm caches. Build, empty launch and one input use microseconds per
command. Both batch sizes use microseconds per argument including
launch and output. Bytes are executable file sizes.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short.c | 170 | 16024 | 27511 / 27241 | 258 / 271 | 260 / 266 | 1.232 / 1.238 | 0.220 / 0.222 |
| short.go | 136 | 2392878 | 78964 / 85069 | 485 / 482 | 465 / 489 | 2.083 / 2.100 | 0.301 / 0.301 |
| short.kn | 163 | 1711 | 237 / 218 | 135 / 139 | 136 / 139 | 0.855 / 0.845 | 0.284 / 0.283 |
| steps.c | 167 | 16024 | 25237 / 25290 | 260 / 270 | 260 / 264 | 1.285 / 1.279 | 0.251 / 0.248 |
| steps.go | 132 | 2393022 | 80461 / 82617 | 473 / 474 | 460 / 486 | 2.102 / 2.168 | 0.327 / 0.333 |
| steps.kn | 163 | 1608 | 239 / 224 | 135 / 136 | 135 / 138 | 0.974 / 0.963 | 0.325 / 0.326 |

Short Metal beat stepping Metal in 22 of 24 paired blocks at each size.
At 256 the median within-block ratios were 0.884 and 0.885. At 4,096
they were 0.858 and 0.880, with second through eleventh observations
0.811 to 0.923 and 0.836 to 0.983. The file grew by 103 bytes.
Single-input ratios were 1.021 and 1.001.

## Computing the triangular number in a helper

The [helper](runs.kn) reads the first byte once and advances past it
before scanning. It computes the triangular number once per run.
The helper also changes register allocation. These changes were tested
together in a separate pair of sessions against the same stepping
images. Both Metal variants use a zero-initialized task total.

| File | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| runs.c | 208 | 16016 | 27655 / 28927 | 260 / 272 | 261 / 262 | 1.224 / 1.367 | 0.222 / 0.229 |
| runs.go | 176 | 2393217 | 82152 / 81921 | 492 / 524 | 480 / 490 | 2.027 / 2.556 | 0.294 / 0.300 |
| runs.kn | 206 | 1691 | 228 / 223 | 135 / 144 | 134 / 139 | 0.785 / 0.865 | 0.236 / 0.233 |
| steps.c | 167 | 16024 | 25050 / 25357 | 265 / 270 | 262 / 263 | 1.286 / 1.564 | 0.251 / 0.253 |
| steps.go | 132 | 2393022 | 79810 / 81009 | 482 / 522 | 467 / 490 | 2.117 / 2.662 | 0.337 / 0.338 |
| steps.kn | 163 | 1608 | 229 / 241 | 137 / 138 | 132 / 137 | 0.984 / 1.103 | 0.326 / 0.335 |

Against stepping Metal, helper ratios were 0.785 and 0.830 at 256,
0.724 and 0.707 at 4,096. At the larger size it beat stepping Metal,
stepping C and helper Go in all 24 blocks. Matched helper C won 22.
The Metal/C ratios were 1.071 and 1.014. This variant costs 43 tokens
above stepping Metal and exceeds the stepping C budget by 39.
It is a separate performance experiment. Comparing the two new Metal
forms directly would require pairing them within the same blocks.

## Reproduction

Use the [field toolchains](../../field#host-and-replay) and Metal at
d41fe9b3 with these study files. Both studies used the original field
inputs with the [five-phase schedule](../../arithmetic/run.py).
Fresh renewal inputs are additional correctness checks only. Each
session retains one excluded warmup per phase per program, then six
builds, 12 empty launches, 24 single inputs and 12 blocks at each
batch size. Each cycle of six balances positions and ordered neighbors.
All outputs are checked. All four sessions recorded CPU pressure and
rising throttle counters. The second helper session also recorded I/O
pressure. This is one task on one host with no independent acceptance
decision. Pomarlang was not rerun here.

The archives for the short form are [one](compact1.json) and
[two](compact2.json). For the helper they are [one](result1.json)
and [two](result2.json). Keep the host logs private and use new
paths and an available CPU for new sessions.

```sh
make metal metal-cross build/metalfmt
.venv/bin/python -m unittest evaluation.centers.runs.test_runs
.venv/bin/python -m evaluation.centers.runs.summary
for study in study compact; do
  for i in 1 2; do
    nice -n 15 .venv/bin/python -m "evaluation.centers.runs.$study" --cpu 10 --session "$i" "build/$study$i.json"
  done
done
```

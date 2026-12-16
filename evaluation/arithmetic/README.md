# Counting balanced intervals and making change

The new Metal programs used less time than their earlier versions in
47 of 48 paired launches at 256 inputs and all 48 at 4,096. At 4,096
the closed form for coins beat the same formula in GCC and Go in all
24 pairs each. The prefix histogram for balanced lost all 24 to each.
Comparing only against the original C and Go algorithms would hide
that loss. The frozen field and the compiler are unchanged.

## Work and bounds

**Balanced** counts nonempty intervals of ASCII digits whose mean is
five. Subtract five from each digit. An interval sums to zero exactly
when its two prefix sums agree. Before reading digit i, increment the
frequency of the current sum. After adding the digit's contribution,
the frequency of the new sum counts exactly the valid starts for this
endpoint. This includes one-digit fives and excludes empty intervals.

For n digits the initial index is 5n. After i digits it lies between
5(n−i) and 5n+4i. With n at most 256 the last index is at most 2,304.
Metal clears slots 9n down to 1. Slot zero starts at zero and can be
read only at the last endpoint, never incremented. Longer previous
arguments cannot affect a shorter one. C and Go also clear slot zero.
The array holds 2,305 eight-byte counts, an extra 18,440 bytes of
working storage compared with the quadratic scan. At most 32,896
intervals contribute per argument.

**Coins** asks for the minimum number of coins worth 1, 4 or 7 for
an integer n from 0 through 256. Each coin contributes one plus zero,
one or two groups of three. With g groups there are n−3g coins and
g ≤ 2(n−3g). The largest possible g is therefore at most floor(2n/7).
This bound is attainable. Use one seven for each pair of groups, one
four for an odd remaining group, and enough ones to reach n−3g coins.
The formula eliminates the table and its updates. All intermediate
products fit signed 64-bit integers on this domain.

[Lean](../../proofs/PrefixCoins.lean) proves the lower bound and its
construction, the prefix index step, the histogram update and the
zero difference criterion. These lemmas cover the arithmetic model.
They assume valid inputs and do not verify the generated code.
Malformed inputs and totals outside signed 64-bit range are excluded.

## Two sessions on x86-64

Base uses the compact Metal spelling and original field C and Go.
Fast uses the same new algorithm in each language. Numbers separated
by a slash are session medians. Build times use warm caches and fresh
output files. Empty and single are whole launches. Batch times include
launch, argument handling and output, divided by the number of inputs.
Tokens use o200k_base on the full source. They exclude development
effort. Image sizes exclude dynamic dependencies.

### Balanced

| Source | Tokens | Bytes | Build ms | Empty µs | Single µs | 256 µs/input | 4,096 µs/input |
|---|---:|---:|---:|---:|---:|---:|---:|
| base.kn | 156 | 1,429 | 0.2182 / 0.2379 | 131.5 / 147.7 | 132.2 / 148.9 | 1.2381 / 1.3977 | 0.7359 / 0.7339 |
| base.c | 162 | 16,016 | 25.9444 / 28.1761 | 261.2 / 289.1 | 256.6 / 286.6 | 1.4027 / 1.5479 | 0.4476 / 0.4552 |
| base.go | 128 | 2,393,126 | 82.4621 / 86.8461 | 469.5 / 550.2 | 465.6 / 533.4 | 2.3364 / 2.7068 | 0.6335 / 0.6324 |
| fast.kn | 150 | 1,598 | 0.2267 / 0.2407 | 131.1 / 148.7 | 134.4 / 150.0 | 0.7855 / 0.8946 | 0.2906 / 0.2914 |
| fast.c | 152 | 16,128 | 24.4748 / 27.7815 | 257.1 / 293.0 | 260.5 / 288.2 | 1.1456 / 1.2908 | 0.1865 / 0.1901 |
| fast.go | 111 | 2,393,134 | 80.4288 / 86.9471 | 473.2 / 574.6 | 476.0 / 525.3 | 1.9485 / 2.2901 | 0.2525 / 0.2565 |

### Coins

| Source | Tokens | Bytes | Build ms | Empty µs | Single µs | 256 µs/input | 4,096 µs/input |
|---|---:|---:|---:|---:|---:|---:|---:|
| base.kn | 211 | 2,083 | 0.2290 / 0.2410 | 133.1 / 139.3 | 132.5 / 131.0 | 0.7963 / 0.8074 | 0.3195 / 0.3045 |
| base.c | 211 | 16,120 | 27.8653 / 27.9936 | 268.6 / 264.0 | 258.6 / 267.6 | 1.1872 / 1.1851 | 0.2459 / 0.2402 |
| base.go | 187 | 2,395,495 | 82.8940 / 84.1870 | 514.8 / 494.9 | 471.4 / 485.7 | 2.0223 / 2.0912 | 0.3364 / 0.3239 |
| fast.kn | 81 | 1,801 | 0.2245 / 0.2170 | 142.4 / 136.4 | 134.6 / 131.7 | 0.6164 / 0.6118 | 0.1303 / 0.1290 |
| fast.c | 84 | 16,024 | 22.8368 / 22.7605 | 265.4 / 263.0 | 261.4 / 257.1 | 1.1229 / 1.1066 | 0.1540 / 0.1508 |
| fast.go | 64 | 2,395,316 | 82.7198 / 85.0473 | 508.5 / 496.4 | 462.3 / 488.1 | 1.9377 / 1.9625 | 0.2210 / 0.2152 |

### Paired large batches

Each ratio divides the new Metal time by its peer in the same block.
Ranges give the second through eleventh of 12 sorted ratios. These
describe one host and are not confidence intervals.

| Task | Peer | First median (range) | Second median (range) |
|---|---|---:|---:|
| Balanced | Base Metal | 0.401 (0.375 to 0.445) | 0.395 (0.356 to 0.445) |
| Balanced | Fast C | 1.538 (1.484 to 1.793) | 1.535 (1.437 to 1.742) |
| Balanced | Fast Go | 1.159 (1.114 to 1.260) | 1.131 (1.035 to 1.251) |
| Coins | Base Metal | 0.412 (0.385 to 0.427) | 0.430 (0.393 to 0.445) |
| Coins | Fast C | 0.825 (0.773 to 0.878) | 0.848 (0.806 to 0.916) |
| Coins | Fast Go | 0.581 (0.559 to 0.639) | 0.607 (0.560 to 0.649) |

In balanced, GCC calls memset at 0x10fd and carries the count loaded
at 0x1158 into the next increment at 0x1140. Metal checks each clear
at file offset 0x37a and decrements in memory via a register. It checks
the histogram read and write separately at 0x3dd and 0x3ff. These are
candidates for follow-up. This comparison cannot isolate their costs.

Each task and phase starts with one excluded warmup. Complete six-block
cycles balance positions and ordered neighbors within each block across
the cycle. Each session kept 6 builds, 12 empty launches, 24 single
inputs and 12 blocks at each batch size per program. Task order flipped
between sessions. Both recorded CPU pressure and throttling. The second
also recorded I/O and memory pressure. We selected these tasks after
seeing losses on the same fixtures. There is no independent acceptance
result or field-wide estimate.

## Reproduce

Use Linux x86-64, Metal at a7cae594, GCC 16.2.1, Go 1.26.11,
tiktoken 0.14.0, qemu-aarch64-static and the repository Lean toolchain.
Build the compiler from that revision and use the study files here.
Choose an available core and unused output paths. The summary and tests
read the checked-in sessions. Detailed host traces stay private.

```sh
make metal metal-cross build/metalfmt
python3 -m evaluation.arithmetic.check
python3 -m unittest evaluation.arithmetic.test_arithmetic
python3 -m evaluation.arithmetic.summary
for session in 1 2; do
  nice -n 15 python3 -m evaluation.arithmetic.run --cpu 10 --session "$session" "build/arith$session.json"
done
```

The executable check compares both individual answers and batch totals
in plain and optimized modes on native x86-64 and emulated Arm64. It
covers all 257 coin values, every nonempty string over 0, 5 and 9 up
to length eight, three uniform strings and one seeded decimal string
at every length through 256. All 12 timed programs also check the 40
field cases individually and the extra cases in groups. Each measured
build must match its checked image and pass the field total.

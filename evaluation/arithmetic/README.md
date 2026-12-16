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

## Compiler follow-up on descending word fills

Balanced clears an array with a descending loop. On optimized x86-64
the compiler now recognizes a complete frame-based loop of this form.

```
while i > 0 {
  cells[i] = 0;
  i -= 1;
}
```

The [compiler](../../src/task_repeat.s) compares the emitted bytes with
the checked scalar template, including both trap targets, the same
negative frame slot throughout, an immediate word value and exactly
one decrement. Register loops and other shapes keep their existing
lowering. A nonpositive start still exits unchanged. For a positive
start the largest index is checked before any write. A failure takes
the original error path. Otherwise REP STOSQ fills slots 1 through i
in ascending order. Its zero remaining count becomes the final i.
The first slot at index zero is untouched. The original guard, store
and decrement source positions remain at the same byte offsets.

The [model](../../proofs/Rotation.lean) proves agreement at every
observed slot for constant fills in either order, plus bounds for
stores and decrements after a valid first index. It assumes ordinary
private storage. It does not verify template recognition or the CPU.
[Tests](../../tests/rotation.py) check complete arrays, signed extremes,
failures after a visible output, both target architectures, source
maps and near misses. Balanced shrank from 1,598 to 1,576 bytes.
Coins has no matching loop and retained its exact binary.

### Results on the same sources

Each entry shows both fresh sessions, with the same units as above.
The prior Metal compiler is from 1d53af74. Both prior Metal images and
all four peer images matched the first study byte for byte. Full source
costs did not change.

| Task | Compiler | Build ms | Empty µs | Single µs | 256 µs/input | 4,096 µs/input |
|---|---|---:|---:|---:|---:|---:|
| Balanced | Prior | 0.2219 / 0.2258 | 132.4 / 140.6 | 135.0 / 137.3 | 0.7966 / 0.8049 | 0.2849 / 0.2817 |
| Balanced | Metal | 0.2257 / 0.2241 | 133.6 / 141.4 | 135.4 / 138.1 | 0.7191 / 0.7220 | 0.1967 / 0.2007 |
| Balanced | GCC | 24.2030 / 26.0783 | 265.9 / 270.8 | 257.4 / 263.4 | 1.1882 / 1.1646 | 0.1854 / 0.1909 |
| Balanced | Go | 84.1794 / 83.3032 | 469.1 / 534.6 | 465.0 / 494.5 | 1.9865 / 2.1544 | 0.2481 / 0.2634 |
| Coins | Prior | 0.2224 / 0.2397 | 134.3 / 151.3 | 134.9 / 137.7 | 0.6114 / 0.6541 | 0.1218 / 0.1287 |
| Coins | Metal | 0.2188 / 0.2344 | 134.3 / 147.5 | 135.4 / 136.9 | 0.6146 / 0.6437 | 0.1203 / 0.1282 |
| Coins | GCC | 23.1172 / 25.3465 | 262.9 / 286.1 | 264.7 / 266.7 | 1.1216 / 1.1659 | 0.1488 / 0.1557 |
| Coins | Go | 84.3964 / 89.0099 | 465.7 / 561.6 | 480.3 / 498.8 | 1.9812 / 2.2296 | 0.2097 / 0.2233 |

At 4,096 inputs the paired Balanced ratios to prior Metal were 0.685
and 0.714, with second through eleventh observations of 0.627 to 0.749
and 0.617 to 0.765. It took less time in all 24 pairs against both
prior Metal and Go. Against GCC it won only 5 of 24. Median ratios
were 1.053 and 1.051. The remaining loop still checks the histogram
read and write separately. At 256 inputs the paired ratios to prior
Metal were 0.887 and 0.891, lower in 22 of 24 pairs. Build and startup
ratios changed direction between sessions. Even the identical Coins
images changed order at 256 inputs.

Each session used four entries per task with eight measured builds
and the same other sample counts as before. Position and ordered
neighbors balance every four blocks. CPU and I/O pressure and
throttling affected both sessions, memory pressure the first.
Only one of these two programs exercised this change. There was no
independent acceptance run.

Save the prior executable as build/prior and build the new compiler
before running these commands. Run from the repository root using
the same tools as above and fresh paths for the timing records.

```sh
make metal metal-cross build/kern-head build/kern-frame
PYTHONPATH=. python3 tests/rotation.py
python3 -m evaluation.arithmetic.check
python3 -m unittest evaluation.arithmetic.test_arithmetic
python3 -m evaluation.arithmetic.summary --fill
for session in 1 2; do
  nice -n 15 python3 -m evaluation.arithmetic.run --prior build/prior --cpu 10 --session "$session" "build/fill$session.json"
done
```

## Reusing the checked histogram index

Balanced still performed two bounds checks in `count[s] = count[s] + 1`.
Two optimized x86-64 changes were tested against d213c6a3 on the same
programs and schedule as the bulk fill comparison.

1. The [word update](../../src/task_repeat.s) keeps the checked index
   in RAX. It loads the value into RCX, adds or subtracts a signed
   immediate and takes the existing overflow branch before storing.
   The compiler checks the complete right operand, including the frame
   slot, array base, extent, width and both error destinations. A
   different index, intervening call or byte store cannot use this form.
2. The [operand change](../../src/task_expr.s) keeps the left operand
   in RAX while reading a word or byte through a frame slot in RCX.
   Removing the push pays for the extra byte of the RCX comparison,
   leaving the bounds branch at the same offset. A byte may also have
   one signed imm8 addition or subtraction. No word arithmetic is
   moved ahead of its check.

The [Lean model](../../proofs/ByteOffset.lean) covers check reuse with
distinct bounds and overflow exits, the stack and operand result, and
the unchanged branch position. It assumes a stable frame slot and
ordinary array reads. [Executable checks](../../tests/byte_offset.py)
verify the selected instructions and compare output, traps and maps
with two controls. They do not formally verify the recognizers.

### Balanced and Coins

The update alone reduced Balanced from 1,576 to 1,559 bytes. Its
4,096-input median paired ratios to prior Metal were 1.014 and 0.991.
The second change was selected after seeing that result. Together
they produced 1,551 bytes. At file offset 0x3c7 the guard dominates
the load at 0x3d3 and store at 0x3e5. The byte and word reads at
0x408 and 0x43d use RCX. Full source tokens stayed at 150 for Metal,
152 for C and 111 for Go. Coins stayed byte-identical at 1,801 bytes.

The table gives session medians with both changes. Each row includes
eight measured builds, twelve empty launches, 24 single launches and
twelve launches at each batch size per session.

| Task | Compiler | Build ms | Empty µs | Single µs | 256 µs/input | 4,096 µs/input |
|---|---|---:|---:|---:|---:|---:|
| Balanced | Prior | 0.2373 / 0.2141 | 133.7 / 133.7 | 138.0 / 134.5 | 0.6977 / 0.7157 | 0.2009 / 0.2006 |
| Balanced | Metal | 0.2181 / 0.2218 | 137.4 / 131.7 | 139.0 / 134.1 | 0.7003 / 0.6939 | 0.1824 / 0.1777 |
| Balanced | GCC | 24.9522 / 23.8001 | 266.5 / 255.3 | 264.4 / 260.4 | 1.1818 / 1.1527 | 0.1854 / 0.1848 |
| Balanced | Go | 80.7405 / 81.6127 | 467.2 / 469.3 | 497.4 / 466.8 | 2.1431 / 1.9653 | 0.2606 / 0.2500 |
| Coins | Prior | 0.2271 / 0.2250 | 136.3 / 135.9 | 135.0 / 134.7 | 0.6853 / 0.6234 | 0.1414 / 0.1246 |
| Coins | Metal | 0.2201 / 0.2079 | 134.6 / 135.0 | 134.9 / 135.6 | 0.6702 / 0.6130 | 0.1357 / 0.1271 |
| Coins | GCC | 23.5858 / 23.0690 | 261.3 / 265.1 | 261.0 / 262.6 | 1.2274 / 1.1101 | 0.1688 / 0.1541 |
| Coins | Go | 83.2682 / 79.7619 | 476.1 / 517.0 | 476.1 / 466.4 | 2.3190 / 1.9268 | 0.2507 / 0.2277 |

Balanced took less time than prior Metal in 22 of 24 large batches.
Paired ratios were 0.912 and 0.890. At 256 inputs they were 1.034
and 0.974. At 4,096 inputs it beat Go in all 24 pairs, but beat GCC
in only 15. Median ratios to GCC were 0.991 and 0.946, with second
through eleventh observations of 0.935 to 1.083 and 0.915 to 1.012.
This leaves the GCC comparison unresolved. These sessions do not
establish a build or startup gain over prior Metal.

### Three additional command-line programs

Two separate sessions compared the prior and combined compilers on
the same numeric histograms. Records reads the entire CSV file,
stream processes CSV in chunks, and lfields counts the first TSV
field. Each row holds a seeded random key from 0 to 999 and two
constant fields. Both builds received the same file on standard
input. Every output byte had to match the expected key counts in
the command's own order. The controls used the same Metal source.
No other language was measured in this part.

| Program | Bytes saved | 4,096 rows, new / prior | 262,144 rows, new / prior | Lower in 24 large pairs |
|---|---:|---:|---:|---:|
| records | 16 | 1.001 / 0.999 | 0.978 / 0.984 | 15 |
| stream | 16 | 0.992 / 1.033 | 1.008 / 1.008 | 9 |
| lfields | 32 | 1.007 / 0.990 | 0.982 / 0.999 | 16 |

For each size and program one warmup pair preceded twelve measured
pairs. Order reversed within each two-block cycle. The second through
eleventh ratios spanned one in every session and size, including
stream where both large medians regressed. These commands show a
size reduction without a reliable runtime gain.

All six sessions recorded throttling. The second session of each
arithmetic comparison and both command sessions recorded CPU
pressure. The command sessions had only three host observations each.
All comparisons are exploratory on one host and have no acceptance score.

### Replay the index changes

Use the same tool versions and host setup as the fill study. Save the
compiler from d213c6a3 as build/prior. To reproduce the update-only
control, build that revision with only src/task_repeat.s from this
change. For the combined compiler use both changed assembly files.
The gzip release b92d5c2b did not change the compiler or timed inputs.
Use fresh paths and keep the detailed host reports private.

```sh
make metal build/kern-frame
PYTHONPATH=. python3 tests/byte_offset.py
python3 -m unittest evaluation.arithmetic.test_arithmetic
python3 -m evaluation.arithmetic.summary --update
python3 -m evaluation.arithmetic.summary --paired
python3 -m evaluation.arithmetic.histograms
for session in 1 2; do
  nice -n 15 python3 -m evaluation.arithmetic.run --prior build/prior --cpu 10 --session "$session" "build/paired$session.json"
  nice -n 15 python3 -m evaluation.arithmetic.histograms --prior build/prior --cpu 10 --session "$session" "build/counts$session.json"
done
```

The histogram runs use the lfields source from 51971645. If the working
copy differs, the runner reads that revision from local Git history into
its temporary directory and verifies its SHA-256 before compiling. A
shallow checkout needs that revision to repeat the measurements.

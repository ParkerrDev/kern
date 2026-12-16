# Adding two table entries in the partition loop

On the [published CLI suite](../matched/README.md), Metal used 1.63 times
C's median CPU time to count partitions of 160 integers. The largest gap
among the four CPU losses against C was in that program. This follow-up
keeps the program, inputs and checks and changes the x86-64 compiler.

The [new build](../../src/task_index.s) used **32.7% less CPU time** than the
[previous build](https://github.com/ParkerrDev/metal-lang/commit/83b8fca8bfd56acd87c5a3fcfd666e1622cc983f)
at 160 inputs and **27.0% less** at 1,280, by the median of paired ratios.
It used less CPU in 23 of 24 pairs at 160 and all 24 pairs at 1,280.
At 160 the CPU ratio to C was 0.979. At 1,280 it lost every CPU pair
to C and used 1.51 times as much CPU at the median. It took 1.6% longer
than Go by paired elapsed time at the larger size.

## What changed

The [archived source](../../docs/matched-sources.zip) in `kn/Suite.kn`
contains this loop in `q80`.

```metal
while vj <= vn {
  temp[vj] = ((temp[vj] + temp[(vj - vi)]) % 1000003);
  vj = (vj + 1);
}
```

With `--opt`, the compiler recognizes a checked sum of the form
`a[j]+b[j-i]` for promoted signed indices. The first load proves that
`j` is nonnegative. Subtracting a signed integer from it cannot underflow.
Positive overflow wraps to a negative word, so the unsigned check against
the second table's capacity rejects it before reading. The second table
can have a different length. The compiler keeps the first entry in RAX,
forms the second index in RCX and adds directly from memory. The signed
sum still traps on overflow. Neither an intervening call nor a different
first index qualifies.

For eligible positive literal divisors, [remainder](../../src/task_power.s)
tries one subtraction. When the unsigned candidate is still too large,
it divides the original signed dividend. This matters for negative
values and sums outside the two-residue range. The compiler gained 332
text bytes. The suite executable shrank from 27,543 to 27,504 bytes.

[Lean](../../proofs/LiteralRemainder.lean) checks the index test, the
addressed element and the composition with checked addition and signed
remainder. The proof assumes the first successful read and signed inputs.
The matcher and emitted instructions rely on [differential tests](../../tests/literal_remainder.py).
Those include all 90 ordered pairs of distinct promoted slots, two
different table lengths, 141 signed residues, eight traps, and controls
for changed operands and observable effects. The frame backend and
emulated AArch64 provide correctness controls.

## Local observations

Each time and memory entry is the median of 24 fresh processes. The last
column divides new Metal CPU time by that row's CPU time in the same
block. It gives the median and the middle half of the paired ratios.
Smaller ratios favor new Metal. The ranges describe the observations
without estimating confidence.

| Task | Inputs | Implementation | Elapsed ms | CPU ms | Peak KiB | CPU ratio |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| partition | 160 | Previous Metal | 2.0909 | 1.4835 | 524 | 0.673 (0.657, 0.691) |
| partition | 160 | New Metal | 1.1435 | 1.0090 | 524 | 1.000 (1.000, 1.000) |
| partition | 160 | C | 1.1809 | 1.0245 | 1840 | 0.979 (0.969, 0.994) |
| partition | 160 | Go | 3.1909 | 2.1455 | 1996 | 0.474 (0.462, 0.487) |
| partition | 160 | ZeroLang | 3.7595 | 2.6485 | 1560 | 0.384 (0.376, 0.395) |
| partition | 160 | Blood (bawk) | 165.4875 | 164.6625 | 4602 | 0.006 (0.006, 0.006) |
| partition | 1280 | Previous Metal | 17.3836 | 11.4605 | 524 | 0.730 (0.726, 0.742) |
| partition | 1280 | New Metal | 13.0462 | 8.3755 | 524 | 1.000 (1.000, 1.000) |
| partition | 1280 | C | 5.7403 | 5.5515 | 1840 | 1.508 (1.495, 1.540) |
| partition | 1280 | Go | 12.7396 | 8.8185 | 1996 | 0.947 (0.941, 0.962) |
| partition | 1280 | ZeroLang | 25.8163 | 18.1575 | 1560 | 0.459 (0.448, 0.463) |
| partition | 1280 | Blood (bawk) | 1305.3639 | 1301.2470 | 4810 | 0.006 (0.006, 0.007) |
| unique | 160 | Previous Metal | 0.3582 | 0.2515 | 524 | 0.998 (0.971, 1.031) |
| unique | 160 | New Metal | 0.3625 | 0.2515 | 524 | 1.000 (1.000, 1.000) |
| unique | 160 | C | 0.5136 | 0.4025 | 1840 | 0.626 (0.616, 0.648) |
| unique | 160 | Go | 2.3339 | 1.3840 | 1996 | 0.181 (0.173, 0.186) |
| unique | 160 | ZeroLang | 0.5980 | 0.4775 | 1560 | 0.524 (0.509, 0.533) |
| unique | 160 | Blood (bawk) | 5.9993 | 5.7830 | 4610 | 0.043 (0.042, 0.045) |
| totient | 160 | Previous Metal | 0.3745 | 0.2610 | 524 | 1.000 (0.988, 1.023) |
| totient | 160 | New Metal | 0.3740 | 0.2575 | 520 | 1.000 (1.000, 1.000) |
| totient | 160 | C | 0.5304 | 0.4040 | 1840 | 0.632 (0.621, 0.646) |
| totient | 160 | Go | 2.3248 | 1.4010 | 1996 | 0.188 (0.181, 0.200) |
| totient | 160 | ZeroLang | 0.5839 | 0.4655 | 1560 | 0.556 (0.549, 0.574) |
| totient | 160 | Blood (bawk) | 3.9240 | 3.7165 | 4624 | 0.070 (0.068, 0.072) |

The two sessions gave CPU ratios to previous Metal of 0.667 and 0.681
at 160, then 0.732 and 0.730 at 1,280. The `unique` and `totient`
controls had mixed results. Their paired elapsed ratios to previous
Metal were 1.009 and 1.001. The earlier leaderboard showed elapsed
losses to ZeroLang on these two tasks. Both Metal builds were faster
than ZeroLang here, so this run cannot attribute that reversal to the
new optimization. Blood's row uses the released bawk interpreter and
the same AWK driver as the larger study. It does not measure a Blood
compiler.

The runner checked all 3,840 answers in both Metal builds before timing.
Each session used a warmup and 12 measured blocks per workload, with a
shuffled order reversed in each pair of blocks. The regular batch has
four copies of 40 inputs and the larger one has 32. All 274,560 answers
matched across 624 launches, including 253,440 measured answers.
The archived C, Go, ZeroLang, bawk and original Metal executable hashes
matched. Function sources and token counts were unchanged.

These selected cases are local and unscored. Both sessions ran on one
logical CPU of a shared Linux x86-64 machine. The observer recorded CPU,
memory and I/O pressure, an increased CPU throttle count and GPU throttling.
Short runs include startup. No inference about all programs or independent
acceptance follows. The [original comparison](../../docs/matched.csv)
remains unchanged.

## Reproduce

[Observations](indexed.json) include every row, output hashes, tool hashes
and the host flags. Check them from the repository root.

```sh
python3 -B -m evaluation.residues.indexed check evaluation/residues/indexed.json
python3 -B -m unittest evaluation.residues.test_indexed
make -j1 kern cross build/kern-frame
PYTHONPATH=. python3 -B tests/literal_remainder.py
```

For a fresh timing run, build the earlier compiler at `83b8fca8` and
the compiler with this change. Use the [study toolchains](../matched/toolchains.py)
to supply the recorded executables at `c/suite`, `go/suite`, `0/suite`
and `bawk/bawk` under a peer directory. The [runner](indexed.py) checks
the hashes against the [archive](../../docs/matched-runs/20261216T221432688031Z.json.gz).
It requires the matching timer build too. Choose an idle CPU and new
output paths. Keep the observer's process samples local.

```sh
nice -n 17 ionice -c 3 python3 -B -m evaluation.residues.indexed collect \
  /path/to/previous/metal ./metal /path/to/peers \
  build/indexed-host.json build/indexed-repeat.json --cpu 25
```

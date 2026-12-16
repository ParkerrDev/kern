# Building products of remainders

Metal Lang can postpone a remainder scan through a multiplier that
varies at run time. For example, consider this function.

```text
fn main(d)=1000000000000%clamp(d,1,1000000)*clamp(d,-11,27)-4
```

The remainder is between zero and 999,999. The product and subtraction
fit even if the compiler treats the multiplier and divisor as
independent. The [previous compiler](https://github.com/ParkerrDev/metal-lang/blob/f45b38f3277a8b454cdc9f0994360131d775642b/src/expr.s)
looked for a tighter bound before subtracting four. The
[revised checker](../../src/expr.s) can use the coarse bound through
the subtraction. The [verification notes](../../docs/verification.md)
show how a later operation can request a tighter bound.

## Fresh processes with warm inputs

Each row gives the median elapsed time in milliseconds over 31 pairs
and a simultaneous 95% interval for the paired geometric ratio of new
time to previous time. The interval uses all measured pairs, including
slow runs. Each of the first four rows contains 256 functions.

| Case | Previous | Revised | Ratio interval |
| --- | ---: | ---: | ---: |
| Factor 1 through 7 | 1.039 | 0.824 | 0.771 to 0.822 |
| Factor -11 through 27 | 1.063 | 0.832 | 0.767 to 0.813 |
| Negative dividend and negative factor | 1.069 | 0.845 | 0.767 to 0.822 |
| Two factors spanning zero | 1.196 | 0.976 | 0.780 to 0.838 |
| Tight offset, 256 functions | 1.094 | 1.105 | 0.965 to 1.030 |
| Factor -11 through 27, one function | 0.333 | 0.326 | 0.922 to 1.016 |

The first four cases favored the revised compiler for both elapsed and
CPU time. The remaining 34 comparisons were inconclusive, including
all peak RSS results and the single-function cases. The tight offset
still forces the scan. Compiler text grew by 130 bytes and BSS by
eight bytes. A second local run of the replay produced the same eight
favorable intervals and 34 inconclusive comparisons. A fresh rebuild
from the commands below also favored the new compiler on CPU time
for the single mixed-sign function. That small effect was inconsistent
across runs.

The [archive](history/range_products.json) contains 924 builds of 14
generated programs. Two warmup blocks preceded the measured blocks.
Each block randomized both program order and compiler order. The
[runner](range_products.py) checks output hashes on every build and
executes both variants on nine signed inputs during the first warmup.
The [analysis](../stats/timings.py) uses 10,000 paired bootstrap draws
with Bonferroni correction across all 42 comparisons.

Local Linux x86-64 observations on one logical CPU of a shared laptop.
The observer recorded CPU pressure and throttling. Another verification
job ran on a different core. These synthetic inputs cannot establish
cold or incremental build speed, performance against another language,
or independent acceptance. All results are unscored.

## Reproduce

From the checkout containing this study, run
`python3 -m evaluation.micro.range_products` to replay the archive.
For new measurements, use a fresh disk-backed directory, the repository
solver environment and an allowed CPU. The following commands build both
compilers from the same revision with only the expression checker changed.
The replay pins both loaded images, since debug paths vary.

```sh
r=$PWD
f=$r/build/range-products
mkdir -p "$f/build"
git archive f45b38f3277a8b454cdc9f0994360131d775642b Makefile src native | tar -xf - -C "$f"
ln -s "$r/.venv" "$f/.venv"
make -j1 -C "$f" kern
cp "$f/kern" "$f/previous"
cp src/expr.s "$f/src/expr.s"
make -B -j1 -C "$f" kern
cc -O2 evaluation/distance/measure.c -o "$f/build/measure"
cd "$f"
PYTHONPATH="$r" nice -n 18 ionice -c3 python3 -m evaluation.observe run -o build/local.host.json --cpu 24 -- \
  python3 -B -m evaluation.micro.range_products --repeat build/local.json
```

The host report stays local because it may contain process details.

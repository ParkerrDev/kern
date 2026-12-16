# Signed division by a positive literal

The optimized x86-64 task compiler now uses the quotient already modeled
for [literal remainder](../../proofs/LiteralRemainder.lean). It keeps the
checked computation of the dividend and verifies the entire saved push,
instruction and immediate before replacing the divisor. A positive signed
32-bit literal other than a power of two cannot cause a zero or signed
overflow trap. The existing power, variable, unsigned and negative paths
are unchanged. The final multiplication and subtraction used for remainder
are unnecessary for division.

The [tests](../../tests/literal_remainder.py) replay the model and compare
both operations against integer arithmetic at signed limits, around
multiples and on random inputs. They check the instructions, the plain
and optimized profiles, a frame control, map identity, overflow and zero
traps. The Lean model covers the arithmetic. Pattern selection and byte
emission are tested separately.

## Results

The [source experiment](README.md) identified the divide in the Josephus
jump loop. This separate experiment compares compilers on identical Metal
programs. It uses the original field input schedule for all four tasks.
Josephus uses the jump loop, coins uses the arithmetic solver, reverse
and zeros use compact argument handling. The measured divisors are 6,
7, 10 and 5 respectively.

At 4,096 inputs the new Josephus executable took 0.799 and 0.802 times
the old time in two sessions, lower in all 24 matched blocks. Against
GCC its paired medians were 0.962 and 0.978. Only 10 and 9 of 12 blocks
favored Metal. Both observed spreads crossed parity (0.946 to 1.035 and
0.923 to 1.013, dropping one extreme at each end). This leaves the GCC
comparison open. Pomarlang was absent from this compiler comparison.

At that size the paired reductions for reverse were 6.3% and 3.8%, and
for zeros 5.2% and 6.2%. Coins changed direction. At 256 inputs Josephus
saved 8.6% and 7.8%, but the other three tasks showed little consistent
benefit. Executables shrank by 27 to 31 bytes. All four Metal sources
are shorter than C and longer than Go under o200k_base. These are full
source counts, without measuring development effort.

Each cell lists the first and second session medians. Build is in
milliseconds, empty launch and one input in microseconds, and 256 and
4,096 in microseconds per input including launch. The table gives absolute
medians. The comparisons above use medians of within-block ratios.

| Task and build | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| josephus prior.kn | 116 | 1855 | 0.252 / 0.242 | 148.014 / 167.897 | 158.839 / 152.455 | 0.790 / 0.843 | 0.282 / 0.277 |
| josephus fast.kn | 116 | 1828 | 0.252 / 0.249 | 150.976 / 177.006 | 157.888 / 152.075 | 0.715 / 0.811 | 0.224 / 0.220 |
| josephus fast.c | 118 | 16024 | 29.183 / 27.538 | 293.390 / 335.322 | 300.922 / 296.299 | 1.208 / 1.330 | 0.233 / 0.223 |
| josephus fast.go | 105 | 2395420 | 87.088 / 90.179 | 546.839 / 683.723 | 583.951 / 558.932 | 2.199 / 2.535 | 0.359 / 0.341 |
| coins prior.kn | 81 | 1801 | 0.238 / 0.240 | 168.734 / 153.833 | 156.654 / 155.226 | 0.705 / 0.714 | 0.150 / 0.155 |
| coins fast.kn | 81 | 1774 | 0.226 / 0.239 | 168.519 / 159.409 | 156.012 / 154.101 | 0.707 / 0.740 | 0.146 / 0.158 |
| coins fast.c | 84 | 16024 | 23.744 / 26.152 | 322.918 / 304.421 | 309.071 / 295.829 | 1.275 / 1.264 | 0.183 / 0.190 |
| coins fast.go | 64 | 2395316 | 86.702 / 92.288 | 628.960 / 553.424 | 608.681 / 540.822 | 2.345 / 2.237 | 0.258 / 0.278 |
| reverse prior.kn | 119 | 1869 | 0.255 / 0.258 | 145.534 / 155.612 | 168.060 / 154.788 | 0.809 / 0.725 | 0.189 / 0.168 |
| reverse fast.kn | 119 | 1838 | 0.265 / 0.250 | 147.209 / 155.365 | 169.748 / 149.261 | 0.805 / 0.693 | 0.183 / 0.162 |
| reverse fast.c | 122 | 16024 | 28.108 / 28.050 | 283.593 / 302.921 | 319.767 / 298.430 | 1.434 / 1.278 | 0.208 / 0.183 |
| reverse fast.go | 104 | 2395396 | 91.690 / 89.965 | 518.130 / 547.634 | 602.524 / 525.726 | 2.502 / 2.227 | 0.293 / 0.250 |
| zeros prior.kn | 110 | 1801 | 0.244 / 0.268 | 145.873 / 162.281 | 147.277 / 163.827 | 0.741 / 0.738 | 0.177 / 0.181 |
| zeros fast.kn | 110 | 1774 | 0.239 / 0.256 | 139.458 / 162.922 | 158.434 / 158.103 | 0.692 / 0.760 | 0.167 / 0.165 |
| zeros fast.c | 113 | 16024 | 25.889 / 27.089 | 284.464 / 308.901 | 300.075 / 318.014 | 1.224 / 1.297 | 0.183 / 0.191 |
| zeros fast.go | 96 | 2395388 | 89.137 / 94.591 | 519.895 / 578.058 | 541.560 / 568.755 | 2.143 / 2.393 | 0.263 / 0.270 |

## Reproduction

Build the prior compiler from cdc51633 in a separate checkout. Supply
its path as PRIOR and build the new compiler as metal. Use GCC 16.2.1,
Go 1.26.11 and tiktoken 0.14.0. Keep private host observations outside
the repository. The [arithmetic runner](../arithmetic/run.py) rotates
the four builds within blocks, discards one warmup per phase and checks
every timed output. It measures eight builds, 12 empty launches, 24 single
inputs and 12 blocks at each larger size per task and implementation per
session. Each executable first answers 80 individual controls. Both
sessions flagged CPU and I/O pressure and throttling. No acceptance test
ran. This is a local comparison of four affected programs.

```sh
python3 -m unittest evaluation.residues.test_quotient
python3 -m evaluation.residues.costs
out=$(mktemp -d)
for i in 1 2; do
  nice -n 15 python3 -m evaluation.residues.quotient --session "$i" \
    --prior "$PRIOR" --cpu 10 "$out/paired$i.json"
done
```

# Counting from the start of each equal run

[start.kn](start.kn) uses 158 tokens, down from 163. The shorter
C control uses 160 and the shorter Go control uses 125. At 256 inputs
per launch the new program had lower paired median times than both C
and both Go controls in both sessions. At 4,096 inputs it took 12.5%
to 15.8% longer than the C implementation of the same run algorithm.
The source saving over the previous Metal loop is clear. The timing
comparison between the two Metal loops is mixed.

## Which index moves

The [previous program](short.kn) holds the start of a run in `i`,
advances `r` to the first different byte, then copies `r` into `i`.
The [new loop](start.kn) saves the start in `l` and advances `i`
directly. Every time it consumes a byte it adds `i - l`. A run of
three equal bytes therefore adds one, two and three. At the end
of the run it copies `i` into `r` and compares bytes at `l - 1` and
`r` while both are in range. Each matching pair adds one more
palindrome. The next run starts at the unchanged `i`.

The [run decomposition](../../../proofs/PalindromeRuns.lean) explains
why each interval is counted once. The [cursor proofs](../../../proofs/RunStart.lean)
check the added length, guard, next pair and equality of the two
outward counts for any common step limit. The models assume byte
access has the intended meaning. They do not verify the compiler.

In optimized x86-64 start.kn loads the byte at the start of the run
at file offset `0x378` on each pass through the inner loop. The branch
at `0x3da` returns to `0x356`. GCC loads the invariant byte in short.c
at `0x10b0` and reuses CL at `0x10d0`. It also keeps the total in
RBX and reads the argument in place. Metal copies the argument and
updates task storage. These differences suggest further experiments
but the timing data do not isolate their individual costs.

## Program costs

The [division](divide.kn) and [stepping](advance.kn) controls use
the [earlier center schedules](../README.md) with task storage for the
total and one integer line operation. All three new Metal programs
fit the 160-token division C ceiling. Both Go programs are shorter.
Tokens count full source files with o200k_base. They exclude testing,
proofs and the work of developing the programs.

Each pair gives separate medians from sessions one and two. Build,
empty and single costs are microseconds per command. Batch costs are
microseconds per input including launch and output.

| Program | Tokens | Bytes | Build | Empty | Single |
| --- | ---: | ---: | ---: | ---: | ---: |
| [start.kn](start.kn) | 158 | 1,654 | 235.100 / 235.292 | 154.685 / 156.619 | 146.339 / 152.909 |
| [short.kn](short.kn) | 163 | 1,658 | 241.584 / 242.883 | 159.670 / 159.623 | 150.679 / 158.815 |
| [divide.kn](divide.kn) | 154 | 1,596 | 241.111 / 235.041 | 153.620 / 156.188 | 151.448 / 155.840 |
| [advance.kn](advance.kn) | 160 | 1,577 | 248.186 / 234.582 | 157.738 / 149.846 | 146.429 / 157.256 |
| [short.c](short.c) | 170 | 16,024 | 28814.936 / 29138.275 | 291.975 / 279.503 | 284.676 / 297.673 |
| [short.go](short.go) | 136 | 2,392,878 | 87200.185 / 88514.410 | 614.756 / 601.861 | 607.279 / 605.998 |
| [centers.c](../centers.c) | 160 | 16,024 | 27772.011 / 27951.523 | 302.877 / 283.579 | 285.317 / 292.024 |
| [centers.go](../centers.go) | 125 | 2,392,926 | 88232.719 / 89669.062 | 611.087 / 601.908 | 595.311 / 599.489 |

| Program | Field 256 | Fresh 256 | Field 4,096 | Fresh 4,096 |
| --- | ---: | ---: | ---: | ---: |
| [start.kn](start.kn) | 0.878 / 0.917 | 0.890 / 0.942 | 0.268 / 0.289 | 0.277 / 0.306 |
| [short.kn](short.kn) | 0.906 / 0.944 | 0.859 / 0.920 | 0.271 / 0.289 | 0.283 / 0.307 |
| [divide.kn](divide.kn) | 1.036 / 1.062 | 1.005 / 1.098 | 0.375 / 0.409 | 0.386 / 0.426 |
| [advance.kn](advance.kn) | 0.937 / 0.975 | 0.909 / 1.011 | 0.305 / 0.325 | 0.307 / 0.347 |
| [short.c](short.c) | 1.340 / 1.408 | 1.320 / 1.433 | 0.234 / 0.259 | 0.242 / 0.260 |
| [short.go](short.go) | 2.693 / 2.780 | 2.612 / 2.803 | 0.347 / 0.378 | 0.356 / 0.393 |
| [centers.c](../centers.c) | 1.433 / 1.496 | 1.418 / 1.536 | 0.267 / 0.298 | 0.280 / 0.309 |
| [centers.go](../centers.go) | 2.735 / 2.877 | 2.692 / 2.861 | 0.389 / 0.428 | 0.402 / 0.431 |

## Paired comparisons

Each ratio divides elapsed time for start.kn by the named program
within each block before taking medians. Below one favors start.kn.

| Peer | Build | Empty | Single | Field 256 | Fresh 256 | Field 4,096 | Fresh 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short.kn | 0.9756 / 1.0280 | 0.9955 / 0.9554 | 0.9910 / 0.9729 | 1.0021 / 0.9856 | 1.0138 / 1.0140 | 1.0148 / 0.9925 | 0.9780 / 0.9922 |
| divide.kn | 0.9841 / 1.0293 | 1.0006 / 0.9684 | 1.0009 / 0.9948 | 0.8693 / 0.8559 | 0.8770 / 0.8681 | 0.7046 / 0.7146 | 0.6966 / 0.7123 |
| advance.kn | 0.9583 / 0.9998 | 0.9870 / 0.9935 | 1.0021 / 0.9705 | 0.9342 / 0.9155 | 0.9490 / 0.9457 | 0.8724 / 0.8824 | 0.8897 / 0.8908 |
| short.c | 0.0081 / 0.0082 | 0.5083 / 0.5226 | 0.5188 / 0.5160 | 0.6468 / 0.6490 | 0.6592 / 0.6684 | 1.1249 / 1.1273 | 1.1381 / 1.1580 |
| short.go | 0.0027 / 0.0027 | 0.2449 / 0.2496 | 0.2525 / 0.2500 | 0.3392 / 0.3359 | 0.3417 / 0.3490 | 0.7662 / 0.7567 | 0.7677 / 0.7800 |
| centers.c | 0.0084 / 0.0084 | 0.5132 / 0.5185 | 0.5173 / 0.5148 | 0.6232 / 0.6122 | 0.6218 / 0.6316 | 0.9603 / 0.9730 | 0.9728 / 0.9837 |
| centers.go | 0.0026 / 0.0026 | 0.2497 / 0.2486 | 0.2541 / 0.2514 | 0.3246 / 0.3259 | 0.3293 / 0.3365 | 0.6822 / 0.6739 | 0.6761 / 0.6964 |

At 4,096 inputs, start.kn beat short.c in 5 and 2 of 48 field
blocks and 1 and 2 of 48 fresh blocks. Against centers.c the counts
were 33 and 35 on field and 32 and 27 on fresh. In the second fresh
session the 17th and 32nd ordered ratios against centers.c were
0.964 and 1.017. The small median advantage there remains uncertain.
Against short.kn the field medians changed direction between sessions.
Paired medians can differ from ratios of the two separate medians.

## Checks and replay

The [tests](test_start.py) cover 2,901 byte strings, including all
binary strings through length ten, all lengths through 256, high
bytes, repeated and alternating bytes. They check individual answers
and grouped totals for the new Metal programs on native x86-64 and
emulated AArch64 in both modes, and for the C and Go controls. The
timed domain is Linux arguments up to 256 bytes without embedded
zeros. Metal rejects longer inputs before printing a total. The peer
sources assume valid lengths.

The [runner](start.py) uses the [field toolchains](../../field/README.md)
and compiler 51e2be98. Each session starts with one warmup per condition.
It measures 16 builds, 24 empty launches, 48 single field inputs and
48 blocks at each size on each pool. Batches repeat and shuffle either
the [field](../../field/cases.py) or [renewal](../../renewal/cases.py)
inputs. The eight programs get the same arguments within a block.
Every program occupies each position and follows every other one
equally often. Builds use warm caches and must reproduce the expected
image. Every trial checks the output.

Both [session one](start1.json.gz) and [session two](start2.json.gz)
ran on CPU 10 of one shared host with CPU and I/O pressure and an
increasing CPU throttle counter. Session one also recorded memory
pressure and GPU throttling. These local observations cover one task.
Independent evaluation and acceptance remain open.

The summary prints the median, two ordered ratios and count below
one. Keep the host traces private and record to new paths.

```sh
make metal metal-cross build/metalfmt
export GOMAXPROCS=1 GOFLAGS=-p=1
.venv/bin/python -m unittest evaluation.centers.runs.test_start evaluation.centers.runs.test_runs evaluation.centers.test_centers
.venv/bin/python -m evaluation.centers.runs.start
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.centers.runs.start --session "$i" --cpu 10 "build/start$i.json.gz"
done
```

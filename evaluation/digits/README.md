# Four digit and recurrence loops

The five-digit window is the clearest gain. Keeping one ASCII offset
for the whole window cut the Metal program from 166 to 147 tokens and
reduced median paired time at 4,096 arguments by 9.1% and 7.9%. It beat
matched GCC in 16 of 24 pairs at that size. Both sessions' spreads
include parity. Smoothing still lost to GCC. Luhn was close after a
second rewrite. The shortest Collatz loop was slower than the original.

These are source comparisons using compiler 0fb8ffe0. Rebuilding on
efe93da1 reproduced all 33 executable hashes. The field programs,
their reports and the compiler are unchanged. The first sessions use
the compact field Metal program and original field C and Go programs as
controls. Each language also gets the same new algorithm. The filenames
use `base` for the controls and `fast` for the candidates, including losses.

## First comparison

Each cell gives the two session medians of within-block time ratios.
Below one favors the Metal candidate. The first two columns compare
against the Metal control. Peer columns compare against the matching
new C and Go loops at 4,096 arguments per launch.

| Task | Metal / control at 256 | Metal / control at 4,096 | Metal / GCC | Metal / Go |
| --- | ---: | ---: | ---: | ---: |
| Five-digit window | 0.971 / 0.977 | 0.909 / 0.921 | 0.971 / 0.990 | 0.725 / 0.722 |
| Smoothing | 0.965 / 0.985 | 0.950 / 0.958 | 1.069 / 1.108 | 0.735 / 0.818 |
| Luhn | 0.961 / 0.926 | 0.972 / 0.944 | 1.034 / 1.021 | 0.741 / 0.732 |
| Collatz | 1.054 / 1.054 | 1.166 / 1.171 | 1.274 / 1.272 | 0.918 / 0.876 |

The window beat its Metal control in 23 of 24 large batches. Against
GCC the second through eleventh ratios were 0.947 to 1.048 and 0.919
to 1.040. Luhn beat the original C loop on median time but lost to
the C pair loop in both sessions. The short Collatz version lost all
24 large batches to the original Metal.

## Follow-up

The local sessions run the first candidates again beside three variants
chosen after the initial measurements. Smoothing puts the index last
in the product. Luhn puts both literal multipliers on the right. These
changes saved five and 19 Metal executable bytes respectively. Luhn's
large Metal/GCC ratios ranged from 0.956 to 1.089 and 0.969 to 1.053
after dropping the two extremes in each session.

The Collatz helper puts the inner loop in a procedure. In the optimized
Metal image its current value and step count use R8 and R9. The short
program updated a frame slot and a global on the hot path. The helper
also uses division by two and puts the literal multiplier last. The
measurement includes all three changes. The helper beat the short
version in 22 of 24 large pairs. There was no direct pairing of the
helper against the original field loop.

| Task | Local / first at 256 | Local / first at 4,096 | Local / GCC at 4,096 | Local / Go at 4,096 |
| --- | ---: | ---: | ---: | ---: |
| Smoothing | 1.024 / 1.046 | 0.999 / 0.977 | 1.097 / 1.082 | 0.764 / 0.764 |
| Luhn | 0.971 / 1.004 | 0.994 / 0.978 | 1.001 / 0.997 | 0.717 / 0.735 |
| Collatz | 0.940 / 0.945 | 0.845 / 0.861 | 1.057 / 1.067 | 0.755 / 0.740 |

Across both comparisons each Metal candidate had lower paired median
warm build, empty launch, single-input and 256-input times than its
matched GCC and Go versions in both sessions. All batch timings include
launch, argument handling and output. The 4,096-input losses remain open.

## Full formatted source and file size

| Program | Metal tokens | C tokens | Go tokens | Metal executable bytes |
| --- | ---: | ---: | ---: | ---: |
| Window | 147 | 160 | 126 | 1,454 |
| Smoothing | 148 | 158 | 126 | 1,514 |
| Smoothing local | 149 | 159 | 127 | 1,509 |
| Luhn | 163 | 178 | 140 | 1,638 |
| Luhn local | 164 | 179 | 140 | 1,619 |
| Collatz | 115 | 117 | 95 | 1,776 |
| Collatz local | 137 | 139 | 119 | 1,786 |

Counts use o200k_base over each complete program, excluding development
effort. Every candidate comes in below its matched C program and above
Go. The original C programs cost 175, 155, 171 and 140 tokens in task
order. Filenames and executable sizes are independent of token counts.

## Correctness and limits

* Window starts at −240, subtracting five ASCII zeroes up front. Even
  four nines give only 228 before the offset. Partial windows cannot
  improve the initial best of zero. On a full window, adding and dropping
  raw bytes cancels the two ASCII offsets.
* Smoothing adds consecutive overlapping pair sums to form the weights
  1, 2, 1. Seed 96 keeps the first shift nonnegative and index zero
  gives that dummy term zero weight. The remaining shifts divide values
  from 0 through 36 by four.
* Luhn consumes pairs from the right. For ASCII byte a, (a−45) divided
  by eight and rounded down equals one exactly for digits five through
  nine. Subtract nine for these doubled digits. A leftover leading digit
  has weight one.
* For a positive odd Collatz value above one, 3x+1 is even and greater
  than one. Count the odd step and immediately halve. Metal still checks
  the product and sum before the shift. All 20,000 positive starts in
  the comparison domain reached one in at most 278 steps and the largest
  intermediate was 27,114,424. This finite check makes no assertion about
  other starts.

The first three tasks assume ASCII digits up to length 256. The study
checks 6,269 inputs per variant including empty strings, every string
over 0, 4, 5 and 9 through length six, and all lengths through 256.
The separate Metal replay checks individual answers and totals on
native x86-64 and emulated Arm64, in both modes. It also checks length
rejection, malformed integer input and Collatz overflow. C and Go are
compared inside the valid domains. The Lean model proves window and
smoothing identities, Luhn pair equivalence and preservation of step
counts for terminating Collatz traces. It does not verify machine code.

## Replay

Each phase discards a warmup, then uses 6 warm builds, 12 empty launches,
24 single inputs, 12 blocks at 256 and 12 at 4,096 per program. The six
entries rotate through balanced positions and ordered neighbors. The
40 field fixtures are reused. The summary gives microseconds per command
for the first three phases and per argument for both batches. It then
prints paired medians, second and penultimate ratios and counts below
one. Sessions recorded CPU and I/O pressure and throttling. The first
also recorded memory pressure. This is local exploratory evidence with
no independent acceptance decision.

Use Linux x86-64, GCC 16.2.1, Go 1.26.11, tiktoken 0.14.0, the repository
Lean toolchain and qemu-aarch64-static. Use the study files with the
measured compiler and cross compiler built at 0fb8ffe0. Choose a free
core and fresh output paths. Keep detailed host traces private.

```sh
make metal metal-cross build/metalfmt
python3 -m unittest evaluation.digits.test_digits
GOMAXPROCS=1 GOFLAGS=-p=1 python3 -m evaluation.digits.check --replay
python3 -m evaluation.digits.summary
for study in run local; do
  for i in 1 2; do
    nice -n 15 python3 -m evaluation.digits.$study --cpu 10 --session "$i" "build/$study$i.json"
  done
done
```

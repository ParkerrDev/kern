# Keep loop variables in registers across argument calls

At 4,096 arguments, the new compiler lowered median whole-launch time
on 25 of 26 single-procedure programs in both sessions. Across the 26
paired task medians, the median reduction was 9.4% and 10.8%. The
range from the sixth to the fifteenth ordered observation was below
one in both sessions for 19 tasks. The exception by median, `common`,
cost 2.2% and 1.1% more. Both of its ranges included one.

Moving a solver into the argument loop still has tradeoffs. In both
sessions at 4,096 inputs the new inline program beat the
[separate procedure](forms.md) by median on only 12 tasks. It beat
field C on 10 and field Go on 21. The corresponding counts for
256 inputs were 7, 23 and 24. Against the prior compiler on the
same inline source the count at 256 inputs was 22.

## Programs and compiler

The [generator](loops.py) takes the 26 [field programs](../field/README.md)
with a byte solver named `solve(size)` and one final return. It moves
the body into the argument loop, uses a global total, shortens simple
updates and prints the total with `say`. The original files are
unchanged. The complete formatted programs averaged 154.23 o200k_base
tokens, compared with 163.54 for the compact procedure form, 171.73
for field C and 139.31 for field Go. All 26 were shorter than their
field C counterparts. The peer programs retain their original structure.
These counts describe these sources, not a minimum cost for any language.

The previous compiler placed all locals in the frame when a procedure
used argument or line output operations. The new [classifier](../../src/task_registers.s)
allows six registers for optimized argument procedures with a second
loop below the outermost block. It reserves the extended bank so the
entry stack stays accessible. The [adapter](../../src/task_native.s)
saves slots after operand evaluation and restores them on success.
[CallRegisters](../../proofs/CallRegisters.lean) checks the transfer
model, including a trapping result and the entry stack slot. The
[tests](../../tests/call_registers.py) check native instructions,
nested calls, output and failures. This is a local proof with
executable checks, not a proof of the full compiler.

A broader pilot grew 35 original field binaries by 58 bytes each
without a consistent batch improvement. The narrower rule reproduced
all 48 original field images on both Linux targets. Of the 26 inline
x86-64 images, 24 shrank. Smoothing grew 8 bytes and pairs grew 244.

## Source and execution results

Each ratio is the median of Metal time divided by its control within
each block. Below one favors Metal. Each cell lists session one then
session two. Bytes are the change in executable size against the same
source built by the previous compiler. The extra `column` row uses
the [compact edit programs](../diagonal/shared/inline.md) and is
excluded from the 26-task summaries. Its procedure control uses the
field edit algorithm. Shorter source alone did not close the edit gap.

| Task | Metal tokens | C tokens | Go tokens | Bytes | Prior 256 | Prior 4,096 | GCC 4,096 | Go 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| words_ascii | 131 | 147 | 118 | -14 | 0.994 / 0.998 | 0.962 / 0.941 | 1.003 / 0.988 | 0.688 / 0.648 |
| run_length | 152 | 170 | 139 | -31 | 0.933 / 0.956 | 0.832 / 0.852 | 1.067 / 1.078 | 0.685 / 0.677 |
| tabs | 128 | 144 | 114 | -19 | 0.987 / 0.966 | 0.903 / 0.891 | 0.907 / 0.903 | 0.621 / 0.629 |
| csv_fields | 145 | 163 | 134 | -10 | 1.000 / 1.005 | 0.908 / 0.911 | 0.992 / 1.012 | 0.742 / 0.767 |
| capitals | 124 | 140 | 111 | -10 | 0.981 / 0.969 | 0.925 / 0.930 | 0.762 / 0.790 | 0.666 / 0.659 |
| percent | 116 | 134 | 103 | -15 | 0.933 / 0.948 | 0.830 / 0.861 | 0.849 / 0.869 | 0.596 / 0.594 |
| luhn | 151 | 171 | 139 | -14 | 0.975 / 0.962 | 0.835 / 0.850 | 1.015 / 1.002 | 0.722 / 0.687 |
| peaks | 130 | 146 | 117 | -26 | 1.024 / 1.008 | 0.964 / 0.956 | 0.928 / 0.934 | 0.627 / 0.621 |
| variation | 130 | 151 | 120 | -1 | 0.998 / 0.989 | 0.927 / 0.942 | 1.050 / 1.027 | 0.699 / 0.684 |
| rise | 137 | 160 | 126 | -26 | 0.984 / 0.948 | 0.917 / 0.892 | 0.934 / 0.940 | 0.645 / 0.627 |
| ascent | 152 | 170 | 139 | -31 | 0.951 / 0.953 | 0.838 / 0.838 | 1.021 / 1.044 | 0.643 / 0.661 |
| water | 194 | 210 | 175 | -21 | 0.965 / 0.969 | 0.969 / 0.952 | 1.066 / 1.031 | 0.708 / 0.695 |
| smoothing | 138 | 155 | 123 | 8 | 0.977 / 1.018 | 0.980 / 0.973 | 1.107 / 1.123 | 0.718 / 0.730 |
| maxsum | 141 | 161 | 127 | -39 | 0.897 / 0.899 | 0.779 / 0.807 | 0.862 / 0.889 | 0.591 / 0.591 |
| pairs | 132 | 148 | 117 | 244 | 0.256 / 0.260 | 0.113 / 0.113 | 0.695 / 0.665 | 0.318 / 0.310 |
| balanced | 148 | 162 | 128 | -39 | 0.671 / 0.658 | 0.606 / 0.630 | 1.451 / 1.469 | 1.010 / 1.013 |
| alternating | 159 | 177 | 144 | -35 | 0.928 / 0.922 | 0.883 / 0.868 | 1.100 / 1.099 | 0.736 / 0.712 |
| window | 160 | 175 | 143 | -29 | 0.919 / 0.968 | 0.803 / 0.833 | 0.995 / 1.016 | 0.657 / 0.665 |
| palindromes | 163 | 173 | 143 | -16 | 0.997 / 0.987 | 0.978 / 0.963 | 1.465 / 1.462 | 1.008 / 0.990 |
| rotation | 173 | 189 | 155 | -78 | 0.971 / 0.991 | 0.975 / 0.990 | 0.927 / 0.915 | 0.741 / 0.755 |
| bigrams | 154 | 169 | 139 | -32 | 0.934 / 0.920 | 0.879 / 0.860 | 1.335 / 1.327 | 0.783 / 0.791 |
| common | 181 | 198 | 161 | -25 | 0.997 / 0.994 | 1.022 / 1.011 | 1.561 / 1.582 | 1.626 / 1.684 |
| lis | 178 | 198 | 166 | -68 | 0.990 / 0.970 | 0.986 / 0.946 | 1.671 / 1.675 | 1.670 / 1.628 |
| nonadjacent | 131 | 152 | 118 | -11 | 0.949 / 0.964 | 0.801 / 0.824 | 0.917 / 0.887 | 0.628 / 0.604 |
| decode | 187 | 208 | 176 | -18 | 1.010 / 0.969 | 0.948 / 0.906 | 0.963 / 0.935 | 0.647 / 0.659 |
| edit | 275 | 294 | 247 | -91 | 0.839 / 0.806 | 0.770 / 0.797 | 5.842 / 6.124 | 2.009 / 2.046 |
| column | 226 | 226 | 186 | -38 | 0.552 / 0.551 | 0.505 / 0.514 | 3.615 / 3.731 | 2.545 / 2.581 |

## A bulk clear lost in the pilot

The pilot changed three of the 48 [renewal](../renewal/README.md)
programs. The [follow-up](renewed.py) used their original sources and
40 fresh cases per task. Here each ratio compares the pilot with its
control over 40 blocks after a warmup. Every program occupied each
position and followed each other program eight times. These programs
use different algorithms from the matching rows above. The Metal,
C and Go source counts are respectively 150, 152 and 111 for balanced,
163, 167 and 132 for palindromes, and 128, 148 and 112 for bigrams.

| Task | Inputs | Pilot / prior | Pilot / GCC | Pilot / Go | Pilot / Pomarlang |
| --- | ---: | ---: | ---: | ---: | ---: |
| balanced | 256 | 1.0930 / 1.0887 | 0.6681 / 0.6720 | 0.3391 / 0.3399 | 0.3261 / 0.3255 |
| balanced | 4,096 | 1.2404 / 1.2267 | 1.3359 / 1.3182 | 0.9092 / 0.9123 | 0.2219 / 0.2211 |
| palindromes | 256 | 0.9301 / 0.9674 | 0.6802 / 0.6950 | 0.3576 / 0.3840 | 0.5695 / 0.5834 |
| palindromes | 4,096 | 0.9407 / 0.9555 | 1.2697 / 1.2515 | 0.8782 / 0.9007 | 0.9607 / 0.9527 |
| bigrams | 256 | 0.9822 / 0.9900 | 0.5947 / 0.6044 | 0.3102 / 0.3218 | 0.4555 / 0.4630 |
| bigrams | 4,096 | 0.9861 / 0.9985 | 0.9825 / 0.9823 | 0.6627 / 0.6753 | 0.5439 / 0.5577 |

The balanced histogram clears a range of words before counting. The
pilot emitted a scalar countdown instead of the frame path's checked
`rep stosq`. It lost 79 of 80 blocks against the prior compiler at
4,096 inputs. The release keeps argument procedures on the x86-64
frame path if the scanner sees `while`, an identifier and `>` in
sequence. This conservative filter can also exclude other countdowns.
The existing [fill matcher](../../src/task_repeat.s) still checks the
entire instruction sequence before replacing a loop.

The [image replay](test_renewed.py) verifies that the released balanced
program matches the prior binary and the other two match the pilot.
The 54 Metal inline and procedure images in the first study also
reproduced. The ratios above for the rejected balanced binary do
not describe the release. At 4,096 inputs the pilot took less time
than the prior compiler in 30 and 29 blocks on palindromes. For bigrams
the counts were 26 and 21 and both central ranges included one.
Both follow-up sessions recorded CPU pressure and increased throttle
counters. The first recorded I/O pressure and the second GPU throttling.

## Replay

Use the field environment, GCC 16.2 and Go 1.26.11 and Pomarlang 0.1.0 with Clang. Save the
`metal` executable built from `964cba69` as `build/prior` before
building the candidate. In the 26-task study each condition has a warmup and 20 retained
blocks. Each program occupied each position four times and followed
every other program four times. Each block repeats and shuffles
the 40 public cases. Each build was checked on the individual cases
and every timed sum was checked. Timing includes launch, output and
exit. Builds and empty launches were not timed here.

Both sessions recorded CPU and I/O pressure, increasing CPU throttle
counters and GPU throttling. The ranges describe repeated launches
on one host using development cases. This is not independent acceptance.
The archives contain source and image hashes, source token and image
byte counts, then task, size, block, expected sum and five wall times
in nanoseconds in schedule order. The summary prints each median,
the two order statistics and count below one. Keep the host sidecars
private and use new paths when recording.

```sh
make metal metal-cross build/metalfmt build/kern-frame build/kern-leaf
python3 tests/call_registers.py
.venv/bin/python -m unittest evaluation.arguments.test_loops evaluation.arguments.test_renewed
.venv/bin/python -m evaluation.arguments.loop_summary
as --64 --defsym ARGUMENT_SCALAR_FILL=1 src/kern.s -o build/pilot.o
ld -z noexecstack build/pilot.o -o build/pilot
for i in 1 2; do
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.arguments.loops --cpu 10 --session "$i" --prior build/prior "build/loops$i.json.gz"
  nice -n 15 taskset -c 8,10 .venv/bin/python -m evaluation.arguments.renewed --cpu 10 --session "$i" --prior build/prior --pilot build/pilot "build/renewed$i.json.gz"
done
```

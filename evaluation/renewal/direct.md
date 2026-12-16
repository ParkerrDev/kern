# Direct register comparisons

The optimized x86-64 compiler saved 36 bytes across the 11 affected
[renewal programs](README.md). Runtime against the previous compiler
was mixed. On fresh batches of 4,096 inputs, Metal had a lower paired
median than GCC on ten tasks and Go on all eleven in both sessions.
GCC led on edit distance by a wide margin.

## What changed

When a condition compares two promoted registers and the only statement
copies the left value into the right, the compiler can use both registers
directly. For example, the depth program previously copied R8 into RAX,
compared RAX with R9 and conditionally copied RAX into R9. Now it emits
`cmp r8,r9` and `cmovg r9,r8`. The source row for the assignment moves
to the start of the conditional move. The existing expression match
still requires a complete, unchanged source. Checked arithmetic and
indexed reads keep their original checks.

The [proof](../../proofs/CheckedChoice.lean) covers the selection rule
and register fields. The [tests](../../tests/checked_choice.py) exercise
all 100 register pairs, including aliasing, verify the two instruction
addresses against source lines, and compare results with the ordinary
and frame builds at signed extremes and equality. These are local
checks of the model and emitter.

## Matched runs

A scan against 37c90f92 identified all 11 changed executables among
the 48 renewal tasks before the two sessions. Each lost three bytes,
except water, which lost six. The complete sources match the archived
[program hashes](programs.csv). Mean o200k_base counts were 173.64 for
Metal, 185.27 for C and 148.09 for Go. Metal was shorter than C on all
eleven. The earlier study covers all 48 programs.

Each cell gives the median paired elapsed ratio for session one and
session two, with the current Metal executable in the numerator. Lower
than one favors Metal. The first column uses 256 input arguments. The
other three use 4,096. Each fresh comparison has 48 blocks after a
warmup. Within each block all four programs received the same argument
list. Each occupied every position 12 times per task and batch size.

| Task | Prior at 256 | Prior at 4,096 | GCC at 4,096 | Go at 4,096 |
| --- | ---: | ---: | ---: | ---: |
| run_length | 0.988 / 1.023 | 1.006 / 1.026 | 0.884 / 0.877 | 0.610 / 0.603 |
| depth | 1.011 / 1.004 | 1.001 / 0.982 | 0.917 / 0.913 | 0.654 / 0.654 |
| rise | 0.996 / 0.991 | 1.000 / 0.999 | 0.951 / 0.952 | 0.664 / 0.659 |
| ascent | 0.999 / 0.996 | 0.997 / 1.033 | 0.900 / 0.913 | 0.619 / 0.637 |
| water | 0.993 / 0.991 | 0.982 / 0.998 | 0.940 / 0.945 | 0.644 / 0.648 |
| maxsum | 1.007 / 1.008 | 1.018 / 0.981 | 0.904 / 0.906 | 0.617 / 0.601 |
| alternating | 0.983 / 1.008 | 0.972 / 0.990 | 0.853 / 0.906 | 0.599 / 0.623 |
| window | 1.004 / 0.995 | 0.963 / 1.014 | 0.955 / 0.991 | 0.652 / 0.671 |
| nonadjacent | 1.018 / 1.003 | 0.987 / 1.000 | 0.894 / 0.910 | 0.623 / 0.616 |
| jumps | 1.000 / 0.984 | 0.980 / 0.988 | 0.960 / 0.962 | 0.636 / 0.656 |
| edit | 1.003 / 1.011 | 1.005 / 0.998 | 1.364 / 1.365 | 0.859 / 0.848 |

At 256 inputs Metal had a lower paired median than both GCC and Go
on all eleven tasks in each session. Against the previous compiler,
Metal won 263 and 262 of 528 pairs at 256 inputs and 283 and 263 at
4,096. The 17th through 32nd ordered ratios against prior Metal included
one in every case except window in session one (faster) and run_length
in session two (slower), both at 4,096. Neither difference replicated.
These are descriptive ranges across launches on one host.

The separate initial field schedule used the original field inputs and
the same renewal sources. Each value below averages the 11 task medians.
Build uses milliseconds, startup and single use microseconds per launch,
and the two batch columns use microseconds per input.

| Tool | Build | Startup | Single | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metal | 0.248 / 0.245 | 145 / 151 | 147 / 146 | 0.843 / 0.838 | 0.297 / 0.295 |
| Prior | 0.255 / 0.244 | 146 / 149 | 146 / 147 | 0.850 / 0.828 | 0.297 / 0.293 |
| GCC | 26.79 / 25.81 | 285 / 293 | 282 / 280 | 1.340 / 1.296 | 0.276 / 0.275 |
| Go | 91.58 / 88.65 | 566 / 600 | 578 / 566 | 2.567 / 2.498 | 0.413 / 0.406 |

Both sessions recorded CPU and I/O pressure and CPU and GPU throttling.
The first also recorded memory pressure. No independent acceptance run
was performed. Arm64 timing remains open.

## Replay

[Session one](direct1.json.gz) and [session two](direct2.json.gz)
record all trials, replies, tool versions and image hashes. Use the
renewal environment with PRIOR set to a 37c90f92 compiler. The image
test accepts either measured compiler as the local metal executable.

```sh
PYTHONPATH=. python3 tests/checked_choice.py
python3 -m evaluation.renewal.check
python3 -m unittest evaluation.renewal.test_direct
python3 -m evaluation.renewal.direct_summary
for session in 1 2; do
    nice -n 15 python3 -m evaluation.renewal.direct --cpu 10 \
        --prior "$PRIOR" --session "$session" "build/direct$session.json.gz"
done
```

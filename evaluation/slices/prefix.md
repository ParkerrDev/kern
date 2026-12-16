# Four-byte searches within the C source budget

The [period](period/prefix.kn) program now uses 149 tokens and the
[border](border/prefix.kn) program uses 151. The [previous four-byte
searches](README.md#source-and-image-cost) used 169 and 172. Both new
files fit the original C budget on all three tokenizers. The original
Go scans still use fewer tokens on two of them.

## What changed

For `abcab`, shifting the string by three puts the final `ab` under the
first `ab`. Three is the shortest positive shift that works. It is the
period, even though three does not divide five. The two matching bytes
form the longest proper border.

Start at shift zero. Each iteration advances at least one byte. If
four or more bytes remain, search for the first four bytes of the input.
A miss rules out every shift except the last three, so resume three
bytes before the end. A hit still needs a full comparison. Stop at the
first complete match or at the end. The empty input returns zero.

The [compiler](../../src/task_expr.s) expands
[`.prefix`](../../docs/tasks.md#comparing-with-a-prefix) calls to
ordinary checked byte operations. Repeating the buffer and zero offset
in the same loop costs eight more o200k_base tokens and produces the
same executable. The other savings come from inlining the loop,
accumulating into a global and counting arguments down from the end.
Only the sum is printed. All summands are nonnegative.

[Lean](../../proofs/PrefixShift.lean) checks the advance bounds, that no
valid shift gets skipped, termination within the input length, minimality,
the equivalence to repeating a prefix and maximality of the border. The
model assumes correct comparisons, an in-range search result and no
missed earlier four-byte match. It does not verify the assembly or the
argument handling.

## Complete file counts

Each cell gives o200k_base, cl100k_base and p50k_base, in that order.
The first three columns use the same four-byte filter. The last two
are the earlier [period](../field/programs/period) and
[border](../field/programs/border) scans. Counts include argument
handling, storage, computation and output. They exclude the brief,
proofs, tools and failed attempts. Task and correct-result costs remain
open.

| Task | Metal | C | Go | Scan C | Scan Go |
| --- | ---: | ---: | ---: | ---: | ---: |
| Period | 149 / 149 / 171 | 183 / 183 / 224 | 150 / 149 / 218 | 149 / 149 / 191 | 120 / 120 / 175 |
| Border | 151 / 151 / 173 | 186 / 186 / 226 | 153 / 152 / 220 | 156 / 156 / 196 | 126 / 126 / 179 |

Optimized x86-64 images shrank from 4,647 to 4,633 bytes for period and
from 4,660 to 4,654 for border. The cross compiler gained 126 bytes of
text. The [tests](test_prefix.py) compare expanded and compact images,
check batch totals and replay 4,694 individual answers per program and
mode on native x86-64 and emulated AArch64. This includes every binary
string of lengths 1 through 11, high bytes, empty inputs and the last
three possible starts. Both builds reject 257-byte inputs.

## Paired elapsed time

Each cell gives two session medians. Divide the new Metal launch time
by the control time in the same block. Values below one favor the new
program. The first control is the [old period](period/four.kn) or
[old border](border/four.kn) program built by the same compiler.

| Task | Inputs | Prior Metal | Four-byte C | Four-byte Go | Scan C | Scan Go |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Period | 256 | .9573 / 1.0101 | .5827 / .5963 | .2827 / .2855 | .5968 / .5994 | .2788 / .2893 |
| Period | 4,096 | 1.0390 / 1.0543 | .8441 / .8379 | .5983 / .5918 | .7994 / .8660 | .5530 / .5687 |
| Border | 256 | .9823 / .9850 | .5908 / .6066 | .2961 / .2836 | .6160 / .6162 | .2803 / .2866 |
| Border | 4,096 | 1.0154 / 1.0005 | .8179 / .8402 | .5909 / .6010 | .8238 / .8527 | .5330 / .5361 |

At 4,096 inputs the new period program took longer in 17 of 24 pairs
against the previous Metal program. The second through eleventh ordered
ratios spanned one in both sessions for both tasks and both sizes.
These comparisons change the program structure as well as the spelling.
They give no evidence that the compiler expansion itself speeds up a
launch.

The [runner](prefix.py) used one warmup and twelve measured blocks
per task, size and session. Every program occupied each position twice.
All 624 launches including warmups matched the expected totals. See
period [one](period/prefix1.json) and [two](period/prefix2.json), and
border [one](border/prefix1.json) and [two](border/prefix2.json).

The shared Linux x86-64 host used an Intel Core i9-14900HX, CPU 22,
nice 17 and idle I/O priority. The observer shared that CPU. It
recorded CPU and I/O pressure and a rising CPU throttle counter in
all four runs, memory pressure in one and GPU throttling in three.
These are local unscored observations on known inputs. Native Arm
timing and independent trials remain open.

## Reproduce

Use the [build dependencies](../../README.md), Lean 4.34.0,
tiktoken 0.14.0, GCC 16.2.1 and Go 1.26.11. Run from the project root.
The unit tests check the archived sessions. For fresh measurements
choose an idle logical CPU and keep the host traces private.

```sh
make -j1 metal cross build/kernfmt
python3 -B -m unittest evaluation.slices.test_prefix
python3 -B -m evaluation.slices.prefix
for session in 1 2; do
  for task in period border; do
    nice -n 17 ionice -c 3 python3 -B -m evaluation.slices.prefix "$task" \
      --cpu 22 --session "$session" "build/$task$session.json"
  done
done
```

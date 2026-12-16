# Scanning names and operators

The [lexer](../src/lex.s) uses one byte to classify the start of a token.
Only six leading bytes need a second comparison for an operator. For example,
`<` consumes the next byte only when it is `=`. Identifier scanning uses the
same table. Bytes outside ASCII cannot extend a name.

Tokens up to eight bytes long use short copies. The first and last writes can
overlap, but both stay inside the token. Empty strings need only a terminator.
The [compiler tests](../tests/compiler.py) cover the copy boundaries, the
1,024-byte name limit, a name one byte too long and malformed operators.

## Keyword lookup

After selecting a group by the first letter, the [compiler](../src/task.s)
compares the second and third bytes together. A one-letter name returns
before this read. For a two-letter name, the third byte is the terminator.
For longer names the remaining suffix must match exactly. The assembler
rejects a keyword shorter than two letters.

The [test driver](../tests/names.s) places each of the 1,876 task-mode
[spellings](../tests/names.py) directly before an inaccessible page and
checks the token and the lexer cursor. Widening the two-byte read to four
bytes in a local test build tripped the guard.

The [paired builds](../bench/keyword-builds.csv) compare this change with
[3ccb0a5](https://github.com/ParkerrDev/metal-lang/commit/3ccb0a580fbf8f173cddee2353b2b379dd09510f)
using the [same procedure](#measurement-method) as the byte classification
study below. The compiler text grew by 16 bytes. All 180 pairs produced
identical output bytes and used fewer user instructions. Time improved in
114 of 180 pairs. Small changes such as the result for `lls` remain uncertain.

| Source | User instructions | User cycles | Elapsed time | Faster builds |
| --- | ---: | ---: | ---: | ---: |
| lfetch | -0.98% | -0.16% | -0.78% | 17/30 |
| lfields | -4.90% | -4.41% | -1.67% | 19/30 |
| lfind | -6.05% | -4.68% | -2.10% | 22/30 |
| lgrep | -5.78% | -4.20% | -2.98% | 23/30 |
| ljson | -4.91% | -4.07% | -0.43% | 17/30 |
| lls | -5.96% | -4.16% | -0.29% | 16/30 |

### Replay after the map runtime change

The [new baseline](https://github.com/ParkerrDev/metal-lang/commit/163ec2dc435a22b10837abd2a9f63afbf05f8363)
includes a different map probe. Both compilers in the [second run](../bench/keyword-map-builds.csv)
include that runtime. Each pair again produced identical output and used fewer
instructions with the new lookup. Elapsed time fell in 116 of 180 pairs.
For `lfind` the count dropped from 22 to 17, and for `lgrep` it rose from
23 to 26. Compare within each run, since machine load and the baseline changed.

| Source | User instructions | User cycles | Elapsed time | Faster builds |
| --- | ---: | ---: | ---: | ---: |
| lfetch | -0.98% | -1.39% | -0.38% | 17/30 |
| lfields | -4.90% | -5.17% | -2.62% | 19/30 |
| lfind | -6.05% | -6.17% | -1.78% | 17/30 |
| lgrep | -5.78% | -5.30% | -4.22% | 26/30 |
| ljson | -4.91% | -4.73% | -1.04% | 20/30 |
| lls | -5.96% | -5.33% | -0.58% | 17/30 |

## Cost of building six utilities

All 180 pairs produced identical output bytes. User instructions fell in every
pair. Elapsed time was mixed. The median paired time increased for `lfind`
and was nearly unchanged for `lfetch`. The compiler itself grew by 263 bytes
in the text column of GNU `size`.

| Source | User instructions | User cycles | Elapsed time | Faster builds |
| --- | ---: | ---: | ---: | ---: |
| lfetch | -1.51% | -0.19% | +0.05% | 15/30 |
| lfields | -7.54% | -4.61% | -1.31% | 16/30 |
| lfind | -8.56% | -3.52% | +1.05% | 11/30 |
| lgrep | -9.21% | -5.10% | -2.46% | 18/30 |
| ljson | -8.38% | -2.89% | -1.65% | 20/30 |
| lls | -9.02% | -2.62% | -3.93% | 21/30 |

## Measurement method

Each percentage is the median of 30 paired changes, computed as
`100 × (after / before − 1)`. Negative means less work or time. The last
column counts pairs with lower elapsed time.

Local and unscored on a shared Linux x86-64 Core i9-14900HX, logical CPU 26.
The [runner](../evaluation/builds/lexer.py) shuffled utility and compiler order
after selecting a fixed seed. Two warmup rounds preceded 30 measured rounds.
Every build started a fresh process with warm filesystem caches. Elapsed time
includes process launch and output creation. A separate launch collected
user-mode counters with Linux perf. The network case builds the lfetch module
before host linking.

The [first set of raw pairs and digests](../bench/lexer-builds.csv) compares byte classification and short copies against
[473043b](https://github.com/ParkerrDev/metal-lang/commit/473043b174fbb21e56dd5f2ae25f9ab393db9b9d).
These local studies do not establish a general wall-time improvement, cold-cache speed,
incremental performance or a lead against another compiler.

## Replay

For the first keyword run, apply only the change to `src/task.s` from the
keyword commit to `3ccb0a5`. For the second, use its parent and the keyword
commit directly. Build `kern` at each revision with `make -j1 kern`. Copy the two binaries to
`./baseline` and `./proposal` in the candidate checkout, alongside the same
solver installation from `make solver`. Use an available CPU with access to
user-mode hardware counters.

```sh
taskset -c 26 python3 -m evaluation.builds.lexer ./baseline ./proposal > build/lexer.csv
```

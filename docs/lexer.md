# Scanning names and operators

The [lexer](../src/lex.s) uses one byte to classify the start of a token.
Only six leading bytes need a second comparison for an operator. For example,
`<` consumes the next byte only when it is `=`. Identifier scanning uses the
same table. Bytes outside ASCII cannot extend a name.

Tokens up to eight bytes long use short copies. The first and last writes can
overlap, but both stay inside the token. Empty strings need only a terminator.
The [compiler tests](../tests/compiler.py) cover the copy boundaries, the
1,024-byte name limit, a name one byte too long and malformed operators.

## Cost of building six utilities

All 180 pairs produced identical output bytes. User instructions fell in every
pair. Elapsed time was mixed. The median paired time increased for `lfind`
and was nearly unchanged for `lfetch`. The compiler itself grew by 263 bytes
in the text column of GNU `size`.

Each percentage is the median of 30 paired changes, computed as
`100 × (after / before − 1)`. Negative means less work or time. The last
column counts pairs with lower elapsed time.

| Source | User instructions | User cycles | Elapsed time | Faster builds |
| --- | ---: | ---: | ---: | ---: |
| lfetch | -1.51% | -0.19% | +0.05% | 15/30 |
| lfields | -7.54% | -4.61% | -1.31% | 16/30 |
| lfind | -8.56% | -3.52% | +1.05% | 11/30 |
| lgrep | -9.21% | -5.10% | -2.46% | 18/30 |
| ljson | -8.38% | -2.89% | -1.65% | 20/30 |
| lls | -9.02% | -2.62% | -3.93% | 21/30 |

Local and unscored on a shared Linux x86-64 Core i9-14900HX, logical CPU 26.
The [runner](../evaluation/builds/lexer.py) shuffled utility and compiler order
after selecting a fixed seed. Two warmup rounds preceded 30 measured rounds.
Every build started a fresh process with warm filesystem caches. Elapsed time
includes process launch and output creation. A separate launch collected
user-mode counters with Linux perf. The network case builds the lfetch module
before host linking. See the [raw pairs and output digests](../bench/lexer-builds.csv).

These measurements compare a lexer change against
[473043b](https://github.com/ParkerrDev/slop-lang/commit/473043b174fbb21e56dd5f2ae25f9ab393db9b9d).
They do not establish a general wall-time improvement, cold-cache speed,
incremental performance or a lead against another compiler.

## Replay

Build `kern` at each revision with `make -j1 kern`. Copy the two binaries to
`./baseline` and `./proposal` in the candidate checkout, alongside the same
solver installation from `make solver`. Use an available CPU with access to
user-mode hardware counters.

```sh
taskset -c 26 python3 -m evaluation.builds.lexer ./baseline ./proposal > build/lexer.csv
```

# One division per factor test

Removing every factor of 3 from 45 takes two successful divisions and
one last test. A single x86-64 division supplies both the quotient and
the remainder. Metal now keeps the quotient when the remainder is zero.

```metal
while x % p == 0 {
  x = x / p;
}
```

The [compiler](../../src/task_repeat.s) applies this change with
`--opt` to signed register operands. It checks both operand loads,
both division sequences, all four error targets, the comparison and the
destination before rewriting the loop. The original guard still rejects
a zero divisor and the smallest signed integer divided by −1. An extra
write, a call or different operands keep the ordinary code. No new
termination guarantee follows. With a dividend of zero and divisor of
two, for example, the loop continues forever.

## Local instruction counts

The [CLI suite](../../docs/matched-sources.zip) has this loop in the
totient and distinct prime factor programs. Each row covers the
[40 published inputs](../matched/cases.py) for one program, once each.
The counts start at the inner guard and stop before the next statement
in the outer loop. They exclude startup, I/O and the rest of the algorithm.

| Program | Build | Loop bytes | Tests | Updates | Divisions | Instructions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| totient | Previous Metal | 135 | 133 | 87 | 220 | 2,993 |
| totient | Current Metal | 67 | 133 | 87 | 133 | 1,903 |
| totient | ZeroLang | 80 | 133 | 87 | 220 | 3,044 |
| factors | Previous Metal | 135 | 148 | 94 | 242 | 3,294 |
| factors | Current Metal | 67 | 148 | 94 | 148 | 2,112 |
| factors | ZeroLang | 80 | 148 | 94 | 242 | 3,362 |

The [archived ZeroLang binary](../../docs/bench-linux.zip) reloads the
two operands from the stack for each division. Its two loops have identical
code. Each test executes 17 instructions, and each successful update
executes nine more. All three builds made the same number of tests and
updates and returned the same 80 answers. The inputs never divide by zero
or produce an overflowing quotient. The comparison covers these programs
on valid inputs only.

The Metal compiler gained 410 text bytes. The suite executable shrank from
27,504 to 27,368 bytes. Both Metal builds passed all 3,840 answers across 96
programs. The sources and token counts stayed the same.

These local, unscored QEMU traces measure guest instructions. In an earlier timed comparison
on 160 inputs, Metal took 0.665 ms for totient, behind C at 0.584 ms
and ZeroLang at 0.591 ms, ahead of Blood’s bawk at 4.120 ms. The
[follow-up controls](indexed.md) did not reproduce the loss to ZeroLang.
The [latest whole-program timings](https://metal-lang.org/leaderboard?kernel=totient#matched)
are a separate experiment. They cannot isolate the effect of this change.

## What the proof covers

[Lean](../../proofs/Rotation.lean) models signed truncating division
and both arithmetic traps. It checks that reusing the quotient gives
the same next step and the same outcome for any finite number of tests.
The divisor can be a separate variable or the dividend itself. The model
distinguishes an exit, a trap and exhaustion of the step budget.

The model assumes the checked division produces the specified pair.
[Compiler tests](../../tests/rotation.py) cover the emitted instructions
and source locations. They compare the frame, normal and optimized builds
on x86-64 and emulated AArch64 with 90 ordered register pairs, 45 signed
cases, three traps with observable output, one trap with aliased
operands and nine fallback controls. A test build flips each of 1,008
bits in one candidate loop separately, excluding the four reserved bytes
for its exit address. The matcher rejected every altered loop and still
optimized the original. This check covers one encoding.
Only the optimized x86-64 build uses this rewrite.

## Reproduce

Build the [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/8c3fe6b3c372ebffafeaf5211a31308ba3311ffe)
with `make -j1 metal` in a separate directory. From the new source tree,
run the [trace replay](factors.py) with QEMU user mode and the proof
tests with Lean and its kernel checker. The local run used QEMU 11.1.4
and Lean 4.34.0. The replay checks the archived sources, all three executable
hashes, all answers, loop visits and division counts.

```sh
make -j1 metal cross build/kern-frame build/kern-head
python3 -B -m evaluation.residues.factors /path/to/previous/metal ./metal
PYTHONPATH=. python3 -B tests/rotation.py
size /path/to/previous/metal ./metal
```

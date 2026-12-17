# Counting unequal bytes in edit distance

The edit-distance program adds one to a candidate distance when two
bytes differ. Of the 53,081 byte pairs in the [40 inputs](../matched/cases.py),
33,301 differ. The new x86-64 code spends five instructions per pair.
The previous code used eight for different bytes and four for equal bytes.

```metal
if s[vi - 1] != s[vhalf + vj - 1] {
  vv = vv + 1;
}
```

## Local results

The [replay](edit.py) counts guest instructions starting immediately after
the second byte load and ending before the next distance test. It excludes
the index calculations, loads, rest of the loop, startup and I/O. Every
row covers the same 53,081 comparisons and returns all 40 correct answers.

| Target | Build | Code bytes | Equal pair | Unequal pair | Instructions |
| --- | --- | ---: | ---: | ---: | ---: |
| x86-64 | Previous Metal | 29 | 4 | 8 | 345,528 |
| x86-64 | Current Metal | 16 | 5 | 5 | 265,405 |
| x86-64 | ZeroLang | 55 | 8 | 15 | 657,755 |
| AArch64 | Previous Metal | 60 | 7 | 14 | 604,674 |
| AArch64 | Current Metal | 24 | 6 | 6 | 318,486 |

The x86-64 change saves 23.2% on this mix. It executes more instructions
when fewer than one in four pairs differ. AArch64 saves 47.3% here.
The [ZeroLang executable](../../docs/bench-linux.zip) materializes a
Boolean and branches on it. For unequal bytes it reloads the counter,
adds one and stores it back. The trace covers valid inputs only.

The compiler gained 532 bytes of text. The [suite](../../docs/matched-sources.zip)
shrank from 27,368 to 27,355 bytes on x86-64 and from 41,464 to 41,428
on AArch64. Both revisions passed all 3,840 answers across 96 tasks on
each target. The input source and its token counts stayed fixed.

These local QEMU counts are unscored. The previous x86-64 executable
matches the SHA-256 in the [42-language run](../../docs/matched-runs/20261217T000237243988Z.json.gz).
For 160 edit-distance inputs, its [median CPU time](https://github.com/ParkerrDev/metal-lang/blob/1f37b0d180727e236c835dc05d2e5a5638117bcb/docs/matched.csv)
was 1.347 ms, behind C at 0.742 ms and ahead of Go at 2.415 ms,
ZeroLang at 4.052 ms and Blood's bawk at 312.043 ms. It also lost to C
on elapsed time, 2.109 ms to 0.899 ms. The shared host recorded pressure
and throttling. The [latest matched run](https://metal-lang.org/leaderboard?kernel=edit#matched)
reports the current costs separately. Differences between sessions cannot
isolate the impact of this change. Independent evaluation remains open.

## Checks and limits

The [assembly compiler](../../src/task_registers.s) recognizes a signed
increment or decrement in promoted slots seven through ten under
`--opt`. It matches the whole right side, including the register, unit
step and target of the overflow branch. A conditional fold requires
exactly one assignment. The condition still runs and both architectures
still trap on a selected overflow. A false condition adds or subtracts zero.

For a right operand known to be a byte, x86-64 can restore the left
operand into RCX, compare it with RAX and put the Boolean in AL. The
upper 56 bits of RAX are already zero. The compiler checks the exact
end of the byte read and the following instructions. The first six slots
keep the code used by the existing vector loop matcher.

[Lean](../../proofs/LoopRegisters.lean) checks the low-byte replacement
and signed update, including failure and the values of untouched slots.
The model assumes a zero-extended byte and the correct comparison result.
It leaves register allocation, decoding and code generation trusted.

The [tests](../../tests/loop_registers.py) compare frame, normal and
optimized builds. On each target they cover all four slots, both step
directions, conditional and unconditional assignments, 16 overflow cases,
six comparisons, invalid reads, short-circuiting and source maps. An
instrumented compiler changes each bit in a sample right side separately.
It rejects 327 changes. The remaining bit converts AArch64 addition
to a valid subtraction. This probe covers one register per target.

## Reproduce

Build the [previous cross compiler](https://github.com/ParkerrDev/metal-lang/commit/6d9cb36620113922dffd72e612c5fb16a4f6c9a2)
in a separate directory with `make -j1 cross`. In the current checkout run
the commands below with Lean and its kernel checker on PATH. The trace
uses QEMU user mode (tested with 11.1.4) and verifies the archived source,
both pairs of Metal executables and the ZeroLang executable by SHA-256.

```sh
make -j1 kern cross build/kern-frame
python3 -B tests/loop_registers.py
python3 -B -m evaluation.residues.edit /path/to/previous/kern-cross ./kern-cross
```

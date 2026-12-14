# Fault tolerance

A bit flip in a stored executable, a corrupted local and an unusual sensor reading need different evidence. These mechanisms have separate failure modes. The tests exercise native x86-64 code and run the AArch64 vote and watch instructions under QEMU.

| Fault | Mechanism | Outcome |
| --- | --- | --- |
| Changed executable bytes | `kern audit` checks size, marker and CRC-32C | Exit 1 with E48 on detected damage |
| Loaded image differs from its stored checksum | Entry code recomputes CRC-32C before parsing arguments | Exit 65 when the check runs and detects a mismatch |
| One corrupted replica of a `keep` scalar | Compare three full 64-bit words on read | Return the matching value and repair the outlier |
| Two wrong words in a `keep[4]` scalar | Require three of the four words to agree | Exit 66, including when the wrong words match each other |
| No two replicas agree | Refuse the read | Exit 66 |
| A proven `watch` predicate evaluates to anything other than true | Retained runtime comparison | Exit 67 |
| One arbitrary reading among three | [Median](../examples/sensors.kn) | A result between the other two readings |
| A new reading far from a baseline | [Deviation policy](../examples/anomaly.kn) | Return a flag or an invalid-input status |

## A protected scalar

```kern
fn main(a,b,c) = {
  keep m = median(a,b,c);
  watch min(a,b) <= m <= max(a,b);
  m
}
```

`keep` costs 24 bytes of stack storage for a scalar instead of eight. The initializer runs once. Every runtime read uses the vote routine for [x86-64](../src/redundancy.s) or [AArch64](../native/aarch64/templates.s). The compiler emits no correction code for erased proofs. Whole-word voting corrects an arbitrary change to one replica when the other two are intact. Three different values cause a controlled exit. Two identical wrong values produce a wrong result, as proved by `commonFault` in [Lean](../proofs/Resilience.lean).

The copies are adjacent in the same stack frame. A fault in the initial computation, a register, the address, the instruction stream or multiple replicas can defeat the scheme. Kern does not protect all memory automatically, and the model assumes the comparison and repair instructions execute correctly. Only scalar locals may use `keep`.

`watch condition;` first requires a proof of the Boolean condition on every reachable fault-free execution. It also runs that condition at the chosen point. In contrast, `prove condition;` has no runtime cost. A watch cannot authorize an uncertain operation by assuming a condition. Use an explicit branch for recoverable input errors. Both monitoring forms, `keep` and `watch`, are excluded from raw functions and proof-only expressions.

The [order proof](../proofs/Order.lean) shows why a single outlier cannot move the median beyond the other two inputs. It checks the selection formula, reversed argument order and monotonicity used to propagate intervals. The proof assumes correct instruction selection. The [differential tests](../tests/order.py) separately run the emitted code on x86-64 and under AArch64 emulation.

### Refusing a split vote

```kern
fn main(x) = {
  keep[4] saved = x;
  saved
}
```

`keep[4]` reserves 32 bytes. Each read requires three identical words. With one wrong copy the voter returns the original and restores every slot. If exactly two copies differ from the original, the program exits with status 66 before using the value. This includes two identical errors. Multiple bit flips confined to one copy count as one damaged word. Three identical wrong words can defeat this check.

The [Lean model](../proofs/Quorum.lean) checks the decision for arbitrary 64-bit words. It assumes a stable read and correct comparisons, stores and control flow. The compiler and instruction decoding remain trusted.

The [native tests](../tests/quorum.py) extract the voter from a strict build and check the initialization and voter bytes before running them in a test harness. On each target, 256 single-bit changes, 12 two-copy ties and 256 input patterns check the result, repaired storage and adjacent sentinels on success, or exit 66 with no output on refusal. The tests use native x86-64 and emulated ARM64. Run `make quorum-test` to repeat them. The [example](../examples/protected.kn) also protects a Boolean.

### Checking the vote against a separate input

`fn main(x)={keep v=x; watch v==x; v}` keeps the caller’s original argument available for comparison. If two replicas change from 42 to 43, the first vote rewrites the third copy to 43. The watch then sees 43 instead of 42 and stops the program with status 67. It cannot undo that write. If the original argument also changes to 43, the check passes with the wrong answer.

With a stable original and no new faults during the read, [the proof](../proofs/Recovery.md#checking-a-vote-against-the-original) covers every combination of the three words. The function returns a value exactly when at least two copies still equal the original. Only that original value can be returned. Three different copies stop the program with status 66 before the watch runs.

## Outliers

```sh
./kern build examples/anomaly.kn --strict --laws examples/anomaly.laws.kn -o build/anomaly
./build/anomaly 99 100 101 103
./build/anomaly 99 100 101 104
./build/anomaly 99 100 101 2147483648
```

The three outputs are `0`, `1` and `-1`. The first three arguments form the baseline. The program computes its median, then the median absolute distance from that center. It flags the fourth argument only when its distance exceeds three times that spread. With zero spread any departure is flagged. Outside the signed 32-bit application domain it reports invalid data. The multiplier is an example policy, with no assumed noise distribution or promised false positive rate.

## File integrity

[The assembly checksum](../src/integrity.s) uses the reflected Castagnoli polynomial, an all-ones initial state and final inversion. The final four bytes of the file store the little-endian CRC of all preceding bytes including the ELF header, generated instructions, entry code and `KRN1` marker. A separate offline audit reads the complete file without executing it. The startup check operates on the mapped image. Appended bytes outside the mapped image are an offline audit concern. A damaged header or checker may prevent safe startup altogether. Prefer an offline check before launching a suspect file.

Pure x86-64 programs check the executing CPU for SSE4.2 support. When available, the [verifier](../src/native.s) processes full eight-byte words and then the remaining bytes individually. Older CPUs use the original bit loop. Both paths cover the same fixed range. The compiler uses this dispatch for sealing, source maps and offline audits. The task runtime and AArch64 verifier are unchanged. [CPU path tests](../tests/tails.py) run the same files under emulation with the feature enabled and disabled, covering all eight possible trailing lengths and mutations to code, marker and checksum.

CRC detects accidental corruption and is easy to recompute after deliberate changes. Authenticate untrusted releases against an independently trusted key using the [ML-DSA-65 workflow](security.md). A failed audit calls for restoring a known-good copy. Neither mechanism repairs damaged storage or protects a process after startup.

## Evidence

`make verify` flips each bit separately in the 542-byte test executable. Offline inspection rejected all 4,336 variants. Only selected mutations to a constant and checksum were executed. [The assembly harness](../tests/faults.s) uses the same instruction macros as generated programs. It tests all 192 single-bit changes to three replicas of one word, checks the repaired storage, and exercises the two controlled error exits. The Lean model covers arbitrary words. These results depend on the stated fault assumptions.

For the two-target [recovery tests](../tests/recovery_proofs.py), run `make kern kern-cross` and then `python3 -B tests/recovery_proofs.py`. Each target exercises 215 votes, 409 reads with an independent check and 66 Boolean inputs to the watch instructions. All 192 matching bit flips in two replicas stopped the checked read with status 67. The controls include a wrong result when the reference and the winning replicas have the same error.

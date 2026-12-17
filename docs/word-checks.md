# Bitwise proofs on the ordinary check path

[Try the masks](https://parkerrdev.github.io/metal-lang/#word-laws) or run `./metal check examples/toggle.kn`.

```metal
fn main(x,p)=bxor(x,p)
law undo(x,p)=main(main(x,p),p)==x
never fixed(x)=main(x,1)==x
```

XOR cancels when applied twice with the same mask. With mask 1 the low bit always changes. Replace 1 with 0 in the last line and the compiler reports E35 with a concrete input of 0. The original involution law still holds.

## What the compiler checks

[The driver](../src/driver.s) tries [word equations](../src/bitwise.s) on standalone pure programs that use bitwise operations. Each output bit depends on the same bit of each input. One assignment to those input bits checks all 64 positions in parallel. Eight input slots give at most 256 assignments per pass. Constants keep their original bit patterns.

A single position where equality is impossible can prove that two words must differ. Conversely, different positions may need different input assignments. Consider `bit(x,15)==5 && bit(x,240)==160`. The low byte must be 165. Metal assembles a candidate from the bits of admissible assignments, then evaluates all the original assertions again on whole signed words. A failure of a bitwise approximation alone cannot justify a counterexample. A strict challenge still requires one consistent alternative implementation.

Run `./metal check examples/distinct.kn` to check [three laws](../examples/distinct.kn) with a single inequality in the premises. In the first, a nonzero mask must change its input. Try to make the output equal the input. This forces the mask to zero at every position. There is no position left to satisfy `m!=0`. In contrast, if only the low eight bits of the output have to match, a mask of 256 works.

## Replacing a bit field

To replace the low four bits of 45 with the low four bits of 26, remove 13 and add 10. The result is 42. The same [program](../examples/replace-bits.kn) works with any signed mask, including one that selects the sign bit.

```metal
fn main(x,y,m)=x-bit(x,m)+bit(y,m)
law replace(x,y,m)=main(x,y,m)==bor(bit(x,bnot(m)),bit(y,m))
law restore(x,y,m)=main(main(x,y,m),x,m)==x
```

```sh
make -j1 cross
./metal-cross build examples/replace-bits.kn --order --no-solver -o build/replace-bits
./build/replace-bits 45 26 15
```

**Why the intermediate values fit.** Every bit subtracted from `x` is already set in `x`. No position needs a borrow. The addition can set bits only where the subtraction cleared the field. No position can carry. In both cases XOR gives the exact signed mathematical result. The [Lean proof](../proofs/WordArithmetic.lean) lifts these tests from the rows to arbitrary word inputs and proves the replacement identity. It assumes the word model and correct decoding of the operands.

The [parser](../src/order.s) keeps the sum or difference as a separate instruction when a word operation is live. Without an earlier equality, every row has to pass the arithmetic check. A signed comparison alone cannot rule out a carry. Counterexamples use the original addition and subtraction with overflow checks.

**Local checks.** The [truth tables](../tests/word_models.py) use every pair of the 16 Boolean functions of two bits at positions 0, 31 and 63. Each pair contributes one sum and one difference. The [previous build](https://github.com/ParkerrDev/metal-lang/commit/c23b8e61e05ea6500c438364c10dff62393bda9f) returned E47 for all 512 with `--order --no-solver`. On each target the new checker proved 162 without a solver. For the other 350, the substitute solver received the entire original script byte for byte. Forwarding says nothing about the final verdict.

The tests also replayed 128 counterexamples per target, one failed law and one failed impossibility claim for each of the 64 positions. The [native tests](../tests/word_proofs.py) compared 317 outputs per target with Python on Linux x86-64 and emulated AArch64. Checked mnemonics and checked instruction bytes produced identical executables to the portable source. Changing the insertion mask made the local build fail and left the previous executable intact.

The [independent certificate](word-replay.md#replacing-bits-with-arithmetic) checks the emitted module bytes against a separate XOR rule on both CPUs.

Run `make -j1 order-test raw-ports-test` to repeat the checks. The cross compiler's text grew from 344,834 to 345,050 bytes. These results are unscored. There is no timing comparison.

## Arithmetic under a guard

A function can now accept two arbitrary words and use an equality to specify which pairs are safe to add or subtract. The [guarded replacement program](../examples/guarded-fields.kn) separates the two operations.

```metal
fn join(x,y) req bit(x,y)==0 = x+y
fn remove(x,y) req bit(x,y)==y = x-y
fn main(x,y,m)=join(remove(x,bit(x,m)),bit(y,m))
```

`join` requires disjoint sets of bits. For `remove`, every set bit of `y` must already occur in `x`. The compiler checks the arithmetic in each helper and both requirements at their call sites. The example proves that the selected bits come from `y` and that restoring the original bits recovers `x`.

```sh
make -j1 cross
./metal-cross build examples/guarded-fields.kn --order --no-solver -o build/guarded-fields
./build/guarded-fields 45 26 15
```

The result is 42. To see why the guard matters, try `law low(x) req bit(x,1)==0 = bit(x,1)+1==1`. The low bit cannot carry. Moving the test to bit 1 leaves bit 0 free and sends the law to the solver.

**How it works.** Each position keeps the rows that satisfy earlier equalities on this path. In the [assembly checker](../src/bitwise.s), a possible carry is a shared 1 on one of those rows. A possible borrow is a 1 in the second operand where the first has a 0. The checker includes the sign bit. A whole input can use different rows at different positions, so dropping an entire row when just one position fails would be unsound. The [Lean theorem](../proofs/WordArithmetic.lean) `guarded_fields` proves the signed integer result for all inputs satisfying the modeled facts. It assumes correct decoding and projection of those facts.

When checking an implication, the first pass can encounter arithmetic before it applies the guard. On a possible carry or borrow it can retry the goal once with the existing path search. This charges the same work budget. For example, Metal can check the addition in `if bit(x,y)==0 { x+y } else { bor(x,y) }`. Metal can also [prove a law about the whole conditional](#arithmetic-in-one-arm). An inequality such as `bit(x,y)!=0` cannot establish disjointness. Unbounded inputs, symbolic multiplication and arithmetic on order ranks remain outside the rule.

**Local checks.** The [truth tables](../tests/word_models.py) vary the allowed input pairs independently at bit 0 and at the two positions 31 and 63 together. There are 15 nonempty subsets at each group of positions, giving 225 combinations per operation. The [preceding compiler](https://github.com/ParkerrDev/metal-lang/commit/a84b5059ca7b4325acd212a7ae024de1acbe7ad8) returned E47 on all 450 per target with `--order --no-solver`. Metal now proves 98 and forwards 352 original scripts byte for byte. Forwarding leaves the verdict open.

With only the sign bit retained, a carry or borrow is exactly a signed overflow. The test tries each nonempty subset of the four input pairs with the operation on either arm of an `if`. All 28 safe functions per target passed locally. All 32 that could overflow kept the original solver script.

Another 256 claims per target use an independent 65-bit sum or difference. The extra bit checks signed overflow before comparing masked results. Metal proved 128 and supplied 128 counterexamples per target. The [execution tests](../tests/word_proofs.py) compare 317 inputs with Python on x86-64 and emulated AArch64. Checked instructions and checked bytes produce the same executables as the portable program. Weakening either guard fails the build and preserves the previous output.

Run `make -j1 order-test raw-ports-test` to repeat the checks. The cross compiler grew from 345,050 to 345,126 bytes of text. These checks are unscored. They establish neither a timing result nor a proof of the assembly implementation.

## Arithmetic in one arm

Suppose a word records which slots are busy. A request can reserve several slots at once. If any requested slot is busy, the whole request fails and the word stays unchanged.

```metal
fn main(x,m)=if bit(x,m)==0 { x+m } else { x }
fn release(x,m)=if bit(x,m)==m { x-m } else { x }
law undo(x,m) req bit(x,m)==0 = release(main(x,m),m)==x
```

In the [full example](../examples/reserve-bits.kn), reserving mask 10 on word 5 returns 15. Requesting mask 3 on word 5 returns 5 because slot zero is already busy. The program also proves that repeating the same request has no further effect.

```sh
make -j1 cross
./metal-cross build examples/reserve-bits.kn --order --no-solver -o build/reserve
./build/reserve 5 10
./build/reserve 5 3
```

**Which operations need a proof?** Consider `if bit(x,y)==0 { x+y } else { bor(x,y) }`. The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/126a9d63fd7e58bb4a7134e6f93d7831d9c72a8f) checked the function but asked for a solver to prove its result always equals `bor(x,y)`. On the second path the operands share a set bit. The old proof search rejected a possible carry in an addition the program would skip.

The [assembly checker](../src/bitwise.s) marks the values required by comparisons, bounds checks and guards on each path. It then walks backward through the instructions. A selected integer value needs only the chosen arm. A shared sum stays marked if any other required computation uses it. Only unneeded additions and subtractions skip the carry or borrow check. The scan uses existing instruction slots and charges the shared work budget.

The [Lean theorem](../proofs/WordArithmetic.lean) `demand_sound` proves that one backward pass suffices when operands precede uses and each required operation preserves its result on equal inputs. The theorem assumes the dependency list for that path is correct. It does not certify decoding or the assembly implementation. The same file proves the signed arithmetic for reserving and releasing a free mask.

**Local results per target.** The [512 claims](../tests/word_models.py) cover sums and differences in either arm at every bit position. The previous compiler forwarded all 512 scripts unchanged. Metal now proves 256 and reports 256 counterexamples. An independent model selects the result at 65 bits before testing signed range and the chosen output bit. It agreed on every verdict and replayed every counterexample.

A separate test keeps only the sign bit and varies which of the four input pairs can reach the arithmetic. Across 60 laws on whole conditionals, all 28 safe cases passed locally. The other 32 could overflow and reached the solver with the original script intact.

The [execution tests](../tests/word_proofs.py) compared 634 reservations with Python on each of Linux x86-64 and emulated AArch64. In 45 runs per target the skipped addition would have overflowed. Checked mnemonics and checked bytes produced the same executables as portable source. Changing either guard to admit unsafe operands failed the build and left its destination intact.

Cross compiler text grew from 345,126 to 345,299 bytes. These results are unscored and include no timing claim.

Run `make -j1 order-test raw-ports-test` to repeat the checks. For the before and after counts, use the [forwarding script](#guarded-equalities) with revision `126a9d63` and substitute `selected_arithmetic` for `guarded_equalities`.

## Overflow in an unused arm

A false law can have a useful counterexample even when an expression the program skips would overflow.

```metal
law overflow(x,y) req x==-9223372036854775808 && y==x =
  (if bit(x,y)==0 { x+y } else { x })==0
```

Both inputs are the smallest signed word. They share the sign bit, so the conditional returns `x`. The result is nonzero. The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/04792c95b97767ad9f8880abe0886746fd051ca8) found those inputs but sent the script to the solver because computing the unused sum overflowed.

The [replay check](../src/order.s) evaluates the original operands on the proposed inputs. On overflow, it treats the low bits as provisional. Before accepting a witness it walks forward from the first overflow, marking every value that depends on an invalid operand. A conditional needs a valid guard and the arm chosen by that guard. A Boolean shortcut needs a valid left operand. Every assertion must be true and free of invalid dependencies. A failed check or insufficient work budget sends the original script to the solver. The extra pass uses the existing slots and costs one query scan from the shared budget.

The [Lean theorem](../proofs/WordArithmetic.lean) `audit_sound` relates the modeled result to exact arithmetic whenever the check accepts it. It assumes correct instruction decoding, overflow flags and operand links. A [direct assembly test](../tests/word_audit.s) bypasses the search to exercise candidates that would pass under unchecked wrapping. It includes invalid guards, a second use of a discarded value and a budget too small for the extra pass.

**Local results per target.** The [256 claims](../tests/word_models.py) fix operands that overflow in the unused arm, varying the operator, sign, arm and output bit. Both compilers proved 128. The previous compiler forwarded the other 128. Metal now returns 64 E34 and 64 E35 counterexamples. A separate 65-bit calculation checked every verdict and every reported input tuple on both targets.

The cross compiler gained 262 bytes of text, from 345,299 to 345,561. Data and zero-initialized storage stayed the same. Nested guards and extrema can still require operands during proof search even when replay would discard them. These checks are unscored and give no timing result.

Run `make -j1 order-test raw-ports-test`. To compare forwarding counts, use the [script below](#guarded-equalities) with revision `04792c95` and replace both occurrences of `guarded_equalities` with `skipped_overflow`.

## Two inequalities

```metal
law odd(x,y) req bit(x,1)!=0 && bit(y,1)!=0 = x!=bnot(y)
```

Can two odd numbers be bitwise complements? Both need a 1 in the low bit. To refute the law, the checker would have to make the two low bits opposite. Either condition alone would allow that, but no single assignment can satisfy both. Change the first mask to 3 and the law fails. For example, 2 and −3 are complements and meet the revised conditions.

The [assembly checker](../src/bitwise.s) first selects a row for each position, favoring rows where the first pair differs. It can then replace one position to satisfy the second inequality. If the first pair can differ at only that position, the replacement must show both differences. The [paired theorem](../proofs/WordWitness.lean) proves the condition for a solution in the word model. The second search examines at most 256 rows and uses two fixed tables totaling 4 KiB.

The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/fae513e1) needed an external solver for this law. A second regression involved `bit(x,3)!=0 && bit(bxor(x,y),5)!=5`. Reversing the premises changed whether Metal needed the solver. The checker now recognizes that the signed result of the nested XOR fits in 64 bits regardless of the first condition. It still requires bounds on both inputs.

[Lean](../proofs/WordWitness.lean) checks the feasibility and inequality rules on top of [the word model](../proofs/WordProof.lean). The argument assumes 64-bit inputs and only decomposes supported conjunctions. It does not establish correctness of the assembly verifier. Metal requires evidence that each symbolic input fits before using the word rule. Unsupported formulas and exhausted budgets keep the original solver path. More than six required differences, unsupported arithmetic or a mixed script may still require Z3. The [language reference](language.md#bitwise-laws) describes the flags.

## Guarded equalities

```metal
law pair(x,y) req bit(x,1)!=0 && bit(y,1)!=0 = bit(bxor(x,y),1)==0
```

The XOR of two odd numbers is even. To disprove this law, both low bits must be 1 and those same bits must differ. No assignment does that. Change only the first mask to 3 and the checker reports E34. For example, −2 and −1 satisfy both premises and their XOR is 1.

Refuting this equality requires three differences, one for each inequality in the premises and one for the failed equality. The [checker](../src/bitwise.s) tracks eight possible subsets of those differences. For each bit it extends only subsets reachable **before** that bit. Otherwise it could combine incompatible assignments to the same position. With only one inequality the search needs just four subsets. Every position needs at least one assignment consistent with the equalities.

When all three differences are reachable, the checker follows at most three links to reconstruct the inputs and replays the original assertions. If the full set remains unreachable after 64 positions, the equality holds. The [Lean theorem `cover`](../proofs/WordWitness.lean) proves this criterion for any permutation of the positions in the word model. It leaves the assembly, transcript parser and work accounting outside the proof.

On each target the [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/1946db9efa186609e89edb2e2a86e62c0aa11119) forwarded 256 of 512 new cases to the solver, including all 192 valid laws and 64 false ones. The [first guarded equality checker](https://github.com/ParkerrDev/metal-lang/commit/288c97454707289b386fa370388a60385d81d6c0) proved 192 and reported 320 counterexamples locally. The cross compiler grew by 344 bytes of text and 2,080 bytes of zero-initialized storage. No timing claim follows from these counts.

With two premise inequalities the search charges up to 64 × 8 × 256 units to the shared budget per equality. In the [budget test](../tests/word_models.py), 20 eight-input laws fit and 32 sent the complete script to the solver. Unsupported arithmetic and missing word bounds also retain the solver path.

<details>
<summary>Reproduce the forwarding counts on Linux</summary>

Run from the repository root. The substitute solver records a call and exits with an error (E40). E34 and E35 count local counterexamples. The separate tests below check the verdicts and models.

```sh
make -j1 cross
mkdir -p build/word-before
git archive 1946db9efa186609e89edb2e2a86e62c0aa11119 | tar -x -C build/word-before
make -C build/word-before -j1 cross
PYTHONPATH=tests python3 -B - build/word-before/metal-cross ./metal-cross <<'PY'
from collections import Counter
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
from word_models import PORTS, guarded_equalities
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    solver = root / ".venv/bin/z3"
    solver.parent.mkdir(parents=True)
    solver.write_text("#!/bin/sh\ncat > forwarded\nexit 1\n")
    solver.chmod(0o755)
    for binary in sys.argv[1:]:
        tool = shutil.copy2(binary, root / "checker")
        for cpu in PORTS:
            counts = Counter()
            for source, _, _ in guarded_equalities():
                (root / "pair.kn").write_text(source)
                cmd = [tool, "--json", "check", "pair.kn", "--target", cpu]
                result = subprocess.run(cmd, cwd=root, capture_output=True, timeout=5)
                event = json.loads(result.stderr)
                code = "proof" if event.get("success") else event["code"]
                assert (root / "forwarded").exists() == (code == "E40")
                (root / "forwarded").unlink(missing_ok=True)
                counts[code] += 1
            print(binary, cpu, counts)
PY
```

</details>

## Three faulty copies

A majority vote can recover a word even when all three copies are wrong.
Suppose the original value is 42. Flipping masks 1, 2 and 4 produces 43,
40 and 46. No bit changed twice, so the majority at each position still
gives 42. The [three fault laws](../examples/vote-faults.laws.kn) require
each mask to be nonzero. The first also requires disjoint masks.

```metal
law repair(x,p,q,r) req p!=0 && q!=0 && r!=0 && bit(p,q)==0 && bit(p,r)==0 && bit(q,r)==0 =
    main(bxor(x,p),bxor(x,q),bxor(x,r))==x
```

The other laws check that an overlap between `q` and `r` prevents recovery
and that the remaining error mask is exactly the majority of the three
masks. Run the [portable vote](../examples/vote-bits.kn) on x86-64 Linux.

```sh
make -j1 cross
./metal-cross build examples/vote-bits.kn --laws examples/vote-faults.laws.kn --strict --order --no-solver -o build/vote
build/vote 43 40 46
sed 's/ && bit(q,r)==0//' examples/vote-faults.laws.kn > build/weak.kn
./metal-cross --json check examples/vote-bits.kn --laws build/weak.kn
```

Dropping just the last condition produced E34 with `x=3`, `p=1` and
`q=r=-2`. The three copies are 2, −3 and −3. The vote returns −3.
The [test](../tests/word_models.py) runs the reported counterexample
through the actual binaries on x86-64 and under AArch64 emulation.
Within each target the portable and [checked](../examples/ports/vote-bits-aarch64.kn)
sources produced identical binaries.

### How the search works

A single 64-bit word tracks every subset of up to six differences.
With five inequalities and a failed equality, bit 63 represents all six
differences together. Each position reads a snapshot of the preceding
sets. An eligible assignment can add several differences at once.
The checker records a link only when a set first appears and follows
at most six links to reconstruct a witness. It replays the full query
before accepting a requirement or reporting a counterexample.

The [Lean theorem `bitmap_cover`](../proofs/WordWitness.lean) connects
the final bit to existence of whole words satisfying the required
differences and equalities. It assumes a permutation of the 64 positions
and tests availability of a row at each one. The proof covers the
mathematical bitmap update. The parser, assembly, witness links and
budget accounting remain outside the proof.

For `k` differences and `n` inputs, a bitmap search charges
`64 × 2^k × 2^n` units before starting. The largest charge is 1,048,576
units against a shared budget of 4,000,000. Other checking also consumes
that budget. The [boundary tests](../tests/word_models.py) exercise six
separate positions, all eight inputs, a seventh difference, an exhausted
budget and inconsistent premises. An impossible requirement still goes
to the solver.

The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/8b3839fb2f3b72c23afcdf29d69564f18f962d69)
forwarded all 896 new claims per CPU target. The new checker proved 448
and reported 224 E34 and 224 E35 failures locally per target. To reproduce
these counts, use the forwarding script above with revision `8b3839fb`
and replace both occurrences of `guarded_equalities` with `many_guards`.
GNU `size` showed 76 more bytes of text and 6,480 more bytes of
zero-initialized storage in the cross compiler. These are local,
unscored results. No timing comparison was run.

## Signed comparisons

Clearing a bit can make a signed number larger. For example, clearing the sign bit of −1 gives 9223372036854775807. For a nonnegative input, clearing bits can only decrease the value or leave it unchanged. Run `./metal check examples/word-order.kn` for [three examples](../examples/word-order.kn).

```metal
law mask(x,y) req x>=0 && y>=0 = bit(x,y)<=x
law reverse(x,y) req x<y = bnot(x)>bnot(y)
never tied(x,y) req bit(x,y)>x = bit(x,y)==x
```

The [assembly checker](../src/bitwise.s) searches for inputs satisfying the premises and the negated claim. It checks the sign bit first, where 0 beats 1. At every lower position 1 beats 0. A comparison stays tied until the first difference. After that, no lower bit can change the result. Equality filters the available input rows at each position. A required difference can succeed in either direction.

Each state records which comparisons have already won. A row that loses a still tied comparison is discarded. For every reachable state at the next position the checker saves one predecessor and its input row. After 64 positions, only weak comparisons may still be tied. Tracing the saved rows back gives a candidate, which must pass every original assertion on whole signed words. The checker also requires a concrete witness for each premise consistency query. It sends impossible requirements to the solver.

[Lean](../proofs/WordWitness.lean) checks that toggling the sign bit gives the same order on unsigned values and that the state recurrence accepts exactly when a sequence of allowed rows satisfies every comparison. The proof assumes the supplied rows and win and loss masks. Translation from source, assembly and reconstruction of witnesses remain outside it.

Signed comparisons use bounded inputs and bitwise expressions. The checker tests one conjunction of comparisons at a time. At most six signed comparisons and required differences can be active together, counting the negated claim. With `n` inputs and `k` such relations, the search charges `64 × 2^n × (2^k + k)` units against the same 4,000,000 unit budget. The checker reserves 22,528 stack bytes for masks and predecessors. GNU `size` reports 1,246 additional text bytes and 128 additional zero-initialized bytes in the cross compiler. Unbounded inputs, unsupported expressions and exhausted searches can still require the solver.

On [the preceding revision](https://github.com/ParkerrDev/metal-lang/commit/be09be336d55b7a8ef7a5701095a5a75331eaa00), all 1,920 signed cases per target reached the substitute solver. The new compiler proved 757 locally and returned 476 E34 and 687 E35 counterexamples per target. To reproduce, use the forwarding script above with revision `be09be33`. Import `chain` from `itertools` and replace `guarded_equalities` in the import with `signed_positions, signed_chains, signed_mixed`. Iterate over `chain(signed_positions(), signed_chains(), signed_mixed())`.

## Checking both bounds of a function result

Run `./metal check examples/word-contract.kn` to check [this function and its law](../examples/word-contract.kn).

```metal
fn meet(x,y) req x>=0 && y>=0 = bit(x,y)
law mask(x,y) req x>=0 && y>=0 = meet(x,y)<=x && meet(x,y)<=y
```

The inputs must be nonnegative before either call. The first call checks that condition before the compiler sees a bitwise operation in the query. The second call only runs if the first bound holds. The [checker](../src/bitwise.s) keeps that guard. It then checks both ways the law could fail. A counterexample must satisfy the premises and violate at least one bound when the original assertions run again on whole words.

For a negated conjunction the checker takes one child per branch. It reads choices from the high end of a 64-bit number. After a branch that used three choices, the remaining 61 bits cannot affect that branch. Adding `2^61` skips all its repetitions. Carry marks the end of the search. [Lean](../proofs/WordWitness.lean) checks how the Boolean formula splits, that a completed scan rules out every branch, and when the increment wraps. The model assumes the atomic predicates and the answers for individual branches. It does not verify the parser or assembly.

A precondition alone cannot certify a word script. A failed call without a word operation still goes to the solver. The four million units of work are shared by every query and branch. [Tests](../tests/word_models.py) check a 59-part conjunction, inject a false comparison at four positions and verify unchanged fallback at 60 parts for that expression. In an eight-input example, two branches fit the budget and three exceed it. The exact cutoff depends on the expression.

The tests also build the same AND function from portable source, a checked mnemonic and checked machine bytes. The executables match within each target. Substituting OR breaks the specification with E34. Keeping only the two bounds permits multiple answers and produces E69.

The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/90bd834e0818c985ce89d53737bfa5d0ca7451fd) forwarded all 512 generated call cases per target. This version proved 128 and returned 384 E34 counterexamples locally on each target. To reproduce, use the forwarding script above with revision `90bd834e` and replace both occurrences of `guarded_equalities` with `signed_calls`. The cross compiler gained 167 text bytes and 16 bytes of zero-initialized storage. No timing claim follows from these local checks.

## Signed minimum and maximum

The two bounds above can also be written as `meet(x,y)<=min(x,y)`.
A minimum chooses a whole word. For example, the minimum of 5 and 6 is
5, while AND gives 4. Selecting each bit independently would let a proof
use a value neither operand supplied.

The [checker](../src/bitwise.s) considers two cases for `min(a,b)`.
When `b>=a`, every bit comes from `a`. When `a>b`, every bit comes from
`b`. For `max` it reverses the comparisons. Ties belong to the first
case. Each choice adds one signed comparison to the limit of six.
Nesting and reusing expressions can exhaust the work budget sooner.
For example, [the eight-input test](../tests/word_models.py) checks three
nested minima locally and forwards the full script at four.

For `clamp`, Metal checks that the lower bound does not exceed the upper
bound before using the nested minimum and maximum. This still applies
when the interval check comes before the first bitwise operation.
Both bounds are inclusive.

```metal
fn clip(x,lo,hi) req lo<=hi = clamp(bit(x,255),lo,hi)
law safe(x,lo,hi) req lo<=hi = clip(x,lo,hi)>=lo && clip(x,lo,hi)<=hi
```

Making either inequality strict produces a counterexample. Reversing two
strictly ordered byte bounds fails the interval check with E32.

Try the [peak-byte program](../examples/peak-byte.kn) with its
[specification](../examples/specs/peak-byte.kn). The result must be at
least as large as both low bytes and must equal one of them. The low
bytes of −2 and 513 are 254 and 1.

```sh
make -j1 metal
./metal build examples/peak-byte.kn --spec examples/specs/peak-byte.kn \
  --order --no-solver -o build/peak
./build/peak -2 513
```

The executable returned the expected answer on 144 input pairs on each
of native x86-64 and emulated AArch64. Changing `max` to `min` or
shortening the first mask to 127 produced an E34 counterexample on
each target. Both failed builds preserved the previous executable.
[Lean](../proofs/WordWitness.lean) checks the split, its use in an
exhausted search and the unique result of the peak-byte specification.
[A second proof](../proofs/PeakByte.lean) reconstructs the two complete
function bodies from their mask operands and signed comparison. It
compares the bytes with the compiled ELF files and checks the same
specification for the model. Both source changes also failed the byte
comparison on each target. The proof assumes the instruction semantics,
calling convention and loader. The search proof assumes correct branch
answers. Neither proof covers the compiler as a whole.

[The previous compiler](https://github.com/ParkerrDev/metal-lang/commit/3bef807068c00958904f9d5468306c7b4039879d)
forwarded all 1,024 new cases per target. The new compiler proved 512
and returned 384 E34 and 128 E35 counterexamples locally on each target.
To reproduce the counts, use the forwarding script above with revision
`3bef8070` and replace both occurrences of `guarded_equalities` with
`signed_extrema`. GNU `size` reported 120 more text bytes in the cross
compiler, with no change to data or zero-initialized storage. These local
checks are unscored. They establish no timing advantage.

## Integer conditionals

Suppose bit 7 tells a reader to ignore a byte and return a fallback value.
The [program](../examples/flagged-byte.kn) uses the low seven bits only
when the flag is clear.

```metal
fn main(x,y) = if bit(x,128)==0 { bit(x,127) } else { y }
```

The separate [specification](../examples/specs/flagged-byte.kn) rules
out both mistakes. A clear flag forbids any answer different from the
payload. A set flag forbids any answer different from the fallback.
Metal checks both that the implementation meets these conditions and
that they determine a unique answer.

```sh
make -j1 metal cross build/kernfmt
./metal build examples/flagged-byte.kn --spec examples/specs/flagged-byte.kn \
  --order --no-solver -o build/flagged
./build/flagged 42 87
./build/flagged 170 87
```

The first run prints 42. Setting bit 7 changes 42 to 170, so the second
run prints 87 even though the seven payload bits stayed the same.

The [checker](../src/bitwise.s) takes the entire first arm under the
condition and the entire second arm under its negation. If the condition
is a conjunction, either failed part can lead to the second arm. A choice
of arm applies to all 64 bits together. Each [instruction](../src/order.s)
now keeps the temporary bitwise evaluator separate from its third operand.
That lets Metal evaluate the original conditional again on a proposed
counterexample. The checker tracks conditionals in the current query,
including when the specification occurs before the implementation in a
proof obligation.

[Lean](../proofs/WordWitness.lean) checks this split assuming correct
results from the remaining search. [A second proof](../proofs/FlaggedByte.lean)
derives the two branch distances from the instructions they skip,
reconstructs the function bytes on both targets and relates the modeled
result to the specification. Moving the second arm's entry by one byte
on x86-64 or one instruction on AArch64 failed the byte comparison. The
proof assumes the instruction semantics, calling convention and loader.
It does not verify the entire compiler.

The [tests](../tests/word_models.py) ran all 256 byte values and 35
additional signed input pairs on each of native x86-64 and emulated
AArch64. Changing the flag mask to 64 or the payload mask to 63
produced a counterexample and preserved the previous executable.
The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/71b81862944fc4ed0258e81a3e5d27bf917884f0)
sent all 1,408 generated conditional cases per target to the solver.
The new checker proved 704 and returned 512 E34 and 192 E35 errors
locally on each target. To reproduce the counts, use the forwarding
script above with revision `71b81862` and replace both occurrences of
`guarded_equalities` with `signed_conditionals`.

A separate truth table checks conditionals in requirements. Masks use
positions 0, 31 and 63. For all 512 triples of masks, the test enumerates
the eight possible masked inputs and checks the original condition and
its inverse with the arms exchanged. Each spelling on each target gave
115 proofs, 362 verified counterexamples and 35 inconsistent requirements.
The last group reached the solver with the original script intact.

GNU `size` reported 148 more text bytes and 16,392 more
zero-initialized bytes for the cross compiler. The existing search budget
and six-relation limit still apply. In the nested test, five choices fit
and six required the solver. Unbounded inputs and
unsupported arithmetic can also require fallback. These local checks are
unscored and make no timing claim.

## Exactly one flag

The low two bits of 5 are 01. Those of 6 are 10. Each has exactly one
of the two flags set. The low bits of 4 and 7 are 00 and 11, so neither
qualifies. The [function](../examples/exclusive.kn) compares the two
individual tests. Its [specification](../examples/specs/exclusive.kn)
recognizes the two allowed patterns.

```metal
fn main(x) = if (bit(x,1)!=0)!=(bit(x,2)!=0) { 1 } else { 0 }
```

```metal
spec(x) = if bit(x,3)==1 || bit(x,3)==2 { out==1 } else { out==0 }
```

```sh
make -j1 metal
./metal build examples/exclusive.kn --spec examples/specs/exclusive.kn --order --no-solver -o build/exclusive
./build/exclusive 5
./build/exclusive 7
```

The two runs print 1 and 0. The [checker](../src/bitwise.s) needs a
single input satisfying both failed tests to refute an OR. For a true
OR it can search either side. Consider `bxor(x,0)==0 || x==-1`.
Every bit of 2 matches the corresponding bit of either 0 or −1, but
the whole number equals neither. The checker reports a counterexample.

The [Lean proof](../proofs/Exclusive.lean) covers every 64-bit input by
reducing the two tests to the four possible low-bit patterns. It also
checks the encoding of that same expression against both emitted bodies
(141 bytes on x86-64 and 192 on AArch64 including 8 bytes of metadata).
The [tests](../tests/word_proofs.py) flip the final comparison and move
a branch separately on each target. Lean must reject each altered image.
This assumes the loader, calling convention and instruction semantics.

For a Boolean `if`, each path must satisfy the guard or its negation
and the selected arm at the requested truth value. Boolean equality
asks for the right side when the left is true and its negation otherwise.
Inequality reverses that choice. The original [typed instructions](../src/order.s)
remain available to replay every proposed counterexample. Short-circuit
calls keep their input obligations. For example, this call requires
a positive argument.

```metal
fn payload(x) req x>0 = bit(x,255)
law safe(x) = bit(x,1)==0 || x<0 || payload(x)>=0
```

Only odd nonnegative values reach the call. Change `x<0` to `x>0`
and a negative odd input violates the contract with E32.

[Lean](../proofs/WordWitness.lean) checks that lowering OR and Boolean
conditionals preserves satisfiability with the same assignment in the
remaining assertions. It also checks the equivalence used for Boolean
equality. The proof assumes the atomic predicates and the branch search
are represented correctly. It leaves parsing and machine execution trusted.

The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/01bd4902ff8982d2f8c758c2f9fffe61312505b6)
sent all 768 new cases per target to the substitute solver. The new
build proved 192 and returned 576 counterexamples per target locally.
Use the forwarding script above with revision `01bd4902` and replace
both occurrences of `guarded_equalities` with `boolean_cases`.

[Tests](../tests/word_models.py) ran the two-flag function on every byte
and seven additional signed inputs on native x86-64 and emulated AArch64.
Replacing Boolean inequality with equality, OR or AND produced a
counterexample on both targets and left the executable unchanged.

A separate enumeration used all masks over positions 0, 31 and 63. For each of 512 mask triples, the test checked both an OR premise
and an equivalent conditional. Each spelling gave 117 proofs, 387
counterexamples and eight impossible requirements per target. The
impossible requirements retained the original solver script. A balanced
test found a witness on its first path with 64 choices and forwarded the
unchanged script at 65. The shared work budget can stop a search sooner.

The disjunction change added 146 bytes of text to the cross compiler.

## Repeated differences

If the low bit of a number is set, must bit 31 also be set? Try 1.

```metal
law pair_flags(x) req bit(x,1)!=0 = bit(x,1)!=0 && bit(x,2147483648)!=0
```

The [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/4153c6d3040e27f02ca11a9c68c41c205a953a21)
sent this law to the external solver. Its proposed input failed replay.
The [checker](../src/bitwise.s) now searches for a failure of either
part under the same required differences. Metal reports E34 locally.
The input in the diagnostic must have bit 0 set and bit 31 clear.

A second problem was charging for the same difference several times.
An assertion on a search path can now reuse a difference with the same
right operand and the same left operand, or a second AND of the same
two operand slots in the same order. The search still has six slots.
Changing the mask, input, operation or right operand can require another
slot. Signed comparisons keep their own slots. Each integer selection
still pays for its guard. The [tests](../tests/word_models.py) check
six different masks followed by a repeat of each in turn. They also
check that a seventh distinct test retains the original solver script.

[Lean](../proofs/WordWitness.lean) proves that removing a repeated
constraint preserves feasibility when both have the same initial and
final requirements and agree at every position along every admissible
path. This assumes that the assembly code identifies such pairs correctly.

The [nested test](../tests/word_models.py) generates 1,800 formulas with
a fixed seed. It evaluates each formula on all eight assignments to
bits 0, 31 and 63. Results were the same on native x86-64 and the
AArch64 target. Each count below is per target.

| Outcome | [4153c6d3](https://github.com/ParkerrDev/metal-lang/commit/4153c6d3040e27f02ca11a9c68c41c205a953a21) | With both changes |
| --- | ---: | ---: |
| Proofs | 222 | 243 |
| Failed laws (E34) | 644 | 735 |
| Failed impossibility claims (E35) | 677 | 763 |
| Sent to solver with satisfiable premises | 198 | 0 |
| Sent to solver with impossible premises | 59 | 59 |

Each counterexample selected a failing row. Every previously local
verdict stayed the same. All 59 impossible requirements still reached
the solver byte for byte.

The first test uses seed 1337418. The cross compiler gained another
149 bytes of text in [this revision](https://github.com/ParkerrDev/metal-lang/commit/dfe9682fac6d2092221678ef28db7eddd7ab16f2).

## Ruling out a difference

If two numbers have the same low byte, they agree at each of its eight
bit positions. Nothing forces them to agree at bit 8. For example, 5
and 261 both end in 00000101.

The [assembly checker](../src/bitwise.s) tries to refute each claimed
equality by finding a bit position where the two sides differ. As it
evaluates the input rows it records which differences occur at a
position allowed by the equality premises. If a required difference
never occurs, this path cannot yield a counterexample. Metal skips the
search over 64 positions on that path. Finding each difference separately
is insufficient. For example, the low bit can differ from 0 or from 1,
but it cannot differ from both. Candidate inputs still undergo replay.

The [Lean proof](../proofs/WordWitness.lean) of `missing_difference`
shows that no sequence of admissible moves can satisfy a required
difference if no move can establish it. This assumes correct construction
of the rows and masks. Signed comparisons still use the ordered search.

The [tests](../tests/word_models.py) rotate the byte through all 64
positions, including the sign bit. Four signed comparisons on six
additional inputs keep the eight-input search large. Each false variant
tests a bit outside the byte in place of one inside. The test checks the
entire reported input, including those comparisons.

| Outcome per target, 128 claims | [dfe9682f](https://github.com/ParkerrDev/metal-lang/commit/dfe9682fac6d2092221678ef28db7eddd7ab16f2) | With the early check |
| --- | ---: | ---: |
| Local proofs | 0 | 64 |
| Replayed counterexamples | 40 | 64 |
| Valid claims sent to solver | 64 | 0 |
| False claims sent to solver | 24 | 0 |

A second sample of 1,800 nested formulas uses seed 8635514. The previous
compiler ran out of work on case 1,773, a valid law. Metal now proves
it on both targets. Per target the sample produced 243 proofs, 726 E34
and 784 E35 counterexamples. All 47 impossible cases reached the solver
with their original scripts. Both nested samples are separate from the
bit-vector comparison below.

The [shared budget](../src/order.s) remains 4,000,000 work units.
Even rejected paths pay for evaluating the rows and forming the masks.
Extending the eight-bit conclusion with another 50 equalities still
exhausts the budget and forwards the original script unchanged.

```sh
make -j1 metal cross build/kernfmt
python3 -B tests/word_models.py WordModels.test_nested_formulas WordModels.test_nested_work_limit WordModels.test_repeated_differences WordModels.test_possible_differences
python3 -B tests/word_proofs.py
```

The early check added 54 bytes of cross compiler text. These results
are local and unscored. Independent evaluation and timing remain open.

## Independent checks

The [differential test](../tests/word_models.py) generates 8,896 claims and a separate quantifier-free bit-vector formulation for each. It uses native bit-vector terms in Z3, avoiding the integer conversions in Metal's SMT output. Metal agreed on both CPU targets.

| Claims | Valid | False | Counterexamples replayed across both targets |
| --- | ---: | ---: | ---: |
| Generated expressions with equality premises | 86 | 106 | 212 |
| One possible differing bit, preserved or discarded | 64 | 64 | 128 |
| Two inequalities with shared or separate positions | 64 | 192 | 384 |
| Nested XOR in both premise orders | 128 | 128 | 256 |
| Equalities with one or two inequalities in the premises | 192 | 320 | 640 |
| Three to six inequalities with fixed or movable witnesses | 448 | 448 | 896 |
| Signed order at every possible first difference | 256 | 256 | 512 |
| Strict and weak comparison chains | 416 | 608 | 1,216 |
| Mixed signed comparisons and bitwise expressions | 85 | 299 | 598 |
| Calls in left- and right-grouped signed comparisons | 128 | 384 | 768 |
| Signed minimum and maximum, including nested selections | 512 | 512 | 1,024 |
| Integer conditionals, including nested and signed guards | 704 | 704 | 1,408 |
| Disjunctions, Boolean comparisons and conditional predicates | 192 | 576 | 1,152 |
| Guarded sums and differences checked at 65 bits | 128 | 128 | 256 |
| Sums and differences in either conditional arm | 256 | 256 | 512 |
| Overflow in the unused arm | 128 | 128 | 256 |

The second group covers every bit including the sign bit. Each pair forces two words to differ at exactly one position. A mask that keeps that position preserves the difference after XOR. A mask that drops it produces equal results. Groups three through six rotate the masks through all 64 positions, including the sign bit. The test fixed the inputs of the independent queries to all 10,218 reported counterexamples across x86-64 and AArch64. Every bound query remained satisfiable. The test also checks the signed endpoints, an incorrect output specification, an unconstraining law, unchanged output after failure and byte-for-byte fallback scripts. These are local, unscored development checks. Run `make -j1 metal cross build/kernfmt`, then `python3 -B tests/word_models.py` and `python3 -B tests/word_proofs.py`. No new timing comparison was run.

A separate truth table uses positions 0, 31 and 63. It enumerates all eight projected values of `x` for each of 343 nonempty mask triples in `bit(x,a)!=0 && bit(x,b)!=b` implying `bit(x,c)==0`. On each target the checker proved 24, returned 298 inputs that refuted the conclusion and forwarded 21 inconsistent cases byte for byte. This oracle uses neither SMT nor the compiler to determine the answers.

A second truth table excludes every subset of three to six of those eight projected values and requires the sign bit to be zero. Across 392 cases per target it found 112 valid claims, 264 counterexamples and 16 empty sets of inputs. The checker agreed and forwarded the 16 inconsistent scripts unchanged.

A third truth table compares two signed inputs restricted to the same three positions. It checks 64 pairs for each of 216 combinations of comparison operators. On each target it confirmed 20 proofs and 190 returned counterexamples. The six remaining combinations had inconsistent premises and reached the solver byte for byte.

A fourth truth table combines two negated conjunctions in the premises and checks both halves of a signed claim. It exhausts 64 input pairs for each of 512 cases. Per target it found 12 proofs, 476 counterexamples and 24 impossible sets of premises. All 24 scripts reached the solver unchanged.

The same test separates the laws in `distinct.kn` from the function. Portable XOR, a checked mnemonic and checked instruction bytes produced identical executables within each target. Applying the sign-bit mask to 42 returned −9223372036854775766 on native x86-64 and emulated AArch64. Substituting the allowed OR instruction violated the first law on both targets. The test rechecked that each reported mask was nonzero and left the input unchanged under OR.

## Timing and outcomes

These measurements cover the [initial automatic checker](https://github.com/ParkerrDev/metal-lang/commit/158983c68b09ebb5b44e411554a9594c5939b104). They predate the extension for a single inequality in the premises.

The [baseline](https://github.com/ParkerrDev/metal-lang/commit/b9d703c8137767f57f607119a39fa44b8f2cffe1) and the compiler with automatic word checks used the same inputs and Z3 5.5.0. Each cell gives the verdict and median elapsed milliseconds, with the minimum and maximum in parentheses. Five pairs ran per row with alternating order. Each sample starts a fresh compiler process and checks a file. It includes startup, any solver processes and diagnostics. The default mode passes no proof flags beyond the law or specification. Local mode adds `--order --no-solver`.

| Check | Mode | Before, ms | After, ms |
| --- | --- | ---: | ---: |
| toggle | default | E38 6,103.671 (6,094.196 to 6,105.082) | verified 1.275 (1.234 to 1.388) |
| toggle | local | E47 1.263 (1.222 to 1.302) | verified 1.268 (1.211 to 1.282) |
| faults | default | E38 15,699.572 (15,553.792 to 16,084.674) | verified 1.305 (1.237 to 1.333) |
| faults | local | verified 1.272 (1.262 to 1.322) | verified 1.313 (1.239 to 1.355) |
| majority | default | E38 9,048.302 (8,730.058 to 9,837.084) | verified 1.282 (1.227 to 1.333) |
| majority | local | verified 1.257 (1.230 to 1.335) | verified 1.281 (1.210 to 1.316) |
| selector | default | E38 6,377.302 (6,353.869 to 6,392.992) | verified 1.290 (1.189 to 1.332) |
| selector | local | verified 1.268 (1.222 to 1.559) | verified 1.341 (1.204 to 1.728) |
| control | default | verified 8.590 (7.587 to 10.002) | verified 9.172 (7.535 to 10.980) |
| control | local | verified 1.301 (1.242 to 1.356) | verified 1.295 (1.260 to 2.653) |

Toggle tests cancellation and a one-bit change. Faults checks the [strict recovery laws](../examples/vote-bits.laws.kn). Majority and selector use [exact](../examples/specs/vote-bits.kn) [specifications](../examples/specs/mask.kn). The [clamp control](../bench/clamp.kn) has no bitwise operations. E38 means the solver did not supply a usable verdict. E47 means local checking left an outstanding obligation. Neither counts as verification, so no speedup ratio is assigned to those pairs.

The [100 raw observations](../bench/word-checks.json) retain elapsed nanoseconds, outcomes, CPU affinity and input digests. The host was a shared Intel Core i9-14900HX running x86-64 Linux. The observer sampled 190 times and flagged CPU and I/O pressure, a rising CPU throttle counter and GPU throttling. Five samples per cell give little information about tails. The clamp intervals overlap. This run cannot establish a general performance advantage, a latency guarantee, agent productivity or an acceptance score.

## Reproduce

On x86-64 Linux with the [build dependencies](../README.md), prepare a separate checkout of the baseline. Run the driver from the new checkout so both compilers see the same files. Pick an available CPU if 10 is unavailable.

```sh
make metal cross solver
make raw-ports-test
git clone https://github.com/ParkerrDev/metal-lang.git build/baseline
git -C build/baseline checkout --detach b9d703c8137767f57f607119a39fa44b8f2cffe1
make -C build/baseline slop solver
python3 -B -m evaluation.observe run --cpu 10 -o build/words.host.json -- \
  python3 -B -m bench.word_checks build/baseline/kern ./metal build/words.json
python3 -B -m evaluation.observe report build/words.host.json
```

The [driver](../bench/word_checks.py) refuses identical compiler images or different solver images. It retains failed checks. The [observer](../evaluation/observe) records local host conditions separately. Keep process traces private.

# Verification scope

## What happens on a build

The compiler starts at [driver.s](../src/driver.s). [lex.s](../src/lex.s) scans one token ahead. The precedence parser in [expr.s](../src/expr.s) produces typed symbolic terms and writes code bytes in the same traversal. [bindings.s](../src/bindings.s) owns frame slots, names and moves. [function.s](../src/function.s) constructs contracts, call sites and scoped function summaries. [fold.s](../src/fold.s) generates induction obligations. [native.s](../src/native.s) writes the standalone ELF and supplies its decimal entry and exit routines.

1. The compiler can certify addition, subtraction and multiplication from operand ranges. For example, `fn product(x:i32,y:i32) = x*y` passes `check` with `--no-solver`. For two signed ranges the compiler checks all four endpoint products for i64 overflow and carries their minimum and maximum into the next operation. Nonnegative ranges need only two products. A square of the same value uses zero as a safe lower bound. If an endpoint overflows, the compiler asks for a proof under the current path conditions. The [signed product theorem](../proofs/Kern.lean) covers the interval rule. The [compiler tests](../tests/compiler.py) exercise overflow at each corner and both limits of the next operation. Simple ordering claims can be discharged from disjoint ranges.

   Metal can also check division and remainder when the divisor stays on one side of zero. For example, `fn f(x,y:u8) = x/(y+2)+1` has a signed i64 dividend and a divisor from 2 through 257. The quotient stays between `-2^62` and `2^62 - 1`, so the addition passes without a solver. For `x/(y-256)`, the divisor can reach -1. If `x` can also equal the minimum i64, the compiler asks for a proof that the pair cannot occur. This check applies to remainder too.

   The [compiler](../src/expr.s) selects two corners of the input ranges, divides toward zero and reverses the quotient bounds for negative divisors. If both quotients agree, the two remainders bound every possible result because `x - d*q` is linear for that fixed quotient. Otherwise the remainder lies between zero and the dividend, with magnitude below the largest divisor magnitude. For dividend ranges on one side of zero, the compiler groups divisor magnitudes that give the same quotient at the largest dividend magnitude. It can check an entire group at once. For example, the largest remainder of 51,684 divided by any integer from 16,972 through 17,484 is 17,226, reached at 17,229.

   The scan spends at most 256 unsigned divisions, counting the extra division used to find a group boundary. If the budget runs out, the compiler keeps an upper bound for all unvisited divisors. This can still require a solver proof. When a function returns the remainder directly, the compiler can skip the scan after ruling out division by zero and signed overflow.

   For an expression such as `fn main(d)=1000000000000%clamp(d,1,1000000)+1`, the remainder is already between 0 and 999,999. Adding one fits in i64, so the compiler skips the scan. It can carry this check through additions and subtractions in the outer expression. If an endpoint would overflow, the compiler tightens the original remainder range and retries that operation once. Each intermediate result must fit, even if a later subtraction would cancel an overflow. An operand with no known range still requires a proof.

   For a product such as `51684%clamp(d,16972,17484)*clamp(x,-4,3)+1`, the compiler can also postpone the scan. The coarse remainder magnitude is 17,483. The coefficients -4 and 3 bound the product in multiples of that magnitude. If a later operation needs a tighter limit, the scan reduces the magnitude to 17,226. This raises the lower endpoint by 1,028 and lowers the upper endpoint by 771. A later addition or subtraction preserves both corrections. A multiplication that might overflow still needs checking before the next operation, even if that operation multiplies by zero.

   The [Lean proofs](../proofs/Kern.lean) cover the four endpoint products, scaling by a nonnegative bound and the signed corrections through later offsets. [Compiler tests](../tests/compiler.py) check scan entry, both signs, zero, extreme divisors and offsets that overflow by one. [Session tests](../tests/session.py) widen a multiplier range, introduce division traps and check that a rejected edit leaves the last executable intact on x86-64, AArch64 and Wasm. Nested remainders can still incur a full scan. The [paired build study](../evaluation/micro/range_products.md) covers warm source files and includes the cases with no clear speedup.

2. Other obligations become SMT-LIB formulas over integers, Booleans and fixed-array contents. Within a path, the checker asks whether the assumptions, path condition and negation of the property can all hold. A satisfiable refutation blocks the build. A separate satisfiability check rejects inconsistent input requirements in the model.
3. For a standalone pure program with word operations the compiler first tries [finite bitwise checking](#bitwise-instructions). Integer rank search requires `--order`. Either every query must pass or a concrete failure must be established. Inconclusive attempts leave the complete script for fallback.
4. [verify.s](../src/verify.s) submits all outstanding queries to one solver process through anonymous memory files. It reads to EOF, rejects embedded NUL bytes and responses of 1 MiB or more, checks complete verdicts and requires exact exhaustion. A counterexample triggers a replay to print a model. Unknown answers, timeouts, malformed responses and solver failure block publication. The three-second solver timeout applies per query.
5. Successful builds publish through a temporary file. The unverified `smt` inspection command cannot publish an executable.

The symbolic model uses unbounded integers and explicit range obligations before each machine operation that might overflow. It models truncating signed division, including the unrepresentable quotient case for remainder. A mathematical `def` and a straight-line function expand to logical definitions. A fold uses an abstract function constrained at each direct call by its proven postcondition. Wrappers retain these facts under the original branch guards. An incomplete summary can leave a true downstream property unprovable. Solver output is trusted, with no proof-certificate checker in Metal.

[Pattern matching](../src/match.s) tracks each enum by declaration identity. The solver sees an integer constrained to the declared range for each enum parameter. A match adds the selected tag equality to the enclosing path while checking an arm. The symbolic result uses a chain of conditional expressions. Native code compares the result register without re-evaluating the subject. Both paths omit the last comparison after the compiler has checked coverage and uniqueness. A task uses the same coverage check and native dispatch, with no logical model for its effects.

## Integer bounds inside branches

In [array.kn](../examples/array.kn), the check `x >= 0 && x < 4` proves
that `b[x]` reads one of four elements. Both comparisons hold on the
true branch. Neither is guaranteed on the false branch. Conversely,
`if x < 0 || x >= 4` establishes the same bounds in the **else** branch.
The generated code still checks the index before loading the array.

The [expression checker](../src/expr.s) tracks the Boolean result of
each comparison while parsing a condition. It follows only operands
implied by the result of the entire condition. Ordered comparisons
can narrow both inputs. Equality intersects the ranges. Inequality
can exclude an endpoint, zero or minus one. For instance,
`if x == -9223372036854775808 {0} else {-x}` rules out the one
unrepresentable negation before reversing the bounds.

A binding and its aliases share a range. Each branch saves the old
endpoints and restores them in reverse order. If the branch returns a
binding, it keeps a separate copy of the local bounds. A subsequent
operation must accommodate the results of **both** arms. A condition
can record 32 comparisons and connectives. If the root is missing,
the checker skips refinement. Unknown bounds, other interior holes and
unresolved arithmetic can still require the solver.

### Replaying the checks

Run `make -j1 kern` and `python3 tests/branch_ranges.py`. The
[enumeration](../tests/branch_ranges.py) checks both operands on both
branches of six comparisons across seven input ranges per operand.
It certified 1,784 exact endpoints and required a proof for 1,784
one-unit overflows. The [compiler tests](../tests/compiler.py) also
exercise actual solver rejection, alias restoration and nested guards.
[Session edits](../tests/session.py) switch the array bound from
`i < 3` to `i <= 3` and check that a rejected build preserves the
previous executable. The [Lean model](../proofs/Kern.lean) covers
the interval rules and the intermediate arithmetic and final residue
in [odd.kn](../examples/odd.kn). It does not verify the assembly parser.

To count solver queries, run `./kern smt examples/odd.kn | grep -c '(check-sat)'`
on each example and compare with the
[previous compiler](https://github.com/ParkerrDev/metal-lang/commit/ed1918a44f2688c2af3bbb59554f88cbf2c2a47a).
A count of zero makes grep return status 1.

| Example | Previous queries | Current queries |
| --- | ---: | ---: |
| [array](../examples/array.kn) | 1 | 0 |
| [odd](../examples/odd.kn) | 7 | 0 |
| [packet](../examples/packet.kn) | 6 | 4 |
| [prices](../examples/prices.kn) | 5 | 4 |
| [profile](../examples/profile.kn) | 14 | 13 |
| [rates](../examples/rates.kn) | 3 | 2 |

All six examples produced byte-identical programs before and after
the change on each of x86-64, AArch64 and Wasm. The host compiler
grew by 788 bytes of text and eight bytes of BSS. These local,
unscored counts measure proof requests. Build latency and independent
acceptance remain open.

### Short-circuit bounds

In `0 < x < 10/x`, the division runs only when the first comparison
succeeds. The [checker](../src/expr.s) uses that positive lower bound
while checking the right operand of `&&`. For `||` it uses the **false**
case. In `x < 0 || x >= 3 || a[x] == 4`, reaching the load proves
that the index is 0, 1 or 2. These bounds expire before the next
unconditional expression. A chain retains its middle value.

Run `python3 tests/branch_ranges.py --short --solver` to replay 1,784
exact endpoints and their one-unit overflow edits. Each safe build ran
without the solver. Each edit needed a proof, failed with E30 and left
the preceding executable intact. [Session tests](../tests/session.py)
also change `0 < x` to `0 <= x` and require a division error on all three
targets. The [Lean model](../proofs/Kern.lean) checks the short-circuit
rule, the divisor and the three-element index.

For a local comparison with [8278049](https://github.com/ParkerrDev/metal-lang/commit/82780497c04a12122c83dc22fed0af1eac8b50eb),
use `fn main(x)=` followed by each expression below. Count `(check-sat)`
in `./kern-cross smt case.kn --target x86_64`. Repeat for `aarch64`
and `wasm32`. Counts were the same on each target.

| [Expression](../tests/compiler.py) | Queries at 8278049 | Queries at 0e54a58 |
| --- | ---: | ---: |
| `int(x>0 && 10/x>1)` | 2 | 0 |
| `int(x<=0 \|\| 10/x>1)` | 2 | 0 |
| `int(0<x<10/x)` | 2 | 0 |
| `int(x!=-9223372036854775808 && -x>=0)` | 1 | 0 |
| `{let a=[2,4,8]; int(0<=x && x<3 && a[x]==4)}` | 1 | 0 |
| `{let a=[2,4,8]; int(x<0 \|\| x>=3 \|\| a[x]==4)}` | 1 | 0 |
| `int(x==0 \|\| 10/x>1)` | 2 | 2 |

At 0e54a58 the last case still required a solver. The next section
covers that case. All 21 outputs matched their earlier builds byte for byte.
In the [chain test](../tests/targets.py), the x86-64 jump at `0xda`
skips `idiv` at `0xf9`. The AArch64 false path at `0xec` skips `sdiv`
at `0x114`. Execution checks used native x86-64, emulated AArch64 and
[Wasm](../tests/wasm.mjs). The host compiler added 134 bytes of text.
An outer expression can use another 1,032 bytes of parser stack for
the 32-entry record. These local checks are unscored. They measure
solver requests and leave build latency and independent safety
evaluation open.

### Divisors of either sign

In `if d==0 {0} else {10/d}`, the else branch admits both positive
and negative divisors. The [checker](../src/expr.s) now remembers
that zero is absent even when it lies between the endpoints. A second
fact tracks `-1`. For a full-width dividend, excluding zero alone still
allows `-9223372036854775808 / -1`. Both division and remainder must
reject that input because the quotient cannot fit.

A Boolean negation reverses which outcome reaches the next expression.
Returning from a branch restores the operand's previous facts. A join
retains an exclusion only if both results rule that value out. For
example, `10/(if d==0 {1} else {d})` needs no solver, while substituting
`0` for `1` gives a real division error. Other interior holes and unknown
bounds can still require proof.

[Lean](../proofs/Kern.lean) checks the two signed quotient bounds,
the safety of the endpoint divisions, the remainder range and the
join rule. It assumes correct translation of guards into facts.
The [endpoint replay](../tests/branch_ranges.py) enumerates both signs,
with and without `-1`. Run `python3 tests/branch_ranges.py --divisors --solver`.
All 128 safe endpoints ran without the solver. All 128 one-unit
overflow edits failed with E30 and preserved the preceding executable.
[Incremental edits](../tests/session.py) remove each exclusion separately
on x86-64, AArch64 and Wasm. The [native tests](../tests/targets.py)
and [Wasm tests](../tests/wasm.mjs) include both signed extremes.
The host compiler grew by 401 bytes of text. Each saved operand now
uses eight additional bytes of parser stack.

#### Local build times

The [runner](../evaluation/builds/divisor_guards.py) compared the checker
with [0e54a58](https://github.com/ParkerrDev/metal-lang/commit/0e54a5820e6693122270acb6d041d842f41a3d3c).
Each row gives median wall time in milliseconds over 30 pairs. Each edit
changes the numerator. A fresh process includes startup and writing the
executable. The incremental measurement starts at the request to an
existing session and ends at its reply.

| Expression | Fresh before | Fresh after | Incremental before | Incremental after |
| --- | ---: | ---: | ---: | ---: |
| `if d==0 {0} else {N/d}` | 17.542 | 1.635 | 16.945 | 0.297 |
| `if d==0 {0} else {N%d}` | 17.870 | 1.657 | 17.351 | 0.296 |
| `int(d==0 \|\| N/d>1)` | 17.514 | 1.616 | 16.492 | 0.293 |
| `if d>0 {N/d} else {0}` | 1.466 | 1.462 | 0.310 | 0.317 |

Each of the first three cases went from two solver queries to zero.
The positive-only control already needed none. Its incremental median
rose by 0.007 ms. Each version won 15 of 30 control pairs in each mode.
All 240 measured pairs produced identical executables. The runner also
checked results at divisors -3, 0 and 3.

These are local, unscored results from one Linux x86-64 host with
elevated I/O pressure. The compiler order was balanced and shuffled
after one warmup pair per case and mode. These small programs do not
measure cold dependency builds, cross-language speed or independent
safety acceptance.

See the [raw pairs](../evaluation/builds/history/divisor_guards/timings.csv)
and [run details](../evaluation/builds/history/divisor_guards/run.json).
Run `python3 -m unittest evaluation.builds.test_divisor_guards` to replay
the table checks. To repeat the experiment, build `kern` at both revisions
with `make -j1 kern`. From the newer tree, pin the process to one available
CPU and run `python3 -m evaluation.builds.divisor_guards /path/to/previous/kern build/divisor-pairs.csv`
with a new output path and the repository's Z3 installation.

### Arithmetic on the same value

In `fn main(x)={let y=x; if x!=0 {x/y+y%x} else {x-y}}`, both names
denote the same integer. The [checker](../src/expr.s) gives the quotient
the exact range `[1,1]` and the remainder and difference `[0,0]`.
The guard still has to establish a nonzero divisor. Equal operands
cannot be both the minimum signed integer and minus one.

[Compiler tests](../tests/compiler.py) move each result to both signed
limits and then one unit beyond. They also reject unguarded division,
distinct inputs that can overflow and a failing addition before
cancellation. The [Lean theorem](../proofs/Kern.lean) proves the integer
identities. Correct alias tracking in the assembly parser remains an
assumption.

On each of x86-64, AArch64 and Wasm, the [example above](../tests/targets.py)
needed five solver queries at [13222f4](https://github.com/ParkerrDev/metal-lang/commit/13222f48d2005aeceb4c8eb68de86461df7ac8f3)
and now needs zero. To replay, save the example as `case.kn`, build
`make -j1 kern-cross` and count `(check-sat)` in
`./kern-cross smt case.kn --target x86_64`. Repeat with `aarch64`
and `wasm32`. Each output matched the previous executable byte for byte.
The host compiler added 64 bytes of text. These local, unscored checks
measure proof requests. They establish no runtime speedup.

## Exact output specifications

For every input tuple `x` and every signed word `y`, the [specification checker](../src/challenge.s) proves `spec(x, y) ↔ y = main(x)`. A separate range obligation rules out a mathematical result with no machine representation. The compiler checks the relation's own safety before introducing any summaries about the call. In particular, an implementation cannot change the meaning of a built-in by defining a helper with the same name.

[Specification.lean](../proofs/Specification.lean) proves existence and uniqueness, rules out ambiguous specifications and shows that two functions passing the same specification agree everywhere. This is a theorem about the logical obligations. It assumes correct translation of the implementation and the relation. It leaves code generation, correct execution, hardware faults and the intent of the requirement outside its scope.

Run `make spec-test`. The [tests](../tests/spec.py) compare executable bytes with and without specifications on both CPUs, check a faulty clamp accepted by range and stability laws, and require counterexamples for ambiguous answers. They also cover fold summaries, programmer-defined names, failed publication, proof sessions and the emitted SMT transcript.

## Two native ports

[RawPorts.lean](../proofs/RawPorts.lean) reads the function bodies from two freshly built ELF files. Its decoder accepts a pair of unary register operations inside fixed frames with an exact call displacement. Each port must decode to a doubling followed by an increment. The theorem covers every signed 64-bit input, including both endpoints. It proves that the modeled result is odd, fits in a signed word and agrees with the three mathematical cases in the [Metal specification](../examples/odd.laws.kn). Metal checks those laws independently on the [portable implementation](../examples/odd.kn).

The two proof systems use separate statements of the same formula. The proof assumes the meaning of each register operation, argument loading, frame setup, calls and returns. It excludes the loader, startup code and I/O. It establishes no general memory guarantee for raw functions. Unknown instruction encodings and changes to the expected call or frame bytes fail this check.

The checked arithmetic forms add a separate test. The compiler decodes each entire emitted instruction and applies the same interval and symbolic arithmetic rules as a high-level expression. Lean reads two additional test executables containing the four unary arithmetic operations. It verifies their frames, register encodings and order, then proves that the modeled signed machine result equals the mathematical result whenever that result fits in i64. The proof assumes instruction semantics. It does not verify the compiler decoder for every possible byte string.

The [replay](../tests/raw_ports.py) compares mnemonic and byte encodings, checks 280 single-bit variants of the five unary operations without executing them, and requires Lean to reject four altered raw images. It exercises 20 boundary values and 128 seeded samples on the portable, checked and unrestricted versions for both CPUs, giving 888 replies. ARM64 runs under QEMU. Run `make raw-ports-test`.

The [register proof](word-replay.md#register-and-memory-effects) connects all 22 encodings to the signed and bitwise replay steps. It tracks the destination register, the next instruction address, preserved flags, all other general registers and data memory. It begins after input evaluation and assumes normal execution of the modeled instructions.

### Signed instructions and forward branches

[ArithmeticReplay.lean](../proofs/ArithmeticReplay.lean) re-encodes the complete KPM1 module on each CPU. It checks branch displacements, local slots and the declared temporary stack budget. Its `runs` predicate follows the selected branch for each input and requires every executed arithmetic operation to fit a signed word. The [specification](../examples/specs/odd.kn) may use wider mathematical values.

The [signed stack proof](word-replay.md#signed-stack-frames) checks the bytes against an addressed memory model on both CPUs. [ArithmeticStack.lean](../proofs/ArithmeticStack.lean) proves that the locals and temporary operands occupy separate regions, each branch reaches its continuation with a valid stack and protected reads repair only the designated cells. It checks the saved frame pointer, return address and caller memory for every execution covered by the signed replay. Linux functions with a distinct failure path require a separate frame check.

The [x86-64](../examples/ports/odd-x86_64.kn) and [AArch64](../examples/ports/odd-aarch64.kn) ports use checked assembly to double a normalized input and literal bytes to increment it. The [certificate](proofs/Odd.lean) binds the same instruction model to both modules. [OddLaw.lean](../proofs/OddLaw.lean) proves that the result is the signed residue of `2*x+1` and cannot be even. The [replay tests](../tests/word_replay.py) check the [portable source](../examples/odd.kn) against the same specification and reject an intermediate overflow even when the final answer would agree.

The [two-input predictor](word-replay.md#two-register-arithmetic) uses checked subtraction, multiplication and addition. Lean checked both modules against a separate [weighted sum](../examples/specs/predict.kn). The [certificate](proofs/Predict.lean) also matches the function bodies in the two Linux images. The [desktop test](../tests/desktop.py) built six executables and matched the same CPU modules in the Windows and macOS images. Runtime checks exercised 81 boundary pairs per target on x86-64 Linux and emulated AArch64 Linux. The compiler rejected a bound one unit too high, and Lean rejected a change from subtraction to addition.

### A switch that reaches exact rest

The [program checker](program-replay.md) decodes both native Lights modules, follows calls from the entry point and checks all nine switch fields against a separate rule. Z3 checks the integer queries. [Lights.lean](../proofs/Lights.lean) proves that after any valid event history, 37 consecutive idle updates are sufficient for exact rest. A full move still has nonzero velocity at update 36. Lean checks the recurrence separately from the decoder and solver.

The [Todo replay](program-replay.md#todo-focus-and-selection) checks all 21 entry operations and five Metal laws on both native modules in the six application kits. The laws compose several calls, including the scroll offset, row position and hit test for a focused slot. Lean proves the exact Tab cycle for a fixed list and excludes reuse of deleted keys in the list model. The host must apply edits from a consistent snapshot.

### Protected reads and sensor errors

If any two readings lie between 20 and 25, a third reading of a million cannot push the result above 25. [SensorLaw.lean](../proofs/SensorLaw.lean) proves this for every closed interval and all signed inputs. When two readings agree, the interval can collapse to a single value. The [certificate](proofs/Median.lean) checks the module and direct Linux function bytes on x86-64 and ARM64 against the [three pairwise bounds](../examples/specs/median.kn).

The [sensor](../examples/sensors.kn) stores three copies of the median. [Monitor.lean](../proofs/Monitor.lean) models the voting instructions, branch distances, repair stores and refusal paths. One arbitrary word can be wrong at each protected read. Observations must stay stable during a vote and the repair writes must succeed. With three copies, two equal wrong words can win. The [four-copy example](../examples/protected.kn) protects an integer and a Boolean. Its [certificate](proofs/Protected.lean) checks identity for every signed input under the same one-fault assumption. A separate theorem shows that a vote with exactly two correct copies out of four stops with status 66.

The [replay guide](word-replay.md#protected-reads) describes the instruction assumptions. The [tests](../tests/word_replay.py) alter stores, refusal code, slot addresses, register use and the independent rule. Each change must fail replay.

### Bitwise instructions

The [word module checker](word-replay.md) can replay a new straight-line word function independently of the compiler. [WordReplay.lean](../proofs/WordReplay.lean) relates each complete KPM1 image to an exact specification. Its `execute` theorem tracks the accumulator, second operand and bounded temporary stack through nested expressions. Its `equal` theorem lifts the finite comparison to all input words. Its `certify` theorem requires the module bytes, specification bytes and equivalence check to agree. The [tests](../tests/word_replay.py) falsify those three obligations separately. The model assumes the instruction meanings and frame convention.

Every bitwise certificate also requires the [stack proof](word-replay.md#bitwise-stack-frames). [WordStack.lean](../proofs/WordStack.lean) checks the byte sequences for argument loads, literals, saves, restores and returns. Starting with input values in source order, `certifyStack` proves that the function returns the specified answer, preserves its arguments and leaves memory outside the reserved region unchanged. The proof models aligned word storage on x86-64 and ARM64.

On Windows and macOS, a [linked caller check](word-replay.md#linked-desktop-callers) reads the executable after linking. [DesktopBridge.lean](../proofs/DesktopBridge.lean) checks the caller bytes against the module header and location. It proves that the modeled argument copies prepare the function's stack in the required order and that only a successful call writes the result. The [archive proof](proofs/Desktop.lean) covers 24 callers for six programs across both CPUs and systems. The proof starts at the bridge. It assumes valid buffers, stack space and the modeled instruction meanings. The C parser, OS startup and CPU implementation remain outside its scope.

[WordProof.lean](../proofs/WordProof.lean) proves why assignments to one bit of each input suffice for the modeled equations. It checks signed conversion, majority voting, selection by a mask and recovery from disjoint error masks. Two copies with the same bad bit force an incorrect vote at that position. [WordCode.lean](../proofs/WordCode.lean) reconstructs the expected frames, operand loads, stack operations, register instructions and returns for the [voter](../examples/vote-bits.kn) and [selector](../examples/mask.kn). Lean checks those bodies against four freshly built Linux binaries. This assumes the instruction semantics and a valid stack. The compiler front end, implementation of the local checker, loader and I/O remain outside the proof.

The [tests](../tests/word_proofs.py) require both programs to produce identical Linux executables and KPM1 modules from portable, checked and formatted checked sources on each CPU. All four operations in the selector use literal instruction bytes on [x86-64](../examples/ports/mask-x86_64.kn) and [ARM64](../examples/ports/mask-aarch64.kn). Replacing XOR by OR must fail the Lean check even though both are permitted instructions. The tests check 344 single-bit changes across the three bitwise and three arithmetic instructions that take two inputs. The variants are never executed. They also compare 317 triples per program and CPU against independent Python results, for 1,268 replies. The ARM64 Linux binaries run under QEMU. Run both suites with `make raw-ports-test`.

[WordWitness.lean](../proofs/WordWitness.lean) proves that a conjunction of word equalities has a solution exactly when every bit position has an admissible assignment. A disequality follows if adding the opposite equality rules out every assignment at some position. The theorem also covers the mask operation that chooses bits for a witness. The native checker replays each proposed witness on whole words. Strict challenges still require a single consistent alternative implementation. An unused bitwise definition cannot enable a successful local proof for an unrelated script.

The `guarded` theorem in [WordWitness.lean](../proofs/WordWitness.lean) covers one additional inequality in the premises. A solution needs a row at every bit satisfying the equalities and one such row where the two operands of the inequality differ. The checker uses this rule to prove that [XOR with a nonzero mask](../examples/distinct.kn) has no fixed point. The `paired` theorem covers two inequalities. Each can use a different bit, but when both need the same position they must agree on the entire input assignment at that bit. The [guarded equality rule](word-checks.md#guarded-equalities) uses `cover` to characterize when two premise inequalities and a failed equality can coexist in the word model. The [bitmap proof](word-checks.md#three-faulty-copies) connects the same rule to a 64-bit set of subsets for up to six differences. Two further theorems check the exact residual error of a majority vote and the loss of recovery when two masks overlap. The assembly implementation remains outside the proof.

[WordArithmetic.lean](../proofs/WordArithmetic.lean) proves that the earlier equalities in a word query can rule out a carry or borrow at each position. The [example](../examples/guarded-fields.kn) uses separate requirements to join disjoint fields and remove a subset of bits. The [checks and limits](word-checks.md#arithmetic-under-a-guard) include an independent signed overflow check.

For [arithmetic in one arm](word-checks.md#arithmetic-in-one-arm), `demand_sound` proves that a reverse scan retains all the operands needed by each required result. It assumes the dependencies for the selected path and a correct local rule for each retained operation. The [reservation example](../examples/reserve-bits.kn) checks four laws, including undo and repeated requests. For [overflow in an unused arm](word-checks.md#overflow-in-an-unused-arm), `audit_sound` proves agreement with exact arithmetic for every result the modeled replay accepts. The [assembly test](../tests/word_audit.s) checks that a required overflow prevents acceptance even if its wrapped value would satisfy the assertion.

The [independent comparison](../tests/word_models.py) constructs 8,896 claims and matching pure bit-vector queries. It checks every returned model by fixing each input in the independent query. A substitute solver records any unexpected external call. The [measurements](word-checks.md) include unresolved checks and a non-bitwise control.

## Startup checksums

[Checksum.lean](../proofs/Checksum.lean) proves six properties of the x86-64 CRC32C loop. The carry from adding sixteen determines when the remaining interval is too short for two words. The word and byte addresses stay within ordered endpoints. The [guarded tests](../tests/checksum.c) compare the compiler routine with a bitwise reference on both sides of a read-only page. The model assumes the instruction semantics and does not verify the hardware CRC operation. The [single-word](../evaluation/micro/checksum.md) and [paired-word](../evaluation/micro/checksum_pairs.md) studies separate instruction counts from elapsed time.

## Tail calls

For each executable pure function, [the compiler](../src/function.s) retains the largest stack bound among earlier calls, the final call's target, its exact result object and its native byte range. Only a direct return of that result at the end of the emitted body can reuse the caller's slots. Raw functions, calls with more parameters than the caller, branches with a pending join and computations after a call keep an ordinary return. Ghost calls never supply a native target.

Let `own` include both saved words, the local frame and all temporary pushes. Let `earlier` be the maximum of all callee bounds before the last call. A normal return needs `own + max(earlier, last)`. A jump needs `max(own + earlier, last)`. The latter accounts for any nested calls in the argument expressions before the old frame is removed. E45 rejects an estimate above the [stack budget](security.md).

[TailCall.lean](../proofs/TailCall.lean) proves the two bounds for this model, a constant peak for arbitrarily long chains with bounded local frames, and the order and extent of argument writes. It also checks the scaled AArch64 store displacement for every permitted slot. The model assumes the emitted instructions implement those operations. [Executable tests](../tests/tails.py) check the exact transfer bytes and results for arities 0 through 32 on x86-64 and emulated AArch64, both sides of the stack limit and a deep chain. Run `make tail-test`.

### Register calls

A pure x86-64 function with one argument can take its input in `rax` and return its result in the same register. Metal recognizes the complete native body of an identity or a conditional replacement using a signed comparison, a 32-bit threshold and a 32-bit replacement. It also recognizes those expressions passed directly to a previous register function. Locals requiring a frame, raw bodies, programs using `--io` and AArch64 keep their existing conventions. The launcher and module host continue to place the input to `main` above its return address. Internal callers skip that load. The compiler keeps the original stack estimate even when the optimized code uses less.

For a chain of adjacent declarations that each call the previous one, the compiler can place comparisons in execution order. It does this after 32 selectors or on reaching `main`. Earlier declarations cannot call a later function, and all calls within the reordered region are known transfers to the immediate predecessor. The compiler keeps one address per function for later calls. It also rebuilds the source map and resolves symbol offsets after placement. A later definition can call `main` but cannot put the launcher's argument load inside a group.

[RegisterChain.lean](../proofs/RegisterChain.lean) proves agreement with source order for arbitrary lists of selectors, including entry at any intermediate function. It models the register and the rest of the stack, bounds the rewrite and checks short and long jump arithmetic. It assumes the selector recognition, instruction semantics and argument locations. [Register tests](../tests/register_chain.py) exercise all 32 internal positions, group boundaries, nested calls, signed limits, maps and import by an I/O task. Run `make select-test`.

## Declaration storage

Metal keeps the global names, types and proof metadata that later declarations need. After exporting solver definitions and recording editor locations it reuses local expression storage. The entry signature stays live for the strict external challenge. The standalone `--no-solver` path can omit serialization when nothing will read the transcript. Unresolved queries still fail with E47. The `smt` command, order checker and private sessions retain the transcript.

## Name lookup

The [assembly index](../src/bindings.s) branches at the first differing bit between two names. A lookup follows increasing bit positions, reads zeros beyond the key and checks the full spelling at the selected leaf. A declaration reserves its insertion point before elaboration and publishes it only after its body passes. Each scoped insertion retains the previous link for reverse-order removal.

[NameIndex.lean](../proofs/NameIndex.lean) models a nonempty tree with strictly increasing split positions, a shared prefix at each branch and consistent routing. Given the first differing bit, insertion preserves those invariants. A lookup then succeeds exactly for the new key or an existing member. Undoing the latest insertion restores the old tree. The proof assumes correct bit extraction. It leaves assembly addressing, the empty tree and the scope stack to the [executable controls](../tests/names.py). Run `make names-test` for both.

## Natural equality

The [natural parser](../src/naturals.s) and [equality checker](../src/induction.s) check [natural equations](language.md#natural-induction) before solver dispatch. The rules use zero, successor, universal instantiation, congruence, reflexivity, symmetry, transitivity and induction on one natural number. There are no user axioms, foreign calls or unrestricted recursion inside this fragment. The only recursive result available to a step comes from the immediate predecessor. Other definitions and proof hints must already have been checked.

Each case starts with new symbolic parameters and no local rewrites. Metal instantiates the listed lemmas in order. For a step it then derives one local rewrite from the induction hypothesis. It evaluates both sides with the same substitution. A recursive call reduces only when its first argument has a known constructor. At a term the newest matching ground equation rewrites once. A hash only chooses where to search. Operation, arity and every child must match before the checker treats two terms as identical. This procedure is intentionally incomplete.

The [tests](../tests/induction.py) cover substitution, wrong arguments, recursive cycles, arithmetic mutations, resource exhaustion, session isolation and erasure on both targets. A separate [translator](../evaluation/proof_tasks/naturals.py) reads the source again and reconstructs Lean proofs of the addition equations. A [bridge](../evaluation/proof_tasks/AdditionBridge.lean.inc) equates the recursive definitions and applies the translated proofs to the exact public statements. Lean rechecks that module and the axiom reports. This gives a second check of those theorems. The parser, assembly checker and erasure implementation still require a general correctness proof. A session's proof field reports SMT cache activity only. Natural equations are checked on every request.

### Why the induction rule works

The [Lean model](../proofs/Induction.lean) gives each symbolic term a natural value under a choice of parameters. An equation is safe to rewrite when both sides have equal value under that choice. The lookup theorem shows that choosing the newest matching rule preserves this value. Specializing an earlier universal equation and installing it on a valid list both preserve validity. The recursion theorem covers zero, successor, an unknown head and a depth limit that returns no result.

The step case can add the proposed equation at the predecessor because induction gives exactly that equality. It must check the successor with the extended list. The base case starts over and never receives this rule. The theorem `induction_sound` proves equality at every natural number when the interpretations of the expressions, hints, zero, predecessor and successor satisfy these conditions. All other arguments stay arbitrary but fixed. The model instantiates these hypotheses for right identity, proves that the symbolic calls finish within two frames, and rejects the two false variants in the interactive example.

Run `make proof-controls` with Lean 4.34.0. The [model checks](../evaluation/proof_tasks/test_induction_model.py) require kernel replay, an empty axiom report for each of 22 theorems and proof failures at specific declarations after seven rule changes. The model treats term identity as exact and assumes the symbolic constructors and semantics of prior definitions agree. Connecting the parser, memory layout, resource accounting and machine instructions to this model remains open.

## List equality

The [sequence parser](../src/sequences.s) checks the types of constructors, functions and list operations. The [shared checker](../src/induction.s) uses distinct empty constructors for each element type. It interns an application using both the function and the argument, so two unrelated functions stay distinct. It checks the empty list before introducing a fresh head and tail. Only the step can use a hint containing `head`. The step starts with the tail equality and specializes earlier laws in source order. Each term lookup uses the newest matching equality once. Incomplete reduction can reject a true claim.

The [Lean model](../proofs/Sequences.lean) proves that a successful bounded reduction agrees with structural recursion given correct constructor tags, step semantics and residual calls. It proves that adding valid hints preserves the interpretation of the rewrite table. The induction theorem requires both case checks and a faithful interpretation of the two sides for every element and tail. The empty case has a separate interpretation so it needs no inhabitant of the element type.

`make proof-controls` audits seven list theorems for axiom dependencies, replays them with `leanchecker` and checks eight [corruptions of the rules](../evaluation/proof_tasks/test_induction_model.py). The [example replay](../evaluation/proof_tasks/README.md#lists-in-three-languages) separately proves agreement with the three catalog statements. The [compiler tests](../tests/sequences.py) exercise scope, type errors, independent concrete examples, both compilation profiles, failed sessions and erasure. These checks leave the parser, representation of types and terms, code implementing the rules and connection to running programs outside the formal model.

## Paired list induction

[Paired.lean](../proofs/Paired.lean) models the three branches of `zip`. The first list shrinks even when the right argument has a different type. When the checker cannot identify a required constructor, it keeps the entire application symbolic. The reduction theorem assumes correct tags and interpretations for the branches and residual calls. The induction theorem generalizes the other parameters, so the tail equation can use their predecessors. The coverage theorem checks both choices of every split. The Boolean rules assume that identical terms have the same value and that a recognized constant has the indicated truth value.

`make proof-controls` checks six axiom-free theorems and rejects 13 mutations of the [model](../evaluation/proof_tasks/test_induction_model.py). These proofs do not verify the assembly parser, the bit mask enumerator, the interning table or the emitted instructions. The [compiler tests](../tests/sets.py) separately exercise 225 bit-list pairs and five indices per pair, independent symbolic heads, all eight corners of a three-Boolean split, a take/drop reconstruction law, budget exhaustion and erasure on both targets.

A [separate translation](../evaluation/proof_tasks/sets.py) checks the [set example](../examples/sets.kn) at the two catalog propositions. Replacing the membership function with one that ignores every positive index still satisfies the union equation. The [agreement proof](../evaluation/proof_tasks/SetBridge.lean.inc) prevents that implementation from satisfying the catalog check. These laws currently concern proof terms only.

## Conditional proof rules

The pure fragment uses classical first-order reasoning about integers and Booleans, with explicit range and domain checks. Definitions can call earlier declarations only. A fold needs an invariant and a bounded induction argument. Laws and impossibility claims are checked obligations and have no call entry. There is no rule for admitting an unproved proposition as a universal fact.

[Named hypotheses](language.md#conditional-laws) elaborate as Boolean definitions. For parameter domain D and predicate P, the checker requires a witness for D and P together. It removes the local assertion before exporting the definition. For a claim with domain D, premise A and result C, it separately requires satisfiability of D and A, then rules out every input where D and A hold and C fails. For `never` the result C is the negation of the written expression. Each check uses the current model, including the contracts of called functions. Satisfiability in this model cannot establish that a real environment meets a premise.

[The compiler](../src/assumptions.s) assigns a bit to each axiom in declaration order. A call records that bit in the direct set and unions it and the callee's closure into the caller's closure. Both sets start empty for each declaration. The report lists every axiom, law and impossibility claim. An axiom lists the dependencies of its body. The `foreign` list is empty because this mode excludes raw code and foreign calls.

The `kern.assumptions.v1` JSON document includes the target and the entire input snapshot, covering helper bodies and parameter types even when names and edges do not change. Each source byte represents the corresponding U+00xx character. Encode the parsed field as Latin-1 to recover the original bytes. The compiler compares the exact document through its final newline and EOF. In standalone mode it reruns every proof on `check`, `build`, `symbols` and `assumptions`. The `smt` command only emits queries. No command imports a prior proof result from a file. An explicit [compiler session](session.md) can reuse the last successful solver batch after rebuilding and comparing the full context.

The policy is a review boundary for one source file. It carries no signature, checker or solver digest, OS model or executable digest. Protect those dependencies and the file itself independently. This leaves the assembly implementation, its translation to SMT, local range analysis, the trusted solver and the target runtime in the trusted base. The release path still forbids conditional axioms.

## Verification within a session

The [session supervisor](../src/session.s) forks a worker with a fresh compiler state for each request. The worker checks current inputs and any policy before comparing the key. A hit needs a live, unchanged solver under a Linux read lease and two equal byte copies with matching length metadata. A miss runs the same verification as a standalone invocation. Only a successful batch can fill the slot. The parent clears it on worker failure before allowing another request. The [session guide](session.md#reuse-rule) lists the exact inputs and remaining trust boundary.

## Independent checks

Run `make verify` after installing the proof tools listed in the README.

| File | Claim | Boundary |
| --- | --- | --- |
| [Geometry.lean](../proofs/Geometry.lean) and [Triangulation.lean](../proofs/Triangulation.lean) | [Exported meshes](../forms/solid.md#what-the-certificate-proves) have a simple contour, the exact sequence of cuts predicted by the model, non-overlapping cap interiors, half-open coverage equal to winding at every rational point and exact volume. Strictly convex rings always produce a fan. | Proofs start at decoded arrays. General success for concave inputs and equivalence of the assembly and model remain open. |
| [Layouts.lean](../proofs/Layouts.lean) | Eight theorems cover least aligned offsets, padding, the 64-bit mask calculation, nesting, separation, alignment, final bounds and capacity multiplication. [Tests](../tests/layouts.py) compare the 16 bytes of the rounding routine in both compilers and check field layouts and bytes against C. | Assumes instruction decoding and the stated bounds on fields, sizes and indices. The parser, code generator and foreign producer remain trusted. General C calling conventions are outside this model. |
| [Session.lean](../proofs/Session.lean) | Eleven theorems establish structured key injectivity, invalidation after any changed field, single-copy fault handling and provenance from an earlier complete solver transcript. [Tests](../tests/session.py) check all 268 bytes of the decision routine in both compilers and reject 18 altered sequences. | Assumes faithful word and byte encoding, stable semantics and dependencies, correct process isolation and a trusted provider. Binary matching covers layout. The CPU semantics, lease machinery and source-to-query translation are outside the theorem. |
| [Assumptions.lean](../proofs/Assumptions.lean) | Twelve theorems connect 64-bit mask updates to direct calls and exact transitive closure. They also rule out self-dependence and establish a witness for a valid conditional conclusion. [Replay](../tests/assumptions.py) checks all 46 bytes of the dependency update in both compilers and distinguishes a mutation at every byte position. | The model assumes correct name resolution, earlier callees, descriptor layout and instruction semantics. The tests compare all 64 bit positions with independent graph traversal. They do not prove the parser, translation or solver correct. |
| [Kern.lean](../proofs/Kern.lean) | Interval endpoint rules imply i64 safety. Safe expression lowering preserves the result, temporary stack and arbitrary continuation. Fold obligations imply a terminating successful result satisfying the postcondition. An unsigned bounds test is equivalent to the signed index rule, and all eight loaded bytes lie inside the slot. | Abstract semantics for literals, an argument, addition, subtraction and multiplication. Fold and array lemmas state their premises explicitly. |
| [Native.lean](../proofs/Native.lean) | Six [native control regions](../native/cpu/README.md#native-replay) match a restricted opcode model for addition, scan and copy. | Exact opcode blocks have assumed semantics. This does not cover the full ISA or the adapter. |
| [Patterns.lean](../proofs/Patterns.lean) | Six theorems connect the 64-bit membership mask to duplicate detection, complete coverage, invalidation after type extension and dispatch with the final comparison omitted. [Replay](../tests/patterns.py) checks exact branch chains, 224 selections and 34 rejected programs per backend. | The model assumes correct tag resolution and valid inputs. The tests cover all four-case orders and two 64-case orders. Neither parser correctness nor the full instruction set is proven. |
| [Unsigned.lean](../proofs/Unsigned.lean) | Twelve theorems cover unsigned arithmetic, modular operations, bit masks, comparisons, conversions, shifts and eight-byte access bounds. [Native tests](../tests/unsigned.py) check both backends and replay the Lean kernel. | Assumes the processor implements the modeled word operations. Does not prove instruction decoding, parser behavior, pointer layout or the edit-distance algorithm. |
| [TaskScalars.lean](../proofs/TaskScalars.lean) | Fifteen theorems cover bound recording, invalidation, reuse, address ranges, floating classification and NaN normalization. For every integer from 2^63 to 2^64 minus one, halving with a sticky bit, rounding to the corresponding spacing and doubling gives the same integer as direct rounding to binary32 or binary64. A counterexample rules out always converting through binary64. [Index checks](../tests/indices.py) replay the model. [Floating checks](../tests/floating.py) compare both backends against rational references and bit encodings. | The model assumes correct tracking of slots and control flow. It does not verify the optimizer, instruction encodings, the link between CPU instructions and the mathematical rounding rule, or general floating-point arithmetic. |
| [Pool.lean](../proofs/Pool.lean) | Nineteen theorems cover slot ownership, packet bounds, exact prefix copies with an untouched suffix and preservation of multiplicity for runs from empty to empty. The [tests](../tests/pool.py) replay the model, exercise all 8,192 valid lengths and interrupt both sides of a transfer. A machine-code refinement proof and progress guarantees remain open. |
| [Borrows.lean](../proofs/Borrows.lean) | Fourteen theorems cover the initial permissions, preservation of writer exclusivity when acquiring a loan, exact scope restoration and detection of transitive conflicts in a 64-bit effect word. The [tests](../tests/borrows.py) replay the theorems, refute four false claims and compare 114 access sequences per target with a separate reader-set model. | Assumes correct name resolution, fresh bindings, nested scope exits, disjoint storage, complete effects and faithful bitmap indexing. The model does not verify the assembly parser, runtime adapters, address arithmetic or scheduling. |
| [RegisterReuse.lean](../proofs/RegisterReuse.lean) | Seven theorems cover last-use bounds, retirement, register allocation, updates and retargeting a chain of word operations. [Differential tests](../tests/register_reuse.py) compare both targets with frame and write-through controls. | Assumes every use is recorded, the stated lexical and loop conditions hold, and the selected instructions implement the modeled operations. The lexer, allocator and encodings remain outside the proof. |
| [ArgScan.lean](../proofs/ArgScan.lean) | Ten theorems cover scan bounds, page containment, the first zero, exact copies, unchanged bytes after failure and a compact address encoding. [Executable tests](../tests/arg_scan.py) bind the scanner bytes to a task on both targets. [Borrow checks](../tests/borrows.py) exercise success, error and indirect writes. | Assumes immutable startup strings, disjoint writable storage, and byte reads from a readable page. The correspondence between the abstract model and native instructions remains trusted. |
| [Optimized.lean](../proofs/Optimized.lean) | Sixteen theorems cover the combined index guard, signed immediates and masks, two AArch64 branch ranges, condition inversion, wrapping doubles, independent registers, paired shifts, the Mersenne remainder and [direct slice arguments](../evaluation/micro/arguments.md). `sliceArguments` checks argument order and restoration of the caller’s stack. `sliceConstant` and `sliceSlot` check the zero extension of nonnegative constants and the two signed frame displacements. `frameTag` checks the tagged displacement used for a deferred store index. `deferredIndex` proves that reloading an unchanged slot after the right-hand side preserves the checked destination, including failure. `globalSlot` checks that both x86-64 displacement widths name the same eight bytes within task storage. [Differential tests](../tests/optimized.py) check the emitted loads and stores, input alignment and overflow. The [program study](../evaluation/micro/scalar_slots.md) separates the task instructions from the startup checksum. The model assumes correct instruction selection and decoding. |
| [Rotation.lean](../proofs/Rotation.lean) | Theorems cover finite loop execution, sign masks, 64-bit signed shifts and low bits, truncating division and remainder, unsigned shifts and masks, and checked word operands. For positive inputs the x86-64 binary GCD model proves termination, equivalence to signed remainder steps, preservation of the final three registers, shift bounds and equality of trailing zero counts for opposite differences. Zero and negative inputs retain the checked scalar loop. [Differential tests](../tests/rotation.py) compare both backends with the preceding compiler and frame-only builds. The model assumes correct encodings and register selection. |
| [CallRegisters.lean](../proofs/CallRegisters.lean) | Eleven theorems cover saves and reloads including nested calls, frame offsets, delayed index checks, signed steps following a successful access and selecting a single bit. The model assumes callee isolation, correct slot selection and correct placement of guards. [Differential tests](../tests/call_registers.py) compare emitted programs with the earlier register allocator and the frame-only build on both targets. |
| [LoopRegisters.lean](../proofs/LoopRegisters.lean) | Nine theorems connect signed overflow to mathematical addition and subtraction, justify guarded unit steps and show that writing a local preserves agreement with its register in the write-through control. [The differential checks](../tests/loop_registers.py) cover every pair of register slots and both targets. | Assumes correct instruction selection, live registers and condition values. The proof does not verify the classifier, native encodings, source maps or a complete loop. |
| [Shifts.lean](../proofs/Shifts.lean) | The i64 count check, signed and logical right shifts, and the arithmetic reversal check for left-shift overflow. [Replay](../tests/shifts.py) checks emitted instructions, 1,946 values and 147 failures on each backend. | Nine bit-vector theorems with exact dependency checks. Seven use Lean library facts depending on classical choice, propositional extensionality and quotient soundness. Two use only propositional extensionality. The probe checks instruction patterns and error branches. The mapping from CPU instructions to bit-vector semantics remains trusted. |
| [Select.lean](../proofs/Select.lean) | For six signed comparisons, reusing matching operands and exchanging the arms with the complementary condition preserves the selected value. Short frame displacements preserve the signed offset. | Assumes stable values, valid slots and the stated instruction semantics. [Template tests](../tests/select_word.py) check emitted bytes and results. |
| [SelectImage.lean](../proofs/SelectImage.lean) | Lean reads the function regions from nine fresh x86-64 builds and checks all six signed comparisons, max, a key replacement and three consecutive replacements. Reversing an equality condition or exchanging two complete comparisons must break the proof. | Covers the decoded examples and their complete argument domains. It assumes signed comparisons, stable input slots and correct entry into the function. |
| [Clamp.lean](../proofs/Clamp.lean) | Lean reads 77 bytes from offset 176 of the freshly built clamp ELF, decodes the lower branch and upper conditional move and proves the exact result and bounds for all ordered endpoints. | Restricted decoder with an assumed argument layout, working frame and signed comparison semantics. It excludes the caller, ELF loader, decimal I/O and OS. |
| [Ownership.bend](../proofs/Ownership.bend) | For every suffix of a binding's access trace, rejection persists. An access after a move is rejected. Inserting a read of an owned array preserves the outcome. | A projection onto a single immutable array. The parser and assembly implementing the state transitions remain outside the theorem. |
| [Recovery.lean](../proofs/Recovery.md) | Two votes with an equality watch can return only the intact reference. Whole-word checks reject every Boolean encoding except one. | [Emitted fragments](../tests/recovery_proofs.py) on x86-64 and emulated AArch64. Requires correct register setup, a stable reference and no new faults during the read. |
| [Resilience.lean](../proofs/Resilience.lean) | A single bad word is correctable, three different values have no quorum and two equal bad words can defeat the vote. A median of three lies between either chosen pair. | Mathematical model of whole-word agreement and integer order. |
| [Quorum.lean](../proofs/Quorum.lean) | Four copies require three equal words. One corrupted copy is correctable and two cause refusal. | [Runtime checks](../tests/quorum.py) test emitted bytes and repairs separately. Three matching wrong copies can defeat the vote. |
| [resilience.py](../tests/resilience.py) | Bit changes in the stored file, recovery, malformed inputs, anomaly thresholds, contract propagation, strict-law challenges and ten incorrect implementations. | Concrete regression corpus and one generated test image. |
| [compiler.py](../tests/compiler.py) | Boundary behavior, randomized arithmetic, raw restrictions, counterexamples, generated byte patterns, negative cases and deterministic output. | Finite sample coverage. |

Run `make utility-proofs` for [fixed-string search and failure links](../proofs/Search.md), [directory membership and ordering](../proofs/Listing.md), [traversal and symlink policy](../proofs/Traversal.md), [response framing and credential routing](../proofs/Framing.md) and [HTTP body and redirect bounds](../proofs/Transfer.md). The guides separate the Lean statements, checked observations and remaining manual assumptions about the surrounding source. The execution tests can detect disagreement with those assumptions. They cannot prove every execution follows the model.

The mutation test changes the signed less-than opcode in the compiled clamp to signed greater-than. It requires the original Lean proof to pass and the modified copy to fail with unsolved goals. Test files live in a temporary directory. This guards against a disconnected theorem that checks a constant example while ignoring the generated bytes.

## Procedure exits

The [task compiler](../src/task.s) tracks whether execution can reach the next statement. A return or explicit `fail` closes the current path. Both arms of a conditional must close for the whole statement to close. A borrow passes on the result of its body. A loop can skip its body. A checked operation can succeed even when its error handler always exits.

[TaskFlow.lean](../proofs/TaskFlow.lean) defines the static rules and execution paths separately. For every block accepted by those rules, Lean proves that a path to the next statement exists exactly when the compiler's modeled exit flag is false. It follows that a block marked as closed has no such path and an accepted error handler cannot fall through. All three theorems check without axioms. This model treats each guard as an independent choice. It cannot detect contradictions between conditions or prove that a loop terminates. It assumes ordinary calls can return and does not verify the parser, generated instructions or runtime.

The [execution tests](../tests/task_flow.py) place a return, a failure or an empty block at each of four leaves of a nested conditional. For all 81 combinations they check which programs require a final return and which reject one. Each accepted program runs on four inputs on x86-64 and emulated ARM64. Separate cases check borrows, handlers and [required updates](#required-updates). Run `make task-test borrow-test` to replay the tests and proofs.

## Required updates

[Writeback.lean](../proofs/Writeback.lean) projects a block onto one reserved scalar. Its static judgment tracks whether a direct store is due and whether the current depth permits it. Execution independently records the list of values written, including repeated writes, through sequences, either branch and any finite number of iterations. A return carries a flag for explicit abandonment.

For an admitted block the list is exactly the singleton staged value, or empty on a return that abandons it. No indirect writer has an admission rule. [The tests](../tests/writeback.py) replay the four theorems with `leanchecker` and exercise the compiler on both targets. Each target and compiler profile checks 480 variations of three stores and an early return. The 24 accepted cases run on both paths. The other 456 must fail without replacing an earlier output. Run `make borrow-test`.

The model assumes correct name resolution, effect summaries and projection from task syntax. It does not verify the assembler implementation, nontermination, traps, the meaning of a status code or the arithmetic that produced a value. An ordinary `let` creates no writeback obligation. The [transfer argument](../proofs/Transfer.md) covers the two specific uses in the HTTP client.

## Checked slices

The [pure program](../examples/slice_bounds.kn) computes a signed end position or -1. Its [six independent claims](../examples/slice_bounds.laws.kn) include acceptance of empty and full ranges, completeness for all valid inputs and impossibility of accepting a negative offset or length. Run both the build and the differential checks from the repository root.

```sh
./metal build examples/slice_bounds.kn --strict --laws examples/slice_bounds.laws.kn -o build/bounds
make micro-test
```

[The Lean model](../proofs/Slices.lean) reuses the checked-prefix model in Micro. It proves the subtraction guard, byte-count divisibility, bounds for individual loads, equality masks for x86 and ARM, and the reduction of four groups of sixteen lanes. An equal prefix can be skipped. The first differing byte alone decides ordering. Grouping four signed checks preserves the unbounded integer reference including failure. Regrouping eight modular lanes preserves the sequential word result. For any initial word, the sequential result equals the initial value plus the mathematical sum modulo 2^64. Starting all eight lanes at zero therefore returns the low 64 bits of the full sum.

For four 16-bit masks, `retained_order` and
[`retained_hit`](../proofs/ByteScan.lean) prove that selected AND and OR
combinations preserve both the first decisive vector and its complete
mask. `second_window` proves that shifting the comparison bases by
64 preserves the end and the dispatch thresholds. After a matching
128-byte prefix the next aligned SSE2 group can start at byte 113
through 128. These proofs assume the masks and alignment offset as
inputs. The [guard tests](../tests/slices.c) exercise all 64 byte
positions and 16 alignments with competing later answers in both
comparison directions and in search. The [timings](../evaluation/micro/retained.md)
include earlier and later mismatches, repeated calls and code size.

For modular sums, `align_prefix` bounds the prefix at three words
and leaves a full group at the wide path threshold. `seeded` puts
that prefix sum in one lane and proves the result for the whole list.
`fold_halves` verifies the order of the AVX2 additions. `group_plan`
splits a valid count into pairs of groups, an optional single group
and a tail of at most seven words. `full_group` justifies the last
legal group start. These are model proofs. Protected pages test the
emitted helpers on both sides of 512 KiB and at every alignment
modulo 32.

For the checked x86-64 reduction, `biased` characterizes the signed range
accepted after adding 2^32 modulo 2^64. `highBits` proves that combining
biased words with bitwise OR preserves the range test. Given the resulting
bound on each word and a bounded initial prefix, `smallBlock` equates the
checked result with the modular fold. `append_checked` allows the ordinary
ordered checks to resume at the first unproven block.

The [tests](../tests/slices.py) reject an off-by-one change and an incomplete negative-length test in the pure example. They also match the emitted helper bytes with the [protected-page harness](../tests/slices.c) on native x86-64 and emulated AArch64. For `findbyte`, the harness checks both edges of a protected page for every length from 1 to 257 and five needle bytes. It checks a miss and then every hit position with later hits still present. The [AArch64 harness](../tests/arm_templates.py) assembles all templates again, checks the symbols against the compiler’s offset table, and requires byte-for-byte agreement with the compiler input before extracting a routine. The example and Lean models do not establish compiler correctness, instruction decoding, physical page protection or an end-to-end theorem about a compiled task.

[ByteScan.lean](../proofs/ByteScan.lean) contains 50 theorems about [forward byte search](tasks.md#byte-search), including the earlier 1,040-byte prefix. The AVX2 proofs cover a 64-byte prefix, aligned restart, paired 128-byte groups and the overlapping last group. `maximum` equates unsigned maximum with bitwise OR on equality masks. `resolve` recovers the first match from four masks in address order. `required_bits` connects a zero test on the complemented register to the required flag mask. `scan_defer` identifies the four counts that can advance after the search prefix. `pending` proves these increments preserve the feature invariant without granting AVX2 access. `raced` shows why an intervening classification survives a pending update. `provisional` and `resume_probe` show that a partial decision can enable AVX and defer the leaf 7 query. `publish` and `dispatch` relate a cached AVX2 choice to the required feature bits. They assume complete byte stores and stable CPU and OS capabilities.

For SSE2, `narrow_start` and `narrow_result` justify moving back by at most 15 bytes within the checked prefix. `narrow_group` bounds a full group and the remaining length. `narrow_tail` shows why testing the final 16 bytes returns the first match even when that window overlaps an earlier one. The `broadcast` theorem checks that multiplying a validated byte by 0x01010101 produces four copies within a 32-bit word.

After two 64-byte misses, `second_restart` checks both alignments
and the first complete group. At count twelve, `third_group`
shows that another 64 bytes fit and the cursor can stay at 128 for a
wide restart. Both searches recover the original first-match index.
`selected_hit` proves that a nonempty combined mask makes the shared
lookup return a nonzero mask. The [third group study](../evaluation/micro/third_group.md)
covers the extra read and the cost of a later miss.

The other pending counts also check a third group. After a miss,
`third_restart` proves that aligning down from byte 192 stays within
the checked prefix and preserves the first match. The `scan_end`
theorem relates the two conditional moves to the original length
decision. The [restart study](../evaluation/micro/scan_restart.md)
compares the paths on both sides of this group.

The default threshold is 8,192 bytes.
For an eligible standalone task, the compiler can divide 131,072 bytes
among up to four calls. `bounded_limit` proves the remaining-length
test after the first 192 bytes and bounds the chosen width.
`bounded_total` shows that the sum of field lengths at or below that
width fits the allowance, even when the lengths differ. The bound
covers logical input lengths. It excludes overlapping loads and
the cost of longer fields. The [measurements](../evaluation/micro/bounded_search.md)
include both sides of each cutoff.
`probe_window` proves that exactly 29 aligned 64-byte groups fit the
temporary 2 KiB limit. It bounds the first unchecked position and
distinguishes a saved end from any valid key. `probe_hit` justifies
the earlier bounded rescan. The current code uses retained masks. `probe_resume`
proves the alignment, bounds and first-match result for both restarts
after a miss. The model assumes a valid slice with a representable end.

The [compiler](../src/task_native.s) uses the fact that task
procedures can only call earlier procedures. A second direct or
transitive search in any procedure rules out the single-search limit.
The compiler then uses the maximum combined search and comparison
count across procedures when that count is at most four.
The [parser](../src/task.s) rejects specialization if a search
can reach a loop back edge, including from the condition. An arm
that always returns cannot reach that edge. Its search remains in
the procedure summary. Workers, streams and network modules keep
the normal threshold. This analysis is conservative. The Lean
model does not prove that the parser computes the summary correctly.

In a standalone optimized x86-64 task without workers, Metal can use
a plain store for each change to the feature byte. Given an unchanged
byte since the read, `exclusive_store` proves that both conditional
updates match the result of compare-and-exchange and preserve the
cache invariant. The completed decision uses the same stored value
as before and discards the old one. The proof assumes exclusive
access. It does not prove that the compiler selected the right build
mode. The [cache study](../evaluation/micro/private_cache.md)
records both the benefits and the limits of this change.

For a standalone task with at most four searches and comparisons
combined, Metal omits both pending counter updates. The feature byte
stays zero until a long call records a decision. The compiler adds
the callee's bound at every call site. An eligible loop back edge or
a sum above four disables this change for the task. `dispatch_budget`
proves that adding two eligible bounds cannot exceed eight and that
a sum at most four bounds the combined actual calls. It assumes the
input bounds hold. The [four-field study](../evaluation/micro/four_fields.md)
reports the measured gains and the remaining losses to libc.

The [compiler tests](../tests/slices.py) check five search variants,
three comparison variants, nested loops, calls through earlier
procedures, worker callbacks, network modules, stream rejections
and the exported symbol kinds. The [measurements](../evaluation/micro/single_search.md)
include matched executables for tasks that repeat the search.

The [guard tests](../tests/slices.c)
exercise every lane of the second group with pending and partial
feature decisions. They check all 256 keys at both guard pages,
including pending counts zero, three, six and nine. They test hits
before, at and after the
extended prefix, including zero and 255 as keys, with a later competing
match and no storage. They also exercise all 64 group remainders at 256 bytes and around each probe threshold. They check invalid ranges, missing storage, mixed calls through the fifth eligible operation, and competing matches.

The [native tests](../tests/slices.py) compare the template and its emitted bytes, check both ends of a guarded mapping and vary alignment, length, repeated matches and the key. QEMU runs the x86-64 helper with a baseline CPU, an AVX configuration without AVX2 and an AVX2 configuration. Translation traces check which paths were reached. The harness makes the dispatch byte read-only after initialization. A separate compiler test fills task storage through the last byte and checks two call sites in each profile. These tests complement the model. Neither establishes an instruction-level refinement theorem.

### Byte copies

[ByteCopy.lean](../proofs/ByteCopy.lean) models a copy as reading the
original source for every destination byte. For any list of block sizes
with the required sum, it proves that moving the blocks in the appropriate
direction gives that result, even when the ranges overlap. For disjoint
ranges, any list of early single-byte copies at valid offsets leaves the
final result unchanged.

For large disjoint copies, `tileStep` proves that subtracting a block
of up to 16 KiB shortens the remaining prefix. `touchesFit` bounds
the early stores within that block. `disjointTail` shows that copying
a suffix first preserves the prefix's source. Combining these results,
`tiledCopy` proves that all the early stores and forward block copies
together implement one copy from the original memory. The model does
not predict page faults or timing.

A saved final vector can overlap the copied
prefix if the two together cover the destination. Separate lemmas bound
the alignment prefix, page step and final loop. For the x86-64 baseline,
`snapshot` checks the chosen widths through 256 bytes and shows that a
saved suffix completes the prefix even when the windows overlap.
`forwardTail` checks the vector count, including the exact 16-byte case.
`reverseWindow` covers the earlier descending vector loop. For AVX,
`groupOrder` establishes which side of the first aligned group holds
the saved 128-byte window. The `ends` and
`middle` prove that restoring two saved windows covers the copy, including
their intersection. `alignedGroups` bounds the last group after rounding
the interior up to a multiple of 128 bytes. `forwardLimit` proves that
the next destination lies below the saved suffix exactly while another
group remains. `sameLane` relates the low five bits of the address
difference to equal alignment modulo 32. `closeGap` proves the wrapped
distance test for checked addresses with at least 32 bytes remaining.
For overlapping spans, `closeGroup` proves the 128-byte distance test
even when the length is less than one group. The model assumes
nonwrapping addresses, valid ranges and a complete read of each block
before its first store.

The [guarded tests](../tests/slices.c) check the emitted helpers against
the original byte pattern in both directions, including one-byte shifts and copies at
the 64 KiB threshold. The x86-64 cases check the dispatch count for both
directions at every length from 32 through 767, with gaps on either
side of a full vector. The [compiler tests](../tests/slices.py) check
when the x86-64 caller supplies a [private word](../native/task/abi.md#byte-copies).
These tests connect the model to selected executions. The proof does
not cover machine instructions, the private word or page fault behavior.

### Byte comparison

[ByteOrder.lean](../proofs/ByteOrder.lean) adds 80 theorems to the [checked slice](tasks.md#checked-slice-operations) models. `locate` connects the carry from adding one to a fixed-width equality mask with the first different byte. `vector_order` proves that selecting that byte yields exactly the unsigned lexicographic sign. `word_order` proves the same property for a word packed most significant byte first. `ordered_groups` covers successive comparisons. `aligned`, `final_window` and `two_words` preserve the result across overlap with an earlier equal prefix.

The [short comparison study](../evaluation/micro/pairs.md) uses two overlapping windows. `sentinel` and `sentinel_order` justify setting the highest bit before locating a lane. `pair_order`, `pair_address` and `pair_result` prove the window order, the byte address and the final sign. `shared_extent` justifies checking a shared position against the smaller capacity. `order_byte` bounds the sum of a comparison result and a constant from 1 through 254. The models assume correct instruction decoding and mask assembly.

For [strided comparison loops](../evaluation/micro/strided.md), `stride_step` proves that one iteration stays within both inputs and the output, preserves the remaining space bound and advances without signed overflow. `prefix_width` bounds the overlapping windows. `prefix_masks` checks their mask reduction, and `prefix_last` proves that the last byte decides the order when those windows match. [Differential tests](../tests/optimized.py) cover aliasing, trap order, updated counters and rejected loop shapes. The model assumes the compiler matched the loop correctly. It does not prove the emitted machine code or register preservation.

The [adaptive comparison study](../evaluation/micro/groups.md) introduced six lemmas. `sample_count` separates the byte counters and checks the mismatch threshold. `probe_remaining` relates the shift to the remaining span. `reverse_count` checks the countdown and reset. `reverse_range` bounds each 64-byte group and proves progress toward zero. `reverse_seed` establishes the last-byte result. `reverse_group` preserves the suffix result or replaces it with the first mismatch of the current group, including overlap.

The [wider comparison study](../evaluation/micro/ranges.md) extended the range through 512 bytes. `cursor_bin` proves the bin bounds and cutoffs. `head_difference` proves that a nonzero incremented mask for the first 64 bytes yields a safe lane and decides the entire record. An equal head alone cannot decide the suffix.

The [study of changing positions](../evaluation/micro/spread.md) extended the full scan through 768 bytes. `sample_offset` checks the subtraction of low pointer words, including wraparound. `retry_rank` bounds retries by assigning a prefix attempt one more step than a full attempt with the same number of records left. This assumes that a matching prefix triggers at most one further pass before any write, and that a completed iteration advances by one record. `reverse_count` covers all three reload values. These are local proofs. The [executable tests](../tests/optimized.py) cover widths 127 through 1025, both sides of the admission thresholds, repeated switches between scans and a retry whose output changes the next record.

The [short prefix study](../evaluation/micro/short_masks.md) extends the prefix paths through 1024 bytes. `first_padded` preserves an unequal prefix's first mismatch under common padding. `compact_equal` and `compact_mask` show that adding eight equal lanes to 24 real bytes preserves equality and selects a real lane on a mismatch. `sample_ready` distinguishes a retry from an initial sample. `wide_cooldown` proves the two-result threshold after an isolated miss. `hint_position` bounds the address eight strides ahead under the loop's admission checks. These results assume the [register contract](../native/task/abi.md#byte-comparison). They give no guarantee about cache behavior or timing.

The [suffix comparison study](../evaluation/micro/suffix_retry.md) reuses a matching 64-byte prefix. `suffix_range` shows that the reverse scan ends in the first 64 bytes after at most eleven groups. `suffix_order` proves that comparing the remainder from any start within that equal prefix or at its end preserves the checked end and the lexicographic result. `suffix_flag` checks how the returned order byte records equality. `close_budget` proves the countdown stays positive after a second close miss. These proofs cover local steps. Connecting them to the full emitted instruction sequence remains open.

The [selected word study](../evaluation/micro/selected_word.md) replaces the padded 24-byte comparison in the compact loop. `word_lane` preserves the carry beyond a full equality mask. `word_select` proves the 32-bit increment cannot wrap, clearing the three low bits selects a complete word, and a tie certifies all 24 bytes. `word_result` proves that an unequal word gives the full lexicographic sign. `word_hint` checks the original 16-stride lookahead.

For the [two endpoint hints](../evaluation/micro/prefix_hints.md), `prefix_hints` checks the hoisted subtraction and both addresses for any lookahead of up to 256 strides. `prefix_limit` proves the exact cutoff even with a partial final stride. It covers both the earlier 24-stride lookahead and the [16 strides](../evaluation/micro/lookahead_results.md). `prefix_lines` proves that every byte of the possible 24-byte prefix lies in a 64-byte line containing its first or last byte. These proofs model the selection and arithmetic. Machine code and cache behavior still require separate checks.

The [split prefix study](../evaluation/micro/split_results.md) keeps the first hint 16 strides ahead. On selected alignments it reads two 16-byte prefixes five strides ahead to choose the second hint. `split_range` bounds the reads, hint addresses and 32-bit displacement. `split_lines` characterizes the alignment test and shows why it holds across a stride divisible by 64. `split_mask` connects unsigned carry to inequality of those prefixes. The real comparison must read the inputs again because an intervening output can change them. [Compiler tests](../tests/optimized.py) exercise such an overwrite.

`pair_lanes` and `probe_correct` cover paired vectors and the decision to skip an equal window. `windows` and `edges_correct` cover lengths 129 through 320, including a 64-byte middle check when the first and last 128 bytes leave a gap. For longer slices, `bulk` proves that restarting on a 64-byte boundary inside the equal prefix preserves the answer.

`word_flags` proves that the greater-than bit minus the borrow gives the
unsigned comparison sign. `short_words` covers the overlapping scalar windows for lengths two
through seven. `narrow_restart` proves that aligning the right operand
of an SSE2 comparison revisits only an equal prefix, leaves room for
a complete group and preserves the ordering. `bulk_suffix` covers
the transition from the last complete AVX2 group to the suffix,
including when the group ends exactly at the start of the suffix.

`prefix_windows` checks the SSE2 choices through 128 bytes.
`residue_window` proves that the final window following the aligned
loop revisits at most 31 bytes. `sse_suffix` proves that an ordered
sequence of 16-byte comparisons in either window ends at the checked
boundary and preserves lexicographic order when the earlier prefix
is equal.

`narrow_batch` checks all three 64-byte groups against the last
legal triple start and connects that bound to the final single groups.
`before_probe` bounds the 21 triples before CPU detection on a first
long comparison. `probe_restart` proves that restarting at the last
equal group preserves the prefix, the end and the comparison result.

The [current comparison](../evaluation/micro/triple.md) shifts by a
fixed amount after a matching prefix. `screen_plan` checks both loop
counts, the 256 and 4,032 byte shifts, the remaining length and the
aligned SSE2 and AVX restart positions. `screen_result` proves that a
restart between the shifted base and the first unchecked byte preserves
lexicographic order. These lemmas assume equal prefixes and model
offsets. They do not verify instruction decoding or CPU feature
detection. Guard tests vary all 16 alignments, the first unequal
byte on either side of the new boundary, and pending decisions.

`narrow_retry` proves that four ordered vectors in the first differing
group recover the lexicographic order of the entire slice. This
also covers an unequal second prefix group starting at byte 64. Protected
x86 tests vary the first mismatch and the feature state at every length
within 16 bytes of the 128 KiB first-call detection threshold.

`all_bits` proves that OR of eight 256-bit XOR results is zero
exactly when all eight vector pairs match. `avx_start` and `avx_group`
bound the aligned start, the eight loads per operand, the advance
and the return to SSE2. `avx_retry` proves that rechecking the
first differing group as four ordered blocks preserves the result.
The x86 tests vary the remainder through 255 bytes starting at
8 KiB, change a low bit at every position of a group and follow
a partial feature decision with both search and comparison.

The [guard harness](../tests/slices.c) compares both ways around inaccessible page boundaries for every length from 194 through 833 and every possible first mismatch. Later differences can have the opposite sign. For lengths 16 through 385 the harness repeats each mismatch and equality with an empty, prefilled or absent feature cache. The forced baseline also sweeps all 16 relative alignments at both guard edges for selected lengths through 4,097. Read-only pages cover all 4,096 pairs of offsets modulo 64, with separate buffers, coincident pointers and overlap in both directions. The [compiler tests](../tests/slices.py) also vary the order of the search and comparison call sites, require one shared dispatch byte, and check the fallback for full storage. Native tests check the assembled helpers. The proofs model equality masks and byte order and assume correctly decoded operands and instructions.

## Stable record sorting

[Radix.lean](../proofs/Radix.lean) models each record as an unsigned word and a separate identity. Its 28 theorems cover the [sort](tasks.md#stable-record-sorting) for lists of arbitrary length. `Correct` requires a permutation, nondecreasing keys and an unchanged subsequence for every key. This last condition preserves the order of even byte-identical records.

`guard` relates the two capacity checks to the byte ranges. `cursor` places a record after all smaller buckets and all earlier records in its own bucket. `in_bounds` bounds that position. `fast_sort` proves the same specification when the mask comes from two groups of records, each reduced by OR of differences from a reference word. A zero byte skips a pass only when the corresponding digit is constant. `copy` and `reverse` cover the ordered shortcuts. Reversal requires strict decrease.

The model assumes correct decoding, word operations and storage. It does not prove the instruction sequences or compiler. [Differential tests](../tests/radix.py) exercise 4,122 cases per profile and target, checking the full result, untouched bytes, work records, failure atomicity and access rules. The [protected-page tests](../tests/slices.c) run the emitted helpers against both edges of inaccessible memory for all eight widths. They cover zero to 35 records, odd tails, both ordered shortcuts, ties and invalid calls with inaccessible pointers. [Larger inputs](../evaluation/micro/candidate.md#stable-sort-by-key-pattern) run through the same public CPU task. Run `make micro-test` to replay the model, audit its axioms and test the emitted code.

## Packed CPU operations

[Micro.lean](../proofs/Micro.lean) uses 64-bit words and mathematical integers. `every_sum` follows a list of arbitrary length, including a prefix that overflows before a later cancellation. `four_digits` and `eight_digits` account for carries between lanes. `parse_four` allows arbitrary following bytes. `parse_eight` checks the full decimal reduction. `entry_bytes` proves the map reply representation and `extent` bounds the last overlapping store. These arithmetic results assume the relevant inputs and bounds. Compiler correctness and the full control flow remain separate obligations.

[Probing.lean](../proofs/Probing.lean) models the map separately from the reply bytes. Its `program` theorem starts with an empty table and any list of sixteen-byte records fitting in 1 MiB. At most eight doublings of the 512 starting slots suffice. The table has a free slot at every insertion and query. Probing stays within the table and returns the value of the last matching record, including a stored zero, or an empty slot. The proof covers arbitrary collisions. `first_mask` and `step_mask` show that masking by the capacity minus one visits those slots in order. The model uses natural numbers and optional entries. The compiler, actual loads and stores, and decoding remain outside this proof.

[Map32.lean](../proofs/Map32.lean) adds 22 theorems about the [bounded map](tasks.md#bounded-maps) representation. `word` recovers both 32-bit fields. `empty` distinguishes a stored pair of zeros from a vacant slot using one tag for the entire table. `insert` combines last-write-wins lookup, reachability, the tag, untouched inactive slots and the exact change in count. `exhausted` characterizes a full unsuccessful probe. `cleared` explains why resetting the old active range also works when the next range is larger.

The `packed_lookup` theorem starts from the packed rows and tag. Given the representation invariants, it returns exactly the specified value or absence for every key. `no_slot` proves a probe fails to find a usable slot precisely when the table is full and the key is absent. `store` shows how changing one packed word and the tag affects every subsequent lookup and the count. `reset` proves that after clearing, every query misses at any new capacity. The emitted instructions are tested separately.

[MapRows.lean](../proofs/MapRows.lean) adds 14 theorems. The model checks four-byte access and little-endian encoding, then compares the last-record bound with the signed multiplication guard on x86-64 and the two product halves on AArch64. These equivalences assume nonnegative arguments and a buffer smaller than 2^63 bytes. Every record in a valid range fits. For any valid initial map and sequence of 32-bit pairs, `batch` proves that the final map models the ordered updates in the successful prefix. A nonempty remainder starts with an absent key in a full map. The count, tag and lookup invariants survive either outcome. The `checked` theorem starts from a byte buffer and a strided range. It relates the decoded records to all three results. Success applies every pair, error 22 leaves the original state intact, and error 28 preserves the successful prefix. The theorem covers the model after signed argument validation. It does not verify the generated machine code.

[DirectMap.lean](../proofs/DirectMap.lean) adds 57 theorems. For [repeated second keys](../evaluation/micro/map_column.md), `repeatColumn` proves that writing a new five-byte reply over the low three bytes of a copied tail preserves the second reply. `repeatStep` checks the row stride, buffer bounds and signed counter range. For the [tagged pair study](../evaluation/micro/map_tag_pair.md), `tagPair` proves that removing a tag at offset two or three leaves the other offset followed by four. Both indices stay distinct from each other and the tag after wrapping. In the [wrapped lane study](../evaluation/micro/map_lanes.md), `clearPair` proves the 32-bit mask clears exactly the low pair. For seven remaining lanes, `wrappedLane` proves that the bounded scan of the cleared mask returns the next candidate index or eight. These lemmas assume the lane encoding. Guarded tests check the assembly on both architectures. With a live zero tag, `nearHit` bounds the predicted index and proves that a matching key returns the specified value. For a nonzero query, `neighborReply` permits a prefix of occupied mismatches and the tagged slot before a matching or vacant slot. The proof assumes this prefix follows the probe route. The [wrap study](../evaluation/micro/map_wrap.md) tests the x86-64 third probe across a live tag. The [distance study](../evaluation/micro/map_distance.md) extends that prefix through a fourth eligible key when the first three physical slots contain two occupied mismatches and the tag. Guarded tests vary the tag through all eight positions and check hits, misses and a fifth key. The model assumes the probe order and does not verify the assembly. On writes, checking one slot beyond the tag uses the exact nonzero match required by `replacement`. Guarded tests exercise the emitted code, including failed insertions after successful replacements. `taggedReplace` shows that the stored zero index permits replacing its payload without changing the count or tag. The [tagged map comparison](../evaluation/micro/map_tag.md) covers both callers. `shortSpan` proves that adding four to the signed eight-slot threshold admits exactly the positions with at least four slots left. The [probe study](../evaluation/micro/map_near.md) records output checks and performance for both callers. A cleared displacement flag implies every live key is at home. For any valid map, `replacement` proves that a guessed slot holding the same nonzero key agrees with a full search and preserves the tag and count. The proof follows single inserts, replacements and whole batches through the first failure. `correct` equates the one-slot answer and the general probe with the same specification. The storage limit keeps the count within its low 32 bits. `mask` proves that retaining the low 32 bits of any 64-bit word implements the mask. `fields` proves that the signed right shift and mask recover the tag and value for every hit or miss. `skip` justifies skipping stores for a pair of misses in a fresh zeroed buffer. Instruction selection is checked separately.

For a packed lookup mask, `lane` proves that dividing the first set bit
index by two selects the first candidate. It also handles a zero mask by
returning the list length. Outside the tagged slot, `candidate` proves
that an equal or zero key is exactly the scalar stopping condition.
`candidateReply` proves that the key test and high word encode the
specified answer there. Guarded tests move key zero through every lane
with zero and nonzero payloads and check all start positions at wrap.

For displaced batch lookups, `spanHome`, `spanAdvance` and `spanIndex`
relate the two consecutive ranges to the original circular probe order.
`spanEnd` checks that the first range ends at capacity and the second
ends after one full cycle. `spanLimit` checks the signed 32-bit comparison
against the last eight-slot start, including a negative limit, and the
addition that recovers the end. `reserveFour` covers the prior writer.
`reserveEight` checks the remaining count and the 32-bit subtraction
before the current writer enters an eight-slot group.

While all keys are at home, `writerTag` shows that negating the
decremented tag produces the threshold for accepting a matching low
word. `writerDelta` distinguishes a new key, a replacement and a row
that requires a full search. For each accepted row, `writerCommit`
proves the first slot, count and tag agree with ordinary insertion
and that all keys stay at home. The same result applies to either
row of an unrolled iteration. These are properties of the model.
The [writer tests](../tests/maps.c) compare all table bytes with scalar
insertion across 1,020 guarded layouts per target, including the
completed prefix on a full table.

For scalar queries, `taggedIndex` and `zeroLookup` show when a tag
identifies the value for key zero. Under the storage limit, `tagSign`
proves that decrementing the tag produces a negative signed 32-bit
index exactly on a miss. For any nonzero key, `scalarStop` justifies
continuing past a tagged slot even if its low word is zero.

For a batch with two keys per row, `pairStride` relates the flat pair
index to both the eight-byte input read and ten-byte output write.
`splitHome` proves that the tag threshold and separate low and high
fields give the specified answer when every key is at home. This
includes key zero with a zero payload. `sameReply` shows that equality
of the two packed query words permits reusing the same ten bytes
across a row boundary. The [guarded native tests](../tests/maps.c)
exercise both the original row layout and the strided reader, including
an unaligned source and a destination ending at an inaccessible page.

The earlier two-slot reader has proofs of order and bounds in
`pairOrder`, `pairProbe` and `pairBound`. For the current x86-64 scalar
lookup, `scalarGroup` checks the signed four-slot limit and the index
advance. `signLane` proves that scanning one bit per lane selects the first
candidate, or the width if no bits are set. `retryCandidate` proves that
retrying there preserves the first stopping slot even if a candidate can
be skipped, as happens with a tagged zero. These are model properties.
[Guarded tests](../tests/maps.c) exercise the called and inlined x86-64
probes, including a caller-supplied fallback, across partial and full
tables. The [scalar comparison](../evaluation/micro/map_quads.md)
records both timing modes and a rerun of the earlier regressions.
The [two-probe study](../evaluation/micro/map_probe.md) moves the four-slot
scan one slot earlier. After the first increment, `pairBound` justifies
wrapping directly when the index reaches the exclusive end.
For an untagged candidate reached by the probe, `scalarCandidate`
justifies [selecting the payload or fallback](../evaluation/micro/map_resolve.md)
using the key comparison alone. Tests also
check signed 64-bit fallbacks and unsigned payloads at the last slot.

For [widening batch probes](../evaluation/micro/map_front.md), `frontReply`
proves the five-byte reply given the first equal or vacant slot on an
untagged route. This includes zero queries and values. The proof assumes
the selected lane and route prefix. Guarded native cases check the
vector loads, bit masks and cursor positions across both retries.

For [small batch maps](../evaluation/micro/map_compact.md), `compactWindow`
shows that a prefix of the circular route has distinct in-range indices.
Given distinct live indices, `compactReply` proves that matching the
header count suffices for the copied entries to answer every key.
`compactOffset` bounds the payload or miss load given the selected
lane. The model assumes correct lane selection. Guarded tests cover
both sides of the entry and row cutoffs, missing zero, zero payloads,
gaps, wraparound, repeated prefixes and incomplete copies.

`highSigned` and `highUnsigned` identify a 64-bit shift right by 32 with
sign extension or zero extension of the high word. `highFrame` combines
these identities with the signed displacement check. For a complete frame
read on little-endian x86-64, the compiler can read four bytes at the
original displacement plus four. A displacement that would overflow
keeps the original sequence. When the complete left operand is a signed
32-bit constant, `highArithmetic` bounds its sum and product with either
extension inside signed 64-bit range. `highImmediate` checks the signed
8-bit and 32-bit immediate choices. The optimized x86-64 path can then
use LEA or IMUL without an overflow branch. Wider constants, different
shift counts and other operations keep their own checks. The
[high-word comparison](../evaluation/micro/high_math.md) separates
machine-code size and instruction counts from elapsed time.

`narrowLoad` and `narrowMask` prove that a zero-extended load or a mask
below 2^32 yields the same value after truncation and zero extension.
The compiler uses this fact only for complete recognized expressions.
For an immediate load after adding a nonnegative signed byte to a frame
value, [`indexGuard`](../proofs/Optimized.lean) shows that the unsigned
bounds check also rejects signed overflow. The same argument applies
to a [narrow store](../evaluation/micro/store_offset.md) only when
its value consists of a nontrapping, effect-free masked frame read.
A store with an effectful value keeps the earlier overflow check
before evaluating the value. These proofs cover value
ranges and lookup semantics. [Executable tests](../tests/direct_map.py)
check instruction selection, failure order and fallback evaluation.

For paired queries on a map without displacement, `presence` relates the
stored low half and zero tag to the abstract lookup. `threshold` proves
that the tag is at most one and justifies the unsigned key check.
`untouchedPair` shows that two misses can leave ten destination bytes
unchanged when the 64-bit and 16-bit reads jointly contain no set bit.
The [guarded tests](../tests/maps.c) vary each stale byte and the
position of the first hit. They also use a read-only x86-64 output page
for a zero-filled span. These claims assume a valid table, checked
ranges and stable inputs.

[Native tests](../tests/direct_map.py) exercise collisions across the end of the table, replacements, key zero and resets. In each profile on both targets they also check 16,768 field and shift results and 12 invalid shift counts. The optimizer matches the complete literal operand before shortening a low-half mask or a right shift with a valid constant count.

The [batch tests](../tests/map_rows.py) compare 4,096 batches per target and profile to an independent dictionary, including 481 invalid ranges and 1,394 full-table failures. They check 32 queries per batch, the error code and the distinct count. Guard pages check that the native helper stops before an inaccessible record after a failure.

The [differential test](../tests/maps.py) compares 8,192 mixed operations per target and profile with a dictionary, including replacement, reset, invalid operands and collisions. It also checks borrowing, argument order and the [example](../examples/count32.kn). The [native harness](../tests/maps.c) checks the emitted helpers against protected memory at 13 capacities from 1 through 4,096.

[Decimal.lean](../proofs/Decimal.lean) contains 22 theorems about [signed decimal fields](tasks.md#decimal-fields). `short_decode` proves that directly applying the sign gives the signed value for fields of up to seven digits. `covered` shows that the two loads see every byte. `halves` accounts for the overlap exactly once. `stages` checks the intermediate lane sizes and the value of an eight-digit reduction. `packed` relates both halves and any scalar prefix to decimal positional notation. `correct` compares the modeled parser with an ASCII specification for every remaining byte sequence and either sign, including syntax and overflow errors. `bitcasts` checks both interpretations of any 64-bit word. The model takes the sign as input. Sign recognition, lowering and native execution are tested separately.

The [differential suite](../tests/decimal_fields.py) compares 79,004 fields per profile and architecture against a regular expression and Python integers. It substitutes every possible byte at each digit position for ten widths, tests both signed limits and checks 8,192 bit patterns. The [native harness](../tests/slices.c) places fields of all permitted lengths against both edges of protected memory.

[FieldStream.lean](../proofs/FieldStream.lean) adds 19 theorems for [terminated fields](tasks.md#decimal-streams). They cover the per-lane grammar and carry bits, load and mask bounds, the padded reduction, ASCII ordering and the three-part limit test. Given the split fields and signs, `refines` and `first_error` relate ordered decoding to the individual field specification. `atomic` and `success` characterize the modeled buffer update. Splitting actual bytes, counting the mask bits, preserving disjointness during code generation and executing the instructions remain outside this model.

[Stream tests](../tests/field_streams.py) compare the entire output allocation with a regular expression and Python integers for 11,306 inputs per profile and target. They include all separator bytes, unaligned destinations, mixed lengths, malformed tails and insufficient capacity. The [guard-page harness](../tests/slices.c) exercises the exact helper bytes embedded in both compiler profiles.

Run `make micro-test` to check the [theorem and axiom inventory](../tests/micro_candidate.py), replay all eleven modules in the Lean kernel and test the [Metal operations](../evaluation/micro/candidate.md) on both targets. AArch64 uses QEMU.

## Inspect a result

```sh
./metal smt examples/sum.kn > build/sum.smt2
.venv/bin/z3 -in < build/sum.smt2
./metal build examples/sum.kn -o build/sum
readelf -l build/sum
objdump -D -b binary -mi386:x86-64 -Mintel --start-address=176 build/sum
./build/sum
```

For this sum, each solver query should be unsatisfiable. Other programs can include satisfiability queries for explicit input requirements. Inspect the query before treating a `sat` answer as failure.

For the sum example, the first 139 bytes of generated code at file offset 176 include a 24-byte frame, a comparison against the saved count, an accumulator update and a backward branch. The executable prints `5050`.

# Foundations, LAW-001 through LAW-006

[The executable Metal Lang example](foundations.kn), [the Lean definitions](Foundations.lean)
and [the replay controls](../tests/foundations.py) exercise six public v0.1
specifications. All six acceptance statuses remain `NOT_RUN`. The concurrency
model has no corresponding safe parallel task implementation yet.

## Reproduce

Run these commands from the project root. Build the existing Metal Lang compilers
first. The replay used Lean 4.34.0 with its bundled leanchecker, the local Z3
binary, an x86-64 Linux host and QEMU user mode for AArch64.

```sh
lean -j1 -t0 proofs/Foundations.lean
./metallang check proofs/foundations.kn
python3 -B tests/foundations.py --out build/foundations-replay
```

Omit `--out` to use a temporary directory. A persistent output must be new.
If the original contract is elsewhere, supply
`--contract /path/to/formal_laws.md`. The harness checks the entire file
against SHA-256 `34cc848bfa33cce2ec761c99fb9c6e7d93e0f80265d848fea8ad6fe86968e8c3`.
Section digests cover the byte spans from each heading up to the newline
before the next heading. The shared interpretation remains part of the
whole contract.

The resulting evidence.json records tool and input digests, symbols,
theorem names, axiom reports, flags, artifact hashes, inputs, expected
outputs, actual outputs and rejected cases. The output directory retains
the executables, generated checks, SMT queries and replies, Lean modules,
statement log and replay logs. Hashes assume SHA-256 collision resistance
and a trustworthy capture process. This is a local reproducibility record.
It has no independent signature or protected acceptance policy.

## Run the example

Pass three integers to the generated binary. Operation 0 computes the
midpoint of nonnegative ordered endpoints. Operation 1 validates an index
against a length. Operation 2 reads index a from the array [b,23,47,89]
after moving it into the reader. Operation 3 adds two unsigned bytes and
operation 4 adds two nonnegative signed-64 values as unsigned 63-bit
numbers. Negative one indicates an invalid index or addition overflow.
Negative two indicates a rejected argument or selector.

```sh
build/foundations-replay/x86_64 0 9223372036854775806 9223372036854775807
build/foundations-replay/x86_64 1 0 0
build/foundations-replay/x86_64 2 1 11
build/foundations-replay/x86_64 3 255 1
```

These print 9223372036854775806, -1, 23 and -1 respectively. Metal Lang runs
six additional external laws in strict mode against the public dispatcher.
The harness requires an exact sequence of satisfiability and refutation
results. Some queries must be satisfiable to establish nonempty domains
and sensitivity to a changed main function. The compiler still trusts Z3
and the generated formulas. Replaying the same solver does not establish
their independent soundness.

## Proof boundaries

| Law | Checked facts | Remaining connection |
| --- | --- | --- |
| LAW-001 | `law001` proves successor inequality for all Lean naturals with no axioms. Metal Lang checks `successor_differs` and `successor_fixed` over unbounded nonnegative mathematical integers. | The interpretation of Metal Lang nat as nonnegative SMT Int and its translation are trusted. Recursive calls, admissions and false laws have rejection controls. |
| LAW-002 | `law002` proves the exact floor midpoint and each intermediate bound for arbitrary positive width. `law002_reversed` proves rejection of reversed endpoints in the reference. | The Metal Lang path uses nonnegative i64 operands through 2^63 minus one. The dispatcher checks ordering before calling midpoint. |
| LAW-003 | `makeIndex` constructs an index tied to a list. `law003_create`, `law003_failure`, `law003_empty` and `law003_access` prove both result directions, zero-length exclusion and exact access. Metal Lang verifies the integer constructor and a reader for arbitrary four-element contents. | Metal Lang returns an integer, then checks it in its own access context. The Lean dependent type is stronger. The full compiler and all sequence operations remain outside this argument. |
| LAW-004 | `law004` proves overflow equivalence and the exact success value for every unsigned width. `law004_encoding` relates the result to the -1 encoding. The subtraction test uses b at most top. | The Metal Lang helper handles 8 and 63 bits through the example CLI. There is one pure build profile. No separate debug versus optimized check or universal lowering theorem follows. |
| LAW-005 | `law005` derives allocation, generation, live owner, actor, bounds, alignment, exact initialized read or exact write update for successful word accesses. The move, release and reuse theorems exclude stale authority even at a recycled address. | The model assumes authentic permits, fresh generations, correctly mapped storage, mathematical addresses and eight-byte aligned slots. It has no temporary loans, foreign accesses or resource exhaustion. Metal Lang controls cover initialized immutable arrays, moves and raw boundary rejection. General runtime soundness remains open. |
| LAW-006 | `law006` orders each conflicting pair of overlapping word accesses under a common phase policy. A slot has one exclusive owner or is shared read-only. Each actor has unique sequence numbers inside each phase. A completion barrier separates phases. | The model assumes barrier semantics and excludes all atomics and external actors. Metal Lang rejects unsupported mutation, spawn and atomic forms. This cannot satisfy SAF-011 or demonstrate synchronization on a real concurrent runtime. |

Lean imports Init and prints the axiom dependencies of all 15 named
theorems. They use at most propositional extensionality and quotient
soundness. The replay rejects other axiom dependencies and runs the bundled
kernel checker on the two compiled proof modules. The four negative model
controls reject a stale dependent index, two unauthorized writes and an
uninitialized read. These checks are separate from rejection by Metal Lang.

## Binding the two arithmetic bodies

The replay extracts complete function bodies at the following half-open
file offsets, in decimal. Lean constructs their layouts using the same
`Expr` terms as the arithmetic proofs, then checks literal equality by
reduction. Each target has one modified addition and one modified signed
comparison that must fail equality. A layout change requires fresh review.

| Function | x86-64 bytes | AArch64 bytes |
| --- | --- | --- |
| midpoint | [176,243) | [176,292) |
| checked_add | [538,637) | [768,940) |

x86-64 uses byte units. AArch64 uses little-endian 32-bit instruction
words. Argument offsets count eight-byte words from rbp or x29. For
midpoint, slots 2 and 3 hold hi and lo. For checked_add, slots 2, 3 and
4 hold b, a and top. The model assumes the frame and temporary stack are
valid, binary operations restore the saved left operand, signed division
of a nonnegative difference by two rounds down, and the signed comparison
and forward branches choose the specified arm. All successful results and
intermediates must fit the signed carrier.

The equality checks bind these specific instruction sequences to a reviewed
layout. They rely on instruction meanings, region selection, Python extraction,
the loader, calling convention, input dispatch and OS. There is no formal
ISA semantics or proof of complete ELF execution here. The 70 public
execution controls per target include extreme inputs, invalid indices and
reversed endpoints. AArch64 execution is emulated. No private or scored
cases are generated or read.

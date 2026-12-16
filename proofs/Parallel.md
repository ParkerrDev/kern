# One process per predicate

[Parallel.lean](Parallel.lean) models the pure `both` expression in [parallel.kn](../examples/parallel.kn). The [public runner](../tests/parallel_proofs.py) also links the memory model to [Foundations.law006](Foundations.lean) and checks the example's emitted function bodies on both compiler targets. LAW-006 and SAF-011 remain `NOT_RUN` for acceptance.

## Reproduce

Use Linux x86-64, Lean 4.34.0 (commit `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`), the bundled `leanchecker`, Z3, the cross-build tools and `qemu-aarch64-static`. The environment must let the executable create and wait for a child.

```sh
make metallang metallang-cross solver
lean -j1 -t0 -DwarningAsError=true proofs/Parallel.lean
python3 -B tests/parallel_proofs.py --out build/parallel-replay
```

Use a new destination, or omit `--out` for an ephemeral run. The receipt records SHA-256 digests of the source, proof modules, checked tools, dependency files and executable images, the block bytes, all observed values, exact flags and diagnostics. To require the original v0.1 formal laws, supply `--contract /path/to/formal_laws.md`. Without this option the harness checks the extracted file when available. If unavailable, it records the expected section digest and `contract_available=false`. The local digests assume collision resistance and a trusted checkout. They do not authenticate the evidence.

## Authority and order

[The compiler](../src/parallel.s) requires explicit `--parallel` authorization and one unconditional split in pure `main`. It rejects I/O and raw mode together with this feature. Both Boolean operands are verified under their surrounding context. A fact returned by one operand cannot justify a possibly failing operation in the other. Initial state contains the same immutable limits for both predicates.

In the model, every event has a phase, process, local operation index, logical address space, byte interval and access mode. Phase 0 precedes the split. The child evaluates the left predicate in phase 1 while the parent evaluates the right. A successful join permits phase 2 in the parent. The model imposes no order between the two phase 1 processes. Within a process it uses the order of operations.

* `issued_authorized` derives authority for any operation in any such schedule. Operations read the common image or read and write their own private data. Shared writes, access to another process's private region and atomic operations have no legal primitive. `reject_image_write`, `reject_other_space` and `reject_atomic` express these exclusions.
* `law006` orders every distinct conflicting pair of overlapping byte intervals. `snapshots_exclude_conflict` excludes conflict between processes. The generated `Bridge.lean` separately projects the entire image and the two private spaces into three conservative slots. It proves preservation of authorization, conflicts, point identity and order, then applies the original `Foundations.law006`. Collapsing a space into one slot may introduce extra apparent overlaps. It cannot remove a genuine overlap.
* `snapshot` proves that an arbitrary list of writes through one view leaves the other view unchanged. In this example the first child argument push and the parent's saved PID both address frame base minus 32. `push_collision` checks the two stores at this numeric address in distinct logical spaces. It models those events specifically, without deriving a complete memory trace from all machine instructions.

## Completion protocol

The runtime requests Linux `clone` with flags 17, leaving shared address space, shared descriptor table, shared signal handlers and thread group flags clear. The child exits with 48 or 49. The parent waits for the exact positive PID using a private word for the status. It subtracts `0x3000` modulo 32 bits and accepts only 0 or `0x100` before shifting and masking with the right predicate. Clone, wait or tag failure takes the status 74 path. Operands that fail independently may terminate their process before a join.

`joined_iff` characterizes all accepted pairs of return PID and 32-bit status, including the case where the right predicate is false. `successful_join` also requires a positive saved PID and an available right result. `signal_rejected` excludes any nonzero low status byte. `after_join` prevents a successful continuation after a failed join. `eager` and `mask_spec` prove Boolean agreement on both targets. `accepted` and `past_end` prove the example's two input laws for arbitrary mathematical integers under normal execution. The native interface admits signed 64-bit inputs only.

## Evidence and assumptions

The runner checks the immutable example, [x86-64 assembly](../src/parallel.s), [AArch64 template](../native/aarch64/templates.s), foundation proof and emitted SMT script against pinned digests. It replays the four expected solver replies separately. It checks each executable's RX segment and non-executable stack flags. Lean checks the complete example bodies at ELF bytes [176,627) on x86-64 and [176,800) on AArch64. The layouts include the range helper, initialization, clone, both calls, tagged exit, saved PID, wait logic and returned integer. `fields` reads syscall constants, tag values, the error code and branch destinations from these layouts. `bound_join` relates the extracted wait constants to the protocol, and `bound_example` derives the range result under the stated call and instruction semantics.

The harness replays four modules, including 35 named model theorems, five bridge theorems and eight image or execution bindings. The axiom inventory permits only `propext` and `Quot.sound`. Each target runs 64 signed input pairs and seven compiler rejection cases. Assignment and atomic syntax are absent in this subset. Their diagnostic checks show this absence. The move and division checks exercise implemented restrictions. Fifteen invalid Lean claims must be refuted, including altered clone flags, branch displacement, exit tag, wait bias, invalid statuses and forbidden permissions. The mutated instruction data is never executed.

The proof assumes the compiler enforces the restricted operation vocabulary, generates canonical Boolean values and preserves the private stack, call and frame conventions. It assumes coherent private process snapshots, immutable shared mappings, a stable unmodified loaded image, the stated Linux syscall ABI, correct PID and exit-status delivery and no external mutation by foreign code, signal handlers or debuggers. A valid tag establishes a two-valued exit code, not the provenance of a computation under arbitrary interference. The interface gives no authority to use inherited descriptors during predicate evaluation. Kernel-internal storage, external observers and process side channels are outside this model.

The checker trusts Lean's kernel, these definitions, interpretation of the instruction groups, the OS, CPU and measurement harness. AArch64 execution here is emulated. The byte comparisons cover one program and omit the argument parser, output stub and loader. They do not prove the whole compiler, an ISA operational semantics, physical memory isolation, guaranteed child cleanup after abnormal termination, scheduling fairness, progress or performance.

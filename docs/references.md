# Implementation references

These sources informed the design. The LLVM repository supplies Clang for both C and C++. Metal Lang builds independently of every project listed here.

| Source studied | Revision | Design connection |
| --- | --- | --- |
| [Rust](https://github.com/rust-lang/rust/blob/8f1368f4836a330b160b483dbf2ee8dcc82e7786/library/core/src/num/int_macros.rs) | `8f1368f4836a` | Checked addition and explicit failure. Metal Lang proves range obligations before publication. |
| [C and C++ via Clang](https://github.com/llvm/llvm-project/blob/3d120df24235dc94a60571db8905b414fdbb0196/clang/lib/CodeGen/CGExprScalar.cpp) | `3d120df24235` | `EmitOverflowCheckedBinOp` selects signed or unsigned overflow intrinsics. Metal Lang emits its own guards. |
| [C and C++ via GCC](https://gcc.gnu.org/git/?p=gcc.git;a=blob;f=gcc/internal-fn.cc;hb=1a7d04ec5e304b89a05cb324f8596b47538a06e8) | `1a7d04ec5e30` | `expand_addsub_overflow` distinguishes operand modes and a separate error path. |
| [Zig](https://codeberg.org/ziglang/zig/src/commit/acc94da02774b5e79670d8123a6dce3cd262476e/doc/langref/addWithOverflow_builtin.zig) | `acc94da02774` | Explicit overflow feedback. Metal Lang uses status codes for runtime fault classes and keeps overflow rejection at build time. |
| [Mojo](https://github.com/modular/modular/blob/83397341b85f8cdef2a9770f47b7a42aeb239a2b/Mojo/docs/site/manual/interop/safety.mdx) | `83397341b85f` | Interop safety and limits of signature checks. Raw calls remain outside proof contexts. |
| [Bend](https://github.com/bendlang/bend/blob/7b935ffd1cffe595afd281d78acb24c4d77b9496/demos/app_win_is_bug_2d/PROOF.bend) | `7b935ffd1cff` | Separation of program, laws and proof. Metal Lang challenges the independent specification as well as the implementation. |
| [Lean](https://github.com/leanprover/lean4/blob/1382035de9691d28d2811becb1fe5542b28411bc/src/Init/Data/Fin/OverflowAware.lean) | `1382035de969` | An overflow-aware operation and separate lemmas for success and failure. Metal Lang records agreement, disagreement and common faults separately. |
| [Go](https://github.com/golang/go/blob/8b66a5f5102d116d51deb9fcf0619e908ec192ac/src/hash/crc32/crc32.go) | `8b66a5f5102d` | Castagnoli polynomial and reversed representation. Metal Lang shares one assembly macro across writer, startup and audit. |
| [Zero](https://github.com/vercel-labs/zerolang/blob/7e1a64d27cc37671df31c6370890bce86f5135e1/conformance/native/pass/direct-checksum-helpers.0) | `7e1a64d27cc3` | Explicit checksum conformance cases and negative tests. Metal Lang tests bit damage independently from signing. |
| [CPython](https://github.com/python/cpython/blob/a9b5de416677952acc3539808c727c40569fd02c/Lib/statistics.py) | `a9b5de416677` | Median as an order statistic. Three inputs need only integer comparisons, without summation or averaging. |
| [HolyC community mirror](https://github.com/cia-foundation/TempleOS/blob/c26482bb6ad3f80106d28504ec5db3c6a360732c/Compiler/Asm.HC) | `c26482bb6ad3` | TempleOS assembler operand parsing. Metal Lang limits supported textual instructions and identifies arbitrary bytes explicitly. |

The [official TempleOS archive](https://templeos.org/Downloads/TempleOS.ISO) matched the supplied receipt at 17,350,656 bytes with SHA-256 `5d0fc944e5d89c155c0fc17c148646715bc1db6fa5750c0b913772cfec19ba26`. The ISO was read as data only. The source link above is a separate mirror. Equivalence to the archive's compressed compiler files remains unverified.

The [Blood site](https://blood-lang.org/) links to [anomalyco/blood](https://github.com/anomalyco/blood/tree/16bcbeefbb553d971d6462f554e00de412a9af95). A [second inspection](https://github.com/anomalyco/blood/tree/5a34411bb54248d821159028fedd37de91f726ec) on 2026-12-13 found the README, license, security policy and GitHub configuration. We could run the [five released tools](../evaluation/cli/README.md). Compiler and source token comparisons still require the compiler and matching submissions. The original acquisition receipt is unchanged. A [December 14 review](blood-architecture.md) found the same revision and examined the five tool descriptions alongside the [current ZeroLang verifier](https://github.com/vercel-labs/zerolang/tree/ab1f704d1e07eb82a19530f01e5dcac7cad564c6/src/verify). The Zero compiler comparison above predates the executable editing system.

## Mechanisms to test

These are proposed experiments. The [pilot](measurements.md) lists the actual toolchain versions measured.

| Reference | Cost or failure mode | Experiment |
| --- | --- | --- |
| Rust, Clang, GCC, Zig | Preserving overflow behavior can add branching or require extra proof time. A wrong signedness can admit a boundary failure. | Exercise both extrema of each width. Measure generated checks, compiler time and run time under matched overflow semantics. |
| Mojo | An unchecked foreign call can violate the assumed ownership model. | Track foreign dependencies and test whether an unapproved call can reach a release artifact. |
| Bend, Lean | Stronger statements increase elaboration and checking costs. Stale statements can pass without binding the changed implementation. | Mutate the implementation and premises separately. Count valid rechecks and compare the same statements at equal axiom budgets. |
| Go, Zero | Checksumming consumes time proportional to bytes scanned. A modified checksum is no defense against an intentional rewrite. | Compare time to first output and damaged-image detection with checksum and signature verification measured separately. |
| CPython | A median rejects one extreme but two wrong readings can determine the result. | Exhaust all permutations including duplicates and compare with an independently sorted middle value. |
| HolyC | A more expressive assembler expands the encoder and the assumptions needed to validate it. | Compare extracted opcodes and clobbers against per-target contract checks. |
| Blood | Public tools alone cannot establish compiler checking or build costs. | Recheck source availability and pin the compiler before scheduling compilation or proof comparisons. |

## License inspection

The inspected repository license files identify Rust's MIT and Apache 2.0 options, LLVM and Mojo's Apache 2.0 terms with LLVM exceptions, GPL version 3 or later for the GCC file, MIT for Zig, Apache 2.0 for Bend, Lean and Zero, Go's BSD terms and CPython's PSF terms. Modular's MAX components have separate terms. The Blood repository has an MIT license at the revision above. The HolyC archive's reuse terms still need review. No compiler code was copied from these sources.

# CPU controls

Each file is a complete Linux assembly program with its own entry point, raw modular addition, bounded byte scan and bounded byte copy. These are native reference implementations for the [public assembly fixtures](../../evaluation/micro/README.md). The programs use no interpreter, dynamic loader, C runtime or external utility at run time. The existing Kern source compiler still targets x86-64. These programs have a separate assembly build path.

Run `python3 tests/native.py` from the repository root on native x86-64 or AArch64 Linux with Clang's assembler, GNU ld and readelf. For supplemental tests on an x86-64 host with LLD and QEMU user mode, use `python3 tests/native.py --target aarch64 --emulate`. The [manual workflow](../../.github/workflows/cpu-controls.yml) runs the native checks on two Linux runner architectures. No timing from this workflow qualifies for an H1 or H2 gate.

The adapter takes one of `a`, `s` and `c` for addition, scan and copy. Feed a single KERNMIC1 packet on standard input. The adapter checks the header, integer ranges and buffer sizes before calling a leaf. Both arrays have 16-byte aligned bases and are disjoint. Each is capped at 16,384 bytes. Malformed packets return a shape or bounds byte. Usage errors exit 64 and syscall errors exit 74. A broken pipe can terminate the process by signal. This fixture adapter has no general file access or runtime allocation.

## Assumptions

All addresses designate valid nonwrapping, mapped regions of the requested length. The process starts on a normal Linux user stack, with a 16-byte aligned initial stack pointer, standard descriptors and intact return state. The targets are little-endian System V AMD64 and AAPCS64. The leaf symbols use baseline integer instructions with no optional ISA features or external relocations. The adapter uses fixed static ELF addresses resolved by the linker. No self-modification or concurrent access is modeled.

| Operation | Inputs and result | x86-64 clobbers | AArch64 clobbers |
| --- | --- | --- | --- |
| Addition | Two u64 words, sum modulo 2^64 | RAX, arithmetic flags | X0 |
| Scan | Base, length and zero-extended byte. First matching index or length | RAX, status flags | X0, X3, X4, NZCV |
| Copy | Destination, source, length. Return the length | RAX, RCX, RDI, RSI, DF cleared | X0, X3, X4, NZCV |

The first three arguments use RDI, RSI, RDX or X0, X1, X2. Results use RAX or X0. The x86 call and return use one eight-byte return address, with a clear direction flag required at entry. AArch64 uses X30. Neither leaf implementation needs a frame. Addition has no data memory access. Scan reads the prefix through the first match or the complete requested range. Copy reads exactly the source range and writes the destination range. Zero lengths permit no data access. The contracts require the inputs and return state to remain valid throughout each call.

## Evidence boundary

The test binds each function's symbol address to a unique executable segment, extracts the actual bytes and verifies the literal addition encoding. It records the ELF digest, recipe hashes and output digests under `build/cpu/<arch>/control/receipt.json`. The tests compare all public vectors with the external oracle and exercise malformed framing. Those results establish finite behavior. They cannot prove all memory accesses, termination, register preservation or correspondence to an ISA semantics. Independent machine proofs remain required.

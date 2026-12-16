# Metal Lang on AArch64 Linux

The compiler runs on Linux x86-64 and emits little-endian AArch64 Linux executables. Both targets share the parser, type rules, bounds checks and proof obligations. The ARM emitter uses [assembly templates](templates.s) and [an assembly encoder](../../src/arm.s) for instructions that depend on the source. Clang's integrated assembler and GNU binutils prepare those templates once when building the compiler. Compiling a Metal Lang program needs no target assembler, linker or LLVM runtime. The default compiler build still needs only GNU Make and binutils.

```sh
make cross
./metallang-cross build bench/clamp.kn --no-solver --target aarch64 -o build/clamp-arm
./metallang-cross audit build/clamp-arm
```

Copy the ELF to an AArch64 Linux host and run it with a signed decimal argument. For example, `./clamp-arm 145` prints `100`. To exercise both targets locally on x86-64, install the solver and `qemu-aarch64-static`, then run `make cross-test`. This is an emulated check of ARM functionality. The [native workflow](../../.github/workflows/targets.yml) builds both sets once, validates their hashes and executes the ARM images on a separate ARM Linux runner. Its receipts are public controls with no timing or M1 credit.

## Execution contract

* Base ARMv8-A, little endian, Linux ELF64. The only load segment is executable and read-only with 64 KiB alignment. The kernel supplies a readable argument vector and at least 1 MiB of available stack. The process has no dynamic interpreter.
* The compiler places arguments left to right on a private downward-growing stack in X28. X29 is the frame base, X30 the return address and X0 the result. Frame links and return addresses occupy 16 bytes. Locals have negative byte offsets from the frame base. The last argument has offset 16. The caller drops its arguments. The OS stack pointer stays 16-byte aligned. This is an internal ABI.
* The startup routine verifies CRC-32C, parses signed decimal inputs, calls the entry point and writes the result to stdout. It assumes a working loader and intact checking instructions. A checksum cannot authenticate input. X0 through X17 and flags are scratch registers.
* Conditional branches skip a patched unconditional branch. The 16 MiB image limit keeps branch offsets in range. Array loads use an unsigned bound test, trap and barriers before computing an address. `keep` requires two matching words out of three and `keep[4]` requires three out of four. A successful read restores all copies. Failed votes exit 66 and failed watches exit 67.
* [Raw example](../../examples/raw-arm.kn) accepts and returns X0. Raw code must preserve SP, X28, X29 and frame memory and return to the generated continuation. The compiler checks four-byte alignment of each literal block. It cannot enforce ABI compliance or safety. Use `--raw` explicitly. Strict releases reject raw code.

These controls provide no general proof of compiler correctness, no AArch64-hosted compiler and no claim of instruction-level verification for the emitted program.

## Native replay

[Run 49007006116](https://github.com/ParkerrDev/metal-lang/actions/runs/49007006116) exercised 15 generated programs with 196 checks per CPU on commit `b501179`. The [program hashes and case outputs](../../evaluation/evidence/targets-49007006116) match local builds with GNU binutils 2.42 and 2.47. These checks include command-line parsing, exact signed arithmetic, array bounds, a fold, a 32-parameter call, raw instructions, a checksum failure and an output error. The workflow runs from a public repository under implementation control.

[The first attempt](https://github.com/ParkerrDev/metal-lang/actions/runs/49006571257) lacked a standalone LLVM assembler. [The second attempt](https://github.com/ParkerrDev/metal-lang/actions/runs/49006745766) exposed incorrect checksum address placement with GNU as 2.42. The compiler now computes label differences as explicit immediates. The test checks the address before running each x86-64 image.

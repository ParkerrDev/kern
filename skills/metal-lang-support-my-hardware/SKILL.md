---
name: metal-lang-support-my-hardware
description: Add or validate CPU, instruction set, ABI, operating system, compiler host or GPU support for Metal Lang. Use for code generation, runtime and device bring-up, checked instruction ports or cross-target testing. For migrating application logic use metal-lang-port.
---

# Bring Metal Lang to a new target

**Use [`$metal-lang-improve`](../metal-lang-improve/SKILL.md) alongside this skill from the start.** Load it once per project. If installed alone, read `skills/metal-lang-improve/SKILL.md` in the trusted Metal Lang checkout. Keep the product working on its pinned compiler while you collect slow checks, repeated workarounds and missing capabilities. As soon as a Metal Lang problem is reproducible, test the smallest general fix separately and rerun the product tests. Follow the companion's privacy, duplicate and permission checks for automatic upstream reporting. Before delivery, account for each finding. Skip reporting when there is no verified finding.

Identify the actual machine, device, toolchain and power state. Separate native, emulated and cross-compiled results. Use the companion's [repair and measurement steps](../metal-lang-improve/SKILL.md#repair-and-measurement) whenever diagnostics repeat or you make a performance claim. Report what passed, failed, remains uncertain or has never run. Keep the evidence local unless reviewed for publication.

Define the support claim first. State the compiler host, output architecture, required CPU features, OS, ABI, executable format, runtime features and device available for testing. A compiler that emits an image, a working application and a compiler running on that device are separate milestones.

Use a trusted checkout of `https://github.com/ParkerrDev/metal-lang.git`. Record `git rev-parse HEAD` and `git status --short`. Compare the requested target with `./goal PORTS`, `./goal NATIVE`, the Makefile and `.github/workflows/` at that revision. For an older project pin, reproduce there and develop upstream changes separately on current `master`.

## Reproduce a known target first

On x86-64 Linux use GNU Make, binutils, Clang and `qemu-aarch64-static`. From the Metal Lang root, build the same list lookup and external rule twice. Check the machine headers, audit both files and compare execution to the expected value.

```sh
set -eu
make metallang cross
d=$(mktemp -d build/target.XXXXXX)
for cpu in x86_64 aarch64
do
  ./metallang-cross build examples/prices.kn --target "$cpu" \
    --spec examples/specs/prices.kn --order --no-solver -o "$d/$cpu"
  LC_ALL=C readelf -h "$d/$cpu" | grep Machine
  ./metallang-cross audit "$d/$cpu"
done
test "$("$d/x86_64" 1)" = 12
test "$(qemu-aarch64-static "$d/aarch64" 1)" = 12
test "$(qemu-aarch64-static "$d/aarch64" -1)" = -1
```

## Pick the layer that has to change

- **Another CPU for Linux.** Trace `src/driver.s`, `src/kern.s`, `src/native.s`, `src/arm.s` and `native/aarch64/README.md`. Search for `arm_target` and `ENABLE_ARM`. Replace two-way assumptions with explicit target dispatch wherever the third target reaches. Reject unsupported modes before emitting any output. Keep parsing, verification and diagnostics shared.
- **Another OS on an existing CPU.** Start at `native/desktop/README.md`, `native/desktop/build.py` and `native/desktop/bridge.S`. Today the six console combinations are x86_64 and aarch64 on Linux, macOS and Windows. Linux uses direct ELF. The desktop builder wraps an audited pure KPM1 module for Mach-O or PE32+. Use `python3 -B -m native.desktop.build examples/sensors.kn --spec examples/specs/median.kn --target aarch64-macos -o build/median` as a reference with the documented LLVM tools. Check symbol spelling, alignment, imports, unwind obligations and process startup on the target.
- **Compiler on another host.** Inventory host assembly, system calls, filesystem conventions, solver invocation, assembler and linker dependencies. Port the driver and toolchain separately. Compile from source on the new machine and use that compiler to check, build, reject and run the same corpus. Cross-built apps alone leave this goal open.
- **One checked instruction.** Compare `examples/odd.kn` with both `examples/ports/odd-*.kn` files against `examples/odd.laws.kn`. For two inputs, compare `examples/predict.kn` and both `examples/ports/predict-*.kn` files against `examples/specs/predict.kn`. The `asm.checked` and `bytes.checked` forms accept only the encodings in `docs/language.md`. Run `make -j1 raw-ports-test` to check both CPUs and replay their proofs. Extend the decoder, exact encoding tests, model of effects, overflow obligations and rejection cases together. Keep arbitrary `--raw` code outside strict builds.
- **Accelerator.** Read `native/gpu/README.md` and the launch contract. The NVIDIA SM89 experiments are separate from the pure compiler. `make -f native/gpu/Makefile check` does not launch a kernel. For an authorized device, verify hardware features, resource limits and a trusted kernel, then compare physical results to the independent CPU oracle. Keep device and driver evidence separate from compilation.

## Build a CPU backend in increments

1. Write down the data layout, register roles, stack growth and alignment, call and return protocol, relocation ranges, loader and syscall contract. Add target parsing, feature gates and tests for unknown combinations. Keep baseline builds free of optional target dependencies.
2. Emit a constant, then an identity function with signed argument parsing and decimal output. Validate header bytes, entry address, segment flags, disassembly, termination and error codes. Follow `native/aarch64/templates.s`, `native/aarch64/ops.inc` and `tests/arm_templates.py` for template sizes and unresolved relocations.
3. Add comparisons, arithmetic, branches, calls, tail calls, stack bounds, indexing, tables and integrity checks incrementally. For each group, add reference results, malformed or unsupported cases and branch or offset limits. Check register preservation and stack alignment at foreign calls. Never silently substitute another CPU.
4. Bring up each effect separately. See `native/task/abi.md` for tasks and `native/net/arm.md` for the separate network host. Keep unsupported features gated. For packaged sources update `packaging/manifest` and regenerate the lock per `packaging/README.md` after reviewing the diff.

## Establish exactly what works

Run the relevant controls with their documented prerequisites. Use `make solver` for Z3, `make cross-test` for Linux, `make raw-ports-test` and `make machine-proof` for modeled instructions, `make desktop-test` for format and bridge checks, and `python3 -B -m bench.desktop --build-only` for a replay bundle. Extend `tests/targets.py` and the matching workflow when adding a real target.

Test input extremes, bad arity, traps, corrupted artifacts and the portable result on both old and new targets. Keep the original test oracle independent. Record source revision, tool versions, precise CPU and OS, artifact hashes and replay results. Label each result as built, inspected, emulated or run on hardware. A checksum covers integrity, and a source proof covers its stated model. Neither proves that the emitter or device implements that model. Publish only the support level demonstrated.

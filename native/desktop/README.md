# Desktop executables

Build on x86-64 Linux. The same Metal [program](../../examples/sensors.kn)
and [exact specification](../../examples/specs/median.kn) can produce six
console executables. Each takes three signed decimal arguments and prints
the median. The compiler and solver run on the build machine.

```sh
make solver cross
python3 -B -m native.desktop.build examples/sensors.kn \
    --spec examples/specs/median.kn --target aarch64-macos -o build/median
```

Choose a target from the table. Use a filename ending in `.exe` on Windows.
After copying the result to its destination, run `./median 6 2 3` or
`.\median.exe 6 2 3` to print `3`.

| System | Intel or AMD | Arm | Output and dependencies |
| --- | --- | --- | --- |
| Linux | `x86_64-linux` | `aarch64-linux` | Direct ELF, Linux system calls |
| macOS | `x86_64-macos` | `aarch64-macos` | Mach-O for macOS 11 or later, libSystem |
| Windows | `x86_64-windows` | `aarch64-windows` | PE32+ console application, kernel32 |

Use GNU Make and binutils, Python 3.11 or later, Clang and LLVM tools
(`ld64.lld`, `lld-link`, `llvm-dlltool`). The repository supplies the small
import declarations in [macos](macos) and [windows](windows). These helpers
are experimental and currently run from a source checkout. Compiling on
Windows and macOS, foreign task runtimes and general UI bindings remain open.

## Check the build

For integer programs with earlier function calls and local arrays, add `--program-proof` to require [separate symbolic execution and Z3 checks](../../docs/program-replay.md). This mode requires Z3.

For one supported bitwise or arithmetic function, including the [protected sensor](../../examples/sensors.kn), add `--word-proof` to require a second check in Lean before the output changes. The [replay guide](../../docs/word-replay.md) covers the specification grammar, register and stack model, and remaining assumptions.

```sh
python3 -B -m native.desktop.build examples/ports/mask-aarch64.kn \
    --spec examples/specs/mask.kn --target aarch64-macos --word-proof -o build/mask
```

```sh
make desktop-test
python3 -B -m bench.desktop
python3 -B build/desktop/x86_64-linux/replay.py
```

The first command needs Lean 4 and the Python Unicorn package. It checks the file
formats and CPU IDs, rejection of incompatible modes, corruption detection
and the calling convention, including 528 emulated calls to
[replace a bit field](../../docs/word-replay.md#replacing-bits-with-arithmetic)
across the four Windows and macOS targets. The
[Rune panel](../../rune/paint) accounts for 300 coverage calls and 12
corruption checks. The [prices example](../../examples/prices.kn) reads a relocated immutable list.
Those calls start at the bridge. A separate [Windows console replay](../../docs/word-replay.md#windows-command-lines)
starts at the PE entry point and checks UTF-16 input, argument order, output
and status in 553 runs per CPU. It substitutes four kernel32 calls and runs
without a Windows loader.

The second command builds each of seven programs twice in separate output
locations, compares the bytes, records the source, specification, image
and case file hashes in `build/desktop/desktop.csv`, and runs the Linux
images. ARM64 Linux uses `qemu-aarch64-static`. Use `--build-only` to
defer execution. The [native replay workflow](../../.github/workflows/desktop.yml)
takes each directory to its matching OS and CPU. On the target, run
`python3 -B replay.py` or `python -B replay.py` from that directory.
Keep the CSV in the parent directory to check the case file against the build.

Each replay checks 56 results and 49 invalid requests, including both
signed endpoints, misplaced signs, bad arity and numbers outside i64.
The [voter](../../examples/specs/vote-bits.kn) uses checked assembly
and literal bytes for the target CPU. The [selector](../../examples/mask.kn)
uses portable word operations. Both build with `--spec --order --no-solver`.
Cases include disjoint faults, a shared low bit and a mask with only
the sign bit set.
It checks standard output, standard error and exit status. A successful
run prints a JSON receipt with the OS release and case file hash. Compare
the hash before associating it with a particular build. File sizes include
headers, alignment, host code and any embedded signature, excluding shared
libraries. They measure neither memory use nor speed.

## Rebuild the native replay

The [recorded run](https://github.com/ParkerrDev/metal-lang/actions/runs/49236151560)
used Clang and LLD 18.1.3. It ran 105 cases on each of six native targets.
While the artifact is available, run the following from the repository root
with the recorded sources, the solver and the cross compiler.

```sh
gh run download 49236151560 -n desktop -D build/recorded
python3 -B -m tools.ports build/recorded
```

With Lean 4 installed, add `--word-proof` to the last command to match the selector, voter, odd number, clamp, interval and median functions in all 36 relevant executables to the [published certificates](../../docs/word-replay.md#replay-the-published-proofs). Add `--program-proof` to check the six Lights programs with Z3 as well. Both checks run on the build machine.

The [check](../../tools/ports.py) reads the artifact without executing it.
It matches all 42 images against the [build record](../../docs/desktop.csv)
and the six case files against the [receipts](../../docs/desktop-replay.json).
It regenerates the expected cases from the sources and specifications.
The seven ARM64 Linux images match the rebuild byte for byte. The seven
x86-64 Linux images use the previous checksum loop. For that archive,
the checker validates the fresh checksum, restores the recorded 62 bytes
at their fixed offset in the caller, recomputes the checksum and requires
the entire file to match. It leaves all function bytes unchanged.
Windows and macOS host executables differed across builds.
All 28 contained exactly one copy of the corresponding rebuilt Metal module.
The replay used checked instructions for the voter and portable Metal for
the selector. The rebuild also checks the [portable voter](../../examples/vote-bits.kn)
and the selector written entirely with checked bytes for
[x86-64](../../examples/ports/mask-x86_64.kn) and [ARM64](../../examples/ports/mask-aarch64.kn).
Both source forms must produce identical Linux executables and KPM1 modules.
An offline replay of these archived files checked all 28 Windows and macOS
callers. The [Lean certificate](../../docs/proofs/Desktop.lean) covers the
24 callers for six word programs. Lights uses a separate Z3 check.

## What the proof covers

The [driver](build.py) uses `metal-cross build --spec`. On Windows and
macOS it adds `--module`, audits the result and links a C argument parser
and an [assembly bridge](bridge.S). The [checker](../../tools/desktop_bridge.py)
requires a single copy of the module in executable code. It checks the
bridge instructions, including the argument loads, checksum loop, call
destination, result store and recovery paths. The destination file changes
only after all checks pass. The module requires a pure main function with an exact output spec.
Checked instructions can appear in that function. Raw code, tasks, parallel
execution, source maps and compiler sessions are excluded.

A KPM1 file contains a 32-byte little-endian header, native code, the four
bytes `KRN1` and a CRC32C of all preceding bytes. The header carries a
four-byte magic, three 32-bit values (ELF machine ID, arity, byte offset
of main) and two 64-bit values (total file length and stack bound).
The maximum arity is 32 and the stack bound is 1 MiB. The bridge accepts
a pointer to the argument words and a pointer to the output word.
It checks the CRC on every call and writes the output only on success.

| Exit | Meaning |
| ---: | --- |
| 0 | One result followed by a newline |
| 64 | Wrong arity or invalid decimal input |
| 65 | Integrity check failed |
| 66 | Insufficient agreement between protected copies |
| 67 | A watched value disagreed with its independent check |

With `--word-proof`, Lean also checks the linked caller bytes against the
[argument and result model](../../docs/word-replay.md#linked-desktop-callers).
The model assumes that execution reaches the bridge with valid buffers and
enough stack. It leaves the host parser, the path to the bridge, OS loading
and CPU instruction semantics outside the proof. Windows
commits the full stack budget plus 64 KiB at startup. The macOS linker
adds an ad hoc signature with no publisher identity. CRC32C only covers
the module in these hosts. An attacker who can replace the host or the
module can replace the checksum too. The [ELF signing process](../../docs/security.md)
does not authenticate these foreign executables.


## Per-call integrity

Rune's **Lights** and **Todo** hosts request `fast_crc=True` from [the builder](build.py).
The console path keeps the original bitwise bridge. Both paths cover the same
module bytes before each call. A failure returns 65 and leaves the caller's
output untouched. Changing an already checked module is observable on the
next call. Neither path caches a successful result.

The [bridge](bridge.S) loads each complete eight-byte word in little-endian
order, then processes zero to seven individual bytes. The length and entry
offset come from the audited build. The x86-64 branch probes SSE4.2 with
CPUID. ARM64 uses the target feature when Clang defines `__ARM_FEATURE_CRC32`.
Other ARM64 builds query [Linux HWCAP_CRC32](https://kernel.org/doc/html/v5.3/arm64/elf_hwcaps.html)
through `getauxval` or use
[IsProcessorFeaturePresent](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-isprocessorfeaturepresent)
on Windows. A negative probe takes the bitwise path.

The [Lean proof](../../proofs/BridgeCRC.lean) models reflected Castagnoli
steps, byte grouping, the final comparison and cursor bounds. It proves
that two images differing in exactly one bit cannot both be accepted. It assumes
the CPU implements those steps and the bridge receives the correct length.
[Instruction tests](../../tests/bridge_crc.py) trace reads on both CPU models
with the feature present and absent. They exercise every tail length and
repeat calls after corruption. The [paired timings](../../bench/bridge) cover
Linux scene updates in the two applications. The [application campaign](../../bench/bridge/faults.py)
flips every bit of the four Linux modules in isolation using Unicorn.

# Check emitted word instructions in Lean

A selector keeps bits from `a` where the mask `m` is set and takes the rest from `b`. The [function](../examples/mask.kn) combines two masked values with OR. Its [specification](../examples/specs/mask.kn) uses an equivalent XOR expression.

```metal
spec(a,b,m) = out==bxor(b,bit(bxor(a,b),m))
```

One incorrect instruction can change the answer. Replace the final OR with AND and recompute the checksum. Both changed modules pass the integrity audit. With `a=0`, `b=-1` and `m=0`, the rule requires −1 and the changed code gives 0. The independent checker reports those inputs on both CPUs. It reads the code as data.

## Replay the published proofs

From this checkout with Lean 4.34.0, run the following commands. These proofs need no Metal compiler, Python or solver.

```sh
mkdir -p build/replay
export LEAN_PATH="$PWD/build/replay"
lean -j1 -t0 -DwarningAsError=true -o build/replay/WordProof.olean proofs/WordProof.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/WordReplay.olean proofs/WordReplay.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/WordStack.olean proofs/WordStack.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/WordArithmetic.olean proofs/WordArithmetic.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/FieldReplay.olean proofs/FieldReplay.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/ReplaceBits.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/DesktopBridge.olean proofs/DesktopBridge.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Desktop.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Mask.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Voter.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/Monitor.olean proofs/Monitor.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/ArithmeticReplay.olean proofs/ArithmeticReplay.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/ArithmeticStack.olean proofs/ArithmeticStack.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Clamp.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Interval.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Predict.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/Odd.olean docs/proofs/Odd.lean
lean -j1 -t0 -DwarningAsError=true proofs/OddLaw.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Protected.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/Median.olean docs/proofs/Median.lean
lean -j1 -t0 -DwarningAsError=true proofs/SensorLaw.lean
```

The [selector](proofs/Mask.lean), [voter](proofs/Voter.lean), [bit replacement](proofs/ReplaceBits.lean), [clamp](proofs/Clamp.lean), [interval](proofs/Interval.lean), [predictor](proofs/Predict.lean), [odd number](proofs/Odd.lean), [protected identity](proofs/Protected.lean) and [median](proofs/Median.lean) certificates each contain the specification bytes and two complete modules. The theorem `checked0` covers x86-64 and `checked1` covers AArch64. Lean prints the axioms used by each theorem. The checked files use `propext`, `Classical.choice` and `Quot.sound`.

## Check your own module

On x86-64 Linux with the [build dependencies](../README.md) and Lean installed, run the following in a fresh output directory. The source can use portable expressions, checked assembly or checked literal bytes.

```sh
make cross
for cpu in x86_64 aarch64
do
  ./metal-cross build "examples/ports/mask-$cpu.kn" --target "$cpu" \
    --module --spec examples/specs/mask.kn -o "build/$cpu.kpm"
done
python3 -B -m tools.word_replay --spec examples/specs/mask.kn \
  --certificate build/SelectorProof.lean build/x86_64.kpm build/aarch64.kpm
cmp build/SelectorProof.lean docs/proofs/Mask.lean
```

The [checker](../tools/word_replay.py) returns JSON with the SHA-256 of the rule and each module. Use `--target x86_64` or `--target aarch64` to require a particular CPU. Without that option it reads the machine field in each file. The optional certificate path must be new. Any unsupported input, mismatched result, missing proof tool or failed proof gives a nonzero exit. A bitwise mismatch includes a concrete `model` in the JSON diagnostic. Arithmetic failures include the Lean diagnostic. An incomplete proof alone cannot establish a counterexample.

To require this check as a condition of publishing a [desktop executable](../native/desktop/README.md), use the desktop builder.

```sh
python3 -B -m native.desktop.build examples/mask.kn --word-proof \
  --spec examples/specs/mask.kn --target x86_64-linux -o build/selector
./build/selector 43 40 1
```

The output is `41`. On Linux the builder checks both the function and the command-line caller. For a function with a vote or watch it checks a separate encoding of the same operations because the failure paths differ. Otherwise it requires the proved module body verbatim. On macOS and Windows the builder checks the module and its caller in the linked executable. Failure preserves any existing destination.

## Replacing bits with arithmetic

The [replacement program](../examples/replace-bits.kn) removes the selected bits from `x` by subtraction, then adds the selected bits from `y`. With 45, 26 and mask 15, it computes 45 − 13 + 10 = 42. Its [separate specification](../examples/specs/replace-bits.kn) flips exactly the selected positions where the inputs disagree.

```metal
spec(x,y,m)=out==bxor(x,bit(bxor(x,y),m))
```

The [certificate](proofs/ReplaceBits.lean) binds that specification to the 120-byte x86-64 module and the 192-byte AArch64 module. For every signed input triple, Lean checks the result, the two intermediate arithmetic operations and the [stack and return convention](../proofs/WordStack.lean). Replay uses the actual module bytes and needs no compiler transcript.

**Why check the intermediate instructions?** If two operands have no set bits in common, their sum equals their XOR. If every set bit in the second operand is set in the first, their difference also equals their XOR. Replacing both operations with XOR too early would hide an instruction substitution. The [replay theorem](../proofs/FieldReplay.lean) first checks the appropriate condition at every arithmetic node. The [signed proof](../proofs/WordArithmetic.lean) covers the sign bit too. Only then can the checker compare the projected output with the rule. A possible carry or borrow fails this check even if a later mask discards the result.

The [tests](../tests/word_replay.py) changed each add to subtract, each subtract to add, and the load of `y` to a load of `x`. After the tests repaired the checksums, all six altered modules passed the integrity audit. The first four failed the arithmetic checks. The last two returned a wrong result. Lean rejected all six even when the tests bypassed Python's preliminary checks.

The [previous checker](https://github.com/ParkerrDev/metal-lang/commit/de823e85421d4f397135ba9c5bfbcab6fb1eda29) rejected each of these modules with `expected a signed integer expression`. To compare versions, keep the specification and modules fixed and run each version of `tools.word_replay` on them. Use a fresh path for the certificate.

```sh
make -j1 cross kern
for cpu in x86_64 aarch64
do
  ./metal-cross build examples/replace-bits.kn --target "$cpu" --order --no-solver \
    --module --spec examples/specs/replace-bits.kn -o "build/fields-$cpu.kpm"
  ./metal-cross build examples/replace-bits.kn --target "$cpu" --order --no-solver \
    --spec examples/specs/replace-bits.kn -o "build/fields-$cpu"
done
python3 -B -m tools.word_replay --spec examples/specs/replace-bits.kn \
  --linux-image build/fields-x86_64 --linux-image build/fields-aarch64 \
  --certificate build/ReplaceBits.lean build/fields-x86_64.kpm build/fields-aarch64.kpm
cmp build/ReplaceBits.lean docs/proofs/ReplaceBits.lean
python3 -B -m unittest tests.word_replay.FieldReplay
```

The Linux check compares both executable function bodies with the modules. The [desktop test](../tests/desktop_abi.py) builds Windows and macOS executables for both CPUs with `--word-proof`. It calls each linked bridge in Unicorn on 132 inputs, including every one-bit mask in both directions. These local checks start at the bridge. Native execution on those systems, the operating system loaders and the full command-line hosts are outside this result.

## Linux console callers

A correct function can still receive the wrong arguments. The [word checker](../tools/word_replay.py) and [program checker](../tools/program_replay.py) share a [reader](../tools/module_replay.py) for direct Linux images. Pass one `--linux-image` per module, in order. The desktop builder runs the same check for Linux releases with `--word-proof` or `--program-proof`.

The reader checks the entire ELF header and both program headers, including one read-only executable mapping, file and memory sizes, alignment and a non-executable stack. It checks the CRC32C over the file up to the checksum. Recomputing that checksum after changing the caller is insufficient.

| Caller | Fields checked against the module and image |
| --- | --- |
| [x86-64](../src/native.s) | The initial address calculation reaches the file base. The argument count matches. The relative call reaches the module entry translated from a 32-byte module header to a 176-byte ELF header. |
| [AArch64](../src/arm.s) | The eight bytes before entry give the argument count and translated function offset. The second instruction computes the file base from its own 4 KiB page, which may differ from the entry page. |

The reader checks a SHA-256 digest over every remaining caller byte, including the checksum loop, parser, output code and trailer. It accepts the current callers and the earlier x86-64 checksum loop from the archived desktop release. A change to fixed code needs review and a new digest. The [address proofs](../proofs/LinuxEntry.lean) cover the signed displacements and split page immediate under a valid mapping without address wrap. The [Lights tests](../tests/program_replay.py) compare those encodings with both compiled images and check AArch64 instruction offsets 4,092, 4,096 and 4,100.

With the build dependencies above, Clang and `qemu-aarch64-static`, run these checks from the repository root.

```sh
make -j1 kern-cross
lean -j1 -DwarningAsError=true proofs/LinuxEntry.lean
python3 -B -m unittest tests.word_replay.Replay.test_linux_caller_bits tests.program_replay
```

On the two selector builds, the [word test](../tests/word_replay.py) flips each bit of the headers, caller and AArch64 metadata separately. It repairs the checksum each time. All 8,496 variants must fail without execution. The tests also corrupt the stored checksum itself and check that rejected releases preserve the destination. The fixed-code digests establish byte identity.

### What the startup checksum covers

The [x86-64 caller](../src/native.s) and [AArch64 caller](../native/aarch64/templates.s) check the bytes from the start of the ELF file through the final `KRN1` tag. The next four bytes contain the little-endian CRC32C. Each caller derives the end address from a fixed instruction, so a changed file size in the ELF header cannot lengthen the loop.

[LinuxSeal.lean](../proofs/LinuxSeal.lean) relates the [replay checksum](../proofs/WordReplay.lean) to the machine models. The current x86-64 hardware path consumes pairs of eight-byte words, then up to 15 single bytes. The [counter proof](../proofs/Checksum.lean) gives the individual addresses. The new proof shows that the entire sequence covers the payload once, in order. The archived x86-64 loop takes one eight-byte word at a time. The [portable paths](../proofs/StreamCRC.lean) process one byte at a time. All three methods agree for any sequence of bytes and any stored checksum.

A fixed payload has exactly one accepted checksum. Changing any bits confined to a window of at most 32 consecutive bits invalidates a sealed stream, even if the window crosses into the checksum. This assumes the verifier still implements the checked algorithm over the original extent. Damage to executing instructions, a changed mapping or a replacement payload with a new checksum falls outside that guarantee.

The [Lights replay](../tests/linux_seal.py) matches the verifier bytes and recomputes the checksum of each complete payload in Lean for both current targets and the reconstructed archived x86-64 build. The [Unicorn test](../tests/bridge_crc.py) records the address and width of every data read through the decision. It covers all 16 x86-64 payload lengths modulo 16 on both verifier versions with the hardware feature on and off, plus the four word-aligned residues on AArch64.

Across 408 traces, the original images and those with a changed tag and repaired checksum reached argument handling. Four corruptions per configuration reached the exit syscall with status 65. The release checker separately rejected all 36 changed and resealed tags. A checksum alone cannot identify the publisher. These local checks assume CPU feature selection, instruction semantics and a readable mapping without address wrap.

With Unicorn for Python, GCC, GNU binutils and both static QEMU runners, replay the read traces and compiler boundary checks from the repository root.

```sh
make -j1 kern kern-cross
python3 -B -m unittest tests.bridge_crc.LinuxCRC
PYTHONPATH=. python3 -B tests/tails.py Tails.test_checksum_boundaries Tails.test_startup_checksum_on_both_cpu_paths Tails.test_checksum_paths
```

### Signed arguments

The pure console programs accept an optional minus sign followed by one or more ASCII digits. The result must fit in a signed 64-bit word. For example, `-9223372036854775808` is valid, while `9223372036854775808`, `+1` and a lone minus sign fail. Leading zeros do not count against a digit limit. A malformed argument or a wrong count exits with status 64 before calling the function.

[LinuxArguments.lean](../proofs/LinuxArguments.lean) compares three models with unbounded decimal arithmetic. The [x86-64 loop](../src/native.s) accumulates a negative value and checks signed overflow after multiplication, subtraction and the final negation. The [AArch64 loop](../native/aarch64/templates.s) checks a cutoff and allows a last digit of eight only on the negative side at that cutoff. The [shared desktop helper](../native/desktop/decimal.h) subtracts the digit from the limit before dividing by ten.

Lean proves the same acceptance and signed value for all three models on any finite byte sequence. For the two Linux callers, it also proves that the push loop supplies the parsed words in source order. Given a [certified bitwise function](../proofs/WordStack.lean) and its stack bound, the modeled call returns the specified result and preserves memory outside the frame and argument area.

The [argument tests](../tests/linux_arguments.py) run as part of `tests.program_replay`. They match the Lean templates against both Lights images and change one overflow branch per CPU as a negative control. The execution tests cover 419 cases each on Linux x86-64, Linux AArch64 under QEMU and the portable macOS entry point linked on Linux. They include every nonzero byte between two digits, both signed limits, long runs of zeros and a three-argument selector.

The Linux proof starts after the integrity check with readable, separated arguments and sufficient stack space. It assumes the instruction meanings and their correspondence to the models. The replay checks the fixed bytes separately. The proof excludes automatic instruction decoding, C compilation, Windows command-line splitting, console I/O, the checksum implementation and the OS loader. The desktop execution check uses the Linux ABI.

### Windows command lines

The [Windows console host](../native/desktop/windows/host.c) reads UTF-16 code units up to the first NUL. It skips the executable name, then splits decimal operands at spaces and tabs outside quotes. A quoted path can contain spaces and non-ASCII characters. Operands must narrow to ASCII before decimal conversion. For example, U+0131 has the same low byte as the digit 1. The host rejects it.

[WindowsArguments.lean](../proofs/WindowsArguments.lean) proves three properties of that model.

- Every accepted operand suffix is entirely ASCII. Parsing each operand as the host copies it gives the same words or rejection as splitting first with the same scanner and then checking unbounded signed decimals.
- For a quoted path containing no NUL or quote, a space and any list of quoted signed words each followed by a tab, parsing recovers every word in order. A different arity fails.
- Given a [checked Windows bridge](#linked-desktop-callers) and space for the argument array, that quoted form prepares the same function frame as supplying the words directly.

Run `make -j1 desktop-test` to replay the [linked executables](../tests/windows_arguments.py) from their PE entry points under Unicorn. Each CPU ran 549 command lines across a constant, an identity function, a bit selector and a 32-argument order check. The tests observe the argument array at bridge entry, the requested output bytes and the exit status. All 312 malformed or wrong-count inputs per CPU stopped before the bridge with status 64. Lean evaluated the same 542 shorter inputs against the test oracle. Seven long inputs ran only in emulation, including synthetic tests of the host's 32,768-byte operand buffer.

Four more runs per CPU checked a short write and a failed write (status 1), a damaged module (65) and malformed input with that same damage (64). Argument rejection precedes the module checksum in this host.

These local checks cover x86-64 and AArch64. The harness substitutes `GetCommandLineW`, `GetStdHandle`, `WriteFile` and `ExitProcess`. The proof assumes the scanner model, readable input, valid storage and the modeled bridge instructions. Shell quoting, the C compiler, the Windows loader, real I/O and physical Windows execution remain outside this check.

### Signed output

A successful pure call requests a single line of signed decimal text. The longest line is `-9223372036854775808` followed by a newline, 21 bytes in total. Both CPUs negate a negative result in a 64-bit register and divide the magnitude as an unsigned word. This distinction matters at the negative endpoint, where the magnitude is one greater than the largest positive signed word.

[LinuxOutput.lean](../proofs/LinuxOutput.lean) proves that x86-64 division and the AArch64 quotient followed by multiply-subtract produce the digits of Lean's base-ten representation. The [desktop helper](../native/desktop/decimal.h) writes digits in reverse order and then reverses just those digits. Its model gives the same line within the 32-byte buffer.

For a certified bitwise function, `LinuxOutput.console` connects the argument proof, call and return to the requested output bytes. Removing the newline and parsing the result recovers the same word. The Linux model stores the newline at RSP on x86-64 and one byte below X28 on AArch64. Given a writable 21-byte window ending there, it proves each byte's position and preserves every byte outside the line. A returned byte count equal to the line length selects status 0. A short count or a negative error selects 1.

The [same tests](../tests/linux_arguments.py) compare both output templates to the compiled Lights callers and change the digit offset from 48 to 49 as a negative control. They check 111 outputs per path, including both signs around powers of ten through 10¹⁸. Two more runs per path use `/dev/full` and a child file size limit of seven bytes. The latter must leave exactly `-922337` in the file and exit with status 1.

These are local checks. The theorem assumes the instruction meanings and a returning syscall. It covers the requested bytes and the response to the return value. It cannot guarantee delivery by the OS. The desktop model assumes reversal of the digit region and does not verify the C compiler or native Windows and macOS execution.

## Linked desktop callers

The selector can be correct and still return the wrong answer if its caller passes the mask in the wrong position. A second problem is a call that lands one instruction past the entry point. Both changes can leave the complete, checksummed module intact.

The [bridge checker](../tools/desktop_bridge.py) locates the unique module and the preceding caller in the executable text section of a Windows PE or macOS Mach-O file. It checks the platform argument registers, checksum loop, stack setup, each input transfer, call target, result store and recovery addresses. A failed checksum must skip the call and the store. On ARM64 that path also skips the private stack allocation.

With `--word-proof`, [DesktopBridge.lean](../proofs/DesktopBridge.lean) requires the exact caller bytes from entry through return. It checks the distance to the module, including alignment, and matches the module header to the target and arity. Lean proves that the modeled copies prepare the same argument stack used by the function proofs. A successful return writes one result word. Failure leaves the result untouched. A successful result of 65 and an integrity failure with status 65 remain distinct.

To check a Windows file on the build machine, use the module from the selector example above. For macOS change the target suffix to `macos` and pass `--macos-image`. Repeat the image option in module order for a batch. Each linked image can be up to 4 MiB.

```sh
python3 -B -m native.desktop.build examples/ports/mask-x86_64.kn \
  --spec examples/specs/mask.kn --target x86_64-windows --word-proof -o build/selector.exe
python3 -B -m tools.word_replay --spec examples/specs/mask.kn \
  --windows-image build/selector.exe --certificate build/Linked.lean build/x86_64.kpm
```

The JSON report includes the executable digest and byte offsets for the caller and module. The [published archive proof](proofs/Desktop.lean) contains 24 callers, one Windows and one macOS caller per CPU for each of six programs. The [tests](../tests/desktop.py) match their module bytes to the six word certificates. They also flip every instruction bit in the four selector callers. All 5,104 changes were rejected. The unreachable padding after the return is excluded from that count.

These checks assume entry at the identified caller, the modeled instruction meanings, valid buffers and enough stack space. They do not verify the C argument parser, the path from OS startup to the caller, the loader or the physical CPU. The Linux command-line programs use a separate entry stub.

## Register and memory effects

On x86-64, `48 01 c8` adds RCX to RAX. Changing the last byte to `c1` still computes a sum, but now the sum overwrites RCX. On ARM64 the analogous change switches the first byte of `00 00 01 8b` to `01`. A test of the sum alone could miss either change.

[InstructionEffects.lean](../proofs/InstructionEffects.lean) decodes the register fields of the [11 checked operations](language.md#native-instructions) on each CPU. It uses the bytes from the arithmetic and bitwise replay encoders. It checks the x86 ModRM addressing mode and register direction. On ARM64 it distinguishes the zero register from the stack pointer and checks the shift fields.

For every initial register file, memory and choice of clobbered flags, Lean proves five properties.

* `transition` identifies the 64-bit result in RAX or X0. Both inputs are already in registers.
* `footprint` preserves all other general registers and every byte of data memory. The instruction pointer advances by the instruction length modulo 2⁶⁴. ARM64 condition flags are unchanged. On x86-64, NOT preserves the arithmetic flags and INC and DEC preserve carry. The model permits arbitrary values for other clobbered arithmetic flags.
* `arithmetic` transfers any postcondition of the signed replay step to the resulting registers when the mathematical result fits in a signed word. This range check rules out silent wraparound.
* `field` connects the signed addition and subtraction steps in the word checker to the register decoder. It requires an exact signed result at each step.
* `bitwise` shows that the resulting registers and temporary stack match the word replay step for every input bit pattern.

After building the proof dependencies above, run `lean -j1 -t0 -DwarningAsError=true proofs/InstructionEffects.lean` with the same `LEAN_PATH`. To compare the compiler with Clang's integrated assembler and replay both Metal spellings, use the checkout's compiler, solver, Lean, Clang and GNU binutils on x86-64 Linux.

```sh
make cross solver
python3 -B -m unittest tests.word_replay.Arithmetic.test_instruction_effects
```

The [test](../tests/instruction_effects.py) builds 44 modules with inputs 7 and 13, using just 7 for unary operations. It compares assembly and literal source for each encoding, checks the literal bytes against LLVM and asks Lean to compare each complete module with its expected frame. Six controls change the destination, use the first input twice, select a memory operand or shift an operand. Metal rejects all six in the two-input expression. Lean models the changed register results where supported and refuses the memory and shifted forms.

These register proofs begin with the operands in registers. They assume normal instruction fetch and exclude hardware faults and unrestricted assembly.

## Bitwise stack frames

For `spec(a,b,m)`, the caller pushes `a`, then `b`, then `m`. In a regular frame, the saved frame pointer and return address take the first two words. The selector reads `m` at byte offset 16, `b` at 24 and `a` at 32. Loading `b` in place of `m` would stay inside the argument area and still give the wrong answer.

The selector and voter certificates require `stack0` on x86-64 and `stack1` on ARM64. [WordStack.lean](../proofs/WordStack.lean) checks the frame bytes and decodes each proposed instruction sequence independently of the encoder. It checks signed and wide constants, argument displacements, saves, restores and bitwise operations. It also checks the six-byte x86-64 identity function, which reads its argument directly above the return address.

For arbitrary input words and initial memory, Lean proves that the modeled call returns the specified result, preserves all arguments and restores the previous frame pointer and return address. The stack cursor returns to the argument area. On x86-64 this cursor is RSP. On ARM64 it is the private X28 register. The frame, arguments and temporary words fit the module's declared byte budget. Writes cannot alter memory outside that region. Popped words may retain old values.

The model uses aligned eight-byte cells with room for the frame and arguments in the 64-bit address space. It starts with supplied input values and a return address. It does not verify the host code that obtains them. Signed arithmetic and branches still use a separate replay model.

The [tests](../tests/word_replay.py) rebuild a copy of the encoder with six changes. They shift the argument on both CPUs, omit a save, pop two words instead of one, move the identity load and restore a different register. The independent checks detect all six. Run them with `python3 -B -m unittest tests.word_replay.Replay` after `make cross`.

## Certificate sizes

The [token test](../tests/benchmarks.py) counts each file separately with `o200k_base`. The two-CPU certificate includes both modules and the specification. The median and protected identity certificates also include separate Linux function bytes. An agent can check these files locally without including the generated proof in its prompt.

| Program | Portable source | Separate specification | Generated certificate |
| --- | ---: | ---: | ---: |
| Clamp | 12 | 13 | 1,203 |
| Interval | 14 | 15 | 1,399 |
| Selector | 18 | 20 | 1,326 |
| Voter | 19 | 22 | 1,492 |
| Replace bits | 54 | 19 | 1,546 |
| Predictor | 56 | 43 | 2,987 |
| Odd number | 57 | 60 | 3,084 |
| Median | 46 | 44 | 6,105 |
| Protected identity | 62 | 7 | 7,587 |

The replacement source includes two laws. These counts exclude the shared Lean libraries, retries and tool output.

## Two-register arithmetic

The [predictor](../examples/predict.kn) extends a line two samples beyond the current reading. It clamps both readings to ±1,844,674,407,370,955,161, the largest symmetric bound that keeps the result in a signed word. With opposite extremes the result has magnitude five times the bound. Increasing it by one makes the final addition unsafe.

The portable function takes 56 tokens, the x86-64 source 87 and the AArch64 source 95. The shared specification adds 43 tokens. The [table](#certificate-sizes) counts the generated proof separately.

The [x86-64](../examples/ports/predict-x86_64.kn) and [AArch64](../examples/ports/predict-aarch64.kn) ports subtract the previous reading, multiply the difference by two using literal instruction bytes and add the current reading. The [rule](../examples/specs/predict.kn) gives the same result as a weighted sum. Lean checks the intermediate arithmetic for every pair of signed inputs and matches the function bytes in both Linux images. The [test](../tests/word_replay.py) changes subtraction to addition, repairs the checksum and requires the proof to fail.

The [desktop test](../tests/desktop.py) builds each CPU port with `--word-proof` for Linux, Windows and macOS. It checks the Linux function frame and the caller and portable module in each PE and Mach-O image. Only Linux execution was tested for this example, with AArch64 under QEMU.

```sh
make cross
for cpu in x86_64 aarch64
do
  src="examples/ports/predict-$cpu.kn"
  ./metal-cross build "$src" --target "$cpu" --strict --spec examples/specs/predict.kn \
    --module -o "build/predict-$cpu.kpm"
  ./metal-cross build "$src" --target "$cpu" --strict --spec examples/specs/predict.kn \
    -o "build/predict-$cpu"
done
python3 -B -m tools.word_replay --spec examples/specs/predict.kn \
  --linux-image build/predict-x86_64 --linux-image build/predict-aarch64 \
  --certificate build/Predict.lean build/predict-x86_64.kpm build/predict-aarch64.kpm
cmp build/Predict.lean docs/proofs/Predict.lean
```

## Signed arithmetic and branches

The [odd number rule](../examples/specs/odd.kn) defines the signed 64-bit residue of `2*x+1`. At the largest signed input the rule computes 18,446,744,073,709,551,615 before subtracting 2⁶⁴. A signed word cannot hold that intermediate value.

The [x86-64](../examples/ports/odd-x86_64.kn) and [ARM64](../examples/ports/odd-aarch64.kn) implementations first bring the input into the interval from −2⁶² through 2⁶²−1. They use checked assembly for the doubling and literal instruction bytes for the increment. The [portable function](../examples/odd.kn) uses multiplication and addition. All four modules satisfy the same rule. [OddLaw.lean](../proofs/OddLaw.lean) connects the two assembly modules to the signed residue and rules out an even result.

```sh
for cpu in x86_64 aarch64
do
  ./metal-cross build "examples/ports/odd-$cpu.kn" --target "$cpu" \
    --module --spec examples/specs/odd.kn -o "build/odd-$cpu.kpm"
done
python3 -B -m tools.word_replay --spec examples/specs/odd.kn \
  --certificate build/OddProof.lean build/odd-x86_64.kpm build/odd-aarch64.kpm
cmp build/OddProof.lean docs/proofs/Odd.lean
```

The [decoder](../tools/arithmetic_replay.py) proposes a structured program. [Lean](../proofs/ArithmeticReplay.lean) independently reconstructs the complete module, including the destinations of forward branches. Each branch skips a known number of bytes on x86-64 or four-byte instructions on ARM64. Both modules can share an execution proof when they decode to the same operations. Each still requires its own byte comparison.

The proof checks every input and arbitrary initial accumulator and operand registers. A local must be written before it can be loaded. Each push must fit, every restore needs a saved value and the final stack must be empty. On every executed path, every arithmetic result must fit the signed range. A test raises a cap by one so that `y+1-1` overflows only at the largest input. The final answer would still equal `y` under wrapping arithmetic. Lean rejects the addition on both CPUs.

### Signed stack frames

The six signed examples require a second theorem for each CPU. [ArithmeticStack.lean](../proofs/ArithmeticStack.lean) follows the same program using addresses in one memory. The caller pushes the inputs in source order. Local zero is eight bytes below the saved frame pointer. With two locals, the first temporary belongs 24 bytes below that pointer even if the function has only initialized one local.

Lean checks the frame size, load and store offsets, temporary pushes and pops, and the two words consumed by a median. It checks the exact byte spans of both branch arms, including the jump that skips an alternative. On x86-64 the displacement starts after the jump. On ARM64 the displacement includes the branch instruction itself.

For every input and allowed fault observation, the selected arm must leave a valid state for the continuation. The function must return the specified result, recover the frame pointer and return address, preserve the arguments and leave memory outside its reserved region unchanged. A protected read may repair exactly three or four adjacent words. In a triple the checker proves that the neighboring fourth word keeps its original value.

The [tests](../tests/word_replay.py) check all eight argument positions and all 64 local offsets on both CPUs. They also check nested branches and empty alternatives. A separate test rebuilds the encoder with seven changes. These shift a local, turn a store into a load, reverse the protected address calculation, shorten a median pop, change two jump distances and invert a branch. Recomputing the module checksum cannot hide those changes from the stack checker.

The proof uses aligned eight-byte cells, mathematical integers and the instruction meanings in the replay model. It starts with supplied inputs and a return address. The [linked caller proof](#linked-desktop-callers) separately checks argument placement. Calls between functions, invalid memory mappings and faults outside the protected observations remain outside the signed stack proof.

## Protected reads

The [sensor function](../examples/sensors.kn) takes three signed readings. Its [rule](../examples/specs/median.kn) gives the interval between each pair. Only the median lies in all three intervals. Lean must show that no second signed word satisfies the same bounds. Dropping the last pair allows every answer from 1 to 2 on inputs 1, 2, 3. The checker rejects that weaker rule.

```metal
spec(a,b,c) =
  min(a,b) <= out <= max(a,b) &&
  min(a,c) <= out <= max(a,c) &&
  min(b,c) <= out <= max(b,c)
```

[SensorLaw.lean](../proofs/SensorLaw.lean) proves that any two readings inside a closed interval keep the answer inside it. When they agree, their value is the only possible answer. The third reading can be any signed word. Independently, one stored copy may be wrong at each protected read.

```sh
make cross
for cpu in x86_64 aarch64
do
  ./metal-cross build examples/sensors.kn --target "$cpu" \
    --spec examples/specs/median.kn --module -o "build/median-$cpu.kpm"
  ./metal-cross build examples/sensors.kn --target "$cpu" \
    --spec examples/specs/median.kn -o "build/median-$cpu"
done
python3 -B -m tools.word_replay --spec examples/specs/median.kn \
  --linux-image build/median-x86_64 --linux-image build/median-aarch64 \
  --certificate build/MedianProof.lean build/median-x86_64.kpm build/median-aarch64.kpm
cmp build/MedianProof.lean docs/proofs/Median.lean
```

Pass one `--linux-image` per module in the same order. For the median and [four-copy identity](../examples/protected.kn), `linux0` and `linux1` require the direct Linux function bytes and the certified module to encode the same program. A failing vote reports 66. A failed `watch` reports 67. The module branches to its host continuation, while the Linux version requests process exit. The proof checks both encodings and their different jump distances.

[Monitor.lean](../proofs/Monitor.lean) uses the same action list for voting and encoding the instructions. A successful read must restore all copies. The second operand register may still contain the damaged word. The proof follows the rest of the computation for every possible value of that register.

| Storage | Required agreement | If exactly two copies are wrong |
| --- | --- | --- |
| `keep` | Two of three | Matching errors win. Three different words stop the program. |
| `keep[4]` | Three of four | The vote stops, including when both wrong words agree. |

The function proofs assume at most one wrong copy per read, a stable snapshot during the vote and reliable repair stores. A fresh fault can affect a different word on the next read. The refusal and matching-error theorems describe individual votes outside that assumption.

## What qualifies

- A batch contains one or more modules for one specification and one instruction model. Each KPM1 module has one function starting at byte 32. Calls, loops, tasks, arbitrary jumps and unrestricted assembly fall outside both models.
- The bitwise model accepts arguments, signed literals, `bit`, `bor`, `bxor` and `bnot` in straight-line expressions. It recognizes the short x86-64 identity function too. A [mixed expression](#replacing-bits-with-arithmetic) can also contain addition without carries and subtraction without borrows. Its separate rule still uses bitwise expressions.
- The signed model accepts the encodings in [ArithmeticReplay.lean](../proofs/ArithmeticReplay.lean) for argument loads, up to 64 local slots initialized in order, signed comparisons, conditional min and max, median selection, three-copy and four-copy reads, watches, structured forward branches, negation, addition, subtraction, multiplication, doubling, increment and decrement. Other compiler optimizations may produce unsupported encodings.
- Use `spec(a,b)=out==EXPRESSION` with distinct ASCII names and canonical signed decimal literals. Signed rules also allow a block with up to 64 initial `let` bindings, parentheses, unary minus, `+`, `-`, `*`, `if` with a single comparison, `min`, `max`, `clamp(x,lo,hi)` with proven ordered bounds and `int(a<=b<=c)`. Instead of equality, a signed rule can give one to 32 ranges of the form `lo<=out<=hi` joined by `&&`. The checker matches tokens, scope and operator precedence. Specification arithmetic uses mathematical integers. Proof automation uses Lean's linear integer arithmetic tactic, so nonlinear identities may need a different proof.
- Each invocation accepts at most eight modules, eight parameters and 4,096 bytes per specification or module. Each optional Linux image may contain up to 16,384 bytes. Expression and branch nesting are limited to 48 levels. Timeouts and exhausted Lean budgets fail the check. Metal's local bitwise proof path also counts `out` toward its eight-slot limit.

## Bitwise equivalence

The Python decoder proposes a word expression for the actual instructions and another for the independent rule. The [Lean theorem](../proofs/WordReplay.lean) requires three checks in the kernel.

1. Re-encode the machine expression and compare it with the complete KPM1 file. This covers argument offsets, immediate values, saves, restores, operations, frame, return, arity, target, entry, lengths, stack budget, trailer and CRC32C.
2. Match the rule expression against the original specification one token at a time. The parameter list fixes the input order.
3. Compare both expressions for every assignment of one bit per input, keeping each literal's exact 64 bits. Each operation depends only on the same bit of each input. The [projection theorem](../proofs/WordProof.lean) lifts that comparison to all signed word inputs.

The execution theorem starts with arbitrary accumulator and operand registers. Argument loads read only valid argument slots. Each save must fit in the declared temporary space, each restore must have a saved word and the final temporary stack must be empty. The result must equal the specified word. The [tests](../tests/word_replay.py) bypass the front end and ask Lean to reject incorrect module bytes, a different specification file and a false equivalence separately.

## What remains trusted

These proofs assume the modeled instruction meanings, valid argument and stack storage, and the calling convention. They exclude faults outside the protected snapshots, including damage to instructions, registers, unrelated stack cells and addresses. The register proof covers flag preservation for the checked operations. It excludes exact values of clobbered flags, instruction timing, the bridge, startup code, console I/O, linker, loader and OS. The file reader and proof invocation connect a certificate to the files a caller selected. The checksum detects corruption and supplies no publisher identity.

## Native evidence

The [recorded desktop run](https://github.com/ParkerrDev/metal-lang/actions/runs/49236151560) executed 17 cases each for the selector and voter, 15 each for the clamp and odd number, and 13 each for the interval and median on each of six native targets. The [receipts](desktop-replay.json) and [hashes](desktop.csv) cover the whole seven-program kit. A later offline replay matched six certificates to the function bytes in all 36 corresponding executables. The [program checker](program-replay.md) uses a separate decoder and Z3 to check the six Lights executables, which call multiple functions. The four-copy example is separate from the archive. This was a check of archived files. The original run predates the independent checker.

With the unpacked artifact, run `python3 -B -m tools.ports build/recorded --word-proof --program-proof` from the checkout. The [archive check](../tools/ports.py) verifies all 42 executable digests and six case files, rebuilds the programs and decodes the 28 Windows and macOS callers. Lean checks 24 of those callers against their word modules. The remaining four call Lights, which has a separate program proof. See the [download instructions](../native/desktop/README.md#rebuild-the-native-replay). The hosted artifact may expire. The published Lean certificates remain independently replayable. These public checks do not count as acceptance runs.

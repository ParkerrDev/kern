# Check emitted word instructions in Lean

A selector keeps bits from `a` where the mask `m` is set and takes the rest from `b`. The [function](../examples/mask.kn) combines two masked values with OR. Its [specification](../examples/specs/mask.kn) uses an equivalent XOR expression.

```kern
spec(a,b,m) = out==bxor(b,bit(bxor(a,b),m))
```

One incorrect instruction can change the answer. Replace the final OR with AND and recompute the checksum. Both changed modules pass the integrity audit. With `a=0`, `b=-1` and `m=0`, the rule requires −1 and the changed code gives 0. The independent checker reports those inputs on both CPUs. It reads the code as data.

## Replay the published proofs

From this checkout with Lean 4.34.0, run the following commands. These proofs need no Kern compiler, Python or solver.

```sh
mkdir -p build/replay
export LEAN_PATH="$PWD/build/replay"
lean -j1 -t0 -DwarningAsError=true -o build/replay/WordProof.olean proofs/WordProof.lean
lean -j1 -t0 -DwarningAsError=true -o build/replay/WordReplay.olean proofs/WordReplay.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Mask.lean
lean -j1 -t0 -DwarningAsError=true docs/proofs/Voter.lean
```

The [selector](proofs/Mask.lean) and [voter](proofs/Voter.lean) each contain the specification bytes and two complete modules. The theorem `checked0` covers x86-64 and `checked1` covers AArch64. Lean prints the axioms used by each theorem. The checked files use `propext`, `Classical.choice` and `Quot.sound`.

## Check your own module

On x86-64 Linux with the [build dependencies](../README.md) and Lean installed, run the following in a fresh output directory. The source can use portable expressions, checked assembly or checked literal bytes.

```sh
make cross
for cpu in x86_64 aarch64
do
  ./kern-cross build "examples/ports/mask-$cpu.kn" --target "$cpu" \
    --module --spec examples/specs/mask.kn -o "build/$cpu.kpm"
done
python3 -B -m tools.word_replay --spec examples/specs/mask.kn \
  --certificate build/SelectorProof.lean build/x86_64.kpm build/aarch64.kpm
cmp build/SelectorProof.lean docs/proofs/Mask.lean
```

The [checker](../tools/word_replay.py) returns JSON with the SHA-256 of the rule and each module. Use `--target x86_64` or `--target aarch64` to require a particular CPU. Without that option it reads the machine field in each file. The optional certificate path must be new. Any unsupported input, mismatched result, missing proof tool or failed proof gives a nonzero exit. A semantic mismatch includes a concrete `model` in the JSON diagnostic.

To require this check as a condition of publishing a [desktop executable](../native/desktop/README.md), use the desktop builder.

```sh
python3 -B -m native.desktop.build examples/mask.kn --word-proof \
  --spec examples/specs/mask.kn --target x86_64-linux -o build/selector
./build/selector 43 40 1
```

The output is `41`. On Linux the builder compares the complete function before the ELF entry stub with the proved module body. On macOS and Windows the builder requires the complete module to appear exactly once in the linked executable. Failure preserves any existing destination.

## What qualifies

- The module has one straight-line word function with its entry at byte 32. Arguments, signed literals, `bit`, `bor`, `bxor` and `bnot` can nest. The checker recognizes the short x86-64 identity function too. Calls, local variables, branches, tasks and unrestricted assembly are outside the supported grammar.
- The rule has the form `spec(a,b)=out==EXPRESSION`. Use distinct ASCII parameter names and canonical signed decimal literals. Whitespace can separate tokens. Comments, additional clauses, type annotations and alternative answers are outside the grammar.
- The checker accepts up to eight modules per invocation, eight parameters per rule, 48 expression levels and 4,096 bytes per input file. These are ceilings. A timeout or exhausted Lean budget fails the check. The compiler's local proof path counts the extra `out` variable toward its own eight-slot limit. Seven arguments plus `out` fit.

## Why the proof works

The Python decoder proposes a word expression for the actual instructions and another for the independent rule. The [Lean theorem](../proofs/WordReplay.lean) requires three checks in the kernel.

1. Re-encode the machine expression and compare it with the complete KPM1 file. This covers argument offsets, immediate values, saves, restores, operations, frame, return, arity, target, entry, lengths, stack budget, trailer and CRC32C.
2. Match the rule expression against the original specification one token at a time. The parameter list fixes the input order.
3. Compare both expressions for every assignment of one bit per input, keeping each literal's exact 64 bits. Each operation depends only on the same bit of each input. The [projection theorem](../proofs/WordProof.lean) lifts that comparison to all signed word inputs.

The execution theorem starts with arbitrary accumulator and operand registers. Argument loads read only valid argument slots. Each save must fit in the declared temporary space, each restore must have a saved word and the final temporary stack must be empty. The result must equal the specified word. The [tests](../tests/word_replay.py) bypass the front end and ask Lean to reject incorrect module bytes, a different specification file and a false equivalence separately.

The proof assumes the modeled instruction meanings, valid argument and stack storage, and the calling convention. It omits hardware faults, flags, instruction timing, physical addresses, the bridge, startup code, console I/O, linker, loader and OS. The file reader and proof invocation connect a certificate to the files a caller selected. The checksum detects corruption and supplies no publisher identity.

## Native evidence

The [recorded desktop run](https://github.com/ParkerrDev/kern/actions/runs/49236151560) executed 17 public cases per function on each of six native targets. The [receipts](desktop-replay.json) and [hashes](desktop.csv) cover the whole seven-program kit. A later offline replay matched the selector and voter certificates to the function bytes in all 12 corresponding executables. This was a check of archived files. The original run predates the independent checker.

With the unpacked artifact, run `python3 -B -m tools.ports build/recorded --word-proof` from the checkout. The [archive check](../tools/ports.py) verifies all 42 executable digests and all six case files before finishing the proof comparison. See the [download instructions](../native/desktop/README.md#rebuild-the-native-replay). The hosted artifact may expire. The two proof files above remain independently replayable. These public checks do not count as acceptance runs.

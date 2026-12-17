# Matched CLI study, edition 4

Add Fire to all 44 [edition 3](edition3.md) entries before timing. Keep the
[original design](design.md), 96 programs, 24 families, 160 answers per
launch and both sessions. Run a fresh permutation of all 45 entries for
every warmup and measured block pair. Reverse each pair. Check source, build
plan, executable and runtime hashes before reusing a build. Reuse no timings.
Run the separate startup probe, extra correctness inputs and 24-program
batch-size control across this same field. Keep those controls separate from
the primary comparison. The index uses the existing scoring rule.

Apply Holm and simultaneous intervals to 44 planned elapsed-time comparisons
with C. The 990 possible pairs and alternate metrics remain exploratory.
This extension follows earlier results and a user request. The workloads and
implementations are deliberately selected, with correlated programs and a
single host. Neither inclusion nor a rank establishes a general language effect.

## Which Fire this measures

[Fire](https://firelang.si/) has two dialects. Checked Fire proves contracts
and arithmetic ranges with Z3. Its effects cover console output, locks and
files, with no access to process arguments. The compiler's `--system` dialect
uses wrapping words, raw memory and C library calls, and skips the proof pass.
Fire's own compiler and command-line tools use it.

Every program here reads its inputs from process arguments, so the whole file
uses the system dialect. **This entry says nothing about Fire's contracts or
proofs.** It carries no safety credit in the index, and neither does any other
entry.

[The emitter](fire.py) lowers the shared program trees to tail-recursive
functions. Each assignment becomes a `let`, as in the Alien and Gig programs.
Loops that produce one value return it. Other loops continue the program from
their exit. Fire words are unsigned, so comparisons that could see a negative
value call a shared signed helper. The emitter works out which ones from the
assignments. Equality needs no helper. A test checks that no division sees a
negative operand on the fixed inputs.

String length is read once per call with `strlen`. Programs that need a table
allocate and free 257 words. Memory access has no bounds checks, as in C. The
loop functions count toward each program's tokens. The helpers for signed
comparison, allocation, parsing, dispatch and output count in the complete
source total.

## Rebuild Fire

Use Linux x86-64 with a C compiler, binutils and glibc 2.39 or newer for the
compiler. From a fresh directory, run the following in one shell.

```sh
curl -fsSLO https://github.com/justrach/firelang/releases/download/v0.0.3.2/fire-0.0.3.2-linux-x64.tar.gz
echo "b0b2e7ad386bd5ef7fd1de1c5bcea0093674c436a892266cb7db3be789defeb9  fire-0.0.3.2-linux-x64.tar.gz" | sha256sum -c
tar xzf fire-0.0.3.2-linux-x64.tar.gz
export FIRE_ROOT="$PWD/fire-0.0.3.2-linux-x64"
```

Version 0.0.3.2 was the latest release when this edition was prepared, even
though tags 0.1.0 and 0.2.0 exist. It was published after both. The builder
checks the compiler and link script digests, compiles with `--system` and links
with the kit's own release profile.

## Other builds

Swift was rebuilt with 6.4.4 after the host updated its shared runtime. C#, F#
and Visual Basic kept their builds and the exact .NET 10.0.14 runtime. The other
40 earlier entries kept their verified builds.

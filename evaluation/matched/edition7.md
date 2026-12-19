# Matched CLI study, edition 7

Add [Rattle](https://github.com/anthropics/rattle) to all 83
[edition 6](edition6.md) entries before timing, for a field of 84 entries.
Keep the [original design](design.md), 96 programs, 24 families, 160 answers
per launch and both sessions. Run a fresh permutation of all 84 entries for
every warmup and measured block pair. Reverse each pair. Check source, build
plan, executable and runtime hashes before reusing a build. Reuse no timings.
Run the separate startup probe and the extra correctness inputs across this
same field. The index uses the existing scoring rule.

Apply Holm and simultaneous intervals to 83 planned elapsed-time comparisons
with C. The 3,486 possible pairs and alternate metrics remain exploratory.
This extension follows earlier results and a user request. The workloads and
implementations are deliberately selected, with correlated programs and a
single host. The Rattle port was written for this study from the shared trees,
not by the language's authors. Neither inclusion nor a rank establishes a
general language effect.

## Rattle

Rattle is a language from Anthropic whose compiler proves programs safe and
carries the proof down to the executable through a verified backend. It
publishes no prebuilt compiler. The compiler used here was bootstrapped from
source at commit 3237c1496bb7566637d2bacf51c67d8c984d4e56 with the
repository's own `bootstrap.sh`, which ends with two O3 builds that must match
byte for byte. The resulting `build/rattle` has SHA-256
f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0.

Plain Rattle asks for a written proof at every arithmetic operator and index.
The repository documents a Rust dialect as the route for code without
contracts: overflow, division by zero and a bad index abort, and the build
proves the crate memory safe with no written proof. The port uses that
dialect, statement for statement from the shared trees, over `i64`. A text is
a `&[u8]`. The suite is one `rattle_binary` with `o3 = True`, built by Bazel
through the repository's rules, which is the documented release build.

The checked arithmetic is the language's default in this dialect, so it stays
on, as the default integer behaviour does for every other entry.

### Rebuild Rattle

Clone Rattle with its `antt` and `x86-model` neighbours, run `./bootstrap.sh`
in `rattle/` (four to six hours on 12 cores) and compare the SHA-256 it prints
with the one above. Then lay out `$AGENT_TOOLS/Rattle/` with `rattle` as a
link to that checkout and `bin/bazel` as Bazelisk. The [module](catalogue/rattle.py)
writes a Bazel module beside the suite that points at the checkout and
registers the same pinned nightly Rust toolchain and build flags as Rattle's
own module, because Bazel builds AnTT, the proof checker, with it. The first
build checks Rattle's logic and standard library, then proves and compiles the
suite. A program that fails its proof does not build.

```sh
python -m evaluation.matched.catalogue.check rattle --extra
```

## Batch-size control

The 24-program batch-size control is not part of this edition. In edition 6
BHC (Haskell) could not finish one program at 1,280 inputs within the time
limit and Vera ran out of WebAssembly heap, so the control would not cover
the same field as the index.

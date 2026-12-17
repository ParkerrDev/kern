# Matched CLI study, edition 3

Add Alien and Gig to all 42 [edition 2](expanded.md) entries before timing.
Keep the [original design](design.md), 96 programs, 24 families, 160 answers
per launch and both sessions. Run a fresh permutation of all 44 entries for
every warmup and measured block pair. Reverse each pair. Check source, build
plan, executable and runtime hashes before reusing a build. Reuse no timings.
Run the separate startup probe, extra correctness inputs and 24-program
batch-size control across this same field. Keep those controls separate from
the primary comparison. The index uses the existing scoring rule.

Apply Holm and simultaneous intervals to 43 planned elapsed-time comparisons
with C. The 946 possible pairs and alternate metrics remain exploratory.
This extension follows earlier results and user requests. The workloads and
implementations are deliberately selected, with correlated programs and a
single host. Neither inclusion nor a rank establishes a general language effect.

## Rebuild the two additions

Use Linux x86-64, a C compiler, Git and Zig 0.17.1. From a fresh directory
with the local benchmark kit, run the following in one shell.

```sh
git clone https://github.com/alienlang/alien.git
git -C alien checkout --detach 90471fcc6b95c74dc9554c997d45f861368291c5
git clone https://github.com/UBIDECO/gig.git
git -C gig checkout --detach bbb382f10a7083cca665469a4387e30e14e0767f
(cd gig && zig build -Dno-lib)
export ALIEN_ROOT="$PWD/alien" GIG_ROOT="$PWD/gig"
```

The [builder](functional_build.py) runs the pinned Alien compiler under
its C bootstrap VM and writes an O2 native ELF. The VM never runs inside
the timer. Gig builds a native executable with ReleaseFast and its own
standard library. Both use the [shared program trees](functional.py) with
immutable bindings and tail calls for loops. The generated loop functions
count toward each program's tokens. Alien uses vectors. Gig allocates and
frees its table inside each affected kernel. The shared driver includes its
bounds-checked pointer accessors, counted in the complete source total.
Allocation, dispatch, checks and I/O all contribute to elapsed time.

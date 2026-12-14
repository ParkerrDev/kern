# Verify Todo without a Kern compiler

The archive contains six application kits, six reference kits, the native code checkers, 130 solver queries and the Lean sources. The checksums detect changes against the enclosed list. They are unsigned. Use a trusted copy of the archive.

## Replay

Install Python 3.10 or newer, Z3 and Lean. The recorded run used Z3 5.5.0 and Lean 4.34.0. Put both executables on PATH. Extract the ZIP and run these commands in its `kern-todo` directory. Choose a new output directory for each replay.

```sh
sha256sum -c SHA256SUMS
python3 -B -m tools.todo_task_replay kits --check --queries replay
diff -r queries replay
python3 -B -m tools.todo_replay
```

The commands read the native programs as data. They run without a network connection, a window or the Kern compiler. The first replay compares the generated reports with the recorded results, including the module and query hashes. The last command checks the reference kits and 19 Lean theorems. The reference kits are under `docs/downloads/todo`.

## What to inspect

The report in `docs/proofs/TodoTask.json` lists the checked byte ranges in each module and the SHA-256 of each query. Linux, macOS and Windows must contain identical task bytes for a given CPU. Both x86-64 and ARM64 are checked.

* The first 20 queries check the pure models against an independent specification and five interaction laws.
* Each CPU has 11 edit queries and 11 pointer queries. A release must follow the original key and button or leave the rows alone.
* Five reset queries per CPU check initialization in both modes from arbitrary old memory. Nine clock queries check the motion predicate, a single animation step and preservation of its input bounds.
* The 19 update queries per CPU cover all ten operations, including their arguments, keyboard navigation, scrolling, the time split and the signed hit result.

Queries named `domain-` require witnesses. The other queries search for counterexamples. Lean proves the list, byte move, navigation and clock properties separately. In particular, splitting a valid time interval into two updates preserves the final animation and fractional remainder if nothing intervenes.

## Assumptions

An update starts with valid arguments and, except at reset, consistent task state. The model assumes a private nonwrapping arena, separate sufficient stack, immutable code and tables, a clear x86 direction flag and the modeled instruction semantics. The clock needs room for the requested whole ticks, at most 60. Edits need room for another 15 ticks. The decoder, solver translation and correspondence with Lean remain trusted. Dispatch, stream I/O, drawing, the linker and platform hosts remain outside these proofs. Replaying the checks does not establish that a window ran on the local device.

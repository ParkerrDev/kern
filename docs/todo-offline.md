# Verify Todo without a Kern compiler

The archive contains six application kits, six reference kits, the native code checkers, 226 solver queries and the Lean sources. The checksums detect changes against the enclosed list. They are unsigned. Use a trusted copy of the archive.

## Replay

Install Python 3.10 or newer, Z3 and Lean. The recorded run used Z3 5.5.0 and Lean 4.34.0. Put both executables on PATH. Extract the ZIP and run these commands in its `kern-todo` directory. Choose a new output directory for each replay.

```sh
sha256sum -c SHA256SUMS
python3 -B -m tools.todo_task_replay kits --check --queries replay
diff -r queries replay
python3 -B -m tools.todo_replay
```

The commands read the native programs as data. They run without a network connection, a window or the Kern compiler. The first replay compares the generated reports with the recorded results, including the module and query hashes. The last command checks the reference kits and 48 Lean theorems. The reference kits are under `docs/downloads/todo`.

## What to inspect

The report in `docs/proofs/TodoTask.json` lists the checked byte ranges in each module and the SHA-256 of each query. Linux, macOS and Windows must contain identical task bytes for a given CPU. Both x86-64 and ARM64 are checked.

* The first 20 queries check the pure models against an independent specification and five interaction laws.
* Each CPU has 11 edit queries and 11 pointer queries. A release must follow the original key and button or leave the rows alone.
* Five reset queries per CPU check initialization in both modes from arbitrary old memory. Nine clock queries check the motion predicate, a single animation step and preservation of its input bounds.
* The 19 update queries per CPU cover all ten operations, including their arguments, keyboard navigation, scrolling, the time split and the signed hit result.
* Per CPU, 12 stream queries check the first read and later reads separately. Ten dispatch queries cover input validation, call arguments, status codes and full row dumps. Eight reply queries check the 56-byte header and the sample of up to 12 rows.
* Each CPU has 18 bridge queries covering both native callbacks, including address overflow, partial reads, failed writes, error codes and cursor bounds. For each system the checker decodes the bridge in the host file and resolves the installed addresses. The `bridge.hosts` offsets in the report are file offsets. Task offsets elsewhere are relative to the KSM1 header.

Of the 226 solver runs, 144 require a witness for a `domain-` case and 82 must rule out a counterexample. The two CPUs can produce identical queries. The archive contains 165 distinct query hashes. Lean proves the list, byte move, navigation and clock properties separately. In particular, splitting a valid time interval into two updates preserves the final animation and fractional remainder if nothing intervenes. The stream proof shows that a failed event stops a sequence after the successful prefix, before the next event can run.

In each host, `bridge.hosts[].checksum` records the first instruction, feature probe, word and byte loops, protected length and stored checksum location. A missing path has a null offset. The decoder checks the compiled routes. In `proofs/StreamCRC.lean`, `portable_decision` checks the portable calculation against the hardware model. The theorem `burst_detected` proves that changing any bits within a single span of up to 32 bits in a valid fixed-length image makes it fail. The span can include the stored checksum. This detects a fault without correcting it or authenticating the image.

## Assumptions

The stream checker accepts arbitrary signed 32-bit event words. It checks the guards before the update calls. A nonzero clock marks initialized state. The update proofs assume a consistent snapshot except at reset. The model assumes a private nonwrapping arena, separate sufficient stack, immutable code and tables, a clear x86 direction flag and the modeled instruction semantics. The clock needs room for the requested whole ticks, at most 60. Edits need room for another 15 ticks. The decoder, solver translation and correspondence with Lean remain trusted.

The bridge check begins at the first instruction. It assumes a valid host call, truthful CPU capability reports, a task allocation and two disjoint, correctly mapped stream buffers. Hardware CRC operations follow the reflected CRC-32C model. The checker follows both callbacks. Lean checks that copying a byte at a time or in 16-byte pairs with a byte tail has the same effect on disjoint ranges. Drawing, linking, loading, platform hosts and OS transfers remain outside these proofs. Replaying the checks does not establish that a window ran on the local device.

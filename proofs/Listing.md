# Directory membership and order

[Listing.lean](Listing.lean) proves properties of a finite directory observation. The [binding test](../tests/listing_proofs.py) also checks concrete output from [lls](../utilities/lls.kn) against executable Lean definitions. LAW-011 and LAW-012 remain `NOT_RUN`. The full mapping from arbitrary Metal Lang executions to the model is open.

## Reproduce

Use Linux x86-64 with Lean 4.34.0 (commit `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`), its bundled `leanchecker`, the cross-build tools and `qemu-aarch64-static`. From the repository root run the following commands.

```sh
make metallang metallang-cross
lean -j1 -t0 -DwarningAsError=true proofs/Listing.lean
python3 -B tests/listing_proofs.py --out build/listing-replay
```

Use a new directory or omit `--out` for a temporary run. Supply `--contract /path/to/formal_laws.md` to require the original v0.1 file. By default the runner checks the extracted package when present. Otherwise it reports `contract_available=false` with the expected SHA-256 values only. A changed contract or a changed utility source stops the run.

The output directory contains both Lean modules, their replay logs, rejected assertions, Metal Lang sources, four native images and `evidence.json`. The receipt binds the source, compiler, proof, executable, fixtures, expected and observed streams, flags, dependency files and tools by SHA-256. It assumes a trusted checkout and collision resistance. It provides no signature or independently controlled evaluation. The test directory contains raw Linux filenames including a newline and invalid UTF-8.

## LAW-011

An occurrence carries its name as a list of eight-bit unsigned values, a unique storage position when allocated, an opaque inode label and a directory bit. Multiple names may share an inode. `remember_spec` relates the implementation's first-byte and length tests to a specification that removes empty fields and device-supplied special names before applying the visibility rule. The decoder must reject an empty name before this step. The default excludes dot-prefixed names, `-A` keeps all ordinary names, and `-a` also inserts one synthetic dot and one synthetic double dot at offsets 0 and 2.

* `law011_membership` proves a permutation of whole occurrences. `law011_occurrences` preserves counts under any projection to a natural number, including an inode label or storage position. `law011_alias` covers each eligible entry without requiring distinct inodes.
* `law011_unique` and `law011_once` use the explicit premise that ordinary names in the observation are unique. Each selected name then appears exactly once and each omitted name has count zero. `law011_no_special_descent` excludes synthetic entries from recursive descent in real directory frames.
* `place_disjoint` keeps the terminator of each stored entry before every later start. `packed_spec` preserves the selected names, inode labels and directory bits when fresh offsets are assigned. The first ordinary name starts at 5 in the diagnostic arena.
* `law011_machine_frame` and `law011_lossless` prove the NUL round trip and injectivity, including path prefixes supplied by the caller. `law011_human` proves the LF round trip after escaping control bytes, high bytes and backslashes as lowercase hexadecimal. These results cover the name-only formats. Long metadata fields, link-target framing and human section headers are outside the model.
* `failed_status` proves that later errors cannot restore success after a reported failure. Whether every required native error actually reaches this transition remains an execution obligation.

Stable membership assumes successful, complete enumeration of all ordinary names exactly once, no namespace or relevant metadata changes, valid nonempty components without slash or NUL, successful required lookups and writes, and sufficient space within the documented limits. The model starts after packet decoding. It makes no snapshot claim during mutation. A returned error prevents a complete listing claim.

## LAW-012

`arena_eq` compares two arbitrary NUL-terminated arena suffixes. It proves that trailing storage cannot affect the answer when the names themselves contain no NUL. `lex_spec` identifies the answer with unsigned lexicographic order, including equal names and prefix termination. `unsigned_trans` and `unsigned_total` prove the order properties used by merge.

The reference starts with singleton runs, merges adjacent pairs with the left run winning equality and retains a short final run. `initial_width`, `double_width` and `width_test` show that this schedule has the same run widths and stopping condition as the doubling loop in `sort`. `merge_eq` reduces the executable inner loop to Lean's checked list merge. `pairs_length` bounds the number of rounds. For every finite observation, `law012_order` gives pairwise nondecreasing order, `law012_permutation` preserves complete entries and `law012_stable` preserves the exact order of the subsequence for each equal name. These theorems require neither a stable namespace nor unique names.

## Evidence boundary

The harness pins the whole source digest to `c23037a18cd0eb2e8ecdb9c657ccf91d93563f0f644b91b1798802ffe1d8d745`. Each target gets an unmodified executable and a separate diagnostic executable. The latter preserves every byte before `proc main`, uses the synthetic-entry setup copied from `collect`, and passes a controlled Linux record packet to the original `decode`, `remember`, `sort`, `merge` and `before` routines. It emits the sorted offsets. Repeated names expose which occurrence won a tie. Additional controls call `frame` and `descend` on missing metadata and reject malformed record boundaries and components.

The unmodified executable observes a stable tree with hidden entries, a space, newline, leading hyphen, control and high bytes, prefixes, hard links, a subdirectory and a directory symlink. Python checks the exact output, exit and diagnostic channels, including two locale settings. The runner then generates closed Lean equalities from the observed offset sequences and actual name output in all three visibility modes, including recursive machine output. It checks these with ordinary kernel reduction and replays both modules. Four changed assertions must be refuted. The generic module imports only `Init`. The runner inspects the axiom dependencies of all 47 named model theorems and 48 observed equalities. Only `propext` and `Quot.sound` are permitted.

Trust remains in Lean's kernel and tools, the interpretation of source operations as the stated model, the receipt harness, compiler, runtime, Linux filesystem and CPU. AArch64 executions here use QEMU. There is no proof of the decoder, scratch-array writes, stack discipline, metadata adapter, path construction, generated machine code, or every source-level control-flow path. The concrete equations bind finite observations. They cannot establish those missing refinements or substitute for native hardware, withheld checks or acceptance review.

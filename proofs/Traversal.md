# Finite traversal and symlink policy

[Traversal.lean](Traversal.lean) proves coverage, multiplicity, termination and link policy in a finite graph model. The [public runner](../tests/traversal_proofs.py) checks the [lfind implementation](../utilities/lfind.kn) on a controlled Linux tree and generates Lean equalities for observed results. LAW-013 and LAW-014 remain `NOT_RUN` for acceptance. A general refinement from every source execution to these definitions remains open.

## Reproduce

Use a Linux x86-64 host with Lean 4.34.0 (commit `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`), its bundled `leanchecker`, the cross-build tools and `qemu-aarch64-static`.

```sh
make kern kern-cross
lean -j1 -t0 -DwarningAsError=true proofs/Traversal.lean
python3 -B tests/traversal_proofs.py --out build/traversal-replay
```

Use a new output directory, or omit `--out` for an ephemeral run. The runner checks the original v0.1 formal laws under the extracted package when available. With `--contract /path/to/formal_laws.md` it requires the exact file. Without either input the receipt reports `contract_available=false` with only the expected digests. A changed supplied contract or utility source stops replay.

The receipt records sources, build flags, dependencies, compiler and artifact SHA-256 digests, model assumptions, checker identities, theorem names and dependencies, inputs and observed bytes. The proof subdirectory retains the exact finite graph, typed theorem statements, Lean modules, checker logs and failed assertions. Raw filenames and cyclic symlinks exist only in the disposable filesystem fixture. Replay assumes a trusted checkout and toolchain and collision resistance of SHA-256.

## LAW-013

Each directory identity is the triple of device major, device minor and inode. The table supplies a finite list of ordinary edges for each directory. A cursor carries the raw path, classification input and current ancestor chain. Roots start with an empty chain at depth zero. A route begins with the argument index and continues with the child index at each descent. Repeating an argument, reaching the same directory through two siblings, or observing distinct names of one file creates distinct routes.

* `Path` describes reachability through a listed child of a fresh directory below the depth limit. It has no fuel, stack or enumeration order. `route_path` and `path_route` relate it to indexed `Reach`. For any total Boolean predicate, `law013_result` proves both directions of path membership under this relation, successful classification, minimum depth and selection.
* `law013_coverage`, `law013_unique` and `law013_once` give exact inclusion and a count of one per selected occurrence. `law013_multiplicity` counts the occurrences that project to each byte path. `law013_root` and `law013_unfiltered_descent` cover repeated roots and children of unselected parents. Minimum depth limits the observed results. Maximum depth limits expansion.
* `ancestor_spec` and `ancestor_reverse` equate the triple scan with membership in the active chain, in either order. `law013_cycle` forces nonzero status, suppresses the cycle edge from output and prevents its expansion. `law013_fresh` permits a non-ancestor alias. `law013_report` characterizes status 1 for modeled lookup and cycle failures.
* `law013_decrease` removes at least one unused table identity along each child edge. The table length bounds every active path, even when the finite graph contains cycles. `walk_exact` proves this fuel suffices for all reachable occurrences. The number of distinct paths can be much larger than the number of directories.
* `law013_stack` proves that popping the encoded NUL-prefixed component stack recovers the names in reverse order and leaves any earlier frame intact. The premise excludes NUL in components. `law013_push_or_skip` and `law013_pop` use twice the number of pending subtree visits plus one per frame. Visiting a node removes two units and adds at most one pop marker. Popping an exhausted frame removes one unit. `law013_termination`, `law013_dfs` and `law013_dfs_output` show that the iterative frame machine finishes within this potential and agrees with the route specification.

## LAW-014

Under physical traversal, `law014_link` proves that a link within the path bound stays a link and produces no child frame. `law014_exclusion` rules out any extended occurrence route through that entry, even if another route can visit the target. `law014_root` proves the exact one-result outcome for a selected root link at minimum depth zero. This includes roots whose display path retains trailing slashes.

The adapter must authorize and resolve supplied root ancestors separately. It must strip trailing slashes for final-component inspection as in `visit`, use no-follow metadata and directory access under `-P`, and report coherent identity and kind information. The model makes no confinement or race-resistance claim under concurrent replacement.

## Executable binding and limits

The harness pins the whole utility to SHA-256 `6ef79d9b435d6228f483db607b9dedd21806ddc3af6eb2018673b946df259851`. It builds an unmodified executable on each target and a separate probe that calls the original `unpack` and `ancestor` procedures with controlled data. The probe adds two diagnostic branches to a temporary copy of `main`. The shipped utility and compiler remain untouched.

Each target runs 26 filesystem cases checked in two ways. A separate path multiset and diagnostic oracle preserves duplicates without requiring a public traversal order. The runner also snapshots the stable enumeration order and device identities, then asks Lean to check the exact observed `-print0` bytes and status for that graph. It tests repeated roots, filtered parents, empty directories, hard links, raw bytes, dangling links, self-links, link loops, ancestor cycles, paths outside the root, missing operands and depth controls. Two further controls cover depth 258. Ten probe observations per target yield checked equalities for packed names and ancestor scans. Two malformed packets must fail. Four altered assertions must be refuted, covering suppressed cycles, global deduplication, expansion of a root link and comparison of the inode alone.

The generic module imports only `Init`. The runner replays both modules through Lean's bundled checker, audits 47 model theorems and 72 concrete equalities, and permits only `propext` and `Quot.sound`. Native x86-64 and supplemental emulated AArch64 executions remain distinct.

Exact enumeration assumes a stable authorized graph, complete directory tables, valid ordinary component bytes, correct identity and link resolution, a total predicate, terminating OS operations and sufficient room for paths, pending data and output. Missing table keys return no children, so the table must account for every nonempty reachable directory. The adapter supplies the effective follow result, including link fallback for dangling targets and errors for unresolved loops. The model handles failed inspection, overlong paths, regular-file trailing slashes and cycles. It does not model every interrupted read, descriptor error or partial write. Single terminal selection and print are in scope. The glob parser, postfix evaluator, multiple short-circuited actions, concurrent changes, compiler, OS, runtime and machine-code correctness remain outside these proofs. The finite output equalities cannot establish universal source correctness or satisfy the separate hardware and withheld evaluation gates.

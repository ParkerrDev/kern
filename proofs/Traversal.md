# Finite traversal and symlink policy

[Traversal.lean](Traversal.lean) proves coverage, multiplicity, termination and link policy in a finite graph model. The [public runner](../tests/traversal_proofs.py) checks the [lfind implementation](../utilities/lfind.kn) on a controlled Linux tree and generates Lean equalities for observed results. LAW-013 and LAW-014 remain `NOT_RUN` for acceptance. A general refinement from every source execution to these definitions remains open.

## Reproduce

Use a Linux x86-64 host with Lean 4.34.0 (commit `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`), its bundled `leanchecker`, the cross-build tools and `qemu-aarch64-static`.

```sh
make slop slop-cross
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

## Dividing the root frame

[Worker groups](../docs/tasks.md#worker-groups) operate on a private snapshot after the root has been evaluated. For a root with n children in enumeration order and w actual workers, worker i takes indices from floor(n i / w) up to but excluding floor(n (i+1) / w). The parent uses only nonempty groups. The bound is 65,536 cached entries and 16 workers, so both products fit in i64. On an unavailable group the original stack remains intact.

`join_cut` and `last_cut` show the intervals abut and cover the list, including repeated values. `chunk_bytes` shows that popping the interval stops exactly at the earlier encoded prefix. `worker_finishes` uses the same decreasing potential as the serial machine. `law013_group` reconstructs its visit list by concatenating the workers in descending interval order. `group_multiplicity` extends this result to any permutation of complete output records. This assumes each worker receives the inherited cursor, uses the intended byte and type boundaries, and delivers each record exactly once under successful I/O. The theorem does not verify the assembly scheduler, kernel or instruction lowering.

The runner checks four widths both with and without a depth cap of two on a 19-directory fixture with two identical root arguments, leaves and ancestor symlinks. It checks the output multiset independently and uses Lean to check the arithmetic cuts. [Worker tests](../tests/workers.py) check all 16 widths and exercise descriptor pressure, failure statuses and record boundaries.

## Saving whole subtrees

The parent can process a directory and queue some or all of its children. `Stage` describes two steps. A visit keeps a cursor and expands its children. A deferral saves the cursor with its ancestor chain and leaves its entire subtree untouched. Both steps reduce the remaining traversal volume. `stage_exact` proves that combining visited cursors with the complete deferred subtrees gives a permutation of the original traversal.

`resumed_prefix` and `resumed_all` cover ascending slices of the saved jobs for any positive group width, including one. `staged_multiplicity` proves the same count for every selected path given complete delivery in any order. `reserve_packet` bounds the queue using the 20-byte minimum validated record length. `save_path` bounds each append to the 2 MiB argument scratch buffer when there are at most 512 pending and saved jobs and each path uses at most 4,095 bytes.

The model assumes that a rejected probe publishes no results from the tentative directory and that resume restores the saved cursor. The [scheduling tests](../tests/frontier.py) exercise those implementation obligations in both profiles. They check repeated roots, partial groups, unavailable workers, oversize listings, short reads, raw filenames, predicates and a synthetic repeated directory identity. The implementation restores the parent identity for a saved grandchild. The descriptor pressure test runs on native x86-64. The model leaves the syscall, byte packing and process implementations outside its proof.

The [work sharing protocol](Pool.lean) models a later handoff between processes. Each successful offer publishes one packet. A successful poll removes exactly one. On runs from empty to empty, the two multisets agree. The [tests](../tests/frontier.py) compare counts by depth, require handoffs across processes, check the active ancestor chain and keep high-bit inode numbers local. The 4,255-byte bound covers a 16-byte prefix, six 24-byte ancestors and a 4,095-byte path. Proving that each packet represents exactly the deferred cursor, that all workers finish and that the assembly enforces these transitions remains open.

## LAW-014

Under physical traversal, `law014_link` proves that a link within the path bound stays a link and produces no child frame. `law014_exclusion` rules out any extended occurrence route through that entry, even if another route can visit the target. `law014_root` proves the exact one-result outcome for a selected root link at minimum depth zero. This includes roots whose display path retains trailing slashes.

The adapter must authorize and resolve supplied root ancestors separately. It must strip trailing slashes for final-component inspection as in `visit`, use no-follow metadata and directory access under `-P`, and report coherent identity and kind information. The model makes no confinement or race-resistance claim under concurrent replacement.

## Cache and suffix checks

An optional tag cache is indexed by the number of pending components. The cache is separate from the 64 MiB byte stack. `tag_lookup`, `tag_preserve`, `tag_push` and `tag_pop` prove the association across pushes, reverse reads and cache overflow. An entry without a usable tag gets zero, which selects full lookup. `no_hint` discharges its coherence condition.

`shortcut_agrees` and `cached_visit` compare the lookup shortcut with a normal visit. They account for path length, minimum depth, classification errors and child expansion. A regular-file or link tag is usable only in physical mode without a size predicate. It must agree with the direct classification, and the component of a regular file cannot end in a slash. In the implementation, a successful dot lookup supplies the searchable parent identity. This assumes coherent directory records, including at mount points. A filesystem that reports an underlying type different from the object mounted over a file can violate this premise.

`quick_steps` proves agreement for any finite stack and step count, allowing a different coherent hint at every step. `quick_trace` instantiates the termination budget and relates the sequence of paths, error flags and selection decisions to the reference route trace. This models predicates on cursors and type codes. It does not prove how the descriptor cache, kernel lookups, size checks or buffered writes implement that interface. `match_tail_iff` proves that checking the final slice for equality is equivalent to splitting off an arbitrary prefix. The recognition of eligible globs in the parser remains outside the proof.

`fixed_length` proves that a successful list of one-byte predicates consumes exactly as many bytes as it has predicates. With arbitrary leading stars, `anchored_iff` proves that testing this one final slice is equivalent to searching every split into a prefix and a matching remainder. The executable reuses the parser's subtree offsets after resolving short-circuit jumps. The model assumes correct translation of classes and escapes into predicates. The [executable checks](../tests/frontier.py) include 13 fixed-width and fallback cases with raw names, escapes, short inputs and compound expressions.

## Streaming leaves in parallel

The [walker](../utilities/lfind.kn) can exchange whole depth-one directories on wide roots. Workers also recognize conjunctions of depth bounds, one type, one size condition, one basename suffix, one positive or negated component prefix and an optional terminal print. Other expressions keep their short-circuit interpreter. Root partitioning, tentative reads, unknown types, failed metadata probes, overlong paths and followed links stay on the ordinary path. A size check requires fresh metadata even for a rejected leaf.

`prefix_boundary`, `no_separator` and `prefix_child` split a slash followed by a literal into a parent search and a single child prefix check. Both the literal and the child name must be slash-free. `leaf_flatten` and `stream_leaves` prove that moving terminal visits ahead of the remaining subtrees preserves multiplicity. `leaf_batch` bounds the concatenated parent, slash, name and terminator after a possible flush for any capacity of at least 4,096 bytes. The walker uses 4,096, so a signal interrupting a blocking Linux pipe write cannot leave part of a path in that write. This statement does not cover arbitrary files or nonblocking output. It computes the directory match once before reading its chunks. A later visit can replace the cached value only after all those chunks have been processed. These results assume coherent names, correct classification and a correct predicate. They leave the recognizer, system calls and [pipe delivery](../native/task/abi.md#direct-pipe-output) to separate testing.

For a known regular file or symbolic link, a worker can check a literal or fixed-width basename suffix directly in the validated directory record. `record_suffix` proves that the bounded slice excludes the header and any following bytes. `record_anchored_iff` shows that applying the byte predicates there agrees with trying every prefix of the name. These results assume correct record offsets and one predicate per consumed byte. Directories still use the full interpreter for name predicates. A rejected directory name cannot suppress traversal of its children.

The [scheduling controls](../tests/frontier.py) compare specialized and forced generic paths against separate expected multisets, including negative prefix tests, short names, non-UTF-8 bytes, duplicate roots, fresh sizes and multiple print actions. The [pool controls](../tests/pool.py) check which descriptor each child actually holds on Linux, record integrity, error propagation and the relay fallback.

## Directory records

The [native reader](../native/task/codecs.md#dirrecordpacket-position-limit) stops at the first zero inside a record. `record_padding` shows that arbitrary padding after that zero cannot affect a valid name. `record_separator` and `record_unterminated` reject a slash before the terminator and a name without a terminator. `record_fields` shows that a validated size and width fit in 32 bits, survive masking and shifting, and advance the cursor within the returned byte count. The native scan and the recognition of dot entries are tested separately against a [byte-level reference](../tests/dirrecord.py). The model assumes that the assembly implements these checks.

## Executable binding and limits

The harness pins the whole utility to SHA-256 `b68154ff75de13ae23c9c5c7a85dcc1178ad33ea36940c264bc573f45a5308aa`. It builds an unmodified executable on each target and a separate probe that calls the original `unpack` and `ancestor` procedures with controlled data. The probe adds diagnostic branches to a temporary copy of `main`. The shipped utility and compiler remain untouched.

Each target runs 31 filesystem cases checked in two ways. A separate path multiset and diagnostic oracle preserves duplicates without requiring a public traversal order. The runner also snapshots the stable enumeration order and device identities, then asks Lean to check the exact observed `-print0` bytes and status for that graph. It tests repeated roots, filtered parents, empty directories, hard links, raw bytes, dangling links, self-links, link loops, ancestor cycles, paths outside the root, missing operands, depth controls and five literal-suffix cases. Two further controls cover depth 258. Thirteen probe observations per target yield checked equalities for packed names, filtered mixed tags, cache boundaries, disabled hints and ancestor scans. Two malformed packets must fail. Eleven altered assertions must be refuted, covering suppressed cycles, global deduplication, expansion of a root link, comparison of the inode alone, two incorrect cache results a literal suffix longer than the subject, a misplaced match and a fixed pattern longer than the subject.

The generic module imports only `Init`. The runner replays both modules through Lean's bundled checker, audits 87 model theorems and 96 concrete equalities, and permits only `propext` and `Quot.sound`. Native x86-64 and supplemental emulated AArch64 executions remain distinct.

Exact enumeration assumes a stable authorized graph, complete directory tables, valid ordinary component bytes, correct identity and link resolution, a total predicate, terminating OS operations and sufficient room for paths, pending data and output. Missing table keys return no children, so the table must account for every nonempty reachable directory. The adapter supplies the effective follow result, including link fallback for dangling targets and errors for unresolved loops. The model handles failed inspection, overlong paths, regular-file trailing slashes and cycles. It does not model every interrupted read, descriptor error or partial write. Single terminal selection and print are in scope. The glob parser, postfix evaluator, multiple short-circuited actions, concurrent changes, compiler, OS, runtime and machine-code correctness remain outside these proofs. The finite output equalities cannot establish universal source correctness or satisfy the separate hardware and withheld evaluation gates.

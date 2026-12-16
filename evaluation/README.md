# M0 evaluation

[Observe a benchmark or measure the compiler](observe/README.md) to inspect local costs, system pressure, power state and missing data. The observer records failed commands and timing conditions separately from the acceptance ledger.

**Scoring is closed.** The [ledger](../docs/ledger.json) accounts for 149 requirements, 29 targets, 24 named laws, 264 metrics, 553 cases, 17 suites, ten fault profiles and 24 comparators. Its current projection can only emit NOT_RUN and BLOCKED. Successful development tests never promote a status. Keep FAIL, PASS, INCONCLUSIVE and justified NOT_APPLICABLE outcomes in independently reviewed evidence when available. The 19 measure-only cases still require execution. Two research fault profiles remain outside M1.

The [tail call compiler](evidence/tails.json) passed 657 public cases in each profile on both targets. Its [16 CLI outputs](evidence/tails/profile-tools.json), [CPU checks](evidence/micro-tails.json) and numerical checks on [x86-64](numeric/tails-x86_64.json) and [emulated AArch64](numeric/tails-aarch64-qemu.json) reproduce the previous program bytes and answers. [Stack and argument transfer tests](../tests/tails.py) exercise both backends.

The [name index compiler](evidence/names.json) passed 657 public cases per profile on both targets. Its [utility images](evidence/names/profile-tools.json) and [CPU replies](evidence/micro-names.json) match the preceding revision. [Deep dependency builds](builds/README.md#deep-dependency-builds) exercise 1,000 and 10,000 functions and retain the capacity failure at 100,000. [Lean](../proofs/NameIndex.lean) checks insertion and reverse removal in the tree model.

The [overlapping comparison build](evidence/edges.json) passed 657 public checks per profile and [103 CPU replies](evidence/micro-edges.json) on x86-64 and emulated AArch64. All [16 utility images](evidence/edges/profile-tools.json) stayed byte-identical. In [repeated comparisons](micro/candidate.md#repeated-byte-comparison), three 256-byte cases took less time than before. Five cases at 64, 4,093 or 4,096 bytes took longer. All 48 intervals against the prior build in the [CPU study](micro/candidate.md#paired-cpu-comparison) included equality.

The [order checker revision](evidence/order.json) preserved all [16 utility images](evidence/order/profile-tools.json) and [103 CPU replies per target](evidence/micro-order.json). The [strict build pilot](../docs/measurements.md#strict-builds) compares two proof engines with the same laws. [Lean](../proofs/Order.lean) proves the finite order abstraction covers unbounded integer assignments. No acceptance status changed.

The [paired recursion compiler](evidence/bits.json) checked 657 public cases per profile on both targets, preserving all [16 utility images](evidence/bits/profile-tools.json) and [103 CPU replies per target](evidence/micro-bits.json). [Union and membership](proof_tasks/README.md#sets-in-three-languages) bring the additional propositions checked in Metal Lang to eight. The [rule model](../proofs/Paired.lean) and the [catalog bridge](proof_tasks/SetBridge.lean.inc) have separate replay tests.

The [byte comparison compiler](evidence/lex.json) passed 657 public cases in each profile on x86-64 and emulated AArch64. All [16 CLI images](evidence/lex/profile-tools.json) stayed identical. [Repeated comparisons in that study](../bench/lex-batch-results.csv) favored Metal Lang over the preceding build in 33 of 36 cases. The checked glibc wrapper led on two 256-byte cases. The [whole programs in that study](../bench/micro-lex-results.csv) showed no clear change between Metal Lang builds. [ByteOrder.lean](../proofs/ByteOrder.lean) models the first mismatch and unsigned word order.

The [packed sort compiler](evidence/radix.json) passed 657 public cases per profile on both targets and reproduced all [16 CLI images](evidence/radix/profile-tools.json). On the public 1 MiB stable sort, prepared time fell 42.6% and whole-process time fell 17.0% relative to the previous timed Metal Lang build. [Seven more key patterns](micro/candidate.md#stable-sort-by-key-pattern) include equal keys and descending groups with ties. Some intervals against the two C builds still cross equality. All timings are exploratory.

The [writeback compiler](evidence/owed.json) passed 657 public cases per profile on x86-64 and emulated AArch64. [All 16 application executables](evidence/owed/profile-tools.json) matched the prior builds. Metal Lang now rejects a missing budget or redirect assignment in [lfetch](../utilities/lfetch.kn). The [mutation test](builds/test_contract_edit.py) also strips the budget annotation to check that the unchanged HTTP oracle still catches the fault. [Proof scope](../docs/verification.md#required-updates) and [CPU replay](micro/candidate.md) keep these checks separate from acceptance.

The [cached search compiler](evidence/lanes.json) passed 657 public cases per profile on each target. The [CLI results](evidence/lanes/profile-tools.json) cover both profiles and targets. [Repeated scans](micro/candidate.md#repeated-byte-search) used the same requests as the earlier scanner. The [consumer checker](builds/README.md#changing-a-contract) now translates the HTTP client's actual budget updates for the two public contract changes.

The [direct lookup compiler](evidence/probe.json) passed 657 public cases per profile on both targets. Its [four utility images](evidence/probe/profile-tools.json) remained unchanged across profiles and targets. The [map study](micro/candidate.md#map-query-patterns) uses the same requests and peer executables as before. [DirectMap.lean](../proofs/DirectMap.lean) models the displacement flag and paired outputs. A [contract change](builds/README.md#changing-a-contract) additionally rebuilds the HTTP client and rechecks its transfer budget in each profile.

The [strided map compiler](evidence/gather.json) passed all 657 public cases per profile on x86-64 and emulated AArch64. The [four tools](evidence/gather/profile-tools.json) match their previous binaries. Fresh [parallel builds](builds/workspace.json) cover both profiles and four worker limits. The [CPU trial](micro/candidate.md) compares the map changes with scalar insertion and the same Rust and C programs. [MapRows.lean](../proofs/MapRows.lean) models ordered updates and partial progress on a full map. The independent evaluation remains open.

The [byte search compiler](evidence/seek.json) passed 657 public cases in each profile on both targets. The [application checks](evidence/seek/profile-tools.json) cover all four tools. [ByteScan.lean](../proofs/ByteScan.lean) models the first matching offset and dispatch conditions. The [CPU study](micro/candidate.md#repeated-byte-search) distinguishes repeated searches from whole-process timing. The [utility rerun](../docs/blood.md#byte-search) checks outputs, timings and sampled memory for six configurations.

The [stream parser](evidence/fields.json) passed the same conformance suite in both profiles on both targets. The [utilities](evidence/fields/profile-tools.json) kept their binary identities. The [CPU and width comparisons](micro/candidate.md) retain earlier trials for replay. [FieldStream.lean](../proofs/FieldStream.lean) covers conversion and publication, and [stream tests](../tests/field_streams.py) check the native helpers.

The [decimal field compiler](evidence/decimal.json) repeated 657 public cases per profile and target. The [four tools](evidence/decimal/profile-tools.json) retained their binary identities. The [earlier experiment](micro/candidate.md#earlier-comparisons) compared the scalar parser with its predecessor, Rust and C. The [model](../proofs/Decimal.lean) and [differential tests](../tests/decimal_fields.py) cover signed range, invalid bytes, overlap and bitcasts.

The [bounded map build](evidence/maps.json) repeated all 657 public cases per profile and target. The [four utilities](evidence/maps/profile-tools.json) retained their images and results. The [earlier intervals](../bench/micro-maps-intervals.json) measure the change from the slice compiler on native x86-64. The [model](../proofs/Map32.lean) and [guarded tests](../tests/maps.py) cover map storage, full tables and recovery.

The [checked slice compiler](evidence/slices.json) repeated the 657 public task cases per target and profile. [All four CLI tools](evidence/slices/profile-tools.json) retained their output and binary identities. A [complete utility repeat](../docs/blood.md#repeat-with-checked-slices) matched the reference on all 1,440 timed launches. The [rebuild check](micro/rebuild.py) reconstructs the current and earlier CPU programs independently of timing.

The [worker pool checks](evidence/pool.json) cover 657 public task cases per profile on x86-64 and emulated AArch64. The [application checks](evidence/pool/profile-tools.json) include all four utilities. The [utility benchmarks](../docs/blood.md#work-sharing) and [paired walks](../docs/blood.md#comparing-work-sharing) are separate local experiments.

## Reproduce the public checks

Use Python 3.11 or newer on Linux, OpenSSL with ML-DSA-65 and Node.js. The language compiler has no dependency on these evaluation scripts.

```sh
python3 -m evaluation.contract
python3 -m evaluation.ledger --check
python3 -m unittest evaluation.test_control
python3 -m unittest discover -s evaluation/stats
python3 -m unittest discover -s evaluation/micro
python3 -m evaluation.micro --all
python3 evaluation/fixtures/test_fixtures.py evaluation/catalog/benchmark_suites.json
python3 evaluation/gpu/test_gpu.py
```

The [public catalog](catalog) mirrors five exact machine-readable inputs and the original manifest. The full contract, acquisition receipts and specifications stay separate from implementation edits. Verify the original ZIP once into a new private directory with `python3 -m evaluation.contract --unpack "$ARCHIVE" --full "$PACKAGE"`. Later use `python3 -m evaluation.contract --full "$PACKAGE"`. The loader authenticates the original ZIP digest, the manifest and each of its 13 members, compares both metric representations and checks the named law index. Use the approved verifier and pins from independent storage.

| Area | Current development controls | Still needed |
| --- | --- | --- |
| [Record validation](records) | JSON Schema and semantic checks, provenance, receipt coverage, missing values and evidence hashes | External plan, protected receipt store, actual observations |
| [Statistics](stats) | Timing distributions, paired bootstrap, simultaneous intervals, task clustering and provider accounting | Reviewed plans, powered rare-event study, two versioned models, tokenizers and full traces |
| [Agent traces](agents) | 400 synthetic assignments covering nested calls, failures, repairs and complete accounting | Real frozen models, signed monitor, independent adjudication and power analysis |
| [Conformance](conformance) | 1,230 public cases in all 24 families on x86-64 and emulated AArch64, with [earlier native Linux logs for both targets](evidence/conformance-49016310363) covering 602 cases | General foreign calls, full semantics, independent review and withheld cases |
| [Builds](builds) | 80 catalog rows, 32 runnable development controls across two profiles, including six builds from source and two proof edits, with two blocks per control. [Supplemental parallel builds](builds/README.md#parallel-workspace) check four worker limits. Two [HTTP contract changes](builds/contract-change.json) per profile cover the helper and its caller model. [Dependency changes](builds/README.md#changing-a-dependency) check both HTTP profiles, output identities and checksum equivalence. [Scale trials](../docs/measurements.md#build-scaling) cover three chain sizes | 48 blocked rows, frozen profiles and environments, independent replication |
| [Tooling](dev) | 18 plans with [offline installation and build trials](dev/development.json), examples and debugger sessions | Native ARM installation, frozen profiles, independent reproduction |
| [Numerics](numeric) | 856,573 exact replies across all 16 templates per target, including binary32 and binary64, plus 16 direct probes | Accepted numerical profiles, native ARM trials and independent checks |
| [CLI](fixtures) | 170 byte, tree and local HTTP recipes exercised against [four Metal Lang utilities](../utilities) on x86-64 Linux | Source proofs, independent oracles, frozen hosts, fixed test PKI and controlled links |
| [CPU](micro) | [30 cases in Metal Lang](micro/candidate.md), [192 unscored CPU comparisons](micro/candidate.md#paired-cpu-comparison), [56 sort comparisons](micro/candidate.md#stable-sort-by-key-pattern), [40 map comparisons](micro/candidate.md#map-query-patterns), [40 decimal comparisons](micro/candidate.md#decimal-field-widths), [72 repeated comparisons](micro/candidate.md#repeated-byte-comparison), [24 repeated scans](micro/candidate.md#repeated-byte-search) and six separate assembly fixtures | Checked machine semantics and independent execution on both targets |
| [GPU](gpu) | [Physical SM89 run](evidence/sm89/receipt.json), [driver JIT](../native/gpu/jit.md), literal vector kernel, five PTX kernels, assembly host and Metal Lang access-plan checker | Authorized H3, driver visibility, independent evidence and complete telemetry |
| [Proof tasks](proof_tasks) | 24 exact additional propositions, constructive Lean proofs and kernel replay. Metal Lang checks three natural, three [list](proof_tasks/README.md#lists-in-three-languages) and two [set propositions](proof_tasks/README.md#sets-in-three-languages) by induction, with separate Lean replays | Independent approval, 16 more Metal Lang proofs and implementation binding |
| [Faults](faults) | Eight finite synthetic profiles and [control traces](evidence/fault-controls.jsonl) | Actual injection points, recovery timing, independent execution and verification |
| [Post-quantum](pq) | [OpenSSL 4.1.1 controls](evidence/pq-provider.json), 18 parameter sets and 648 public ACVP cases | Full vector inventory, protocol, interoperability, secret handling and assurance |

The control runs use disposable test data. Materialize and review the exact instances again before freezing them. No pilot in `bench/` enters this ledger. The three source-length denominators there exclude actual participant and repair costs.

## Independent control

Use a separate evaluator account under owner control. It alone should read hidden instances, sign acceptance inputs, hold adjudication keys and write run receipts. Keep the public key fingerprint and current manifest pin on a separate device outside the implementation accounts. Grant implementation workers no access to evaluator storage or signers. The implementation repository, its administrators and its CI are outside this trust boundary. A separate folder under the same account would not establish separation.

[Bundle validation](custody.py) checks an evaluator-supplied, read-only export before measurement. The evaluator owns the verifier revision, evidence store and all transitive imports. No acceptance key was generated in this project. Use an isolated host, a read-only tree of single-link regular files and an independently authenticated current pin. Keep the signature, key and plan outside that tree. Supply the latest trusted manifest digest to prevent replay of an older signed plan.

```sh
python3 -m evaluation.custody --root "$EXPORT" --public-key "$PUBLIC_KEY" \
  --key-sha256 "$KEY_PIN" --manifest "$MANIFEST" --manifest-sha256 "$PLAN_PIN" \
  --signature "$SIGNATURE"
```

The signed payload is compact JSON with ASCII escapes, sorted keys, no final newline and no non-finite numbers. Use format `kern-evaluator-v1`, the original package manifest SHA-256 as `contract`, and these three maps.

* `artifacts` maps every relative file name to its `sha256` and `imports`, an array of paths relative to the root. Include all code, checker binaries, imported predicates, policies, assumptions and immutable dependency artifacts.
* `roles` names the nonempty root sets in `ROLES`. Every included file must be reachable. The amendments log must retain prior digests, evidence and the authority for each change.
* `cases` maps each mandatory case ID to a nonempty array. Each instance names distinct `fixture` and `oracle` files, Boolean `private` for the oracle, and a `kind`. Conformance needs at least 20 positive and 20 negative instances per family, with at least one in five withheld. At minimum that is 192 withheld out of 960. All 100 agent and bypass task oracles must stay private. Each task has four assignments per language.

The verifier rejects undeclared files, missing dependencies, content changes, duplicate fixtures within a case, missing templates and insufficient declared withholding. A signed list cannot demonstrate actual access isolation, prove the list captures every semantic dependency, establish that an oracle is correct or demonstrate a functioning runner. Separate review and execution receipts are required. Never load this private export on an implementation host.

## Hosts

[Discovery](discovery.json) records a development snapshot. Run `python3 -m evaluation.preflight` to inspect a proposed machine without changing its settings.

* H1 needs eight dedicated physical cores with SMT off, at least 32 GiB RAM, local SSD and pinned power, thermal and load conditions. The current i9-14900HX laptop has SMT on. No H1 times are scored.
* H2 needs native AArch64 Linux. The available ARM64 Mac runs macOS. [Shared ARM CI](evidence/conformance-49016310363) executes functional controls under Linux. Emulation is supplemental only. Neither counts as a frozen performance host.
* H3 discovery identified an RTX 4060 Laptop GPU with compute capability 8.9. [The driver attempt](evidence/gpu-attempt.log) failed before execution. The [availability receipt](evidence/gpu-blocked.json) records the exclusive client. A [later comparator run](evidence/gpu-comparator.json) on the available device matched 15 public outputs. The [assembly host](../native/gpu) then matched 16 public cases on that GPU, including the hand-encoded vector kernel. Device policy, observable firmware and final native objects still need binding to an authorized run.

## Comparators

All 24 entries retain distinct idiomatic and equal-assurance tracks. C and C++ require GCC and Clang cells. Rails stays a framework. Assembly needs an explicit target, ABI and optimization budget. Neither [Cobalt candidate one](https://cobalt-language.github.io/) nor [candidate two](https://cobaltlang.vercel.app/) has been selected. [Blood's public repository](../docs/references.md) lacks the compiler at the inspected revision. Unavailable or noncomparable cells give no wins.

## Open work

Before an M0 freeze, complete the remaining expansions, decide the exact native host and toolchain pins, install the independent evaluator, register cold and warm cache states, match comparator work and assurance, and approve the statistics, budgets and exclusions. Bind every final case, including executable oracles, transitive dependencies and expected results. The public pilot, local self-tests and unsigned fixture hashes carry no release authority.

# M0 evaluation

**Scoring is closed.** The [ledger](../docs/ledger.json) accounts for 149 requirements, 29 targets, 24 named laws, 264 metrics, 553 cases, 17 suites, ten fault profiles and 24 comparators. Its current projection can only emit NOT_RUN and BLOCKED. Successful development tests never promote a status. Keep FAIL, PASS, INCONCLUSIVE and justified NOT_APPLICABLE outcomes in independently reviewed evidence when available. The 19 measure-only cases still require execution. Two research fault profiles remain outside M1.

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
| [Conformance](conformance) | 602 public cases in 15 families with [native Linux logs for both targets](evidence/conformance-49013817989) | Nine remaining families, full semantics, independent review and withheld cases |
| [Builds](builds) | 80 catalog rows, 12 runnable development controls and two blocks per control | 68 blocked rows, frozen profiles and environments, independent replication |
| [Tooling](dev) | 18 plans with [offline installation and build trials](dev/development.json), examples and debugger sessions | Native ARM installation, frozen profiles, independent reproduction |
| [Numerics](numeric) | 16 templates, 847,208 checked outputs in nine supported templates per target, plus direct probes | Seven blocked templates, including unsigned 64-bit and floating-point work. The anomaly detector has false positives and false negatives. |
| [CLI](fixtures) | 170 byte, tree and local HTTP recipes exercised against [four Kern utilities](../utilities) on x86-64 Linux | Source proofs, independent oracles, frozen hosts, fixed test PKI and controlled links |
| [CPU](micro) | 30 microbenchmarks and six assembly fixtures. Includes the other 24 core cases | Checked machine semantics and independent execution on both targets |
| [GPU](gpu) | [Physical SM89 run](evidence/sm89/receipt.json), [driver JIT](../native/gpu/jit.md), literal vector kernel, five PTX kernels, assembly host and Kern access-plan checker | Authorized H3, driver visibility, independent evidence and complete telemetry |
| [Proof tasks](proof_tasks) | 24 exact additional propositions, constructive Lean proofs and kernel replay | Approved statements, Kern proofs and implementation binding |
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
* H2 needs native AArch64 Linux. The available ARM64 Mac runs macOS. [Shared ARM CI](evidence/conformance-49013817989) executes functional controls under Linux. Emulation is supplemental only. Neither counts as a frozen performance host.
* H3 discovery identified an RTX 4060 Laptop GPU with compute capability 8.9. [The driver attempt](evidence/gpu-attempt.log) failed before execution. The [availability receipt](evidence/gpu-blocked.json) records the exclusive client. A [later comparator run](evidence/gpu-comparator.json) on the available device matched 15 public outputs. The [assembly host](../native/gpu) then matched 16 public cases on that GPU, including the hand-encoded vector kernel. Device policy, observable firmware and final native objects still need binding to an authorized run.

## Comparators

All 24 entries retain distinct idiomatic and equal-assurance tracks. C and C++ require GCC and Clang cells. Rails stays a framework. Assembly needs an explicit target, ABI and optimization budget. Neither [Cobalt candidate one](https://cobalt-language.github.io/) nor [candidate two](https://cobaltlang.vercel.app/) has been selected. [Blood's public repository](../docs/references.md) lacks the compiler at the inspected revision. Unavailable or noncomparable cells give no wins.

## Open work

Before an M0 freeze, complete the remaining expansions, decide the exact native host and toolchain pins, install the independent evaluator, register cold and warm cache states, match comparator work and assurance, and approve the statistics, budgets and exclusions. Bind every final case, including executable oracles, transitive dependencies and expected results. The public pilot, local self-tests and unsigned fixture hashes carry no release authority.

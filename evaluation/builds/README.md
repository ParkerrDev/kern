# BS-BUILD development controls

[plans.json](plans.json) accounts for all 80 [catalog templates](../catalog/benchmark_suites.json). The runner exercises four utilities in three development states, using Kern's one direct backend. These 12 controls use only the fast slots as references. They confer no approved profile, performance score or M1 status. The other 68 cells retain their IDs, parameters and blockers.

## Reproduce

Run from the repository root as a regular user on Linux x86-64. Use Python 3.11 or newer, a kernel with pidfd support, GNU as and ld, system OpenSSL and glibc link inputs, and IPv4 and IPv6 loopback. The HTTP workload needs the pinned Z3 executable beside the compiler under `.venv/bin/z3`. The [offline package](../../packaging/README.md) supports that layout.

```sh
python3 -B -m evaluation.builds
python3 -B -m evaluation.builds --show --case BS-BUILD-0051
python3 -B -m evaluation.builds --inventory | cmp - evaluation/builds/plans.json
python3 -B -m evaluation.builds --verify evaluation/builds/development.json
make kern
python3 -B -m unittest discover -s evaluation/builds -v

work=$(mktemp -d)
python3 -B -m evaluation.builds --run --trials 2 --compiler ./kern > "$work/trace.json"
python3 -B -m evaluation.builds --verify "$work/trace.json"
```

Use a trusted prebuilt compiler. The runner copies it and executes the resulting programs with your account's authority. You can supply an installed compiler with `--compiler "$prefix/bin/kern"`. Repeat `--case` to select individual controls. Explicit selection of a blocked cell exits 3 before starting the compiler. Invalid inputs or stale plans exit 2. A recorded execution failure exits 1. Keep the trace when a run fails. A zero exit means that the requested development checks completed.

## What runs

A trial starts with a new private source tree, HOME, temporary directory, cache directory and output directory. The runner hashes each copied input against the plan and records the actual prebuilt compiler and tool identities. Application builds invoke both `kern check` and `kern build` as separate processes. They can repeat work. There is no persistent compiler service. No file or cache in the source checkout is deleted or warmed by a special preparation command. The OS page cache remains uncontrolled.

| Catalog state | Preparation | Observed transition |
| --- | --- | --- |
| `clean_app` | Copy declared inputs and prepare dependency objects only. Reject an existing application artifact. | Check, compile, link where needed and validate the new executable. |
| `no_change` | Build and validate a prior runnable artifact. Retain it and its inputs. | Invoke check and build again without any edit. Require identical bytes in the resulting tree. |
| `local_edit` | Build and validate a prior runnable artifact. | Replace one expression in one procedure and rebuild. Require the selected source and executable to change. Validate against the same oracle. |

[The four edits](__init__.py) commute a bounded addition in `lgrep.normalize`, reverse a comparison and its operands in `lls.before`, reorder two pure equality tests in `lfind.step` and commute a bounded addition in `lfetch.lower`. Each anchor must occur exactly once in the selected body. The expected complete edited source digest is pinned. A distinct executable is a check on this backend and these edits. An optimizer can legitimately emit identical bytes.

The three nonnetwork tasks use `--io --no-solver` and the embedded runtime. The network build uses `--io --net`. Kern checks the pure helpers `charge` and `next_hop` and their associated laws. The isolated tree includes the exact Z3 executable pinned by the package. Execution of the provider and any fallback remain untraced. Application checking and compilation include their solver work. No separate discovery or checking timer is available inside Kern.

The network transport and output adapters are preassembled per trial. The host must be assembled again after generation because it embeds the new KTM1 module. GNU ld links the application against the system providers, recording its direct input list with `-t`. This captures file identities for the objects, link inputs and declared loader. Dynamic loading, transitive host libraries and the compiler's own construction remain separate trust boundaries.

## Validation and traces

The runner checks the emitted ELF target, independently checks CRC-32C on Kern output and requires exactly one copy of the network module in the linked file. The three standalone executables also undergo `kern audit`. The runner uses the existing focused scripts with their own expected outputs and negative cases. They run in isolated Python processes without importing the implementation. Both the priming and observed executable must have the expected receipt, hash and check count.

| Script | Checks per executable |
| --- | ---: |
| [lgrep](../../tests/lgrep.py) | 108 |
| [lls](../../tests/lls.py) | 55 |
| [lfind](../../tests/lfind.py) | 115 |
| [lfetch](../../tests/lfetch.py) | 90 |

The [development trace](development.json) has two deterministically shuffled blocks, 24 observations and 3,680 individual checks including priming. Each block orders the selected cases by SHA-256 of the canonical JSON array containing the version, seed 1711, zero-based block and case ID. The source lock, compiler, output trees and observed artifacts carry separate hashes. No percentiles or threshold decisions are calculated.

The recorder captures the host CPU, affinity, governor snapshot and clock metadata without changing them. Trial fields include independent compiler, proof, code, process, dependency, page-cache and application state. Monotonic nanoseconds bound the intent, edit when present, build, separate command intervals and validation. The preparation and priming commands have their own records. The build interval includes harness overhead. It is unsuitable for a verified-build latency claim. Each command records wait4 user and system time, maximum RSS in KiB, page faults, block I/O counts, context switches, exit status and original streams as base64 with SHA-256. Maximum RSS is a per-command high-water mark, never the sum of simultaneous process memory. Block counts do not define bytes read. No clock calibration, cache hit rate, energy reading or internal compiler phase estimate is inferred from these fields.

[Trace validation](verify.py) checks plan selection, order, process intervals, streams, file transitions, output agreement and repeated image identities. The digests detect accidental drift. A separately controlled signature or trusted copy is required to establish authenticity. The public runner and focused scripts have no withheld tests. The trace format is for developer use only.

## Remaining coverage

All 32 optimized cells require a distinct backend profile. The 20 additional fast slots require source-cold dependency closure, contract edits, compatible dependency pairs, proof-only changes or independently validated target transitions. The 12 scale templates bind deterministic abstract unit graphs. They still need source-equivalent projects and executable oracles. The four parallel templates retain their worker counts without claiming a source-cold workspace build. Use `--show` to inspect each reason and the original M1 selectors.

A dedicated H1 environment, the specified eight-thread budget, independent release evidence and complete utility proofs remain open. The development runner issues one compiler command at a time and leaves thread scheduling uncontrolled. The 100-observation gates, matched baselines and all timing claims remain unscored.

## Change history

The [original trace](history/lfetch-aa44c6c2/development.json) and [original plans](history/lfetch-aa44c6c2/plans.json) used the HTTP client at revision `0ec860c232bfdf66e64b96246dec4a44a676637c` and 88 HTTP checks. The [second trace](history/lfetch-4807abe1/development.json) and [second plans](history/lfetch-4807abe1/plans.json) include proxy-credential rejection. The current plans bind the client and host after the addition of bearer input. All controls were rerun with the same 90 focused HTTP checks. The distinct bearer tests run outside the build timing harness. Changing a project input invalidates earlier observations for that project.

When sources, oracles or the harness change, use `--inventory` to print a candidate lock for review. Preserve the preceding plan and evidence before adopting a revised development plan. Never use that mechanism to revise an evaluator-controlled acceptance policy.

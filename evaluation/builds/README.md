# BS-BUILD development controls

[plans.json](plans.json) accounts for all 80 [catalog templates](../catalog/benchmark_suites.json). The runner exercises all four utilities in three states. It also starts the three standalone tools from source and changes a proof in the HTTP client. Both profiles run in each supported state. All 32 controls are local development exercises. Independent profile approval, performance scores and M1 status remain open. The other 48 cells retain their IDs, parameters and blockers.

## Startup integrity checks

The [launch study](startup.py) compares the [CRC32C release](https://github.com/ParkerrDev/metal-lang/commit/ee83945) on x86-64 with the [preceding compiler](history/tails-development.json). The [old source patch](history/tails-source.patch) and [old package lock](history/tails-kern.lock) preserve the previous compiler. The 64 utility build observations and eight cross-target transitions use the same application images as before. Each [fresh comparison](../evidence/startup/profile-tools.json) records which target ran under emulation.

The [source snapshot](history/startup-source.json.gz) contains the 56 UTF-8 assembly and include files under `src/`, `native/task/` and `native/aarch64/` in that release's [package lock](https://github.com/ParkerrDev/metal-lang/blob/ee83945/packaging/kern.lock). It is a compressed JSON object keyed by relative path. Check the compressed digest before decoding. The historical reverse patches start from that tree. Each patch still has to reproduce the corresponding locked sources.

The [chart replay](replay.py) places those inputs and the build harness in a temporary directory. A separate interpreter validates the original 80 plans and rebuilds the project descriptions for both scale reports. It never substitutes this snapshot for the live inputs when collecting a new build. Run `python3 -B -m unittest evaluation.builds.test_replay` to check corruption detection and rejection of changed bootstrap inputs.

Run the following from the repository root. The first two commands verify the archive and rebuild the previous compiler. To collect new measurements, supply the original chain trial directory with its hash-matched binaries. A new output path protects the existing measurements.

```sh
python3 -B -m evaluation.builds.startup
python3 -B -m evaluation.builds.prior_compiler --tails build/kern-before-startup
python3 -B -m evaluation.builds.startup --collect build/tails/collection --out build/startup-local.json
```

## Replay the recorded builds

Run from the repository root as a regular user on Linux x86-64. Use Python 3.11 or newer, a kernel with pidfd support, GNU as and ld, system OpenSSL and glibc link inputs, and IPv4 and IPv6 loopback. The HTTP workload needs the pinned Z3 executable beside the compiler under `.venv/bin/z3`. The [offline package](../../packaging/README.md) supports that layout.

Run `python3 -B -m evaluation.builds.replay` from a newer checkout. This requires GNU make, patch and objcopy, Clang with AArch64 support, and `qemu-aarch64-static`. The command restores the recorded compiler sources and [Makefile](history/startup-Makefile) in a private temporary directory. It checks all 80 plans and 64 build observations before assembling the two compilers and running the build tests. Any mismatch stops replay. The working compilers and the recorded measurements stay unchanged.

The original cross-compilers embedded the absolute build directory in their debug information. The [identity table](history/startup-compilers.json) pairs each of 17 historical executable hashes with a second build that records `.` as its directory. The [generator](identities.py) requires the original directory and toolchain. It checks the original executable against the corresponding measurement, then compares both executables after removing debug information and the build ID. Reproduce the table in that original directory with `python3 -B -m evaluation.builds.identities | cmp - evaluation/builds/history/startup-compilers.json`. Elsewhere, replay checks the original measurement hash, the full rebuilt file with a fixed directory and its stripped hash. The table still depends on the original comparison and matching tool versions.

## Collect on the matching revision

The commands below operate on the current source tree. Run them on [the measured revision](https://github.com/ParkerrDev/metal-lang/commit/d350e55). A changed compiler requires a separate plan review and a fresh study. The live runner rejects a stale inventory.

```sh
python3 -B -m evaluation.builds
python3 -B -m evaluation.builds --show --case BS-BUILD-0051
python3 -B -m evaluation.builds --inventory | cmp - evaluation/builds/plans.json
python3 -B -m evaluation.builds --verify evaluation/builds/development.json
make metallang
python3 -B -m unittest discover -s evaluation/builds -v

work=$(mktemp -d)
python3 -B -m evaluation.builds --run --trials 2 --compiler ./metallang > "$work/trace.json"
python3 -B -m evaluation.builds --verify "$work/trace.json"
```

Use a trusted prebuilt compiler for the three ordinary states and the proof edit. A selection containing only standalone `cold_deps` cases ignores the compiler path. The runner copies it and executes the resulting programs with your account's authority. You can supply an installed compiler with `--compiler "$prefix/bin/kern"`. Repeat `--case` to select individual controls. Explicit selection of a blocked cell exits 3 before starting the compiler. Invalid inputs or stale plans exit 2. A recorded execution failure exits 1. Keep the trace when a run fails. A zero exit means that the requested development checks completed.

## What runs

The fast profile uses the default task backend. The optimized profile adds [`--opt`](../../docs/tasks.md#optimized-profile) to both compiler commands, including the priming build. Within each state, the two profiles use the same compiler binary, source, edits and validation programs. [KERN-BUILD2](verify.py) checks each command against the selected profile, requires stable bytes across repeated builds and checks that these four programs have distinct images under the two profiles.

A trial starts with a new private source tree, HOME, temporary directory, cache directory and output directory. The runner hashes each copied input against the plan and records the actual prebuilt compiler and tool identities. Application builds invoke both `kern check` and `kern build` as separate processes. They can repeat work. This runner uses standalone commands with no persistent compiler service. No file or cache in the source checkout is deleted or warmed by a special preparation command. The OS page cache remains uncontrolled.

| Catalog state | Preparation | Observed transition |
| --- | --- | --- |
| `cold_deps` | Copy only the pinned compiler, runtime, application and test sources. | Assemble and link Metal Lang, check and build the application, audit and validate it. |
| `clean_app` | Copy declared inputs and prepare dependency objects only. Reject an existing application artifact. | Check, compile, link where needed and validate the new executable. |
| `no_change` | Build and validate a prior runnable artifact. Retain it and its inputs. | Invoke check and build again without any edit. Require identical bytes in the resulting tree. |
| `local_edit` | Build and validate a prior runnable artifact. | Replace one expression in one procedure and rebuild. Require the selected source and executable to change. Validate against the same oracle. |
| `proof_only` | Build and validate the HTTP client and replay its pure helper proofs. | Add one proof, rebuild, replay all obligations and require identical executable and module bytes. |

### Building from source

The [source closure](cold.py) contains 49 assembly inputs from the package manifest. For each standalone tool and profile, the timer starts before GNU as constructs the compiler with its embedded runtime. The runner checks the actual assembler dependency file against every pinned source. GNU ld must report exactly one object. The compiler and application must have loadable segments and no ELF interpreter or dynamic segment. The compiler, object and dependency file must be identical across all 12 builds from source. The application must also match the same profile's clean and unchanged outputs.

To run a single source-only control, use `python3 -B -m evaluation.builds --run --case BS-BUILD-0008`. The runner installs no packages. Python, GNU binutils and their host dependencies are preinstalled. The inputs are local and the OS page cache is uncontrolled. The cold state refers to the application and embedded runtime, with compiler assembly included. The HTTP client also requires Z3, OpenSSL and libc. Its two cold cases remain blocked.

[The four edits](__init__.py) commute a bounded addition in `lgrep.normalize`, reverse a comparison and its operands in `lls.before`, reorder two pure equality tests in `lfind.step` and commute a bounded addition in `lfetch.lower`. Each anchor must occur exactly once in the selected body. The expected complete edited source digest is pinned. A distinct executable is a check on this backend and these edits. An optimizer can legitimately emit identical bytes.

The three nonnetwork tasks use `--io --no-solver` and the embedded runtime. The search and traversal builds also pass `--workers`. The network build uses `--io --net`. Metal Lang checks the pure helpers `charge` and `next_hop` and their associated laws. The isolated tree includes the exact Z3 executable pinned by the package. The compiler’s internal solver calls and any fallback remain untraced. Application checking and compilation include their solver work. No separate discovery or checking timer is available inside Metal Lang.

The network transport and output adapters are preassembled per trial. The host must be assembled again after generation because it embeds the new KTM1 module. GNU ld links the application against the system providers, recording its direct input list with `-t`. This captures file identities for the objects, link inputs and declared loader. Dynamic loading, transitive host libraries and the compiler's own construction remain separate trust boundaries.

### Changing a proof

[BS-BUILD-0061 and BS-BUILD-0062](proof_edit.py) add a claim to `charge` in `lfetch`. For a valid charge n the remaining budget lies between zero and the original budget. The expression computing that budget and both laws stay unchanged. Reproduce the pair with `python3 -B -m evaluation.builds --run --case BS-BUILD-0061 --case BS-BUILD-0062`.

At each stage the runner checks and builds the full client. It extracts the exact pure prefix before the network task, checks the `kern assumptions` manifest and compares the `kern smt` output byte for byte against [the frozen obligations](lfetch.smt2) plus the one expected insertion after the edit. It then runs `.venv/bin/z3 -smt2 build/helpers.smt2` in the isolated tree. The trace must contain eight unsatisfiable queries before the edit and nine afterward. Each stage must also pass all 90 focused HTTP checks. The build interval includes the extra proof commands.

The [tests](test_builds.py) reject stale transcripts, modified solver responses and a false claim that excludes exact exhaustion of the budget. The separate replay uses the same pinned solver as Metal Lang. Its scope is the pure prefix. The network implementation, solver and compiler still need independent assurance.

### Changing a contract

The [supplemental control](contract_edit.py) exercises the two profiles of BS-BUILD-0057 and BS-BUILD-0058. It edits only the postcondition of `charge` in a private copy of [lfetch](../../utilities/lfetch.kn). On a successful debit the remaining byte budget cannot increase. It strictly decreases when the chunk size is positive. The original guarantee that the residual plus the debit equals the old budget stays in force.

The first block starts with the fast profile. The second reverses the order. A private tree retains all artifacts of the original build. Only the source changes before the next build. The control reruns checking, compilation, host assembly, linking and the HTTP oracle. It compares both builds with the independently recorded clean application for that profile, down to module, executable, link inputs and every file in the tree. Both versions produce identical binaries.

The [trace](contract-change.json) covers four edits, eight builds and 720 HTTP checks. Each build regenerates the declaration manifest, exports the helper obligations and replays eight queries with the pinned solver. A [separate caller model](budget-client.smt2) takes only the contract as a premise. It checks the success and refusal paths and demands satisfying witnesses for an empty chunk, exact exhaustion and an excessive debit. The [tests](test_contract_edit.py) remove conservation from the caller assumption, reuse stale evidence, change profile order and check that an invalid promise leaves the last accepted module intact.

The [consumer checker](consumer.py) also translates the budget guard, sink arguments, assignments and conditional updates in `consume` into integer formulas in source order. Each build checks four counterexample queries and four reachable paths. It uses the supplier contract and assumes a valid nonempty receive with a cursor inside a 65,536-byte buffer, the pinned chunk selection code and a nonnegative remaining budget. It checks refusal, sink range, signed bounds, conservation and progress on continuation. The body must stay inside the supported statement subset. Changes outside it require review. The network implementation, error exits from the sink and global loop invariants remain outside this model.

The [standalone checker](check_consumer.py) accepts a path to a local copy of `lfetch.kn`, or checks the working file by default. It recognizes the two recorded contract contexts and allows edits only between the charge call and the loop boundary. It uses the pinned solver without compiling or executing the client. Run the compiler separately to check full syntax and types. Removing `remaining=residual;` produces a counterexample with a positive debit and an unchanged budget. Other counterexamples distinguish refusal, sink arguments and cursor updates. An unsupported statement or an unknown solver result fails the check.

The [previous trace](history/probe-contract-change.json) used the [earlier runner](history/probe-contract_edit.py) and checked only the abstract caller. The new source check finds eleven faulty edits with either contract and accepts a second correct implementation of the subtraction. This supplemental check runs independently of compiler acceptance.

The [writeback rule](../../docs/tasks.md#required-updates) reserves `remaining` for `residual` and `hops` for `following`. With the strengthened helper intact, removing the budget assignment now fails both `check` and `build` with E67 in both profiles. A second mutation removes the reservation and its explicit early exits as well. This unprotected variant still compiles. The unchanged HTTP oracle catches exactly one failure per profile. A one-byte chunk followed by a two-byte chunk succeeds despite the two-byte limit. The unmodified caller correctly stops after the first byte with status 63.

This is a public fixture. The model covers one transfer step. The complete task, transport and compiler remain outside it. Independent authorization of the edit, H1 execution, matched comparators and acceptance timing are open. The registered plan and scoring state are unchanged.

```sh
python3 -B -m evaluation.builds.check_consumer utilities/lfetch.kn
python3 -B -m evaluation.builds.contract_edit
python3 -B -m evaluation.builds.contract_edit --out build/contract-new.json
python3 -B -m evaluation.builds.contract_edit --verify build/contract-new.json
python3 -B -m unittest evaluation.builds.test_contract_edit
```

### Changing a dependency

The [dependency runner](dependency.py) exercises BS-BUILD-0059 and BS-BUILD-0060 in separate private trees. It builds and checks `lfetch` with the [original startup checksum](../../src/crc.inc), then replaces that single include with a [four-bit lookup implementation](fixtures/crc-nibble.inc). The compiler and release sources stay unchanged. The assembler dependency file must name exactly the host source, the Metal Lang module and this include. After the edit, the runner removes the dependent host object, dependency file and executable. It reruns the application check, compiler, assembler, linker and HTTP oracle. It requires the same module, support objects and external link inputs, plus new pinned host and executable bytes.

The [Lean proof](fixtures/CRC.lean) establishes equality for every initial state and byte and lifts it to all byte sequences with CRC-32C initialization and final complement. It models the recurrences. The [native checks](test_dependency.py) compare the lookup constants to that model and run both assembled routines against the reference on every zero-, one- and two-byte string, a standard check string and a 65,792-byte input.

The [record](dependency-update.json) contains two blocks in opposite profile order, four changes, eight builds and 720 HTTP checks. The collector requires Lean. Replay checks recorded commands, input identities, invalidations, artifacts and oracle receipts. The host, edit and comparator equivalence still need independent approval. The main inventory retains its 32 runnable controls. This supplemental exercise has no timing verdict.

```sh
python3 -B -m evaluation.builds.dependency --verify evaluation/builds/dependency-update.json
python3 -B -m unittest evaluation.builds.test_dependency
python3 -B -m evaluation.builds.dependency --out build/local-dependency.json
```

## Validation and traces

The runner checks the emitted ELF target, independently checks CRC-32C on Metal Lang output and requires exactly one copy of the network module in the linked file. The three standalone executables also undergo `kern audit`. The runner uses the existing focused scripts with their own expected outputs and negative cases. They run in isolated Python processes without importing the implementation. Both the priming and observed executable must have the expected receipt, hash and check count.

| Script | Checks per executable |
| --- | ---: |
| [lgrep](../../tests/lgrep.py) | 126 |
| [lls](../../tests/lls.py) | 55 |
| [lfind](../../tests/lfind.py) | 138 |
| [lfetch](../../tests/lfetch.py) | 90 |

The [development trace](development.json) has two deterministically shuffled blocks, 64 observations and 10,176 individual checks including priming. Each block orders the selected cases by SHA-256 of the canonical JSON array containing the version, seed 1711, zero-based block and case ID. The source lock, compiler, output trees and observed artifacts carry separate hashes. No percentiles or threshold decisions are calculated.

The recorder captures the host CPU, affinity, governor snapshot and clock metadata without changing them. Trial fields include independent compiler, proof, code, process, dependency, page-cache and application state. Monotonic nanoseconds bound the intent, edit when present, build, separate command intervals and validation. The preparation and priming commands have their own records. The build interval includes harness overhead. It is unsuitable for a verified-build latency claim. Each command records wait4 user and system time, maximum RSS in KiB, page faults, block I/O counts, context switches, exit status and original streams as base64 with SHA-256. Maximum RSS is a per-command high-water mark, never the sum of simultaneous process memory. Block counts do not define bytes read. No clock calibration, cache hit rate, energy reading or internal compiler phase estimate is inferred from these fields.

[Trace validation](verify.py) checks plan selection, order, process intervals, streams, file transitions, output agreement and repeated image identities. The digests detect accidental drift. A separately controlled signature or trusted copy is required to establish authenticity. The public runner and focused scripts have no withheld tests. The trace format is for developer use only.

## Literal calls

[Interactive results](https://parkerrdev.github.io/metal-lang/#sessions) · [All intervals](../../docs/dispatch.csv) · [Raw pairs](../../bench/dispatch.json) · [Runner](dependencies.py) · [Selection rule](../../docs/session.md#calls-with-a-known-operation)

The [parent](https://github.com/ParkerrDev/metal-lang/tree/77521952ff10e33c6a35d2a11bf7b497ac75359a)
tracks whole definitions. The [next revision](https://github.com/ParkerrDev/metal-lang/tree/58a62399aef452bd7ef9f5804db0351715f84a56)
can narrow a dependency when a direct call supplies a literal operation
number. Both include the same WebAssembly session settings. This follow-up
uses the ten edits, paired schedule, checks and analysis described
[below](#proof-dependencies). Only the compiler identities and two expected
reuse counts change. The previous slowdown motivated this experiment.
It cannot establish performance on unseen workloads or against Blood.

Use the shell block below with these substitutions. Keep the remaining
arguments, including the pin to one CPU. Use a new directory for each run.

| Setting | Value |
| --- | --- |
| Work directory | <code>build/proof-dispatch</code> |
| Prior revision | <code>77521952ff10e33c6a35d2a11bf7b497ac75359a</code> |
| Current revision | <code>58a62399aef452bd7ef9f5804db0351715f84a56</code> |
| Runner | <code>python3 -B -m evaluation.builds.dependencies --dispatch</code> |

## Proof dependencies

[Interactive results](https://parkerrdev.github.io/metal-lang/#sessions) · [All intervals](../../docs/dependencies.csv) · [Raw pairs](../../bench/dependencies.json) · [Runner](dependencies.py)

Both compilers use `metallang session --incremental`. The [earlier
compiler](https://github.com/ParkerrDev/metal-lang/tree/26b4c3bb34f51360ffc66ff38560a6b98b7685a4)
discards the rest of the proof batch after a global definition changes.
The [next compiler](https://github.com/ParkerrDev/metal-lang/tree/6d22436bf5be1ac4b8ba0dc0740cf2218342c15b)
follows generated symbols through preconditions, function bodies,
postconditions and derived facts. See [the reuse rule](../../docs/session.md#which-proofs-survive-an-edit)
and [the checked model](../../proofs/Dependencies.lean).

The seven [edit-distance cases](#incremental-proof-checks) keep the same
inputs and output hashes. Three additional edits exercise [Rune's Todo
view](../../rune/todo/view.kn) under its [interaction laws](../../rune/todo/interaction.laws.kn).
Both compilers use strict law checking. Two edits reorder arithmetic
in the row count and progress bar. A third changes the pointer release
test to accept an older key. The runner requires E35 on line 39 of the
external laws for that edit and E34 on line 12 for the false distance law.
Rejections must preserve the previous file. A successful build must match
a fixed binary digest and all 28 pair distances or ten Todo probes.
The runner checks the solver hash, both compiler load images and every
expected query and reuse count, including warmups.

One trial starts a fresh session, checks the original file, changes it
on disk and requests a build. Rebuild time starts at the second request
and includes the response and shutdown. Combined time adds startup and
the first successful check. Neither includes rewriting the source or
running the resulting executable. In each block the ten scenarios run
in shuffled order, with an independent random choice of compiler order
per pair. The seed is 771043. Keep two warmup and 30 measured blocks.
Medians use the 15th ordered time. Paired ratios use geometric means
of new over previous time. The [analysis](../stats/timings.py) draws
10,000 bootstrap samples with Bonferroni adjustment across all 20
comparisons. It cannot account for choosing a workload after seeing
an earlier result, shared host load or time dependence across trials.

Run from this repository's root with a new build directory, an installed
pinned solver and two available logical CPUs. Substitute local CPU IDs.
Use the checkout containing this study for the Python driver and fixtures.

```sh
set -eu
work=build/proof-dependencies
mkdir "$work"
mkdir "$work/tmp"
export TMPDIR="$PWD/$work/tmp"
build_revision() {
  mkdir -p "$work/$1/.venv/bin"
  git archive "$2" Makefile src native | tar xf - -C "$work/$1"
  make -s -j1 -C "$work/$1" slop
  cp .venv/bin/z3 "$work/$1/.venv/bin/"
}
build_revision prior 26b4c3bb34f51360ffc66ff38560a6b98b7685a4
build_revision current 6d22436bf5be1ac4b8ba0dc0740cf2218342c15b
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run \
  -o "$work/host.json" -- taskset -c 22 python3 -B -m evaluation.builds.dependencies \
  "$work/prior/slop" "$work/current/slop" "$work/new.json"
python3 -B -m evaluation.observe report "$work/host.json"
```

## Incremental proof checks

The [experiment](incremental.py) compares two modes of the same compiler
on the [edit-distance application](../distance/oriented.kn). Download the
[14 comparisons](../../docs/incremental.csv) or inspect the [raw observations](../../bench/incremental.json).
The compiler and solver images, source changes, complete executables and
expected distance output are pinned. The compiler image hash excludes
path-dependent debug information. This study uses Z3 5.5.0.0 on Linux x86-64.

Reproduce from the repository root with a fresh output directory and a
verified solver at `.venv/bin/z3`. Pick a logical CPU available on your host.
The compiler needs a read lease on the solver. A session without reuse
fails the experiment's protocol check.

```sh
mkdir -p build/edit-study/compiler/.venv/bin build/edit-study/tmp
export TMPDIR="$PWD/build/edit-study/tmp"
git archive bd17bd710b7bc779943cc5cfe82690eb9ceff1c3 Makefile src native |
  tar xf - -C build/edit-study/compiler
make -s -j1 -C build/edit-study/compiler slop
cp .venv/bin/z3 build/edit-study/compiler/.venv/bin/
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run \
  -o build/edit-study/host.json -- taskset -c 22 python3 -B -m evaluation.builds.incremental \
  build/edit-study/compiler/slop build/edit-study/run.json
python3 -B -m evaluation.observe report build/edit-study/host.json
```

Every trial launches a private supervisor, checks the original file, writes
the revision at the same path, then builds with `--io --opt`. The ordinary
session needs a complete source match. The incremental session compares
[local proof scopes and their active context](../../docs/session.md#rechecking-edited-definitions).
Both modes rebuild the executable. Each successful output must match its
pinned bytes and reproduce all 28 distances from a separate Python dynamic
program. The false law must give E34 at line 12 and leave a sentinel file
untouched. A missing trial, solver fallback, changed answer count or failed
output check stops collection.

The edit measurement starts before sending the build frame and ends after
the response and supervisor exit. The combined measurement adds startup
and the original check. Neither includes editing files, validating artifacts
or running the programs. Two warmup blocks and 30 measured blocks each
shuffle scenario order and the two modes within each scenario. The runner
keeps every observation, including two warmups. The comparison uses
nearest-rank median times and geometric means of paired incremental to
ordinary ratios. The interval calculation uses 10,000 paired bootstrap
draws with a simultaneous 95% adjustment across all 14 comparisons.

This is a development study of one program on a shared laptop with warm
filesystem caches. CPU and I/O pressure and increased throttling were
observed. There is no independent score for the compiler or for Blood here.

## Compiler sessions

A [separate pilot](session.py) using the [previous lfind source](../blood/archive/lfind-root.kn) and [original runner](history/session-original.py) compares two standalone commands with a new [compiler session](../../docs/session.md). Both sides check one file and then build it unchanged, using the same prebuilt x86-64 compiler, the same installed solver and a new output file. One pair per program runs in each of 30 shuffled blocks. Seed 6301 also selects which side goes first. [All 180 paired observations](session-pairs.json) include matching output digests. The [site table](../../docs/session-results.csv) shows medians in milliseconds.

| Program | Standalone pair | Session pair | Standalone build | Build after session check |
| --- | ---: | ---: | ---: | ---: |
| lfetch | 22.686 | 14.843 | 11.539 | 2.652 |
| clamp with strict laws | 19.846 | 10.718 | 9.115 | 0.426 |
| sum | 20.931 | 11.523 | 10.212 | 0.478 |
| lfind | 3.222 | 3.619 | 1.762 | 1.787 |
| lgrep | 2.657 | 2.912 | 1.457 | 1.375 |
| lls | 2.452 | 2.787 | 1.356 | 1.286 |

The first three programs reused a solver batch on the second request. All three solver-free utilities took longer over the full pair in a session. Keep standalone compilation for a one-off build. The pair clock runs from before process launch through the build reply, including the first check. The session check column in the CSV excludes supervisor launch. Session shutdown is timed separately after recording the idle supervisor's Linux memory counters. These counters omit worker and solver peaks and can omit shared pages touched only by workers. The pilot has no whole-tree memory result.

The checks use a monotonic client clock and leave the OS page cache and system load uncontrolled. The lfetch result is a KTM module before linking. This experiment measures compiler invocations only. It confers no BS-BUILD or cross-language performance credit. The earlier application build controls above still check and build separately, then link and exercise the output.

```sh
python3 -B -m evaluation.builds.session --verify evaluation/builds/session-pairs.json
python3 -B -m evaluation.builds.session > build/session-trial.json
python3 -B -m evaluation.builds.session --verify build/session-trial.json
```

## Application checks

The [full CLI run](../evidence/tails/profile-tools.json) used separate private directories and the same oracles for both profiles. Each x86-64 profile passed 549 checks. Each emulated AArch64 profile passed 545 checks. The traversal oracle skips four descriptor-limit cases under QEMU. Source maps preserved the sequence of source lines, and a build without a map reproduced each executable or network module. All eight x86-64 executables matched the corresponding clean application builds in the timed trace.

| Tool | x86-64 default bytes | x86-64 optimized bytes | AArch64 default bytes | AArch64 optimized bytes |
| --- | ---: | ---: | ---: | ---: |
| lgrep | 21,880 | 21,436 | 31,648 | 28,000 |
| lls | 17,478 | 17,142 | 25,732 | 22,444 |
| lfind | 37,820 | 36,865 | 55,116 | 47,088 |
| lfetch | 66,344 | 62,248 | 80,936 | 74,360 |

Sizes are whole ELF files. The `lfetch` totals include the host and embedded module. Shared libraries are separate. Run `python3 -B -m evaluation.profile_tools` on x86-64 after building Metal Lang. For both architectures, also build `metallang-cross` and supply `--sysroot PATH` pointing to a Debian arm64 root with the dynamic loader, glibc and OpenSSL 3. Cross execution uses Clang, LLD and `qemu-aarch64-static`.

The [tail call compiler](../../docs/verification.md#tail-calls) changed six bootstrap plans. The other 74 plans and all 16 utility images stayed identical. Run `python3 -B -m evaluation.builds.prior_compiler --names build/before-tails` to rebuild the name index compiler. Its [plans](history/names-plans.json), [builds](history/names-development.json), [workspace](history/names-workspace.json), [target switches](history/names-target-switch.json), [contract changes](history/names-contract-change.json) and [dependency changes](history/names-dependency-update.json) are archived.

The [name index](../../docs/verification.md#name-lookup) changed the same six bootstrap plans and preserved the other 74 plans and all 16 CLI images. Run `python3 -B -m evaluation.builds.prior_compiler --edges build/before-names` for the prior compiler. Its [plans](history/edges-plans.json), [builds](history/edges-development.json), [workspace](history/edges-workspace.json), [target switches](history/edges-target-switch.json), [contract changes](history/edges-contract-change.json) and [dependency changes](history/edges-dependency-update.json) are archived.

The [overlapping comparison windows](../../native/task/abi.md#byte-comparison) changed the six compiler bootstrap plans. The other 74 plan hashes and all 16 CLI images stayed the same. Reconstruct the [prior compiler](history/order-kern.lock) with `python3 -B -m evaluation.builds.prior_compiler --order build/before-edges`. The [plans](history/order-plans.json), [isolated builds](history/order-development.json), [workspace](history/order-workspace.json), [target switches](history/order-target-switch.json) and [contract changes](history/order-contract-change.json) remain available.

The [order checker pilot](../../docs/measurements.md#strict-builds) measures separate strict builds with and without an external solver. The new compiler changed six bootstrap plan hashes. The remaining 74 plan hashes and all 16 utility images match the preceding revision. Rebuild the prior compiler with `python3 -B -m evaluation.builds.prior_compiler --bits build/before-order`. Its [plans](history/bits-plans.json), [isolated builds](history/bits-development.json), [workspaces](history/bits-workspace.json), [target switches](history/bits-target-switch.json) and [contract edits](history/bits-contract-change.json) remain available.

The paired recursion revision changed the six compiler bootstrap plans. The other 74 plan identities and all 16 utility binaries stayed identical. Rebuild the [compiler before paired recursion](history/lex-kern.lock) with `python3 -B -m evaluation.builds.prior_compiler --lex build/before-sets`. Its [plans](history/lex-plans.json), [builds](history/lex-development.json), [workspaces](history/lex-workspace.json), [target switches](history/lex-target-switch.json), [application checks](../evidence/lex/profile-tools.json) and [contract edits](history/lex-contract-change.json) remain available.

Rebuild the [compiler before vector comparison](history/radix-kern.lock) with `python3 -B -m evaluation.builds.prior_compiler --radix build/before-compare`. Its [plans](history/radix-plans.json), [isolated builds](history/radix-development.json), [workspaces](history/radix-workspace.json), [target switches](history/radix-target-switch.json) and [contract changes](history/radix-contract-change.json) are preserved. The updated comparison helper leaves all 16 [CLI images](../evidence/radix/profile-tools.json) byte-identical. The six plan changes cover compiler builds from source.

The [compiler before native stable sorting](history/owed-kern.lock) rebuilds with `python3 -B -m evaluation.builds.prior_compiler --owed build/before-sort`. Its [plans](history/owed-plans.json), [isolated builds](history/owed-development.json), [workspace trial](history/owed-workspace.json), [target switches](history/owed-target-switch.json) and [contract changes](history/owed-contract-change.json) remain available. All 16 [earlier CLI binaries](../evidence/owed/profile-tools.json) match the current builds. None of the four tools calls the new sort.

The [last compiler before writeback](history/lanes-kern.lock) can be rebuilt with `python3 -B -m evaluation.builds.prior_compiler --lanes build/before-writeback`. The [prior client](history/lanes-lfetch.kn), [plans](history/lanes-plans.json), [isolated builds](history/lanes-development.json), [target switches](history/lanes-target-switch.json), [workspace](history/lanes-workspace.json) and [contract trial](history/lanes-contract-change.json) retain their original inputs. The [application checks](../evidence/lanes/profile-tools.json) match all 16 new executables. Only the HTTP source and its source maps changed among the four tools. All five proof outputs per contract build matched the previous trace.

The earlier [plans](history/probe-plans.json), [isolated trace](history/probe-development.json), [application checks](../evidence/probe/profile-tools.json), [target switches](history/probe-target-switch.json) and [parallel trace](history/probe-workspace.json) used the direct lookup compiler. The [cached scanner](../../docs/tasks.md#byte-search) increased the x86-64 binaries for `lgrep` by 292 bytes and `lfind` by 284 bytes. The other x86-64 tools and every AArch64 executable were unchanged.

Before direct lookup, the [plans](history/gather-plans.json), [isolated trace](history/gather-development.json), [target switches](history/gather-target-switch.json) and [parallel trace](history/gather-workspace.json) used the strided insertion compiler. The [previous utility checks](../evidence/gather/profile-tools.json) agree with the direct lookup tool images, source maps and oracles. Rebuild that compiler with `python3 -B -m evaluation.builds.prior_compiler --gather build/prior-strided`.

The byte search compiler's [plans](history/seek-plans.json), [isolated trace](history/seek-development.json), [target switches](history/seek-target-switch.json) and [parallel trace](history/seek-workspace.json) retain the inputs from before the map update. The [previous application checks](../evidence/seek/profile-tools.json) and the strided insertion run agree on every tool image, source map and oracle result across both targets and profiles. Rebuild that compiler with `python3 -B -m evaluation.builds.prior_compiler --seek build/previous`.

The [plans](history/seq-plans.json), [trace](history/seq-development.json), [application checks](../evidence/seq/profile-tools.json) and [target changes](history/seq-target-switch.json) before [work sharing](../../docs/tasks.md#sharing-work) used 47 compiler inputs. Only the walker changed its executable. The optimized image grew by 3,470 bytes on x86-64 and 4,620 bytes on AArch64. Run `python3 -B -m evaluation.builds.prior_compiler --seq build/previous-seq` to reconstruct the list induction compiler from the [saved changes](history/seq-source.patch).

The [plans](history/frontier-plans.json), [trace](history/frontier-development.json), [application checks](../evidence/frontier/profile-tools.json) and [target changes](history/frontier-target-switch.json) immediately before list induction used 46 compiler inputs. The list induction trace reproduces all 64 observations' application artifacts and oracle results, including the priming builds. The compiler and its assembly input set changed. The [reconstruction tool](prior_compiler.py) applies both the work sharing changes in reverse and the [earlier source delta](history/frontier-source.patch) inside a temporary copy, checks every prior input hash and rebuilds the old compiler. Run `python3 -B -m evaluation.builds.prior_compiler build/previous` with GNU patch and binutils. The destination must be new. The debug directory matches the current checkout, so the path and toolchain can affect the compiler hash.

The [prior plans](history/scan-plans.json), [trace](history/scan-development.json), [application checks](../evidence/scan/profile-tools.json) and [target switches](history/scan-target-switch.json) use the [earlier walker](../blood/archive/lfind-root.kn). The new [subtree scheduler](../../docs/blood.md#comparing-the-two-walkers) changed only the lfind artifacts. The x86-64 optimized image grew by 2,771 bytes and the AArch64 optimized image grew by 3,812 bytes. The compiler stayed the same.

The [natural induction trace](history/induction-development.json) and [plan](history/induction-plans.json) preserve all 32 controls before the [argument scanner](../../docs/tasks.md#argument-scanning). Default images stayed identical. The optimized binaries grew on both targets except the x86-64 `lfetch` host, where the larger embedded module fit within existing padding.

The [loop check trace](history/stream-development.json) and [plan](history/stream-plans.json) cover the same 32 controls. Adding natural induction changed the compiler and its source closure. Both profiles reproduced every prior application executable and module, including the proof-only changes.

The [SIMD trace](history/vector-development.json) and [plan](history/vector-plans.json) cover 30 controls, including all six standalone builds from source. The natural induction run reproduced every corresponding application executable and module across both profiles.

The [earlier two-profile trace](history/optimized-development.json) and [plan](history/optimized-plans.json) cover 24 controls. The natural induction runner reproduced every executable and module from those controls. The [first two-profile trace](history/optimized-initial-development.json) preceded the session capacity correction. The [tests](test_builds.py) compare all 48 observed builds and their priming builds with the corrected run. Their compiler hashes differ and the application outputs are identical.

## Switching targets

The [switch runner](target_switch.py) exercises the eight `target_switch` plans for lgrep, lls, lfind and lfetch in both profiles. It starts on x86-64, switches to AArch64 in the same output directory, then switches back. Each stage uses `metallang-cross` to check and build the same source at the same output path. The previous program and source map remain in place until the next build. Each lfetch link gets a fresh host build directory and a copy of the new module.

Only the source, requested profile and test specification carry over. The runner rechecks the program, rebuilds the module and map, links as required and repeats the original behavior checks. It reuses no proof or test verdict. Each target must reproduce the corresponding [clean build](../evidence/scan/profile-tools.json), including the executable, module, map and oracle results. The [locator](../../native/locate/README.md) must accept the current map and reject its predecessor at the predecessor's own first valid offset. On the return trip both x86-64 artifacts must match the initial build exactly.

The [public replay](target-switch.json) covers 24 builds, 16 stale-map checks and 3,286 behavioral checks. AArch64 ran under QEMU with the same four descriptor-limit omissions per profile as the clean control. The test is untimed. It does not establish native ARM behavior or acceptance. The 32 timed development controls remain separate.

```sh
make kern-cross build/kern-locate
python3 -B -m evaluation.builds.target_switch --sysroot .research/arm64 > build/switch.json
python3 -B -m evaluation.builds.target_switch --verify build/switch.json
python3 -B -m evaluation.builds.target_switch
python3 -B -m unittest evaluation.builds.test_target_switch
```

The first command after `make` needs the arm64 sysroot described above. The final two commands check the archive offline. The [mutation tests](test_target_switch.py) reject wrong targets, reused maps, changed checks, hidden omissions, reordered cases and claims of native ARM execution.

## Parallel workspace

The [supplemental run](workspace.json) covers the worker limits of BS-BUILD-0077 through 0080 in each profile. Each of eight fresh trees started with the compiler and utility sources, network assembly, unchanged oracles and a pinned installed solver. No compiler object or executable, network object or application artifact was present. The [scheduler](workspace.py) ran 17 build commands per tree with limits of 1, 2, 4 and 8. Observed peaks in both profiles were 1, 2, 4 and 4 overlapping command spans. Four tools have limited independent work once the shared compiler is built.

The compiler and two network support objects can start together. Each utility waits for the compiler. The HTTP client also waits for its module and all three network objects before linking. Validation begins after the last build, with one oracle at a time. All 32 outputs matched their isolated controls and passed 3,272 checks. The [tests](test_workspace.py) reject dependency violations, oversubscribed slots, missing checks, changed commands and different products even after recomputing the report digest.

```sh
python3 -B -m evaluation.builds.workspace
python3 -B -m evaluation.builds.workspace --out build/parallel-new.json
python3 -B -m evaluation.builds.workspace --verify build/parallel-new.json
python3 -B -m unittest evaluation.builds.test_workspace
```

The cap limits build commands. It does not bound threads inside the compiler or solver. The toolchain, solver and system libraries remain installed. Fully source-cold dependencies, controlled caches, independent validation and qualified timing are still open. These supplemental checks leave all four catalog statuses unchanged.

## Deep dependency builds

The [scale driver](scale.py) binds the public dependency graphs of BS-BUILD-0066, BS-BUILD-0070 and BS-BUILD-0074 to generated Metal Lang, Rust and C sources. Node zero returns its conditional result. Node i passes its result to node i minus one. A seeded permutation assigns each key from 0 through n minus one exactly once. The oracle for canonical signed i64 argument x is `-1-x` inside that interval and x elsewhere. It is independent of the permutation. The [current driver](chains.py) builds all three sizes with Metal Lang, Rust, GCC and Clang. It also builds the first two sizes with the prior compiler and preserves its 100,000-function rejection as a diagnostic. The [earlier study](../../bench/scale-builds.json) compared the name index compiler with its own predecessor. Use `python3 -B -m evaluation.builds.scale_verify` to replay those archived timings.

Every chain build must pass CLI checks at the signed extrema, negative one, n and three active keys. Each engine must reproduce its entire first binary in every trial. The [exhaustive oracle](chain_oracle.py) checks every key on one captured binary per engine and size. For the largest Metal Lang binary it first audits the ELF, embeds the original bytes unchanged in a batch driver, calls the native entry function directly and checks each signed result. This avoids repeating a whole-file startup checksum 100,000 times. All other exhaustive runs use the CLI. The [validator](chain_verify.py) matches the independent checks to the exact artifacts, reconstructs the schedule and recomputes the simultaneous intervals.

For the four applications the comparison uses only the compile phase of the existing clean build command and the pinned clean artifact for each profile. The full network build, dependency and behavioral checks remain separate. See [measurements](../../docs/measurements.md#build-scaling) for profiles, timer boundaries and limitations.

Replay the [current trial](../../bench/chain-builds.json) or collect into a new private directory on Linux x86-64 with GCC, Clang, Rust, pinned Z3, GNU build tools and `qemu-aarch64-static`. The collector pins each compiler invocation to the same logical CPU and sets a 256 MiB process stack and `RUST_MIN_STACK=536870912` for all children. The latter controls Rust's worker stack.

```sh
make metallang metallang-cross names-test tail-test
python3 -B -m evaluation.builds.chain_verify
python3 -B -m unittest evaluation.builds.test_scale evaluation.builds.test_chains
cargo build --offline --locked --release --manifest-path bench/rust/Cargo.toml
work=$(mktemp -d)
python3 -B -m evaluation.builds.chains "$work/run"
for engine in Metal Lang Previous Rust GCC Clang
do
    python3 -B -m evaluation.builds.chain_oracle "$work/run" "$engine"
done
python3 -B -m evaluation.builds.chain_verify --collect "$work/run" --out "$work/trial.json"
```

The [validator](scale_verify.py) reconstructs source and graph digests, commands, order, block counts, capacity diagnostics, CLI references and oracle stream digests. The tests separately pin the archived raw bytes. These controls use public generated programs. Independent project review, reference environments, withheld inputs and the full range of build states remain open.

## Remaining coverage

Each profile has 16 remaining utility slots. They require the HTTP dependency closure, contract edits, compatible dependency pairs, proof-only changes in the standalone tools or independently validated native target transitions. The 12 scale templates bind deterministic abstract unit graphs. The supplemental chain programs cover three sizes. All 12 still need frozen equivalent projects and independent oracles. The four parallel templates retain their worker counts without claiming a source-cold workspace build. Use `--show` to inspect each reason and the original M1 selectors.

A dedicated H1 environment, the specified eight-thread budget, independent release evidence and complete utility proofs remain open. The development runner issues one compiler command at a time and leaves thread scheduling uncontrolled. The 100-observation gates, matched baselines and all timing claims remain unscored.

## Change history

The [byte search update](../../docs/tasks.md#byte-search) repeated the 64 observations and eight target changes. `lgrep` and `lfind` grew by 364 bytes on x86-64 and 128 bytes on AArch64. Both profiles preserved the other two tools. The [preceding plans](history/fields-plans.json), [trace](history/fields-development.json), [switches](history/fields-target-switch.json) and [application checks](../evidence/fields/profile-tools.json) remain available. Rebuild that compiler with `python3 -B -m evaluation.builds.prior_compiler --fields --cross build/fields-cross`.

The [decimal stream compiler](../../docs/tasks.md#decimal-streams) repeated the 64 build observations and eight target changes. The [scalar parser plans](history/decimal-plans.json), [trace](history/decimal-development.json), [target changes](history/decimal-target-switch.json) and [tool checks](../evidence/decimal/profile-tools.json) preserve the preceding build. Recreate that compiler with `python3 -B -m evaluation.builds.prior_compiler --decimal --cross build/decimal-cross`.

The [decimal field compiler](../../docs/tasks.md#decimal-fields) repeated 64 observations and eight target changes. All tool images, maps, modules and oracle results matched the preceding compiler. The [map plans](history/maps-plans.json), [trace](history/maps-development.json), [switches](history/maps-target-switch.json) and [application checks](../evidence/maps/profile-tools.json) retain those identities. Use `python3 -B -m evaluation.builds.prior_compiler --maps --cross build/map-cross` with the same checkout path and tools to reproduce the earlier cross compiler.

The [bounded map compiler](../../docs/tasks.md#bounded-maps) reproduced the preceding application images and oracle results across all 64 observations. All eight target transitions kept their program, source map and module identities. The [slice plans](history/slices-plans.json), [trace](history/slices-development.json), [target changes](history/slices-target-switch.json) and [application checks](../evidence/slices/profile-tools.json) pin the preceding revision. Rebuild that cross compiler with `python3 -B -m evaluation.builds.prior_compiler --slices --cross build/slice-cross` in the same checkout with the same tools.

The [slice compiler](../../docs/tasks.md#checked-slice-operations) changed the bootstrap inputs. The [previous plans](history/pool-plans.json), [trace](history/pool-development.json), [target changes](history/pool-target-switch.json) and [application checks](../evidence/pool/profile-tools.json) remain reproducible. All 64 development observations retained their application binaries and oracle results. All eight target transitions retained the program, map and module identities. For a byte-identical rebuild of the old cross compiler, run `python3 -B -m evaluation.builds.prior_compiler --pool --cross build/prior-cross` with the same checkout path and tools. This checks the package source identities and regenerated AArch64 template before assembly.

The [original trace](history/lfetch-aa44c6c2/development.json) and [original plans](history/lfetch-aa44c6c2/plans.json) used the HTTP client at revision `0ec860c232bfdf66e64b96246dec4a44a676637c` and 88 HTTP checks. The [second trace](history/lfetch-4807abe1/development.json) and [second plans](history/lfetch-4807abe1/plans.json) include proxy-credential rejection. The subsequent plans bind the client and host after the addition of bearer input. All controls were rerun with the same 90 focused HTTP checks. The distinct bearer tests run outside the build timing harness. Changing a project input invalidates earlier observations for that project.

The [serial traversal plans](history/serial-plans.json) and [trace](history/serial-development.json) predate worker groups. The [traversal group plans](history/traversal-groups/plans.json) and [trace](history/traversal-groups/development.json) added worker authority for lfind and expanded the traversal oracle. The [ordered search trace](history/ordered-development.json), [register reuse trace](history/registers-development.json), [borrow checker run](history/borrow-development.json), [register preservation trace](history/calls-development.json), [conditional proof trace](history/axioms-development.json), [session compiler trace](history/session-development.json), [integer layout trace](history/layouts-development.json) and [loop rotation run](history/rotation-development.json) share a [plan](history/rotation-plans.json) that enables worker authority for lgrep and covers 18 more checks per search executable.

When sources, oracles or the harness change, use `--inventory` to print a candidate lock for review. Preserve the preceding plan and evidence before adopting a revised development plan. Never use that mechanism to revise an evaluator-controlled acceptance policy.

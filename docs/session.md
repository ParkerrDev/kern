# Compiler sessions

Use `metallang session` when an editor or build tool checks a file before building it. Metal Lang can reuse the last successful batch of solver answers within that process. It still reads the current files, checks the policy, elaborates the program, computes all obligations and generates the requested image again. Standalone commands and release signing continue to verify from scratch.

For edits to an existing program, try the [incremental mode](#rechecking-edited-definitions).

## Try it

Run `make metallang solver` from the repository root. This Python client sends the two commands through a private pipe and checks both replies before using the executable.

```python
import json
import struct
import subprocess


def frame(*args):
    body = b"".join(arg.encode() + b"\0" for arg in args)
    return struct.pack("<I", len(body)) + body


source = "examples/sum.kn"
requests = frame("check", source) + frame("build", source, "-o", "build/sum")
result = subprocess.run(["./metallang", "session"], input=requests,
                        stdout=subprocess.PIPE, check=True, timeout=15)
replies = [json.loads(line) for line in result.stdout.splitlines()]
if len(replies) != 2 or any(row["status"] != 0 for row in replies):
    raise SystemExit("check or build failed")
print([row["proof"] for row in replies])
```

With the local solver and Linux file leases available, the result is `['miss', 'hit']`. An installation without a usable lease can still check the file with a fresh solver invocation. See [paired measurements](../evaluation/builds/README.md#compiler-sessions) before enabling sessions for a workload without solver queries.

## Protocol

Each frame begins with a four-byte little-endian unsigned payload size from 1 to 65,536. The payload contains 2 to 64 NUL-terminated argument strings, including `check` or `build` and the source path. There is no executable name, shell quoting or command expansion. Paths are relative to the session working directory unless absolute. The compiler consumes one frame at a time, forks a fresh worker for it and disconnects that worker from the request pipe. `metallang-cross session` accepts `--target aarch64`.

Read one JSON object per line from stdout. Status 0 means that request succeeded. Status 1 rejects it and clears the cached proof. A worker error can include a JSON diagnostic on stderr. Drain stderr concurrently or inherit it. A nonzero supervisor exit, missing line or invalid frame makes outstanding requests unusable. EOF between frames closes the session. Require both a successful request and a complete response before using an output file. An existing file can survive a failed build.

| Proof field | Meaning |
| --- | --- |
| `miss` | The verifier checked a nonempty batch and retained the successful result. |
| `hit` | The current batch matched a previously verified batch in this session. |
| `none` | The request produced no solver queries. |
| `fresh` | The verifier ran without reuse because no leased provider was available. |
| `rejected` | No success is available for this request. |

The `queries` count reports the current batch size on success. Rejections report zero even if the solver was invoked. No proof result can satisfy `--no-solver` when obligations remain. Strict external laws and assumption policies obey the same admission rules as ordinary commands.

## Rechecking edited definitions

Run `metallang session --incremental` to reuse checks across edits. Send the
same frames as an ordinary session. Every success reports `queries` for
the whole request and `reused` for the solver queries it skipped. For
example, an edit to the tie rule in the [distance program](../evaluation/distance/oriented.kn)
changes two of 30 queries with this compiler.

```json
{"status":0,"proof":"miss","queries":30,"reused":0}
{"status":0,"proof":"partial","queries":30,"reused":28}
{"status":0,"proof":"hit","queries":30,"reused":30}
```

The first request checks the file. The second changes `i<j` in the tie
law to `j>i`. The third builds the edited source. `partial` means that
the solver checked the remaining queries during this request. A hit in
this mode means all the **solver obligations** matched. Source bytes and
line numbers can differ. A failure has the same response as an ordinary
session and clears the retained batch. Use the original `metallang session`
when any source edit must trigger a new solver invocation.

### Which proofs survive an edit

Every request generates a complete solver script. At each exported
definition the [compiler](../src/function.s) records the name, signature
and body boundaries. This covers a function's precondition, value,
derived facts and abstract postcondition. Each balanced local proof
records its script, the relative end of each query and its expected
answer. Local scopes without queries also have boundaries.

The [selector](../src/incremental.s) walks the two scripts in declaration
order. If a body changes, it marks the exported name. If a later definition
reads a marked name, it marks that definition too. The solver rechecks
each changed local proof and each proof that can read a marked value.
For example, changing the helper that assigns distance pairs to workers
affects the tie rule. The proof that two pairs cannot share a result slot
uses a different helper, so it can survive that edit.

* The compiler compares actual bytes. It uses an 8 KiB bit set only to
  request extra checks. Each generated symbol maps to one of 65,536 bits.
  Two names with the same bit can cause a redundant check. A matching
  bit never suffices to reuse a result.
* A signature change, a difference in the remaining global context or an
  affected name in that context sends the rest of the script to the solver.
  Inserting, removing or reordering definitions can do the same.
* The worker replaces reused local scopes with spaces to preserve the
  remaining diagnostic offsets. It leaves every exported definition in
  place. Neither the executable nor its data comes from a prior request.
* Both retained copies must agree, the length must match its complement,
  and the profile and provider checks still apply. Switching targets,
  effect flags, separate contract presence or strictness invalidates reuse.
  Requests with an assumption policy or without a leased solver run fresh.
  Only successful jobs populate the next batch. Exiting discards it.

### Calls with a known operation

The [Todo view](../rune/todo/view.kn) uses one entry point for several
commands. Operation 0 edits rows and operation 8 moves keyboard focus.
Editing the row helper marks the entry point. A law that calls operation
8 can still use its earlier proof.

The [call check](../src/dispatch.s) requires an exact callee name and an
unchanged signature and body. It follows leading conditionals that compare
the first integer parameter with a nonnegative literal, including a pair
of comparisons for a range. The call must supply a nonnegative integer
literal. Both sides must fit in a signed 64-bit word. Every argument is
checked separately, including nested calls. The compiler scans the whole
remaining expression at an unknown condition. It never specializes a
changed definition or drops an exported definition from the solver input.

A private 256 KiB index fits inside the existing session mapping. Each
lookup charges the full definition size against a 32 MiB budget per
request. A collision or insufficient budget can force a fresh check.
The ordinary session uses neither the index nor this selection rule.

[Six Lean theorems](../proofs/Dispatch.lean) model branch selection and
prove reuse given equal arguments and agreement on the selected term's
dependencies. They assume that the decoder identifies the same function
and predicate in both scripts and that each recognized guard depends only
on the first parameter.

[Ten Lean theorems](../proofs/Dependencies.lean) prove that prior and
fresh checks together cover the aligned jobs and a freshly checked suffix.
The model allows arbitrary function meanings, including two names that
share a bit. It assumes exact framing, complete discovery of free names,
deterministic interpretation and balanced local scopes. The [earlier model](../proofs/Incremental.lean) covers the original three-field format
and the rule for two retained copies. Neither proof verifies the assembly
or Z3. [Executable tests](../tests/session.py) check the bytes that reach
the solver, compare edited binaries with clean builds, inject storage
faults and exercise both direct and indirect changes to requirements.

## Reuse rule for the ordinary session

The [assembly supervisor](../src/session.s) owns one anonymous slot. Only a completed verification can populate it. A failed worker or failed publication invalidates it before the next request. There is no network endpoint, disk cache, import command or trusted client success flag.

Metal Lang compares both complete source snapshots, including a separate laws file, policy presence, target, strict mode, effect permissions (including `--spawn` and `--files`), solver mode (including `--order`), task profile (including `--opt`), query count, exact SMT script and each query's diagnostic, line number, expected polarity and script position. The current policy, when present, must match the newly computed manifest before lookup. Switching between native targets, scalar WebAssembly, `--batch` and `--batch --simd` invalidates reuse even if the solver queries are identical. Comment edits also invalidate reuse. Paths can change without changing the proof. The output destination, map request and choice between checking and building have no role in the proof. Each request still checks the current output paths. Only the solver step can be skipped.

The current key must match two byte copies and a length with its complement. A discrepancy forces a fresh check. Each of two slots and the private scratch mapping reserves 49 MiB plus 176 bytes for a key. The bound covers two 8 MiB files with lengths, a 32 MiB script, 32,768 query records and framing. Pages are committed on demand. The copies are one logical entry. Memory is private to a session and its compiler workers. The supervisor can retain source text and proof data, including bytes left beyond a shorter replacement. Use one trusted client and one trust domain per session. End it before changing projects or dependencies.

## Trusted installation

Reuse requires a trusted regular ELF solver at `.venv/bin/z3` beside the compiler and a Linux read lease. A worker checks the lease and the path's file identity and metadata before and after verification or lookup. It launches that exact open descriptor on a miss. Replacing the solver invalidates the session's provider. A conflicting write can terminate the session through SIGIO. Close sessions before updating the toolchain. Where the compiler cannot acquire a lease, it uses the ordinary solver path and disables reuse. This includes script wrappers and many shared system installations.

The loaded compiler, solver, dynamic libraries, OS and session memory must remain trusted throughout a session. Protect their installation and use a private output directory. A read lease cannot authenticate a solver or independently validate its mathematics. Restart the compiler after any trust change. A session offers no protection against privileged memory modification, coordinated faults affecting both copies, a dishonest solver or a compromised compiler.

## Rechecking calls with known operations

[Interactive comparison](https://parkerrdev.github.io/metal-lang/#sessions) · [20 measurements with intervals](dispatch.csv) · [Raw trials](../bench/dispatch.json) · [Reproduce](../evaluation/builds/README.md#literal-calls)

**The median rebuild after editing the row count fell from 231.208 to
31.389 ms.** In the [earlier study](#tracking-changed-definitions),
skipping 75 checks still left a slower rebuild. The [new compiler](../src/dispatch.s)
also skips checks for operations that cannot reach the edited code.
It left 26 queries for the row count edit and three for the progress bar.

Both versions used incremental sessions. The first two time columns
measure the second request through shutdown. Combined times include
startup and the first check. Each time is a median of 30 trials in ms.
The false law and stale click rows measure time to rejection.

| Change | Reused before | Reused now | Prior ms | Now ms | Prior combined ms | Now combined ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No edit | 30/30 | 30/30 | 0.804 | 0.802 | 35.669 | 35.636 |
| Output buffer | 30/30 | 30/30 | 0.783 | 0.833 | 35.900 | 35.882 |
| Tie rule | 28/30 | 28/30 | 10.986 | 10.953 | 45.738 | 45.941 |
| Extra law | 30/32 | 30/32 | 11.993 | 11.435 | 47.117 | 46.732 |
| Slot formula | 12/30 | 12/30 | 31.847 | 31.777 | 66.930 | 66.469 |
| Pair selection | 20/30 | 20/30 | 11.800 | 12.039 | 47.035 | 46.739 |
| False law | Rejected | Rejected | 20.813 | 20.118 | 54.909 | 55.339 |
| Row count | 75/125 | 99/125 | 231.208 | 31.389 | 435.978 | 235.089 |
| Progress bar | 90/125 | 122/125 | 203.623 | 18.383 | 407.088 | 221.040 |
| Stale click | Rejected | Rejected | 434.769 | 29.660 | 635.226 | 233.573 |

The simultaneous 95% intervals for the ratio of new to prior rebuild
time were 0.132 to 0.138 for the row count, 0.087 to 0.092 for the
progress bar and 0.067 to 0.070 for rejecting stale clicks. All three
also improved with startup included. The seven distance comparisons
were inconclusive in both phases. We selected this work after seeing
the earlier regression. Both experiments used a shared Linux x86-64
laptop. This run recorded CPU, memory and I/O pressure and CPU throttling.

Including warmups, all 512 successful builds matched their expected bytes
and outputs. The 128 rejections reported the expected errors and left
existing output intact. Only the [interaction laws](../rune/todo/interaction.laws.kn)
ran in timed Todo sessions. A separate run used the [full specification](../rune/todo/spec.kn),
whose operation is symbolic. Both revisions reused 75 of 108 checks for
rows and 90 for progress. Both rejected the stale click with E34.
Standalone checks agreed. The extra reuse depends on a known operation.

The compiler executable grew from 400,376 to 401,000 bytes. Uninitialized
storage grew by eight bytes. The private index uses space inside an
existing mapping and may touch extra pages. Resident memory remains
unmeasured. The comparison covers two Metal Lang revisions.

## Tracking changed definitions

[Interactive comparison](https://parkerrdev.github.io/metal-lang/#sessions) · [20 measurements with intervals](dependencies.csv) · [Raw trials](../bench/dependencies.json) · [Reproduce](../evaluation/builds/README.md#proof-dependencies)

Changing which worker owns a word pair took **12.587 ms to rebuild, down
from 35.337 ms**. The [original incremental compiler](#timing-the-edit)
retained two checks. The new compiler retained 20, including the proof
that result slots cannot overlap. In Rune's Todo view the progress bar
edit also got faster, but the row count edit got slower.

Both compilers ran in incremental mode on the same inputs. Each row shows
median milliseconds from 30 paired trials. Combined time adds session
startup and the first check. The false law and stale click rows measure
time to reject the change. Neither failure produced a reusable verdict.

| Change | Reused before | Reused now | Prior ms | Now ms | Prior combined ms | Now combined ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No edit | 30/30 | 30/30 | 0.789 | 0.784 | 35.686 | 35.799 |
| Output buffer | 30/30 | 30/30 | 0.878 | 0.796 | 36.487 | 35.966 |
| Tie rule | 28/30 | 28/30 | 11.161 | 11.420 | 46.220 | 46.646 |
| Extra law | 30/32 | 30/32 | 12.311 | 12.068 | 47.667 | 47.362 |
| Slot formula | 12/30 | 12/30 | 32.001 | 31.998 | 67.076 | 67.302 |
| Pair selection | 2/30 | 20/30 | 35.337 | 12.587 | 70.429 | 48.273 |
| False law | n/a | n/a | 21.862 | 21.805 | 56.932 | 57.161 |
| Row count | 0/125 | 75/125 | 218.506 | 228.471 | 419.722 | 431.025 |
| Progress bar | 18/125 | 90/125 | 283.533 | 202.373 | 487.498 | 405.881 |
| Stale click | n/a | n/a | 430.075 | 434.643 | 633.658 | 638.083 |

The simultaneous 95% intervals cover the geometric mean ratio of current
to prior time. In both phases they favor the new compiler for pair
selection and the progress bar, and the earlier compiler for the row
count. The other seven cases were inconclusive. The rebuild intervals
for those three changes were 0.348 to 0.371, 0.706 to 0.735 and 1.019
to 1.066 respectively.

**Why keep the slower result?** The row count edit left 50 of 125 queries
for the solver. Those 50 took longer together than the full batch.
Removing earlier queries can change how the solver handles later ones.
A local replay using the solver directly also showed the slowdown.
Keeping the declaration scopes or restarting the solver did not reliably
help. These observations do not isolate the underlying solver decision.
That x86-64 compiler file grew by 280 bytes to 399,928 bytes.
Its uninitialized storage grew by 8,200 bytes, including the bit set.
File and section sizes do not measure resident memory.

Across 640 sessions including warmups, 512 builds matched the expected
executable bytes. We checked 28 distances per successful distance build
and ten outputs per successful Todo build. The compiler rejected 128
incorrect changes at the expected lines and left the prior output intact.
A separate run with [Todo's exact specification](../rune/todo/spec.kn)
accepted both valid edits and rejected the stale click. Only the
[interaction laws](../rune/todo/interaction.laws.kn) ran in timed Todo
trials. The Linux x86-64 laptop showed CPU and I/O pressure and CPU
throttling. These local results leave other projects, platforms and
independent comparisons with Blood open.

## Timing the edit

This earlier study compares two modes of [one compiler](https://github.com/ParkerrDev/metal-lang/tree/bd17bd710b7bc779943cc5cfe82690eb9ceff1c3). It predates dependency tracking.

[Interactive comparison](https://parkerrdev.github.io/metal-lang/#sessions) · [14 measurements](incremental.csv) · [All trials](../bench/incremental.json) · [Reproduce](../evaluation/builds/README.md#incremental-proof-checks)

**Changing the output buffer brought median rebuild time from 34.185 ms to
0.919 ms.** The executable changed. All 30 solver checks still matched.
Editing the tie rule changed two checks. Rechecking those two took the
rebuild to 10.479 ms, including code generation and publication.

Both columns for each phase show median milliseconds over 30 paired trials
on the edit-distance application. The combined phase adds session startup
and the initial check. The last row measures rejection of an incorrect law.
The compiler reports no reusable verdict for that request.

| Change | Checks reused | Default rebuild | Scoped rebuild | Default combined | Scoped combined |
| --- | ---: | ---: | ---: | ---: | ---: |
| No edit | 30/30 | 0.917 | 0.802 | 34.380 | 34.542 |
| Output buffer | 30/30 | 34.185 | 0.919 | 67.893 | 35.073 |
| Tie rule | 28/30 | 34.000 | 10.479 | 67.344 | 43.807 |
| Extra law | 30/32 | 34.998 | 11.301 | 68.306 | 44.931 |
| Slot formula | 12/30 | 34.145 | 30.969 | 67.889 | 64.168 |
| Pair selection | 2/30 | 33.877 | 33.687 | 67.241 | 67.314 |
| False law | Rejected | 41.725 | 19.051 | 74.178 | 52.647 |

Adjusted 95% intervals favored incremental checking in five of seven cases
in each phase. Neither phase showed a clear difference for an unchanged
file or an edit to the early pair selection function. Editing that function
invalidated later checks, including the expensive collision proof. Skipping
two queries saved little total time.

All 384 successful builds matched their expected bytes and 28 independent
distance results. The 64 rejected builds preserved the previous output.
These counts include warmups. The shared Linux x86-64 laptop recorded CPU
and I/O pressure and throttling. The study compares modes of one compiler.
It leaves performance against other languages, cold files, larger projects
and other machines open.

## A checked application

The historical [distance application](../evaluation/distance/oriented.kn) study used 36 solver queries. The current compiler checks six guards for positive constant divisors locally and sends 30 queries. [Regression tests](../tests/pair_distance.py) replay both transcripts. For an unchanged check followed by a build, a new session took 43.12 ms at p50 and two standalone processes took 81.58 ms in a [paired experiment](../evaluation/distance/README.md#cost-of-the-proofs). The hit alone took 1.21 ms at p50. A hit requires an earlier successful check. The [failure tests](../tests/pair_distance.py) replace the selector and address functions with incorrect ones and require a new check after each rejection.

## Evidence

The [Lean model](../proofs/Session.lean) derives exact context equality from the structured key and relates reuse to an earlier complete [verifier transcript](../proofs/Recheck.lean). It assumes faithful encoding of lengths, fixed widths, the parser's dependency capture and a stable interpretation of the session inputs. [Replay tests](../tests/session.py) check the 268-byte decision routine in both compiler binaries. They also watch the solver inode, replace the provider, force publication errors and inject single-copy and metadata faults in temporary builds. These checks leave instruction semantics, compiler correctness and lease behavior as assumptions.

Run `PYTHONPATH=. python3 -B tests/session.py` with the tools listed in [the verifier guide](../proofs/Recheck.md). The [public conformance cases](../evaluation/conformance/cache.py) exercise changed proof inputs on both targets. All observations are development evidence.

# Compiler sessions

Use `kern session` when an editor or build tool checks a file before building it. Kern can reuse the last successful batch of solver answers within that process. It still reads the current files, checks the policy, elaborates the program, computes all obligations and generates the requested image again. Standalone commands and release signing continue to verify from scratch.

## Try it

Run `make kern solver` from the repository root. This Python client sends the two commands through a private pipe and checks both replies before using the executable.

```python
import json
import struct
import subprocess


def frame(*args):
    body = b"".join(arg.encode() + b"\0" for arg in args)
    return struct.pack("<I", len(body)) + body


source = "examples/sum.kn"
requests = frame("check", source) + frame("build", source, "-o", "build/sum")
result = subprocess.run(["./kern", "session"], input=requests,
                        stdout=subprocess.PIPE, check=True, timeout=15)
replies = [json.loads(line) for line in result.stdout.splitlines()]
if len(replies) != 2 or any(row["status"] != 0 for row in replies):
    raise SystemExit("check or build failed")
print([row["proof"] for row in replies])
```

With the local solver and Linux file leases available, the result is `['miss', 'hit']`. An installation without a usable lease can still check the file with a fresh solver invocation. See [paired measurements](../evaluation/builds/README.md#compiler-sessions) before enabling sessions for a workload without solver queries.

## Protocol

Each frame begins with a four-byte little-endian unsigned payload size from 1 to 65,536. The payload contains 2 to 64 NUL-terminated argument strings, including `check` or `build` and the source path. There is no executable name, shell quoting or command expansion. Paths are relative to the session working directory unless absolute. The compiler consumes one frame at a time, forks a fresh worker for it and disconnects that worker from the request pipe. `kern-cross session` accepts `--target aarch64`.

Read one JSON object per line from stdout. Status 0 means that request succeeded. Status 1 rejects it and clears the cached proof. A worker error can include a JSON diagnostic on stderr. Drain stderr concurrently or inherit it. A nonzero supervisor exit, missing line or invalid frame makes outstanding requests unusable. EOF between frames closes the session. Require both a successful request and a complete response before using an output file. An existing file can survive a failed build.

| Proof field | Meaning |
| --- | --- |
| `miss` | The verifier checked a nonempty batch and retained the successful result. |
| `hit` | The current batch matched a previously verified batch in this session. |
| `none` | The request produced no solver queries. |
| `fresh` | The verifier ran without reuse because no leased provider was available. |
| `rejected` | No success is available for this request. |

The `queries` count reports the current batch size on success. Rejections report zero even if the solver was invoked. No proof result can satisfy `--no-solver` when obligations remain. Strict external laws and assumption policies obey the same admission rules as ordinary commands.

## Reuse rule

The [assembly supervisor](../src/session.s) owns one anonymous slot. Only a completed verification can populate it. A failed worker or failed publication invalidates it before the next request. There is no network endpoint, disk cache, import command or trusted client success flag.

Kern compares both complete source snapshots, including a separate laws file, policy presence, target, strict mode, effect permissions (including `--spawn` and `--files`), solver mode (including `--order`), task profile (including `--opt`), query count, exact SMT script and each query's diagnostic, line number, expected polarity and script position. The current policy, when present, must match the newly computed manifest before lookup. Switching between native targets, scalar WebAssembly, `--batch` and `--batch --simd` invalidates reuse even if the solver queries are identical. Comment edits also invalidate reuse. Paths can change without changing the proof. The output destination, map request and choice between checking and building have no role in the proof. Each request still checks the current output paths. Only the solver step can be skipped.

The current key must match two byte copies and a length with its complement. A discrepancy forces a fresh check. Each of two slots and the private scratch mapping reserves 49 MiB plus 144 bytes for a key. The bound covers two 8 MiB files with lengths, a 32 MiB script, 32,768 query records and framing. Pages are committed on demand. The copies are one logical entry. Memory is private to a session and its compiler workers. The supervisor can retain source text and proof data, including bytes left beyond a shorter replacement. Use one trusted client and one trust domain per session. End it before changing projects or dependencies.

## Trusted installation

Reuse requires a trusted regular ELF solver at `.venv/bin/z3` beside the compiler and a Linux read lease. A worker checks the lease and the path's file identity and metadata before and after verification or lookup. It launches that exact open descriptor on a miss. Replacing the solver invalidates the session's provider. A conflicting write can terminate the session through SIGIO. Close sessions before updating the toolchain. Where the compiler cannot acquire a lease, it uses the ordinary solver path and disables reuse. This includes script wrappers and many shared system installations.

The loaded compiler, solver, dynamic libraries, OS and session memory must remain trusted throughout a session. Protect their installation and use a private output directory. A read lease cannot authenticate a solver or independently validate its mathematics. Restart the compiler after any trust change. A session offers no protection against privileged memory modification, coordinated faults affecting both copies, a dishonest solver or a compromised compiler.

## A checked application

The [distance application](../evaluation/distance/oriented.kn) has 36 solver queries. For an unchanged check followed by a build, a new session took 43.12 ms at p50 and two standalone processes took 81.58 ms in a [paired experiment](../evaluation/distance/README.md#cost-of-the-proofs). The hit alone took 1.21 ms at p50. A hit requires an earlier successful check. The [failure tests](../tests/pair_distance.py) replace the selector and address functions with incorrect ones and require a new check after each rejection.

## Evidence

The [Lean model](../proofs/Session.lean) derives exact context equality from the structured key and relates reuse to an earlier complete [verifier transcript](../proofs/Recheck.lean). It assumes faithful encoding of lengths, fixed widths, the parser's dependency capture and a stable interpretation of the session inputs. [Replay tests](../tests/session.py) check the 268-byte decision routine in both compiler binaries. They also watch the solver inode, replace the provider, force publication errors and inject single-copy and metadata faults in temporary builds. These checks leave instruction semantics, compiler correctness and lease behavior as assumptions.

Run `PYTHONPATH=. python3 -B tests/session.py` with the tools listed in [the verifier guide](../proofs/Recheck.md). The [public conformance cases](../evaluation/conformance/cache.py) exercise changed proof inputs on both targets. All observations are development evidence.

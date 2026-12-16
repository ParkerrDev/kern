# HTTP body and redirect bounds

[Transfer.lean](Transfer.lean) proves two properties of the transition model below. For a body budget of 3, two writes of 1 and 2 bytes exhaust the budget. A third write of 1 byte cannot start. With two allowed redirects, the server can observe three requests, including the initial one. Another eligible redirect returns status 66 before another request.

## Replay

Run from the repository root on Linux x86-64. The standalone proof needs Lean 4.34.0 and its Init library. The public controls also need the matching leanchecker, Python 3, the Metal Lang build prerequisites, GNU binutils, prlimit, glibc and OpenSSL development libraries. They use loopback only.

```sh
lean -j1 -t0 -DwarningAsError=true proofs/Transfer.lean
make metallang
python3 -B tests/transfer.py
```

For both targets, supply an AArch64 sysroot containing lib/ld-linux-aarch64.so.1 and lib/aarch64-linux-gnu with glibc, OpenSSL 3 and their dependencies. This also needs Clang, LLD and qemu-aarch64-static. The AArch64 executions are emulated.

```sh
make metallang metallang-cross
python3 -B tests/transfer.py --arm-root .research/arm64/usr --out build/transfer-controls
```

The default contract is .research/contracts/language_goal_v0_1/formal_laws.md. Use `--contract PATH` for another copy of that exact v0.1 file. The optional output directory must be new. It retains a source copy, the two checked modules, checker and mutation diagnostics, native modules and executables, loopback replies, observed requests, client output and evidence.json. Without it the controls use a temporary directory. SHA-256 binds these files under the collision resistance assumption. Local hashes give no independent authority to change a source pin or an oracle.

## LAW-016

The input is any finite list of decoded slice lengths. Any observed prefix of a longer stream also has such a representation. The model quantifies over every partition. It makes no progress assumption, including on a write retry that sends zero bytes.

* In a ready state, completed bytes plus remaining budget equal the configured limit. Completed bytes plus the sum of the unconsumed slices equal the original decoded length.
* A write of n bytes starts only if charge accepts n. While a write is in flight, its offset may increase by any amount up to the authorized length. The budget still has its old value. Only a full write can install the new residual. An error may expose the completed bytes and the partial offset. Failure has no outgoing transition.
* A response can complete only with no slices left. Each redirect body gets a fresh budget and is discarded. Only the final response can deliver bytes, and there is no transition from that delivery back to another request.

`law016_prefix` bounds the total visible body bytes at every reachable stage. `law016_success` equates a completed delivery with the decoded length. `law016_impossible` rules out completion above the budget. `law016_partial` constructs an output-error execution at every possible prefix of a legal write. `failure_terminal` rules out turning that error into a successful completion.

`charge_spec`, `checked_arithmetic` and `law016_counter` give the subtraction, accepted addition, reservation and partial-offset bounds. The runtime receives nonnegative signed 64-bit limits through 9223372036854775807. The mathematics uses unbounded integers and natural counts. Representability of the stored counters follows with that maximum as a premise. A rejected subtraction or increment is never evaluated. The mathematical total of an oversized stream need not fit a machine word.

## LAW-017

The model starts with one permission, zero followed redirects and zero issued requests. Issuing spends the permission. After issuance, the request count equals the redirect count plus one. An eligible follow first checks next_hop. Draining a response grants no new permission by itself. Only a completed drain and successful redirect preparation can advance the counter and grant one request. Failures before a send can end at a prefix with an unused permission.

`law017_issued` and `law017_exact` distinguish reserved hops from issued requests. `law017_exhausted` and `law017_limit_status` give the refusal, status 66 and exclusion of a further request. `law017_zero` allows the initial request alone. `cycle` and `law017_cycle` construct saturation with empty redirect bodies for any natural cap. Neither proof needs a changing URL or an acyclic chain. The CLI accepts 0 through 100, defaults to 10 and requires -L to follow. There is no automatic HTTP request retry. Transport continuations must belong to the same request.

## Source connection and assumptions

[tests/transfer.py](../tests/transfer.py) checks the SHA-256 of all of [lfetch.kn](../utilities/lfetch.kn), including the helper signatures, postconditions, negative laws, task entry point and transitive Metal Lang callees. Any edit requires a fresh control-flow review. Six fragments are extracted with byte spans, rejecting unknown characters. Lean checks the following equations by reduction.

| Fragment | Connection |
| --- | --- |
| charge and next_hop | The token printers and integer evaluator consume the same two Rule values. Argument order, comparisons, rejection, arithmetic and both operands are fixed. |
| outputSite | The remaining budget and n go to charge. A negative result returns 63 before output. The sole body sink receives n bytes at cursor when save is set. Errors return immediately, and the assignment to remaining follows success. |
| followSite and grantSite | The status 66 check precedes response_body(0). The hop assignment follows successful resolution. |
| requestSite | One send_request per loop. Only an eligible redirect with a successful redirect() call can loop. The other branch exits to deliver once. |

The compiler [reserves each scalar](../docs/tasks.md#required-updates) before the helper call. `remaining` can receive only `residual` and `hops` can receive only `following` until the enclosing block ends. Each earlier return explicitly abandons the corresponding update. The [writeback model](Writeback.lean) treats these values as opaque. Correct debit arithmetic, redirect policy and the ordering of the sink call still need the separate arguments above.

The surrounding review connects these fragments to the model as follows.

* scalar checks digit bounds before accumulation. response_field permits identity content encoding only. There is no decompression. response_body resets the budget once per response. Fixed lengths and connection close use consume directly. Every nonempty chunk goes through the same procedure. Known oversized quantities can fail before a write. HEAD, no-body statuses and header-only output add no body bytes. Diagnostics are separate.
* redirect discards its body and closes the old connection. deliver alone requests response_body(1). Its file, atomic and stdout destinations share the same body site. A digest, close or publication failure cannot start another delivery. The model counts bytes sent to a staging file even if they never become visible at the destination.
* main invokes transfer at most once. The task frame initially zeroes hops. send_request uses one build_request call, then any upload is part of this same HTTP request. A failed connection, incomplete request or failed response can stop at a prefix. The model counts issuance at request submission and assumes no hidden replay or extra HTTP messages in the adapter, request bytes or upload.

The source-to-transition correspondence outside the two helper expressions still relies on the reviewed control flow, the extraction script, correct parsing, framing and faithful task execution. The theorem assumes the decoded slice list accounts for the complete response if completion is reported. It assumes a sink writes at most the requested bytes, reports full success only after the complete slice, and never silently duplicates bytes on retries. Headers, control messages, TLS records and upload bytes are outside the body count. These proofs do not establish HTTP framing correctness, deadlines, memory limits, publication atomicity, compiler correctness or a machine-byte theorem.

The trusted base includes Lean's kernel, Init, propext and Quot.sound. The script separately replays both modules with leanchecker and rejects other reported axioms. Metal Lang checking and solver diagnostics are regression controls. The Lean proofs consume no solver answer. Execution also trusts the assemblers, linkers, Metal Lang compilers, network adapters, OS, dynamic loader, libraries and hardware or emulator. The receipt records local checker and tool digests, assembly inputs, loaded library paths and digests, exact executable hashes and the embedded task image. The library list describes the local loader resolution, excluding kernel mappings and possible late provider loading.

## Public controls

The harness rejects 17 source mutations and five invalid proof examples. Four helper mutations and five writeback mutations must also trigger the expected Metal Lang diagnostics. The executable helper matrix covers 98 signed boundary cases per target, including both integer extrema. A fresh client runs 31 loopback cases per target. They check zero, exact and excess lengths, very large declarations, a chunk spanning the 65536-byte buffer, premature EOF, unsupported compression, file and atomic delivery, short writes forced by a two-byte file limit, redirect drains, zero, exact and excess chains, and two-node and self cycles up to the configured maximum. The listener records each request and checks for unexpected connections. Neither these controls nor the proof modules change acceptance status or establish native AArch64 performance.

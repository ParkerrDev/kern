# Opaque bearer credentials

LAW-021 and LAW-022 remain `NOT_RUN` for acceptance. These are public,
unscored controls for the one HTTP credential path. The proof checks an
explicit model. The compiler, task source and native hosts have separate
source bindings and execution checks.

## Reproduce

Use a Linux x86-64 host with Python 3, Lean 4.34.0 with its sibling
`leanchecker`, GNU as and ld, Clang, LLD, LLVM nm and objcopy, and
`qemu-aarch64-static`. No network access, CA bundle or real token is needed.
From the repository root run

```sh
make metallang metallang-cross
python3 -B tests/secret_proofs.py
```

Pass `--out PATH` to retain a new private directory with checks, modules,
test executables, source and tool hashes, observed operation counts,
diagnostics and `evidence.json`. These executables link a synthetic
provider that cannot authenticate any peer. Never use them for transfers.
Pass `--contract PATH` to require the original v0.1 formal_laws.md.
The harness checks it automatically at its research path if present.
Otherwise only the stored section digests are available.

## Designation and authority

A `secret access;` declaration names one opaque input operation in an
effectful network task. It allocates no addressable task value. The host
designates bytes as private when it reads fd 0 inside
`try bearer(access,request,pos)`. The task supplies the public request
prefix and receives only success or an error code. The caller must
authorize this program, its first HTTPS origin and the trust roots, including
any explicit CA path. The host enforces one attempted use per process and
connection ordering. It has no independent list of user-approved origins.

Use a dedicated fd 0 with no unrelated consumers, descriptor aliases or
paths into the credential source. This includes the CA file and other
provider inputs. The caller must keep ordinary arguments, request data,
environment, inherited handles and the process image distinct from the
secret. A custom task can read ordinary input before designation or choose a
different destination. The compiler does not label arbitrary bytes as
secret. Raw `-H`, literal POST data and URLs are ordinary data. They carry
no such guarantee. Do not pass credentials as arguments.

| Boundary | Enforced rule or assumption |
| --- | --- |
| Compiler | `src/task.s` permits one secret in a network task. Ordinary name lookup rejects it at `t_get_name`. `src/task_expr.s` uses `t_get_any` for the dedicated first operand of `t_bearer`, checks the byte buffer and lowers private operation 11. Generic `net` accepts only operations 0 through 10. The bearer operation must be handled with `try` and cannot bind a result. |
| Caller | `utilities/lfetch.kn` rejects cleartext initial URLs, custom headers and both file and stdin uploads with `--bearer-stdin`. It supplies the marker only at `hops==0`, closes the header with four bytes after success and returns errors before upload. Redirection disconnects the original stream. Ordinary literal POST bodies can follow their own redirect rules. |
| Host | `native/net/host-*.s` owns the credential scratch and state. It arms only after the first successful connection with packed port in 65537 through 131071. Connect attempts, ordinary receive, send, disconnect or attempted authorization otherwise spend the capability. Configuration, trust, output operations and TLS inspection cannot arm it or change the identity of an armed stream. |
| Transport | `native/net/transport-*.s` is trusted to authenticate the selected DNS name or IP and certificate chain, to preserve the connection, to report truthful bounded outcomes and to use each send buffer synchronously. A failed send can have exposed bytes to that provider. The model charges release at presentation, before the transport returns. |
| Platform | Trust the compiler, assembly and ABI, loader and linked libraries, OS, fd identity, private host storage, CA configuration and process environment. Require a non-reentrant host with its original module. An arbitrary native image or changed provider is outside this argument. |

## Checked properties

`Secrets.lean` imports Init. All 25 general theorems and 28 generated
observation equations are replayed by the standalone checker. The harness
rejects missing queries and axioms outside `propext` and `Quot.sound`.
It requires 14 deliberately false propositions to fail by computation.

* **LAW-021.** `lookup`, `law021` and `opaque_values` quantify over every
  payload, including empty and unbounded values. Ordinary lookup fails
  wherever a secret occurs in an operand, conversion, product, guard or
  branch. This is a precondition for formatting, logging, serialization,
  error and debug views and process arguments. The recursive nodes describe
  proposed expression uses. Metal Lang has no general-purpose recursive debug
  facility, secret containers or redacted-view API. Some attempts already
  fail because the sink requires a literal. No automatic redaction is a
  successful formatting operation.
* **Input.** `all_bytes` checks the two case-folding arithmetic widths on
  all 256 byte values. `read_ok`, `token_parts` and `safe_line` require EOF
  before 1026 bytes, strip at most one final LF, enforce 1 through 1024
  resulting bytes and require a nonempty string of ASCII letters, digits
  or `-._~+/` followed by zero or more `=`. Accepted content cannot insert
  a CR or LF. Read failure has no value. The proof starts with a finite
  byte sequence or failure and trusts syscall assembly of that input.
* **Header.** `barrier_exact` and `checked_field` check the 24-byte
  CRLF and Authorization marker, capacity, 73728-byte ceiling, reserved
  argument and absence of an earlier CRLF CRLF. The checks do not parse a
  complete HTTP request. Correct purpose also depends on the shipped
  request constructor, validated host and route, and header restrictions.
  An arbitrary custom prefix may be malformed even if it passes the marker
  checks.
* **LAW-022.** `ready_iff` characterizes any prior history by removing
  local operations. Exactly one successful TLS dial must remain for that
  connection. `law022` requires this authority at presentation, an accepted
  header, a successful public prefix send and exactly the validated payload.
  `no_default_release` excludes direct routing to logs, diagnostics, process
  arguments and ordinary bodies. `no_retry` forbids any release after a
  previous attempt or ordinary stream operation, even across later dials.
  `refusal` and `first_send_error` cover failed prerequisites.
* **Control dependence.** Approved observables are the attempt to send
  the public prefix, presence of an authentication send to the authorized
  stream and ordinary status. Failure before sending returns generic code 2.
  A provider failure returns its prescribed status. `public_equation`,
  `projection` and `control_flow` prove that two inputs of equal validation
  outcome give identical public observations and identical continuations
  that consume only that observation, for fixed public context and provider
  results. Validity and provider status can be inferred. Error text is
  selected from fixed messages in the shipped client. There is no user
  callback or exception object containing the credential.
* **Erasure.** `wipe` checks the exact effect of 129 consecutive eight-byte
  zero stores on a byte-addressed memory function, including preservation
  beyond 1032 bytes. The observer checks that whole scratch area is zero
  before normal process exit. Neither claim covers registers, library or
  kernel copies, signals, abrupt termination, crash dumps or physical media.

The authorized peer receives the token. An adversarial server could echo
it in a response, redirect or error. This argument requires that provider
and peer outputs reveal only approved outcomes and treats subsequent
response bytes as ordinary input. It does not infer information flow through
foreign code, timing, traffic size, speculation or the physical environment.
Any new secret source, sink, callback, redaction API or provider behavior
requires a new review.

## Source and execution binding

The test pins source files, both shipped lfetch module hashes and both
relocatable host adapter byte ranges. It assembles each unmodified host
around the real module and a separate small adversarial probe. It exposes
two local symbols for observation only, verifies unchanged object text,
compares the embedded module to the compiler output and checks the marker
against the model. Static test assembly replaces the transport, output and
signal services. No sockets or real TLS are used.

The source and module pins track the local task compiler. Rebuilding the
earlier revision `cb16cd24927f` reproduced the two previous module hashes.
After loop and expression lowering changed, the compiler immediately before
the unsigned extension and the one after it produced identical lfetch
modules for each architecture. The floating-point and index optimizations also reproduced those modules.
Register reuse then shortened the module by 140 bytes on each target.
The leaf-only compiler control still reproduces both module digests.

The [borrow checker](../src/task_borrow.s) does not assign storage to an opaque input.
The compiler rejects shared and exclusive borrow attempts before resolving
an alias. The borrow checker alone preserved the preceding module hashes.

Saving local registers across direct calls and the associated loop changes
then reduced the x86-64 client module from 41,870 to 41,022 bytes and
the AArch64 module from 66,940 to 64,340 bytes. Both host adapter pins
stayed fixed. Loop rotation, direct word reads and constant division then
reduced those modules to 40,870 and 63,916 bytes, respectively. The
[replay](../tests/secret_proofs.py) checks all three sets of module pins
against the same adapter identities. Build the compilers and controls with
`make metallang metallang-cross build/kern-leaf build/kern-head`.

Each target exercises 289 provider controls and 34 compiler rejections. Four check that network tasks reject both `workers` and `ordered`, with and without the worker flag.
The extra rejection cases cover unsigned and floating casts, bit decoding, decimal buffers, masks, wrapping arithmetic,
and the buffer, offset and value positions of 64-bit accesses.
The host reads synthetic input from an anonymous memory file or a deliberately
unreadable descriptor. The local provider compares the private pointer,
length and exact payload with the original input in-process. It checks the
final CRLFs and the complete ordinary request after a cross-origin redirect.
The observer returns five counters or state bytes. The harness checks input
consumption, status and exact diagnostics. It retains no credential contents,
lengths, payload hashes or raw unexpected streams in the report. The byte
table describes the public alphabet.

Observed Lean equations compare the actual field marker, the full public
alphabet and twelve selected control projections per target. The bridge
abstracts valid public request prefixes to their checked suffix and removes
ordinary sends outside the selected bearer attempt. Classifying provider
calls and translating observations remain trusted harness work. The other
cases check concrete boundaries independently. AArch64 execution is
emulated. These checks neither verify instruction semantics nor establish
that the stubbed environment is equivalent to TLS, a native AArch64 test,
an independently controlled evaluation or a whole-program flow proof.

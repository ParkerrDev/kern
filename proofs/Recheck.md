# Standalone verification

This guide covers ordinary compiler invocations. An explicit [compiler session](../docs/session.md) can reuse a checked batch. Its [separate proof](Session.lean) uses the complete transcript theorem below and its [tests](../tests/session.py) replay the session branch in both binaries.

[Recheck.lean](Recheck.lean) models the acceptance path for one invocation of the [Metal Lang compiler](../src/driver.s). [The replay](../tests/recheck_proofs.py) builds the locked compiler from source, checks two verifier byte regions, records the live proof requests and exercises stale-input and damaged-reply controls.

A failed build can leave an old executable on disk. **Require the current build to succeed** before running or distributing the file. A previous exit status, a matching digest, a CRC audit or a valid signature on the old binary does not establish a new statement.

## Replay

Use Linux x86-64, Python 3, Lean 4.34.0 with its matching leanchecker, the [offline package prerequisites](../packaging/README.md), GNU nm and the locked Z3 executable. The script accepts a Z3 executable at .venv/bin/z3 or an explicit `--solver PATH`. It checks the executable against the member digest in the current package manifest. The default contract path is .research/contracts/language_goal_v0_1/formal_laws.md. Use `--contract PATH` for a separate copy of that file.

```sh
lean -j1 -t0 -DwarningAsError=true proofs/Recheck.lean
python3 -B tests/recheck_proofs.py
```

For an independent lock check, obtain the expected SHA-256 of packaging/kern.lock separately before running the following command. Without a supplied pin the script uses the current local lock, which detects accidental disagreement but cannot authenticate a replaced checkout.

```sh
python3 -B tests/recheck_proofs.py --lock-sha256 "$LOCK_SHA256" --out build/recheck-controls
```

Use a new output directory. The default run uses temporary storage. The optional output contains evidence.json, the lock, package receipt, tool identities, both compiler images, the per-case inputs, scripts, solver outputs, diagnostics, fresh program images, Lean modules and checker logs. Inspect Linked.log for statements and Recheck.log for axioms. AArch64 is a cross-compilation control here. No target performance or native AArch64 execution is measured.

## LAW-019

The model describes a build with a single immutable input snapshot. Context identifies the subject, statement, imported contracts, assumptions, semantics, dependencies, compiler, provider, policy, target and code generation. Fields represent full byte values, including the assumed transitive closure. This is a mathematical record of one execution. The CLI emits no reusable theorem receipt.

1. The driver reads the source and, for the strict profile, a separate laws file. The source and statement must be stable throughout the invocation. The reviewed strict path excludes raw code and forces refutation of each external property. It also asks whether some alternative entry point could violate that property. This satisfiability challenge does not establish that the specification is complete.
2. The current front end generates a Plan with an ordered list of obligations and the associated SMT script. A consistency check and a strict challenge each expect `sat`. A refutation expects `unsat`. The [verifier](../src/verify.s) records each expectation with the script offset, diagnostic and source location. There is no lookup of previous verdicts. The zero-obligation branch performs no solver call. With unresolved obligations, disabling the solver fails with E47.
3. The solver path uses anonymous files for a fresh request and response. The parent checks process status, reads through EOF, rejects empty, oversized or NUL-containing output and consumes bounded fixed-width answers. Every answer must match its corresponding expectation. The final pointer must equal the recorded byte end. A negative answer can trigger a second request for diagnostic details. That path always fails the check.
4. After verification the driver finishes the native image and publishes via a new temporary file and rename. The model records the resulting image in Plan. It models the successful publication path and verification failures. It assumes correct generation and publication, an isolated directory and no concurrent file replacement. A later I/O failure also requires the caller to reject the invocation.

`exact_reply` characterizes accepted byte sequences by equality with the full ordered transcript. `polarity_unique`, `no_trailing` and `no_truncation` rule out changed expected truth values, arbitrary extra bytes and shorter replies. `checked_reply` adds size, process status, EOF and NUL constraints. `law019` binds every accepted result to the current context, plan, checked reply and installed image. `current_solver` identifies the exact invocation of the trusted provider for a nonempty batch. `cannot_relabel` excludes substituting another statement. `changed_artifact` gives the exact published-image identity at build completion.

The relation checks protocol and binding integrity. A malicious provider could return the expected tokens without solving anything. `same_answers` shows why the tokens alone cannot identify the underlying query. The compiler trusts its sibling provider and may fall back to /usr/bin/z3. The harness checks a pinned sibling and uses a separate instrumented copy for transcript observation. The compiler does not enforce this external pin internally. Solver soundness, the completeness of emitted obligations and preservation through code generation remain separate assumptions. The sample arithmetic in `subject` is checked directly in Lean.

## LAW-020

`prior_irrelevant` establishes equality of current outcomes for any prior installation, prior receipt or other untrusted bytes. `failed_recheck` allows the old file to remain while the new result is absent. `law020` quantifies over every projection of the context. A change to any field or nested dependency selected by such a projection makes the old receipt impossible as a current result. Successful reruns of identical inputs can have identical byte values. The live protocol controls also observe a new request on those reruns.

The package lock is a conservative source inventory. It includes compiler and runtime inputs, build recipes, the manifest and a generated AArch64 image digest. It does not include the user's program and contracts. The harness binds those separately for each run. Metal Lang's exercised pure subset has local helper contracts and a separate laws file. There is no general imported proof cache. The model assumes the declared closure includes every relevant dependency. It cannot discover an omitted dependency or authenticate the checkout, system tools, OS or their transitive libraries.

## Checked binding and controls

* The harness verifies the checkout and a private package snapshot against the same lock, then installs the toolchain offline. The negative cases change trusted sources, generated-image inputs, the manifest, the lock plus its adjacent checksum, installed compilers and provider identity. The external pin and receipt checks reject these substitutions. All mutations use private copies.
* Reviewed source spans cover [verification](../src/verify.s), [input and publication](../src/driver.s), [law generation](../src/function.s), [name resolution](../src/match.s), [layout constants](../src/layout.s), [session reuse](../src/session.s), [assumption scope and policy](../src/assumptions.s), [strict challenges](../src/challenge.s) and [package input validation](../packaging/package.sh). The harness extracts the little-endian tokens, widths, record offset and stride, and size limits. Lean checks equality to the format used in the proofs.
* The lock also pins the [natural parser](../src/naturals.s), [list parser](../src/sequences.s), [induction checker](../src/induction.s), [include list](../src/kern.s) and [symbol output](../src/symbols.s). The 22 package mutations include private changes to each of these files. The [natural](../docs/verification.md#why-the-induction-rule-works) and [list rules](../docs/verification.md#list-equality) have separate models outside the solver transcript.
* For each installed compiler, the harness resolves ELF symbols and reads 147 bytes from verify through its successful return. Lean checks the entire region, including the solver call, relative branches, expectation checks and end pointer comparison. A changed byte in each of three positions per compiler and five false transcript claims must be rejected. The byte equality is a layout check. Its correspondence to the modeled actions still assumes the reviewed instruction semantics, loader and extraction program.
* Eighteen build pairs compare an unmodified compiler and pinned solver with a second copy of the same compiler whose provider wrapper records the exact script and reply. Both must agree on failures or successful image bytes. The cases cover a corrupted prior output, deletion, identical input, a comment, a changed implementation, stronger and weaker laws, a changed precondition, a changed postcondition, contradictory premises, strict and ordinary policies, disabled solver, forbidden raw mode and both targets. Stale verdict, certificate and script files are present during the builds. Passing them as laws fails, and purported evidence options are rejected. The strict sample must match the reviewed script and all ten answers. Lean checks the captured transcript.
* Fourteen provider responses run against each compiler in separate fault controls. They cover a healthy reply, unknown, empty, shortened, extra, forged status, embedded and trailing NULs, provider failure and the size ceiling. The fault provider is deliberately outside the trusted identity set. Its responses are parser test inputs only.

SHA-256 receipts assume collision resistance. The proofs use Lean's kernel, Init, propext and Quot.sound. Both modules undergo separate leanchecker replay. No solver answer serves as a mathematical proof. These are public controls without an independent evaluation freeze or a cache-performance claim.

## Preserved pre-repair failure

The original failure was replayed from a private Git archive of the revision below with GNU binutils 2.47. The commands were `as --64 src/kern.s -o kern.o`, `ld -z noexecstack kern.o -o kern`, `./kern smt verified.kn` and `./kern check verified.kn`. The source file contained the recorded input. The private .venv/bin/z3 stub returned the bytes of a file named response. Each failing case appended bytes to the genuine two-answer Z3 output. The verifier checked a zero sentinel instead of the recorded response length. The clean transcript exited 0 and ordinary extra text exited 1 with E40. Both NUL variants incorrectly exited 0. The repaired checks now require E40 for these exact cases.

```json
{
  "revision": "219665f7ab4c6ba1cae1a41f32005f0d8c364d98",
  "compiler": "fdebd2b7819b0ce978d5f2eddf5c404beedb3fcc9606a25634e7a4559e33db69",
  "verifier": "34362c41c98979c8089a6804a5967977b1490d641bcd7765abe25d8ecdc61282",
  "driver": "82d7530b069fb1051c791da4bfe7fea9ee4b840198d1c63bc9d612a233e155a9",
  "input": "fn main(x)=x\nlaw identity(x)=main(x)==x\n",
  "input_sha256": "7cc8fcb9f1e28f5d0953d8bff02a363dd18b43567190298c869a4fd0972a8165",
  "smt_sha256": "ffbf0aed1515d4d07e5324d58a2c787cf37a2d64bbdb41039587e8e0965f5241",
  "stub": "#!/bin/sh\n/bin/cat response\n",
  "stub_sha256": "4482077e6671f76380dfaa8ec0f0224fa02aed4370924a71dc08581008b96426",
  "z3_sha256": "da6ff4e0768c4deb4fff02b9feb77d7f0a300fcef85dccb96dff896330e874fa",
  "expected_exit": 1,
  "expected_diagnostic": "E40",
  "observed_exit": 0,
  "observed_stderr": "checked\n",
  "responses": [
    {
      "hex": "756e7361740a756e7361740a006578747261",
      "sha256": "297ec0beb5e61bdac9e0475c2abbc6336f79b2159d07238047063de1ff7fd698"
    },
    {
      "hex": "756e7361740a756e7361740a00",
      "sha256": "f00188578c6fd30943a48eacb37024426b8bc0e59c67dbce8074a5226f03b804"
    }
  ]
}
```

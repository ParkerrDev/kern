# Memory and trust model

Treat Metal Lang as experimental. Its safe fragment aims to exclude specific memory errors by construction. The assembly compiler, its encoding of proof obligations, the external solver when used, the OS and the CPU remain trusted. A mistake in one of them can invalidate the result. No independent audit has established end-to-end memory safety.

The optional [order checker](language.md#integer-order-proofs) adds a trusted script reader, expression evaluator and finite enumeration loop to the compiler. [Lean](../proofs/Order.lean) checks coverage, preservation of comparisons and the validity of the two replacement strategies in its mathematical model. The proof leaves assembly execution, witness search and translation from Metal Lang to the trusted implementation. Use the default path or replay `metallang smt` with an independent solver when reviewing a result. No order result enters the session cache. Release signing still uses the default proof path.

The [task form](tasks.md) has separate runtime checks and can read files using process authority. The [task borrow checker](tasks.md#borrowing-task-storage) restricts access to global storage through lexical aliases, earlier calls and worker callbacks. It trusts the declared built-in effects and assumes distinct globals occupy disjoint storage. The rules below for pure functions do not certify tasks.

## Design decisions from the interview

The [Developer Voices conversation with Filip Pizło](https://www.youtube.com/watch?v=_SGloEchcog) informed four concrete choices. Timestamps are approximate. The working transcript came from local speech recognition.

| Interview segment | Metal Lang decision | Observable check |
| --- | --- | --- |
| [6:47, a length supplied by the sender](https://www.youtube.com/watch?v=_SGloEchcog&t=407s) | Length comes from the array declaration. Validate an external length against it before use. | [Packet example](../examples/packet.kn) and the test at both i64 extremes |
| [48:20, keeping bounds with an access](https://www.youtube.com/watch?v=_SGloEchcog&t=2900s) and [50:24, protecting metadata](https://www.youtube.com/watch?v=_SGloEchcog&t=3024s) | The compiler embeds a constant length and a fixed frame displacement in the instructions. A program cannot write either through the safe language. | Byte check in `test_elf` and the Lean index and slot lemmas |
| [54:19, invalidating stale references](https://www.youtube.com/watch?v=_SGloEchcog&t=3259s) | Local arrays have one owner. A move consumes the old binding, an index borrows briefly, and no reference can escape the function. | Bend ownership laws and compiler rejections E18 and E19 |
| [65:15, least privilege](https://www.youtube.com/watch?v=_SGloEchcog&t=3915s) | No direct addresses, general allocation, threads, FFI or system calls in safe expressions. Unsafe authority propagates to callers. | E62, the default CLI and the release target |

The compiler proves each index against the declared length. On x86-64 it also emits an unsigned range check, a trap on failure and an LFENCE before the load. The address uses RBP, the checked index multiplied by eight and the array's fixed displacement. This design avoids storing any user-controlled array base. The [AArch64 backend](../native/aarch64/README.md) uses X29 as its frame base with an unsigned check, a trap and DSB and ISB barriers. A fence here does not establish general side-channel resistance.

Calls target previous functions only. Each safe function has at most 64 KiB of local slots. Metal Lang limits the conservative stack estimate to 1 MiB. Each pure function charges its local slots, all temporary pushes and two saved words. An ordinary call adds the callee peak. An eligible [tail call](verification.md#tail-calls) restores the frame before the jump, so its callee peak combines by maximum. A call inside an argument still counts as an ordinary call. The program reserves another 320 bytes for startup. Task procedures retain their separate cumulative accounting. This bounds generated stack use subject to the ABI and OS supplying sufficient stack. A very long fold can still consume significant CPU time.

A pure executable has one read/execute load segment, a read/write stack request and no interpreter. The position-independent header permits relocation by the kernel. The compiler has fixed storage budgets. It rejects inputs larger than 8 MiB per file, expression nesting beyond 128, more than 131,072 function and proof declarations in total, more than 4,096 simultaneously live bindings in either the pure or task table, more than 32 function arguments or arrays longer than 256. Each identifier is limited to 1,024 bytes. The packed declaration table holds 32 MiB, the solver script 32 MiB and the native image 16 MiB. Wide signatures, large symbolic formulas and solver limits can exhaust capacity earlier. These are compiler limits. A pure executable does not include the compiler's buffers.

## Trust boundaries

[KTB1 recovery](../forms/storage.md#recover-one-flipped-bit) trusts a separately retained digest for the intended table version. A party that can substitute both a file and its expected digest can change the accepted data. The [CRC proof](../proofs/TableRecovery.md) covers bit inversions at fixed length. It makes no claim of authenticity or freshness.

The [desktop module](../native/desktop) excludes task and raw modes. Its bridge checks CRC32C over the embedded Metal Lang module on entry. The [single-bit proof](../proofs/BridgeCRC.lean) concerns the CRC model. An [emulated test](../bench/bridge) covers every bit of four Linux application modules on the hardware CRC path. The host parser, bridge, loader, linked libraries and GUI remain trusted. The compiler proves the pure function against its spec. The check does not authenticate the enclosing executable or prove correct event delivery.

- Treat source code as untrusted input to a new assembly compiler. Run it with low privileges and resource limits. Use a trusted compiler directory and solver executable. A project-local Z3 beside the compiler takes precedence over the system copy.
- A raw program can run arbitrary machine instructions. The warning and CLI flag are consent mechanisms. They provide no sandbox. Memory, control flow, termination and arithmetic guarantees do not apply to that process.
- Use [compiler sessions](session.md) only with a trusted client and a stable toolchain. The request pipe can direct builds to output paths under your account. Session memory can retain complete sources. Close the process before changing the solver or its dependencies.
- Keep the [assumption policy](language.md#conditional-laws) read-only to the implementation author. A party that can replace both source and policy can change the premise. The report contains the entire source, including comments. Treat it as sensitive whenever the source is sensitive.
- Review laws separately. Passing a theorem only establishes the specified property under the model. It cannot guarantee useful specifications, authorization policy, confidentiality or availability. See [CISA's memory-safe roadmap guidance](https://www.cisa.gov/sites/default/files/2023-12/The-Case-for-Memory-Safe-Roadmaps-508c.pdf).
- The host is responsible for file access, execution controls, process isolation and key custody. Use a private build directory. A failed proof leaves the previous executable in place, so require a successful build exit code before running it.

## Post-quantum release signatures

The optional release workflow uses [OpenSSL's ML-DSA-65 implementation](https://docs.openssl.org/3.5/man7/EVP_SIGNATURE-ML-DSA/), a signature parameter set from [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final). The release target builds from source with strict external laws or an exact specification, excludes raw mode, audits the resulting ELF and checks its CPU header. It signs those bytes and verifies the signature against a supplied public key before moving either file to the destination.

```sh
make pq-test
make seal SOURCE=examples/clamp.kn LAWS=examples/laws.kn \
  SIGN_KEY=/private/signing.pem VERIFY_KEY=/trusted/public.pem \
  ARTIFACT=build/release
make authenticate VERIFY_KEY=/trusted/public.pem ARTIFACT=build/release
```

Use `SPEC=examples/specs/clamp.kn` in place of `LAWS=examples/laws.kn` to require one correct output per input. An empty specification path or two supplied contracts stops signing. The signature covers the executable bytes. Review and preserve the specification separately.

`SEAL_TARGET` defaults to `x86_64`. Set it to `aarch64` on both commands for an ARM64 release. This example uses the [checked ARM64 port](../examples/ports/odd-aarch64.kn) and the same [law](../examples/odd.laws.kn) as the [x86-64 port](../examples/ports/odd-x86_64.kn).

```sh
make seal SEAL_TARGET=aarch64 SOURCE=examples/ports/odd-aarch64.kn \
  LAWS=examples/odd.laws.kn ARTIFACT=build/odd-arm64 \
  SIGN_KEY=/private/signing.pem VERIFY_KEY=/trusted/public.pem
make authenticate SEAL_TARGET=aarch64 VERIFY_KEY=/trusted/public.pem ARTIFACT=build/odd-arm64
```

Authentication checks the expected ELF header and verifies a detached signature over the same temporary copy of the executable. The signature covers the CPU field. A correctly signed file for the other CPU fails the target check. The signature alone says nothing about which source, laws or compiler produced the file.

`make pq-test` runs [disposable-key tests](../tests/releases.py) for both targets. The other commands require your own keys. Keep the private key off untrusted build hosts and pin the public key through a trusted channel. The two file moves are separate. An interruption can leave mismatched files, so always authenticate before deployment. The workflow has no key rotation, rollback protection, trusted timestamp, automatic loader enforcement or protection against replacing the file after verification.

Signatures authenticate releases. [lfetch](network.md) uses OpenSSL for HTTPS. Its transport has no post-quantum assurance. Metal Lang gives no constant-time guarantee or automatic upgrade of application cryptography. [NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) specifies ML-KEM for key establishment, which is outside this release workflow.

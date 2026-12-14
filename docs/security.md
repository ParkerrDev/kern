# Memory and trust model

Treat Kern as experimental. Its safe fragment aims to exclude specific memory errors by construction. The assembly compiler, its encoding of proof obligations, the external solver when used, the OS and the CPU remain trusted. A mistake in one of them can invalidate the result. No independent audit has established end-to-end memory safety.

The [task form](tasks.md) has separate runtime checks and can read files using process authority. The rules below for pure functions do not certify tasks.

## Design decisions from the interview

The [Developer Voices conversation with Filip Pizło](https://www.youtube.com/watch?v=_SGloEchcog) informed four concrete choices. Timestamps are approximate. The working transcript came from local speech recognition.

| Interview segment | Kern decision | Observable check |
| --- | --- | --- |
| [6:47, a length supplied by the sender](https://www.youtube.com/watch?v=_SGloEchcog&t=407s) | Length comes from the array declaration. Validate an external length against it before use. | [Packet example](../examples/packet.kn) and the test at both i64 extremes |
| [48:20, keeping bounds with an access](https://www.youtube.com/watch?v=_SGloEchcog&t=2900s) and [50:24, protecting metadata](https://www.youtube.com/watch?v=_SGloEchcog&t=3024s) | The compiler embeds a constant length and a fixed frame displacement in the instructions. A program cannot write either through the safe language. | Byte check in `test_elf` and the Lean index and slot lemmas |
| [54:19, invalidating stale references](https://www.youtube.com/watch?v=_SGloEchcog&t=3259s) | Local arrays have one owner. A move consumes the old binding, an index borrows briefly, and no reference can escape the function. | Bend ownership laws and compiler rejections E18 and E19 |
| [65:15, least privilege](https://www.youtube.com/watch?v=_SGloEchcog&t=3915s) | No direct addresses, general allocation, threads, FFI or system calls in safe expressions. Unsafe authority propagates to callers. | E62, the default CLI and the release target |

The compiler proves each index against the declared length. On x86-64 it also emits an unsigned range check, a trap on failure and an LFENCE before the load. The address uses RBP, the checked index multiplied by eight and the array's fixed displacement. This design avoids storing any user-controlled array base. The [AArch64 backend](../native/aarch64/README.md) uses X29 as its frame base with an unsigned check, a trap and DSB and ISB barriers. A fence here does not establish general side-channel resistance.

Calls target previous functions only. Each safe function has at most 64 KiB of local slots. Kern limits a conservative sum of local slots, temporary pushes, frame links, return addresses and entry scratch space to 1 MiB. This bounds generated stack use subject to the ABI and OS supplying sufficient stack. A very long fold can still consume significant CPU time.

A pure executable has one read/execute load segment, a read/write stack request and no interpreter. The position-independent header permits relocation by the kernel. The compiler has fixed storage budgets. It rejects inputs larger than 1 MiB per file, expression nesting beyond 128, more than 2,048 declarations, more than 32 arguments or arrays longer than 256. Large symbolic formulas can hit the arena or solver limits earlier.

## Trust boundaries

- Treat source code as untrusted input to a new assembly compiler. Run it with low privileges and resource limits. Use a trusted compiler directory and solver executable. A project-local Z3 beside the compiler takes precedence over the system copy.
- A raw program can run arbitrary machine instructions. The warning and CLI flag are consent mechanisms. They provide no sandbox. Memory, control flow, termination and arithmetic guarantees do not apply to that process.
- Review laws separately. Passing a theorem only establishes the specified property under the model. It cannot guarantee useful specifications, authorization policy, confidentiality or availability. See [CISA's memory-safe roadmap guidance](https://www.cisa.gov/sites/default/files/2023-12/The-Case-for-Memory-Safe-Roadmaps-508c.pdf).
- The host is responsible for file access, execution controls, process isolation and key custody. Use a private build directory. A failed proof leaves the previous executable in place, so require a successful build exit code before running it.

## Post-quantum release signatures

The optional release workflow uses OpenSSL's ML-DSA-65 implementation, a signature parameter set from [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final). The compiler and runtime contain no custom cryptography. The release target builds from source with strict external laws, excludes raw mode, signs the resulting ELF and checks that signature against a supplied public key before publishing.

```sh
make pq-test
make seal SOURCE=examples/clamp.kn LAWS=examples/laws.kn \
  SIGN_KEY=/private/signing.pem VERIFY_KEY=/trusted/public.pem \
  ARTIFACT=build/release
make authenticate VERIFY_KEY=/trusted/public.pem ARTIFACT=build/release
```

The first command generates disposable test keys, rejects a modified binary and confirms the signing path rejects raw source. The other commands require your own keys. Keep the private key off untrusted build hosts and pin the public key through a trusted channel. A detached signature covers the exact executable bytes. The mechanism has no key rotation, rollback protection, trusted timestamp, automatic loader enforcement or protection against replacing the file after verification.

Signatures authenticate releases. [lfetch](network.md) uses OpenSSL for HTTPS. Its transport has no post-quantum assurance. Kern gives no constant-time guarantee or automatic upgrade of application cryptography. [NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) specifies ML-KEM for key establishment, which is outside this release workflow.

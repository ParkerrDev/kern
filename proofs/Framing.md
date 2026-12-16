# HTTP framing and origin-bound fields

[Framing.lean](Framing.lean) checks the body and unused suffix for a decoder parameterized by a control-line scanner. It also checks the redirect method and custom-field routing policy. [The replay harness](../tests/framing_proofs.py) extracts source operands, rechecks the proofs and tests a fresh [lfetch](../utilities/lfetch.kn) against local HTTP and HTTPS servers.

For example, a GET receiving Content-Length 3 and the bytes `abcTail` yields `abc` and leaves `Tail`. A HEAD with those same response bytes yields no body and leaves `abcTail`. The client closes the connection after each response. The harness checks the exact suffix in Lean. The executable exposes only the body and process outcome.

## Replay

Use Linux x86-64, Lean 4.34.0 with the matching leanchecker, Python 3 with SSL support, GNU binutils, glibc, OpenSSL development libraries and CLI, and the Metal Lang build prerequisites including Z3. The tests bind only to IPv4 and IPv6 loopback. The TLS test creates a disposable self-signed certificate for 127.0.0.1, loads its temporary key into the server, unlinks the key and supplies the certificate as a local client trust root.

```sh
lean -j1 -t0 -DwarningAsError=true proofs/Framing.lean
make metallang
python3 -B tests/framing_proofs.py
```

To exercise both targets, add Clang, LLD, qemu-aarch64-static and an AArch64 sysroot with lib/ld-linux-aarch64.so.1 and lib/aarch64-linux-gnu containing glibc, OpenSSL 3 and their dependencies.

```sh
make metallang metallang-cross
python3 -B tests/framing_proofs.py --arm-root .research/arm64/usr --out build/framing-controls
```

The default contract is .research/contracts/language_goal_v0_1/formal_laws.md. Use `--contract PATH` to supply a copy of that exact v0.1 file. The optional output directory must be new. Without it the replay uses a temporary directory. With it, inspect evidence.json, Linked.lean, Linked.log, both checker replay logs and Rejected.log. The receipt includes the law and source spans, executable and module digests, tool identities, loader resolution, public case outcomes and request metadata. Only synthetic markers are used. The server records field counts and outcomes without recording request contents, authorization values or TLS keys.

## LAW-015

The theorem `law015` quantifies over all finite input byte lists, methods, followed redirect status sequences, transport completion flags, scanner instances, decoded bodies and suffixes. It gives both directions of equivalence between the functional decoder and the relational grammar G. `unique_result` proves that two accepted parses agree on the payload and the exact unconsumed bytes. These are decoder properties before later output, digest and HTTP-status policy.

| Layer | Checked statement |
| --- | --- |
| Request context | `method_path` and `issued_method` establish the method after any sequence of successful follows. POST becomes GET for 301, 302 and 303. HEAD stays HEAD. The selected wire method and decoder method agree. |
| Status and framing declarations | `fields_iff`, `header_sound`, `header_complete` and `head_iff` relate the procedural checks to Legal and HeaderGrammar. Every valid series ends with one final response. Status 101, a declaration on an interim or 204 response, HTTP/1.0 chunking, duplicates and conflicting length declarations fail. |
| Body selection | `select_policy` checks HEAD, 204 and 304 before ordinary framing. For other methods 205 requires no content. Positive lengths and nonempty chunks are invalid there. Connection-close framing requires a clean end of stream. |
| Exact byte consumption | `cut_iff` proves length and prefix decomposition. `crlf_iff` checks both separator octets. `chunks_iff` proves soundness and completeness including a terminal zero chunk and trailers. Each nonzero chunk consumes at least one data byte and two separator bytes. Input length plus one bounds recursion even if the size reader consumes zero bytes. |
| Numeric guard | `digit_guard` proves the pre-multiplication overflow comparison for every positive base and representable digit. The source also checks digit validity and uses the signed 64-bit maximum. |

The scanner interface Lex supplies the ordered status sections and framing declarations, size lines, accepted trailers and exact remaining bytes. It must reject invalid byte syntax, unsupported field values, malformed extensions, forbidden trailers and incomplete control lines. The proof requires that the size reader never lengthens its input. The grammar and decoder share this scanner. Their equivalence cannot detect a common tokenization error. The proof models complete in-budget messages with an accurate clean-EOF signal. It omits line and memory limits, syscall behavior and transport failures. [Transfer.md](Transfer.md) covers separate body and redirect budgets.

The public byte theorems use a finite vocabulary of exact control lines with supplied interpretations. They consume literal prefixes from the same response bytes used in the executable cases. The decoder derives the body and suffix, including binary content. The finite vocabulary does not implement the complete wire lexer. The CLI may emit a prefix before a malformed or incomplete message fails. The harness checks both that prefix and the nonzero status.

## LAW-018

An origin is a secure-scheme bit, an address representation tag, a canonical host vector and an effective port. Name comparison assumes ASCII lowercase bytes. IPv6 comparison assumes eight decoded words. Relative locations preserve the origin. `effective_port` checks the 80 and 443 defaults and explicit ports. `same_iff` shows that component comparison accepts exactly equal tuples.

The active custom-field count selects a prefix of the backing field table. A changed origin clears that count. `law018` proves that for any stored fields, any entity filtering and any number of subsequent hops, even back to the first origin, the constructed request has only its independently generated prefix and suffix. `no_credential_flow` proves identical emitted bytes for any two field stores under these same inputs. This covers repeated fields, Authorization, Cookie and user-defined header names without a release exception. The backing storage need not be erased for this routing property. `proxy_refused` binds the direct client's rejection of a normalized Proxy-Authorization field to exit 2.

This statement assumes the request components outside the custom-field table are independent of the field values. It does not claim secrecy for an application that independently places credentials in a URL, payload or destination. A 307 or 308 may replay a POST body. A server that already knows a secret could put it into a Location value. The theorem covers client-side field forwarding. It provides no general information-flow guarantee, cookie-store policy or memory erasure. URL userinfo is rejected and there is no proxy mode.

## Binding and remaining trust

The harness pins the full reviewed source by SHA-256 and locates 17 operands within exact procedure fragments. They include the outgoing method tags, bodyless status and method tests, both 205 checks, POST rewrite conditions and result, default ports, field reset and proxy rejection. The generated Linked module proves these values equal the profile, then specializes the theorems to those extracted values. Seventeen individual operand mutations and eight false decoder or origin claims must fail. Lean and leanchecker replay both checked modules. The allowed reported axioms are propext and Quot.sound. Solver responses do not enter the proofs.

The source review connects the unextracted code paths as follows.

* response_head and response_field supply the sections and declarations. read_line, scalar, extensions and field_section supply lexical checks. consume, chunk_end and chunks operate on the unread portion of wire and later reads. The correspondence assumes these routines maintain byte order and cursor accounting across fragments.
* resolve compares the saved and current scheme, effective port and address tag. It compares normalized host lengths and bytes or all eight address words. A relative reference retains the origin. The only custom-header construction loop in build_request runs below fields. After arguments finish, no redirect adds fields. The request adapter must transmit only the constructed prefix.
* The observed client must use the reviewed control flow. The proof does not mechanically verify the whole task parser, URL normalization, source extraction, assembler, linker, Metal Lang compiler, foreign adapters, OS, TLS provider, loader, late-loaded dependencies, hardware or emulator. SHA-256 pins rely on collision resistance. Independent review is still necessary for any updated source or evidence pin.

The 36 byte examples and 11 additional parser cases include identical response headers for HEAD, GET and POST, method rewrites, interim responses, truncation, numeric overflow, chunk separators and trailers, body-forbidden responses, a payload spanning the receive buffer and writes fragmented one byte at a time. TCP may coalesce writes. Thirteen routing controls include port-only, host-only and same-port scheme changes, return to the original origin, repeated custom fields, POST redirects, IPv6 spelling, normalized explicit ports, downgrade, userinfo and proxy rejection before connecting. AArch64 runs use emulation. These public controls leave both acceptance statuses unchanged.

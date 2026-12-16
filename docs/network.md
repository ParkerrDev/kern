# HTTP transfers in Metal Lang

Build on x86-64 Linux with GNU binutils, Make, glibc 2.34 or newer and OpenSSL development libraries. The checked budget and redirect helpers require Z3. Run the public transport tests with Python 3 and an OpenSSL CLI supporting explicit certificate dates. All test endpoints use loopback.

```sh
make solver
make lfetch
build/lfetch --help
make fetch-test
make fetch-catalog
```

To download a file, supply an independently trusted SHA-256 digest in hexadecimal.

```sh
build/lfetch -L --fail --max-time 30 --max-filesize 1048576 \
    --expect-digest "sha256:$SHA256" --atomic-output -o build/item "$URL"
```

[lfetch.kn](../utilities/lfetch.kn) parses arguments, resolves relative URLs, normalizes authorities, builds requests and handles responses, redirects and replay. It supports HTTP/1.1 GET, HEAD and POST. `-I` emits final response headers. Use repeated `-H` for headers, `-d` for literal data and `--data-binary @FILE` for a regular file. The special source `@-` reads stdin once with chunked framing. Do not place secrets on a command line visible to other users.

## Transfer contract

The client connects directly to the origin. It rejects `Proxy-Authorization` before opening a connection, including mixed-case spellings. Earlier builds through `0ec860c` could forward that header to the origin. Never use those builds with proxy credentials.

* The initial connection budget is 10 seconds per hop and the total default is 60 seconds, including redirects. The response body limit defaults to 1 GiB per response. The header budget is 64 KiB with an 8 KiB line limit. Malformed lengths, ambiguous transfer framing, unsupported content encodings and premature EOF fail. The parser accepts fixed length, chunked and close-delimited bodies.
* Redirects require `-L`. The default cap is 10, configurable from 0 to 100. POST becomes GET on 301, 302 and 303. A 307 or 308 requires a replayable body. Upload files must stay stable. Metadata checks cannot prove immutability. A changed scheme, host or port strips all custom headers. HTTPS downgrade and URL userinfo are errors. A redirected POST may resend its body to another origin. Only enable redirects for trusted destinations.
* HTTPS requires TLS 1.2 or newer, chain verification and a matching DNS or IP subject alternative name. An explicit `--cacert` replaces the provider roots. The provider, local environment, resolver, OS, time, entropy and trust store remain trusted. Use `--tls-info` to report each HTTPS hop on stderr. The version, cipher, negotiated group, peer signature digest and signature type come from OpenSSL. Missing fields read `unavailable`. A group name alone cannot establish post-quantum authentication. No post-quantum transport profile is frozen.
* Standard output and ordinary files can receive a prefix before failure. Atomic mode uses a [temporary file](https://man7.org/linux/man-pages/man3/mkstemp.3.html) beside the destination. It checks framing and any supplied digest over the emitted bytes, syncs and closes the file, then [renames it](https://man7.org/linux/man-pages/man2/rename.2.html). Use a stable, trusted parent directory. The directory itself is not synced. A crash can leave a temporary file. This operation makes no crash-durability promise.
* The host arms a process alarm after argument processing and transport configuration. This covers stalled input and output pipes. The alarm is cancelled for the final rename. Scheduling, blocked diagnostics, uninterruptible system calls and signal delivery preclude a hard real-time bound.

| Exit | Meaning |
| --- | --- |
| 0 | Completed, including HTTP errors unless `--fail` is set |
| 2 | Invocation or task failure |
| 6, 7 | Name resolution or connection failure |
| 8, 18 | Invalid framing or incomplete transfer |
| 22, 23 | HTTP error under `--fail` or output failure |
| 28 | Deadline exceeded |
| 35, 60 | TLS protocol failure or identity verification failure |
| 63, 65, 66 | Resource limit, digest mismatch or policy violation |

## Native boundary

The compiler requires both `--io` and `--net` for a `task net`. It emits a native KTM1 image with entry offset, architecture, storage size and CRC32C. The [build rules](../Makefile) embed that image in an assembly host and link the system loader, libc, libssl and libcrypto. The host checks the image and calls its entry. CRC32C detects some accidental corruption. It provides no authentication. The image, host and providers are trusted.

The checked call `try net(operation,buffer,a,b) else { return errno(); }` requires a literal operation. Receive needs `try let n=net(3,buffer,len(buffer),0)` with an [error handler](tasks.md#procedure-exits). The compiler rejects silently discarded receive counts. The [x86-64](../native/net/transport.md) and [ARM64](../native/net/arm.md) adapters implement operations 0 through 5. Operations 6 to 9 open an output, append a slice, verify and publish, or cancel. Operation 10 reads a negotiated TLS field by index and requires a bound byte count. Only one connection and one output can be active. The adapter checks bounds and state at runtime. The task has the process's file and network authority. There is no static confidentiality or descriptor-ownership proof.

For a cross build use `make build/lfetch.arm ARM_LIB=/path/to/aarch64-linux-gnu/lib` with Clang, LLD, AArch64 glibc and OpenSSL 3. The [native workflow](../.github/workflows/targets.yml) instead links the compiled ARM module on Linux ARM64. See the [fixture guide](../evaluation/fixtures/README.md) for the limits of public checks.

[Run 49011557069](https://github.com/ParkerrDev/metal-lang/actions/runs/49011557069) compared TLS 1.2 and 1.3 negotiation reports with local servers on both native architectures. [Receipts](../evaluation/evidence/tls-49011557069) include the four utility hashes, provider dependencies and observed negotiation fields. The servers used temporary test certificates. No independent acceptance or post-quantum result follows.

## Bearer input

The [transfer program](../utilities/lfetch.kn) can read one bearer token from a dedicated standard input stream with `--bearer-stdin`. Use only test data. For a reproducible loopback demonstration run `make fetch-test`. The [test](../tests/bearer.py) uses a temporary certificate and synthetic marker. No account, external host or real token is required.

The origin must be HTTPS. After verifying its identity, the host reads to EOF with a maximum of 1,024 token bytes and one optional LF. The token must satisfy the [RFC 6750 bearer grammar](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1). Empty input, embedded newlines, non-ASCII bytes and malformed padding fail before request transmission. Padding is permitted only at the end. The client rejects extra `-H` headers and `@FILE` or `@-` uploads in this mode to keep the credential input separate. Ordinary literal bodies remain available.

Only the initial request receives the bearer. Even a redirect to the same origin cannot reuse it. Metal Lang constructs the request prefix and line endings. The host requires an unused first authenticated stream, an exact field prefix and no earlier header terminator. It sends the prefix and private token before returning to Metal Lang. Sending can still fail partway through.

The ordinary `-H` path treats its argument as public bytes. A process argument is already exposed before Metal Lang parses it. Keep actual credentials out of arguments, uploaded bodies and URLs. Read the [secret boundary](tasks.md#opaque-bearer-input) before relying on any of these checks.

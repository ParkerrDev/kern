# AArch64 connection adapter

[transport-aarch64.s](transport-aarch64.s) implements a synchronous byte stream for one Linux process. The caller handles URLs, HTTP requests, response framing, redirects and publication. The adapter owns at most one connection at a time. Callers must serialize operations, keep the module loaded until process exit, ignore SIGPIPE before any TLS call and terminate the entire process with libc exit or Linux exit_group. glibc may keep a resolver worker alive.

## Calling convention

Use little-endian AArch64 Linux LP64 with the base integer ISA and the ordinary AAPCS64 procedure call standard. Enter `net_transport` with 16-byte aligned SP. Registers x0 through x4 supply the operation, byte buffer address, unsigned capacity, signed a and signed b. The return in x0 is a signed 64-bit count or status. The adapter preserves x19 through x29 and SP. It leaves x18 alone and uses no vector instructions. Assume volatile registers and condition flags can change across provider calls.

| Op | a | b | Result on success |
| --- | --- | --- | --- |
| 0 | Connect seconds | Total seconds | 0, starts the total clock. Both durations must be in 1 through 2147483647. |
| 1 | CA filename length | 0 | 0, replaces the private NUL-terminated filename. Up to 4095 bytes. |
| 2 | Host length | Port + 65536 for TLS, port alone for TCP | 0 after connection and required authentication. Port is 1 through 65535. |
| 3 | Positive receive bound | 0 | Count written at the buffer start, or 0 for EOF. |
| 4 | Send length | 0 | 0 once all supplied bytes have been sent. A failure may follow partial transmission. |
| 5 | 0 | 0 | 0, frees the connection. Safe to repeat. The CA filename and total deadline persist. |

Configure before connecting and once per complete transfer. Set an explicit trust file before or after configure. Neither operation is permitted while connected. The caller must check every return and abandon the transfer on failure. A failed connect or transport I/O error releases connection state. No shutdown exchange is attempted on release. A close error during an explicit disconnect returns -18. The original error has priority during cleanup.

Operations 1 through 4 require a live, non-null, nonoverlapping buffer and a truthful capacity. The adapter rejects address wrap, negative lengths, lengths above capacity, embedded NUL in input names, empty names and unsupported parameter combinations. The caller owns read access for inputs and exclusive write access for receives. No caller buffer is retained. Raw pointer validity and concurrency discipline are caller obligations.

| Return | Cause |
| --- | --- |
| -2 | Invalid arguments, malformed host or invalid connection state |
| -6 | DNS resolution failure |
| -7 | No candidate TCP address connected |
| -18 | Interrupted transfer, reset, abrupt TLS EOF or close failure |
| -28 | Deadline expired, unavailable clock or a resolver request still in flight from a timeout |
| -35 | TLS setup or handshake failure |
| -60 | CA loading, peer certificate or identity failure |
| -63 | Host or CA path exceeds the size limit |

## Resolution and deadlines

Numeric IPv4 and IPv6 literals go through inet_pton. IPv6 excludes brackets and zone identifiers. Abbreviated, octal and hexadecimal forms recognized only by inet_aton are rejected. DNS labels use 1 through 63 ASCII letters, digits or interior hyphens. A name has at most 253 bytes plus an optional final root dot. The root dot is retained during lookup and removed before hostname verification and SNI.

The DNS request uses [glibc asynchronous resolution](https://man7.org/linux/man-pages/man3/getaddrinfo_a.3.html) with one process-lifetime request, hints and hostname. On expiry, the adapter requests cancellation. An uncancellable worker may continue to own that storage. The next connection checks for completion and frees any stale result before reuse. The layout assumptions are glibc LP64 gaicb of 56 bytes and addrinfo of 48 bytes. glibc 2.34 or newer supplies these asynchronous calls in libc.

The connection budget starts before parsing and resolution. All addresses, TCP establishment and the TLS handshake share the earlier of that budget and the original transfer deadline. Each nonblocking [connect](https://man7.org/linux/man-pages/man2/connect.2.html) checks SO_ERROR after writability. Receive and send use the remaining total time. The adapter recomputes CLOCK_MONOTONIC milliseconds after interrupted waits. DNS waits and socket polling are bounded. Blocking filesystem lookups for trust anchors, provider initialization, resolver submission, scheduling and provider CPU time are outside a hard real-time guarantee. There is no separate watchdog.

## TLS policy and trust

Each connection uses a new TLS client context with a [TLS 1.2 floor](https://docs.openssl.org/3.0/man3/SSL_CTX_set_min_proto_version/), renegotiation disabled, and [peer verification](https://docs.openssl.org/3.0/man3/SSL_CTX_set_verify/) with the default callback. The adapter [loads the selected CA file](https://docs.openssl.org/3.0/man3/SSL_CTX_load_verify_locations/) or uses the provider's default trust paths. A successful handshake also requires an actual peer certificate and a successful verification result.

DNS hosts use [SSL_set1_host](https://docs.openssl.org/3.0/man3/SSL_set1_host/) and SNI. The [hostname flags](https://github.com/openssl/openssl/blob/openssl-3.0/doc/man3/X509_check_host.pod) require subject alternative names and disallow partial wildcards. Numeric endpoints instead supply their four or sixteen original address bytes to [X509_VERIFY_PARAM_set1_ip](https://github.com/openssl/openssl/blob/openssl-3.0/doc/man3/X509_VERIFY_PARAM_set_flags.pod) and omit DNS SNI. There is no verification bypass.

TLS operations clear the error queue first and inspect [SSL_get_error](https://docs.openssl.org/3.0/man3/SSL_get_error/) immediately on failure. Retries preserve the requested slice and can wait for either read or write readiness. Each call handles at most 16 KiB. An authenticated close notification means TLS EOF. Unexpected transport EOF fails. The HTTP implementation must independently validate completeness.

The OS, clock, DNS and name service configuration, dynamic loader, runtime libraries, entropy, trust anchors and provider configuration remain trusted. Cipher and group selection follow that configuration. The adapter adds no revocation checks. These controls give no post-quantum assurance or formal certificate of the assembly.

## Reproduce the development controls

Run from the repository root. Supply an AArch64 sysroot containing `lib/ld-linux-aarch64.so.1` and `lib/aarch64-linux-gnu` with libc, libssl, libcrypto and their compression dependencies. The test uses a local OpenSSL CLI supporting explicit certificate validity dates.

```sh
clang --target=aarch64-linux-gnu -c native/net/transport-aarch64.s -o /dev/null
python3 -B native/net/test_transport.py --target aarch64 --sysroot .research/arm64/usr
```

The ordinary object exports only `net_transport`. Page-relative addresses locate 4520 bytes of private static state. Provider calls use ordinary linker-resolved branches. The adapter's own stack frames reach 272 bytes, in addition to caller, signal and library requirements. The [test harness](test_transport.py) defines TRANSPORT_PROBE to include a separate assembly entry point. It links a PIE with immediate binding, RELRO and a non-executable stack. It tests malformed calls, TCP and TLS loopback over IPv4 and IPv6, DNS, SNI, 64 KiB uploads, identity rejection, reset and truncation, and deadlines spanning multiple connections.

The development run used Clang and LLD 23.1.5 and QEMU user mode 11.1.4. The Debian arm64 library inputs below identify the local check. Dynamic dependencies, provider modules, configuration files and trust stores still need independent deployment accounting. QEMU checks provide no native hardware, performance or acceptance result.

| File | SHA-256 |
| --- | --- |
| ld-linux-aarch64.so.1 | `8839358cf3489b3399256c8ad6daff5147e61023cc3dd584966dfb3eb1928035` |
| libc.so.6 | `8ca3645e66bacafe8f1f0d3a1919ec2b1f3931ec99015beec432a88ec5a4704e` |
| libssl.so.3 | `a0867244ac5456ea260ba76d200e035dc9082a5650deef09012d1c51734ce50b` |
| libcrypto.so.3 | `5626fa63f2ab0d5452dbe2e65636e9e80b61917c2cef667af556c10961c8445e` |
| libz.so.1 | `ac4b7f163145ca73ddba8e657cc35c5b5380ce01f75cbf3b65f8deeebd9c1e72` |
| libzstd.so.1 | `1279c4edfbfb08878b5b7fb40d392c1bdc9b30100d9b7a019d4aefaf10d2046c` |


## Negotiation reporting

Operation 10 requires an established TLS connection, writable storage and b equal to zero. Select the TLS version, cipher name, negotiated group, peer signature digest or signature type with a equal to 0 through 4 respectively. The return value is a byte count, zero for an unavailable value or a negative error. Names come from the provider and use printable ASCII without spaces. No library pointer crosses the adapter boundary. See [group selection](https://docs.openssl.org/3.0/man3/SSL_CTX_set1_groups/) and [peer signature information](https://docs.openssl.org/3.0/man3/SSL_get_peer_signature_nid/). The signature field describes the handshake. It does not describe every certificate in the chain.

The [loopback check](../../tests/tls_info.py) compares the provider reports with TLS 1.2 and TLS 1.3 test servers using an EC certificate, a single group and ephemeral trust material.

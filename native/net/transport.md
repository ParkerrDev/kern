# Linux x86-64 transport

[transport-x86_64.s](transport-x86_64.s) exports a synchronous byte stream
called `net_transport`. The caller owns HTTP parsing, requests, body limits,
redirects and publication. See the [AArch64 implementation notes](arm.md)
for the second target.

## Host contract

Use little-endian Linux LP64 with the ordinary System V AMD64 calling
convention. Pass the operation, buffer, unsigned byte capacity, signed a
and signed b in rdi, rsi, rdx, rcx and r8. Read the signed 64-bit result
from rax. The adapter preserves rbx, rbp, r12 through r15 and rsp. Align
the stack to 16 bytes before calling. Its local frames use up to 112 bytes
below entry rsp, excluding library and signal stack needs. The adapter uses
RIP-relative addressing, PLT calls and a single process-lifetime state block.

Call from one thread, serialize all operations, and keep the adapter loaded
until process exit. The host must ignore SIGPIPE before the first call and
use Linux exit_group to end all threads. A glibc resolver worker can outlive
a failed operation. No SIGALRM or child process is used.

| Operation | a | b | Success |
| --- | --- | --- | --- |
| 0 configure | Connect seconds | Total seconds | 0, starts the total clock. Both durations are 1 through 2147483647. |
| 1 trust | Filename length | 0 | 0, copies a CA filename of 1 through 4095 bytes into private storage. |
| 2 connect | Host length | Port plus 65536 for TLS or port alone for TCP | 0 after connection and any required TLS authentication. The port is 1 through 65535. |
| 3 receive | Positive byte limit | 0 | Bytes placed at the start of the buffer, possibly short. Zero means EOF. |
| 4 send | Byte count | 0 | 0 after writing all bytes from the start of the buffer. |
| 5 disconnect | 0 | 0 | 0, releases the connection. Repeated calls are safe. |

Configure once per transfer, including any redirects. Trust may be set
before or after configuration. Neither can be changed while connected.
Disconnect preserves the CA filename and the original deadline. The caller
must handle each error. A failed send may have already sent a prefix.
The adapter releases the socket and TLS state on a transport failure.
It does not wait for a TLS shutdown exchange.

Operations 1 through 4 require live, non-null caller storage, a truthful
capacity and no overlap with the adapter or its stack. Inputs must be
readable and receives require exclusive write access. The adapter checks
address wrap and the requested length against capacity. It rejects embedded
NUL in names. It retains no caller pointers.

| Result | Meaning |
| --- | --- |
| -2 | Invalid state, argument or host syntax |
| -6 | Name resolution failed |
| -7 | No candidate TCP address connected |
| -18 | Transfer interrupted, connection reset, unexpected TLS EOF or explicit close failed |
| -28 | Deadline expired, clock unavailable or a previous resolver request still active |
| -35 | TLS setup or handshake failed |
| -60 | CA load, certificate verification or identity check failed |
| -63 | Host or CA filename exceeds its limit |

## Resolution and time budgets

Strict IPv4 and IPv6 literals go directly from inet_pton to a socket
address. Brackets and zone identifiers are outside this interface. The
adapter rejects abbreviated, octal and hexadecimal IPv4 forms accepted
only by inet_aton. DNS labels use 1 through 63 ASCII letters, digits or
interior hyphens. A name can have 253 bytes plus an optional root dot.
The dot remains during lookup and is omitted for certificate checks and SNI.

DNS uses [glibc asynchronous lookup](https://man7.org/linux/man-pages/man3/getaddrinfo_a.3.html)
with one 56-byte gaicb and 48-byte addrinfo hints. These sizes assume glibc
LP64. The request, hints, list and host all have static storage. A timeout
requests cancellation. A later attempt checks completion before reusing
the storage, even if cancellation failed.

All address candidates, resolution, TCP establishment and TLS negotiation
share one connect budget capped at the original total deadline. Nonblocking
connect checks SO_ERROR after writability. Reads and writes use the
remaining total time. The adapter recomputes CLOCK_MONOTONIC nanosecond
budgets before retries and uses ppoll for socket waits.

The budget cannot preempt provider CPU work, resolver submission,
scheduling delays, or blocking trust-file and provider configuration reads.
Use trusted local regular files for CA inputs. The caller also needs its
own bounds for work outside the transport.

## TLS and external trust

Every connection gets a fresh SSL_CTX with a
[TLS 1.2 minimum](https://docs.openssl.org/master/man3/SSL_CTX_set_min_proto_version/),
renegotiation disabled and [peer verification](https://docs.openssl.org/master/man3/SSL_CTX_set_verify/)
with the default verification callback. An explicit CA file replaces
provider defaults. Authentication requires a peer certificate and a
successful verify result.

[Verification parameters](https://docs.openssl.org/master/man3/X509_VERIFY_PARAM_set_flags/)
bind the reference DNS name or original four or sixteen IP bytes before
the handshake. DNS uses subject alternative names only, disables partial
wildcards and sets [SNI](https://docs.openssl.org/master/man3/SSL_set1_host/).
IP connections omit SNI. There is no insecure mode.

The adapter clears the error queue before a TLS operation and calls
[SSL_get_error](https://docs.openssl.org/master/man3/SSL_get_error/) immediately
after failure. Retries preserve the requested slice and can wait in either
direction. Individual TLS operations process at most 16 KiB. Only a peer
close notification gives a clean TLS EOF. The caller must separately
validate HTTP framing and completeness.

The Linux kernel, loader, glibc, DNS configuration, clock, entropy,
OpenSSL, provider configuration, environment and trust store remain
trusted. The client performs no additional revocation checking. Cipher and group selection follow the provider policy.
These controls give no post-quantum assurance or formal machine proof.

## Loopback reproduction

Run from the repository root on Linux x86-64 with GNU binutils, glibc
2.34 or newer, OpenSSL development libraries, Python with ssl, loopback
IPv4 and IPv6 and an OpenSSL CLI supporting explicit certificate dates.

```sh
python3 -B native/net/test_transport.py
python3 -B native/net/test_transport.py --target aarch64 --sysroot .research/arm64/usr
```

The [test harness](test_transport.py) assembles a standalone caller and
links a PIE with immediate binding, RELRO and a non-executable stack. It
uses disposable local certificates in a private temporary directory.
It checks 64 KiB sends, raw bytes, EOF, TLS 1.2 and provider defaults,
DNS SNI, numeric identities, repeated connections, untrusted and expired
chains, missing and mismatched subject alternative names, missing CA file,
TCP reset, TLS truncation and deadlines shared across connections.

The AArch64 command needs the [cross tools and sysroot](arm.md) and uses
QEMU. Neither command scores a benchmark. Resolver timeouts, interrupted
syscalls, disk stalls, severe socket backpressure and injected allocation
failures are outside these controls.

## Local x86-64 development inputs

GNU binutils 2.47 produced an object with 2,736 text bytes and 4,616 bytes
of private zero-initialized state. The development run used glibc 2.44
and OpenSSL 4.1.1. These library hashes identify local inputs. They exclude
configuration files, optional providers, the system trust store and other
deployment dependencies that still need separate accounting.

| File | SHA-256 |
| --- | --- |
| ld-linux-x86-64.so.2 | `2dcb0d5e2c3809af1b4dc9ed311d67d6d6541ace2519b36434797d2f20c14cb5` |
| libc.so.6 | `79e49ff45c40ad03f95b220a70eb80acf61f04b230711f8a94cec2db0dfe7b13` |
| libssl.so.4 | `1d067af69a8575cc12651cffc46c722cfe785fb121367f9645a794e5daf0a6c3` |
| libcrypto.so.4 | `18054ceab01fb11f262db5581812fb05869343b1ef7725e101960fd15d145c6f` |
| libz.so.1 | `c2c5f54b3ec754b47e843ca661ada7448d73a33d7fa241f342550f1ed87c7f82` |
| libzstd.so.1 | `a93dbe27817aef15efc5c75599234174a77b1897b1ecd60500cd5f205c54232e` |
| libbrotlienc.so.1 | `036fd3cac00bc8a28de8b9e01380a8872e034203b81222ee3c4f92510593805f` |
| libbrotlidec.so.1 | `380ec042c35705a2dbfcb3e0ed392ce7e1262d62b7e626252cd8bce4adad43f2` |
| libbrotlicommon.so.1 | `98826693f4a8c563890f89ed04ab255d871948e07eabf314d10f79c895e0f03c` |
| libm.so.6 | `c4ffbff821afaa0fdf871390db8b4e7dfed32a3f35b4fb5f66855009476971e8` |


## Negotiation reporting

Operation 10 requires an established TLS connection, writable storage and b equal to zero. Select the TLS version, cipher name, negotiated group, peer signature digest or signature type with a equal to 0 through 4 respectively. The return value is a byte count, zero for an unavailable value or a negative error. Names come from the provider and use printable ASCII without spaces. No library pointer crosses the adapter boundary. See [group selection](https://docs.openssl.org/3.0/man3/SSL_CTX_set1_groups/) and [peer signature information](https://docs.openssl.org/3.0/man3/SSL_get_peer_signature_nid/). The signature field describes the handshake. It does not describe every certificate in the chain.

The [loopback check](../../tests/tls_info.py) compares the provider reports with TLS 1.2 and TLS 1.3 test servers using an EC certificate, a single group and ephemeral trust material.

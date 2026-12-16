# External post-quantum provider checks

This directory exercises OpenSSL outside Metal Lang. The compiler and runtime do not link these evaluation tools. The [catalog](../catalog/benchmark_suites.json) contains 25 BS-PQ cases. The harness covers provider behavior in cases 0001 through 0018 and an isolated signing workflow in 0025. Each receipt explicitly leaves M1 scoring closed.

## Reproduce

Use little-endian Linux, Python 3.11 or later, GNU C++17, OpenSSL 4.1.1 headers and the default provider. The pilot uses the stock Arch locations `/usr/bin/openssl` and `/usr/lib/libcrypto.so.4`. From the repository root, build the example, fetch the pinned public JSON once, replay offline and run the regression tests.

```sh
make
./metallang build bench/clamp.kn --no-solver -o build/pq-example
python3 evaluation/pq/check.py --fetch --artifact build/pq-example
python3 evaluation/pq/check.py --vectors --artifact build/pq-example
python3 evaluation/pq/test_pq.py
```

Without flags, `check.py` runs the 18 local parameter checks only. `--fetch` downloads missing data from the pinned NIST repository, verifies each file and runs the vector subset. `--vectors` requires the same files in the local cache. Missing data and changed digests fail the requested replay. The offline test suite skips one vector mutation test if the cache has never been populated.

Each run writes a fresh probe executable and `receipt.json` in a private directory under ignored `evaluation/pq/build/`. It records the provider version, local binary and harness digests, parameter sizes, executed vector IDs, omitted groups, and the optional artifact digest. The published vector files contain public test seeds and test key material. Never use them outside testing.

## Standards and control cases

[check.py](check.py) checks expanded key sizes, ciphertext or signature lengths against [FIPS 203, Table 3](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.203.pdf), [FIPS 204, Table 2](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.204.pdf) and [FIPS 205, Table 2](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.205.pdf). The pilot includes three ML-KEM sets, three ML-DSA sets, and all twelve SLH-DSA combinations of SHA2 or SHAKE, strength and speed profiles. The [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) and [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) publication pages also list potential updates. Independent review and pinning of applicable errata remain open.

[probe.cpp](probe.cpp) invokes the OpenSSL default provider through EVP. The local tests generate disposable keys, reimport public bytes and check a valid DER encoding alongside a corrupted tag and shorter and longer raw keys. Signature cases check the original message, changed message, changed signature and truncated and extended signatures. ML-KEM checks agreement on 32 bytes, refusal of malformed lengths and implicit rejection of a one-bit ciphertext change. For the last check two decapsulations must return the same replacement secret, different from the original.

For each parameter set, a separate OpenSSL library context selects an empty TEST-RAND seed source. Private random generation and key generation must fail while the default context still supplies fresh bytes. This tests an unavailable seed source during key generation. It does not exercise every entropy call, operating system failure or the release build's handling of deterministic test entropy.

## Independent expected answers

NIST [points to its ACVP repository](https://csrc.nist.gov/Projects/post-quantum-cryptography/pqc-archive) for final ML-KEM and ML-DSA test vectors. The [receipt](acvp.json) fixes a [specific repository revision](https://github.com/usnistgov/ACVP-Server/tree/c719d09ba78c58c8a2083f0967c23fafb2e088bc/gen-val/json-files), byte sizes and SHA-256 digests for twelve JSON files across six groups. Inputs and answers are joined by exact vector group and test IDs. The replay covers 648 expected answers.

| Operation | ML-KEM | ML-DSA | SLH-DSA |
| --- | ---: | ---: | ---: |
| Deterministic key generation, both key components | 75 | 75 | 120 |
| Encapsulation, decapsulation and key checks | 165 | n/a | n/a |
| Pure external signature verification, positive and negative | n/a | 45 | 168 |

These are public development controls. Internal and prehashed signature verification account for 135 omitted ML-DSA cases and 336 omitted SLH-DSA cases in these files. Signature generation currently receives local round-trip testing only. Additional NIST groups, a second provider for interoperability, applicable errata and an independently frozen vector inventory remain outstanding.

## Signed artifact

With `--artifact`, the probe reads a local ELF of at most 4 MiB without executing it. It signs an exact versioned header followed by the unmodified file bytes. The header fixes policy version 1 and ML-DSA-65. The test accepts the original and rejects changed content, a wrong key, a forbidden version and a changed algorithm identifier. Both metadata changes are also signed afresh with the correct key to confirm that policy is enforced separately from signature validity. This is a disposable test workflow. The repository's release target signs raw bytes and has its own [documented boundary](../../docs/security.md).

## Remaining evidence

BS-PQ-0019 through 0024 remain open for the candidate's secret API, test entropy isolation, protocol downgrade behavior, leakage study, zeroization scope and provider migration. Disposable private keys remain in OpenSSL objects, KEM output buffers are cleansed on scope exit and the harness disables core dumps for its subprocesses. Fresh key bytes and shared secrets never enter a receipt or a command argument. Private component export in the probe is limited to the published deterministic key-generation cases. The tests do not establish erasure of registers, provider-internal copies, swap or the operating system.

These checks establish no FIPS certification, provider audit, constant-time property, negotiated HTTPS protection, production key custody or unconditional cryptographic guarantee.

# Public utility fixtures

Run from the repository root with Python 3.11 or newer. The regular tests exercise a small subset. The full test expands all 170 public CLI templates, compares 23 core outputs against GNU tools and curl and tries three negative certificate scenarios. It uses temporary files, including a 1 GiB input and trees of up to 100,000 entries. Allow at least 2 GiB of temporary storage and 110,000 free inodes.

```sh
catalog=evaluation/catalog/benchmark_suites.json
python3 evaluation/fixtures/test_fixtures.py "$catalog"
python3 evaluation/fixtures/test_fixtures.py "$catalog" --full
python3 evaluation/fixtures/cli.py "$catalog" --case BS-GREP-0011
python3 evaluation/fixtures/cli.py "$catalog" --case BS-FIND-0016 --control
```

Controls require GNU grep, ls and find, curl with HTTP/1.1 and TLS, and a loopback interface. The full test uses OpenSSL with `req -not_before` and `-not_after` to issue disposable test certificates. Run as uid and gid 1000 in an isolated Linux test account for filesystem tests. The driver checks that identity to keep long listings reproducible.

Each output line is one JSON object. Supply `--suite BS-GREP`, `--core`, `--all`, or one or more `--case` selections. A plain invocation generates a recipe. With `--binary /path/to/lgrep` the driver exercises a trusted local executable on a single suite or case. The driver supplies a private temporary working directory and a minimal environment. It provides no sandbox. Run untrusted candidates only in a separately controlled evaluator.

```sh
python3 evaluation/fixtures/cli.py "$catalog" --all --cert "$TEST_CERT" > build/cli-recipes.jsonl
python3 evaluation/fixtures/cli.py "$catalog" --core --control --cert "$TEST_CERT" --key "$TEST_KEY"
```

The evaluator supplies a test-only PEM certificate trusted for IP 127.0.0.1, a sibling with the final suffix replaced by `.expired.pem` signed with the same test key, and the corresponding key outside the repository. Only local exercise needs the key. The certificate PEM bytes enter the recipe. Rotating a certificate changes its digest. Full self-tests deliberately create new certificates each time. An official freeze needs fixed external PKI and trust configuration.

## Scope

| Suite | Public recipes | Core controls | Independent expected result |
| --- | ---: | ---: | --- |
| BS-GREP | 57 | 6 | Record selection on raw LF-delimited bytes |
| BS-LS | 28 | 4 | Sorted logical entry manifest and field-level numeric metadata |
| BS-FIND | 36 | 9 | Length-framed path multiset that preserves duplicates |
| BS-HTTP | 49 | 4 | Response bytes, request transcript, framing, error class and file conditions |

The other 24 core cases are in BS-MICRO. A recipe includes the untouched source template, settings, argv, input hashes, comparison rule and expected status. `fixture_digest` covers the concrete logical fixture with canonical JSON and SHA-256. `recipe_sha256` also covers the original catalog entry, pinned catalog digest and this harness's Python sources. These hashes allow change detection. They do not provide evaluator custody or sign any results.

Recipes stay `NOT_RUN`. The controls check whether a reference command produces the independently derived result on the common subset. They grant no candidate score. The runner exits nonzero for differences, missing setup or harness failures. Public expansion covers templates only. Official M0 still needs protected dependencies, pinned host and tool versions, independent review, the withheld corpus and evidence validation. No scored agent oracles are included here.

## Development policies awaiting freeze

* **Search.** Line width includes LF. An explicitly seeded 12,800-record period uses SHAKE-128 hex bytes and disjoint match markers. Match placement cycles every 100 records. Both streaming-memory cases use the same 1% density. The oracle scans LF records independently of placement and reuses selected bytes only for identical repeated slabs. The line ceiling counts bytes before LF.
* **Listing.** A tree hash covers ordered logical entries including path bytes, kind, mode, body or target, with ownership and timestamps bound by the surrounding manifest. Directory and inode numbers are host details. Default names escape control, high and backslash bytes as lowercase `\xhh`. Numeric rows use type and mode, link count, uid, gid, size, Unix seconds and name, separated by single spaces. Symlink targets follow ` -> `. The regular-file GNU control removes the block summary and normalizes interfield spacing. The broken-pipe case chooses exit 1.
* **Traversal.** Trees exclude the root from the requested entry count. Wide trees have no interior directories, balanced trees use fanout eight and deep trees place a file at the declared maximum depth. Size thresholds use the byte suffix `c`. A depth of 258 calls for the exact leaf or an explicit resource failure with a diagnostic. Descriptor pressure uses Linux `prlimit` with three descriptors and requires a standalone executable whose loader needs no additional handle.
* **Live changes.** A bounded pipe delivers the first 4096 output bytes before the evaluator mutates a designated name or sends SIGINT to its own child. Output may already reflect a cached snapshot. Listing and traversal require every stable name exactly once and permit only the declared old and new names to vary. Cancellation requires exit 1, a diagnostic and a proper subset of complete records. These cases test the observable output schedule. They cannot establish which internal lookup was in flight.
* **Transfer.** The responder binds ephemeral loopback ports. `PORT` and `SECOND` in the recipe normalize those endpoints. A 64 KiB seeded byte block repeats up to the requested size. Chunk boundaries use that same block size. The checker validates the method, path, HTTP version, host, identity encoding, required headers and upload bytes. The binary POST uses `@post.bin`. The HEAD profile uses `-X HEAD` with no output body. TLS is restricted to 1.3. A test-only header checks cross-port redirects. Negative identity cases require a TLS alert and no HTTP request. Error cases that permit a prefix carry that explicit byte prefix in the manifest. Atomic-output failure must preserve the original file.
* **Transport prerequisites.** DNS failure requires a loopback-only evaluator namespace whose resolver returns `EAI_NONAME` for `kern-fixture.invalid`. The 10 and 100 ms round trips require an isolated, preconfigured loopback netem delay of 5 or 50 ms per direction with no extra loss. The zero-delay control accepts a normal noqueue device. The harness inspects `tc` settings without changing them. Connection timeout checks that a single queued connection suffices to close admission on a private zero-backlog listener. The two one-second timeout probes require the expected error between 0.95 seconds inclusive and 2 seconds exclusive in this development harness. IPv6 requires `::1`.
* **I/O prerequisites.** Disk exhaustion writes to Linux `/dev/full`. A file size limit of 4093 bytes forces the short-output fixture to retain the exact prefix and report failure. A syscall trace is still required to distinguish an actual short write from reaching the same limit with several complete writes. Fault activation, timing, denied operations, cleanup and resource telemetry require separate evidence before scoring.

### Public fixture correction

The [first BS-FIND-0022 attempt](../evidence/hardlink-setup.json) stopped during fixture setup. The hard-link constructor resolved the source name relative to the workspace instead of its containing directory. The diagnostic retains the failing paths relative to the temporary root. The constructor now links sibling `tree/x` to `tree/copy`. A regression verifies shared file identity and requires all three expected path occurrences including `tree/a/f`. The expected names, multiplicity, exit code and supplied catalog are unchanged. This correction changes the public runner digest before the independent freeze.

### Loopback settings

The [initial isolated network preflight](../evidence/netem-setup.jsonl) rejected two links before starting the candidate. The installed iproute2 serializes inactive jitter, correlation, ECN and gap values explicitly. The revised public preflight requires these values to be zero or disabled, checks the configured seed 5003 and queue limit 1000 when present, and rejects extra parameters such as loss. Tests verify the exact half-RTT delay and reject active impairments. The fixture, request transcript and expected output remain unchanged.

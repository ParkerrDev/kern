# Public robustness runs

The [retained combined run](../evidence/fuzz-public-01) exercised each BS-FUZZ target 1,000 times on Linux x86-64. The six logs contain no mismatches, signals, timeouts or harness failures. M1-FUZZ remains `NOT_RUN`. Every target still needs an independently controlled run of at least 24 CPU-hours **and** 1,000,000 valid executions. Matching outputs do not exclude invalid memory accesses.

| Target | Generated categories | Child CPU seconds | Oracle |
| --- | ---: | ---: | --- |
| [Compiler](../evidence/fuzz-public-01/compiler_frontend.jsonl.gz) | 14 | 0.187801 | 0.196783
| [Proof checker](../evidence/fuzz-public-01/proof_checker.jsonl.gz) | 10 | 12.413321 | 13.305888
| [CLI](../evidence/fuzz-public-01/cli_argument_parsers.jsonl.gz) | 16 | 0.849819 | 1.184631
| [HTTP](../evidence/fuzz-public-01/http_framing.jsonl.gz) | 24 | 2.188229 | 3.122199
| [Paths](../evidence/fuzz-public-01/filesystem_path_processing.jsonl.gz) | 16 | 0.761593 | 0.837332
| [Artifact decoder](../evidence/fuzz-public-01/cache_artifact_decoder.jsonl.gz) | 8 | 0.292103 | 0.238402

## Run or check

Use a trusted checkout with the ordinary Linux build prerequisites, Python 3.11 or newer, and access to loopback. Each collection requires a fresh directory. The log check works without compiler binaries.

```sh
make metallang solver utilities
python3 -B -m unittest discover -s evaluation/fuzz
python3 -B -m evaluation.fuzz check evaluation/evidence/fuzz-public-01/*.gz
python3 -B -m evaluation.fuzz run all build/fuzz-local --count 1000
python3 -B -m evaluation.fuzz run http_framing build/fuzz-one --start 83 --count 1
```

Each case uses the catalog seed 6501 and a zero-based index. The last command regenerates exactly one recipe. Preserve the original trace and any minimized regression separately. The runner uses ordered category rotations with deterministic variation within each category. Distinct indices can exercise identical bytes. Coverage is by input category. There is no feedback from instruction counters, memory instrumentation or control flow.

[Compiler and artifact controls](language.py) request structured diagnostics and never execute generated sources or damaged artifacts. They require the expected error code for an invalid input. CRC-32C here only detects selected changes. [Utility controls](cli.py) run in disposable directories and serve their own IPv4 loopback traffic. The harness does not isolate untrusted binaries. TCP may merge writes. Traversal compares sorted, NUL-terminated records with multiplicity. The recipe digest covers the fixture before assigning a transient port.

The harness records child user and system time from successive Linux `RUSAGE_CHILDREN` snapshots in a serial parent process. They include waited-for descendants such as the solver. Elapsed time covers invocation and checking, including fixture preparation inside the driver. The counters exclude timeouts and harness errors from valid totals. Signals and semantic disagreements count as observed failures. No delivery or acceptance gate consumes these observations.

The verifier checks the manifest pin, public scope, regenerated recipes, order, categories, accounting, summary and digest of the preceding lines. It performs no execution and cannot detect wholesale replacement with a newly computed digest. Review the recorded binaries and harness hashes separately. Use a trusted evaluator for actual scoring.

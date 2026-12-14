# Source token pilot

This is a comparison of three small submissions per language. It has no model usage logs, independent adjudication or withheld tests. It cannot satisfy AGT-013, M1-AGENT or X-TOKENS.

| Implementation | Clamp | Median | Between | Mean per program | With brief per task | With brief per passing task | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Kern](../bench/median.kn) | 13 | 19 | 24 | 18.7 | 56.3 | 56.3 | 3/3 |
| [Ruby](../bench/median.rb) | 19 | 12 | 29 | 20.0 | 57.7 | 57.7 | 3/3 |
| [Python](../bench/median.py) | 22 | 17 | 25 | 21.3 | 59.0 | 59.0 | 3/3 |
| [Lua](../bench/median.lua) | 24 | 30 | 37 | 30.3 | 68.0 | 68.0 | 3/3 |
| [Swift](../bench/median.swift) | 44 | 23 | 51 | 39.3 | 77.0 | 77.0 | 3/3 |
| [Strict](../bench/median.kn) | 44 | 43 | 53 | 46.7 | 84.3 | 84.3 | 3/3 |
| [Lean](../bench/Median.lean) | 59 | 63 | 64 | 62.0 | 99.7 | 99.7 | 3/3 |
| [Go](../bench/median.go) | 80 | 86 | 97 | 87.7 | 125.3 | 125.3 | 3/3 |
| [C](../bench/median.c) | 112 | 109 | 81 | 100.7 | 138.3 | 138.3 | 3/3 |
| [C++](../bench/median.cpp) | 126 | 103 | 87 | 105.3 | 143.0 | 143.0 | 3/3 |
| [Rust](../bench/rust/src/bin/median.rs) | 98 | 131 | 134 | 121.0 | 158.7 | 158.7 | 3/3 |
| [Zig](../bench/median.zig) | 130 | 162 | 156 | 149.3 | 187.0 | 187.0 | 3/3 |
| [Zero](../bench/median.0) | 116 | 231 | 169 | 172.0 | 209.7 | 209.7 | 3/3 |
| [Bend](../bench/median.bend) | 255 | 198 | 199 | 217.3 | 255.0 | 255.0 | 3/3 |

The first three columns count source tokens. Each language name links to its median program. The [machine-readable report](../bench/tokens.json) lists each file, SHA-256 digest, literal brief, test count and outcome. Reproduce it with `make tokens` using the [comparison toolchains](measurements.md#reproduction). Missing optional commands are reported and excluded from the local run. The output goes to `build/tokens.json`.

## One portable program and two native ports

All three programs double a signed word and add one with wraparound. A single [Kern file](../examples/odd.kn) uses 57 source tokens on both targets. The two raw versions use 35 for [x86-64](../examples/raw.kn) and 41 for [AArch64](../examples/raw-arm.kn), or 76 across both. Each individual raw port is shorter. The portable file saves 19 tokens when maintaining both targets.

These counts use o200k_base on each exact file. The [separate Kern laws](../examples/odd.laws.kn) add 115 tokens. The [Lean checker and theorems](../proofs/RawPorts.lean) for both native ports use 2,058 tokens, including the checks for all four register operations. The checked ports use [72 tokens on x86-64](../examples/ports/odd-x86_64.kn) and [78 on AArch64](../examples/ports/odd-aarch64.kn). Both include the same range adjustment as the portable version. The proof scopes differ. Counts exclude the test runner, toolchains, prompts and repairs. See the [checks and assumptions](verification.md#two-native-ports).

## Counting

The [driver](../bench/tokens.py) encodes each complete file separately with tiktoken 0.14.0 and o200k_base, including whitespace. It adds any separate law file. The task column also counts the shared brief once per submission. The last cost column divides the sum charged to all submissions, including failures, by the number passing all their cases. With zero passes the ratio is undefined. Here every submission passed, so the last two costs agree.

For example, plain Kern used 56 source tokens and 113 brief tokens in total. The cost with briefs is 169 / 3. A single failed task with the same text would raise the cost per pass to 169 / 2.

## Scope

Clamp accepts signed 64-bit arguments. Median and between take three nonnegative integers through one billion. Tests include repeated values, reversed endpoints, boundary values and deterministic pseudo-random triples. There are 10, 51 and 51 cases respectively. All require exact decimal output, a newline and a successful exit. These are finite checks on valid input, with no malformed-input parity requirement.

Kern supplies decimal I/O through its entry point. Other languages handle that work differently. The Rust examples use checked argument handling. Several shorter fixtures assume valid arguments. Strict uses the plain Kern functions plus one external law per program. The [timing pilot](measurements.md) uses a longer, parameterized strict implementation.

This pilot excludes build files, dependencies, tool calls, context, hidden reasoning, repairs, abandoned attempts and verification effort. The governed study requires a separate accounting of every assigned run, all participating agents, source, specifications, configuration, proof and dependency closure under multiple pinned tokenizers. A reference solution's length alone cannot establish that study's result.

## Eight CPU operations in one executable

The [eight-operation task](../evaluation/micro/candidate.md#program-size) uses [stream parsing](tasks.md#decimal-streams) and [stable record sorting](tasks.md#stable-record-sorting). Moving the sort into a checked operation reduced the task from [1,559 tokens](../bench/micro-lanes-programs.csv) to 1,106. Formatting Kern raises that to 1,287 with identical executables. The Rust file took 2,444 and the shared C file took 1,829. The [inventory](cpu-programs.csv) includes source hashes. Counts exclude runtime and library implementations, prompts and retries. An agent-efficiency comparison needs complete independent attempt histories.

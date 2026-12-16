# Source token studies

## Checked prefix operations

The [four-byte searches](../evaluation/slices/prefix.md) use the start
of the same buffer as the pattern. Each program saves eight o200k_base
tokens from [two shorter calls](tasks.md#comparing-with-a-prefix). The
short calls and their full expansions produce identical executables.
Inlining the loop and changing how arguments are accumulated account
for the rest of the source savings.

| Complete program | Earlier Metal | Metal | Original C | Original Go |
| --- | ---: | ---: | ---: | ---: |
| [Shortest period](../evaluation/slices/period/prefix.kn) | 169 | 149 | 149 | 120 |
| [Longest border](../evaluation/slices/border/prefix.kn) | 172 | 151 | 156 | 126 |

Both fit the original C counts on all three tokenizers. The original
Go scans are shorter on o200k_base and cl100k_base. At 4,096 inputs the
new period program took 3.9% and 5.4% longer than the earlier Metal
version by paired median in two sessions. The middle ten of twelve
paired ratios spanned parity in each. These local results cover source
and execution. Full task and correct-result costs remain open.

## 48 matched programs

The [original study](../evaluation/field) counted complete command-line programs. With o200k_base, Metal averaged **186.3 tokens**, C **166.5** and Go **137.2**. Metal exceeded C on every complete program.

A [later study](../evaluation/renewal) used revised programs and fresh
inputs. Metal averaged 152.8, C 161.9 and Go 131.8. Metal used fewer
tokens than matched C on each task across all three tokenizers. Go
was shorter on all 48 with o200k_base. Sixteen tasks changed algorithm.
The leaderboard retains the original study.

Each file includes argument handling, storage, the algorithm and output. The Metal programs share two versions of the same command-line loop. A [separate change to that loop](../evaluation/field/control.py) saved 11 tokens per file with identical formatting rules and unchanged solvers. It put one program below C and two level with C. The timed programs keep the original loop.

[Compare six languages and three tokenizers](https://metal-lang.org/leaderboard?cost=Tokens#programs) · [Counts per source](program-costs.csv) · [Separate CLI control](program-control.csv)

## Three small programs

This is a comparison of three small submissions per language. It has no model usage logs, independent adjudication or withheld tests. It cannot satisfy AGT-013, M1-AGENT or X-TOKENS.

| Implementation | Clamp | Median | Between | Mean per program | With brief per task | With brief per passing task | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Metal](../bench/compact/median.kn) | 12 | 12 | 14 | 12.7 | 50.3 | 50.3 | 3/3 |
| [Julia](../bench/median.jl) | 16 | 11 | 12 | 13.0 | 50.7 | 50.7 | 3/3 |
| [Ruby](../bench/median.rb) | 19 | 12 | 29 | 20.0 | 57.7 | 57.7 | 3/3 |
| [Python](../bench/median.py) | 22 | 17 | 25 | 21.3 | 59.0 | 59.0 | 3/3 |
| [R](../bench/median.R) | 24 | 19 | 22 | 21.7 | 59.3 | 59.3 | 3/3 |
| [Lua](../bench/median.lua) | 24 | 30 | 37 | 30.3 | 68.0 | 68.0 | 3/3 |
| [Dart](../bench/median.dart) | 24 | 25 | 43 | 30.7 | 68.3 | 68.3 | 3/3 |
| [Elixir](../bench/median.exs) | 25 | 28 | 39 | 30.7 | 68.3 | 68.3 | 3/3 |
| [D](../bench/median.d) | 29 | 31 | 35 | 31.7 | 69.3 | 69.3 | 3/3 |
| [Haskell](../bench/median.hs) | 32 | 34 | 38 | 34.7 | 72.3 | 72.3 | 3/3 |
| [Swift](../bench/median.swift) | 44 | 23 | 51 | 39.3 | 77.0 | 77.0 | 3/3 |
| [Strict](../bench/compact/median.kn) | 43 | 36 | 43 | 40.7 | 78.3 | 78.3 | 3/3 |
| [Mojo](../bench/median.mojo) | 27 | 60 | 60 | 49.0 | 86.7 | 86.7 | 3/3 |
| [Lean](../bench/Median.lean) | 59 | 63 | 64 | 62.0 | 99.7 | 99.7 | 3/3 |
| [HolyC](../bench/median.HC) | 63 | 98 | 59 | 73.3 | 111.0 | 111.0 | 3/3 |
| [Go](../bench/median.go) | 80 | 86 | 97 | 87.7 | 125.3 | 125.3 | 3/3 |
| [C](../bench/median.c) | 112 | 109 | 81 | 100.7 | 138.3 | 138.3 | 3/3 |
| [C++](../bench/median.cpp) | 126 | 103 | 87 | 105.3 | 143.0 | 143.0 | 3/3 |
| [Rust](../bench/rust/src/bin/median.rs) | 98 | 131 | 134 | 121.0 | 158.7 | 158.7 | 3/3 |
| [Zig](../bench/median.zig) | 130 | 162 | 156 | 149.3 | 187.0 | 187.0 | 3/3 |
| [Cobalt](../bench/median.co) | 149 | 191 | 128 | 156.0 | 193.7 | 193.7 | 3/3 |
| [Zero](../bench/median.0) | 116 | 231 | 169 | 172.0 | 209.7 | 209.7 | 3/3 |
| [ASM x86-64](../bench/median.s) | 138 | 243 | 201 | 194.0 | 231.7 | 231.7 | 3/3 |
| [Bend](../bench/median.bend) | 255 | 198 | 199 | 217.3 | 255.0 | 255.0 | 3/3 |

With o200k_base the three plain Metal files totaled 38 tokens, one fewer than Julia. Metal used fewer on clamp. Julia used fewer on median and between. The difference is sensitive to formatting and the choice of these three small programs. Adding the separate Metal laws raises the total to 122. Only the Strict row includes those laws.

We used the public tasks while developing the language. The original [clamp](../bench/clamp.kn), [median](../bench/median.kn) and [interval check](../bench/between.kn) totaled 56 tokens. The [previous pilot](https://github.com/ParkerrDev/metal-lang/blob/0cf8ef9/docs/tokens.md) used 47. The latest version uses [checked bounds](../bench/compact/clamp.kn) and an [explicit Boolean conversion](../bench/compact/between.kn). Each has the same external law as its original. We reran all 112 cases for each Metal row and kept the recorded peer submissions and outcomes. The [five-program study](compact.json) separately compares the original and shorter forms on two CPU targets.

## How the tokenizer changes the result

The one-token lead depends on the tokenizer. Each column below counts exactly the same files. Each number is the total across the three programs, excluding the briefs. Metal strict also includes the three external law files.

| Tokenizer | Metal | Julia | Python | Metal strict |
| --- | ---: | ---: | ---: | ---: |
| [o200k_base](https://parkerrdev.github.io/metal-lang/?compare=Julia#compare) | 38 | 39 | 64 | 122 |
| [cl100k_base](https://parkerrdev.github.io/metal-lang/?compare=Julia&encoding=cl100k_base#compare) | 38 | 37 | 64 | 122 |
| [p50k_base](https://parkerrdev.github.io/metal-lang/?compare=Julia&encoding=p50k_base#compare) | 55 | 49 | 85 | 163 |

[Download all counts](tokenizers.csv) for 24 submissions per task. The site lets you switch tokenizers in the direct comparison and program chart. The leaderboard and other studies keep their original counts. Tokenizers split the same text into different units. These are alternative measurements of the same 72 submissions, so they do not increase the number of tasks tested.

The [recount script](../bench/recount.py) verifies each file hash, recounts the shared briefs and reuses the original execution verdicts. The first run may download the vocabularies. Compare the output with the published data from the project root.

```sh
uv run --no-project --with tiktoken==0.14.0 python bench/recount.py > build/recount.csv
cmp docs/tokenizers.csv build/recount.csv
```

## Reproduction

The [original group](../bench/tokens.json) and [additional implementations](../bench/peer-tokens.json) use identical briefs, counters and test inputs. Both reports include the files, SHA-256 digests, test counts and outcomes. The newer Metal sources ran on [this compiler](https://github.com/ParkerrDev/metal-lang/commit/e70ac67). Timing results in the [clamp pilot](measurements.md#original-clamp-benchmark-pilot) come from earlier builds.

Run `make tokens` for the original group using the [comparison toolchains](measurements.md#reproduction). For the additional group, run these commands from the repository root on x86-64 Linux.

```sh
uv run --no-project --with tiktoken==0.14.0 python bench/tokens.py --peers
```

Both commands save JSON and Markdown tables in `build/`. The runner lists missing tools and skips them. Only a run with all ten additional toolchains reproduces the full second report. See the [exact invocations](../bench/peer_tools.py).

* The assembly files use the System V x86-64 ABI, GNU assembler syntax, GCC 16.2.1 and the C library for decimal I/O.
* We used [Cobalt 0.7.1](https://github.com/cobalt-language/cobalt-lang/releases/tag/0.7.1) with LLVM 16.0.6. The two longer programs include a decimal printer. HolyC used [hcc 0.0.17-beta](https://github.com/Jamesbarford/holyc-lang/tree/150c0e4d4059d6433c833c528728f84608ff3d03) with libtos on Linux. These names refer only to those implementations.
* D used DMD 2.114.0. Haskell used GHC 9.6.7 with dynamic linking. Mojo used version 1.2.0.
* The other scripts used Dart 3.14.1, Elixir 1.20.4 with Erlang/OTP 29, Julia 1.13.5 and R 4.6.2. R clamps a floating-point value. Every integer in the output interval is exactly representable, and large inputs map to an endpoint.

## Five jobs in one program

[Compare all 15 submissions](https://metal-lang.org/leaderboard?suite=Driver+tokens#benchmarks) · [Counts and file digests](driver-tokens.csv) · [Compact Metal](../evaluation/leaderboard/compact.kn) · [Timed Metal](../evaluation/leaderboard/candidate.kn) · [C](../evaluation/leaderboard/program.c) · [Go](../evaluation/leaderboard/program.go)

The project sets C as the token ceiling for equivalent work. We counted each complete source file once, including whitespace and error handling. One program handles startup, a recurrence, greatest common divisors, a prime sieve and a byte stream. The table compares two Metal submissions with the published C and Go entries. The CSV also includes every other index entry, including Pomarlang, Kova and Zed.

| Tokenizer | Compact Metal | Timed Metal | C | Go |
| --- | ---: | ---: | ---: | ---: |
| o200k_base | 325 | 512 | 368 | 347 |
| cl100k_base | 327 | 511 | 368 | 348 |
| p50k_base | 413 | 626 | 414 | 465 |

The compact program used 43 fewer tokens than C on o200k_base and just one fewer on p50k_base. Formatting matters. Removing leading spaces and tabs from every line leaves compact Metal below C on all three tokenizers. Go uses 354 tokens on p50k_base under that rule, below Metal’s 373. The formatting check only recounts text. The original files are the ones we ran.

The compact program parses the two decimal arguments directly, shares a counter between jobs and marks multiples through the square root before counting unmarked bytes. It reads the entire stream into one buffer with a leading seed byte. The main buffer grows from 333,337 to 1,048,577 bytes. Only the 512-token program supplies the published index times, memory and score. The compact entry has no timing or peak memory result here.

All five jobs matched the [recorded answers](../evaluation/leaderboard/results.json) for each of nine seeds. The compact program also exited with status 1 and no output on every short stream at 0, 1, 32,767, 32,768 and 1,048,575 bytes. These checks cover the benchmark inputs. They cannot establish token cost for an agent completing a task with specifications, retries, diagnostics and tools. The project goal stays open. The independent X-TOKENS contract retains its original criteria.

Run from the repository root with the [measured compiler](../evaluation/leaderboard/README.md#repeat-the-experiment) or the current compiler. The [checker](../evaluation/leaderboard/compact.py) verifies all archived source digests, recomputes the answers and token counts, builds the compact program and tests its output.

```sh
make kern
uv run --no-project --with tiktoken==0.14.0 python -m evaluation.leaderboard.compact --check
```

## One portable program and two native ports

All three programs double a signed word and add one with wraparound. A single [Metal file](../examples/odd.kn) uses 57 source tokens on both targets. The two raw versions use 35 for [x86-64](../examples/raw.kn) and 41 for [AArch64](../examples/raw-arm.kn), or 76 across both. Each individual raw port is shorter. The portable file saves 19 tokens when maintaining both targets.

These counts use o200k_base on each exact file. The [separate Metal laws](../examples/odd.laws.kn) add 115 tokens. The [Lean checker and theorems](../proofs/RawPorts.lean) for both native ports use 2,084 tokens, including the checks for all four arithmetic register operations. The checked ports use [72 tokens on x86-64](../examples/ports/odd-x86_64.kn) and [78 on AArch64](../examples/ports/odd-aarch64.kn). Both include the same range adjustment as the portable version. The proof scopes differ. Counts exclude the test runner, toolchains, prompts and repairs. See the [checks and assumptions](verification.md#two-native-ports).

### Majority at each bit

The [portable voter](../examples/vote-bits.kn) uses 19 tokens. The two checked ports use [58 on x86-64](../examples/ports/vote-bits-x86_64.kn) and [68 on ARM64](../examples/ports/vote-bits-aarch64.kn). Each produces exactly the same Linux executable as the portable source on its CPU. The [specification](../examples/specs/vote-bits.kn) costs 22 tokens once across targets. With that specification the totals are 41 tokens for one portable source and 148 for both ports. The [fault laws](../examples/vote-bits.laws.kn) cost another 85 tokens if supplied separately. These are complete source files in o200k_base. They exclude prompts, retries and independent verification. The two Lean files also cover the selector and use [2,656](../proofs/WordProof.lean) and [1,036](../proofs/WordCode.lean) tokens.

### Selecting bits

The [portable selector](../examples/mask.kn) uses 18 tokens. The versions written with checked instruction bytes use [54 on x86-64](../examples/ports/mask-x86_64.kn) and [63 on ARM64](../examples/ports/mask-aarch64.kn). The [shared specification](../examples/specs/mask.kn) adds 20 tokens. That gives 38 tokens for the portable source and specification, or 137 for the two ports and specification. The [replay check](../native/desktop/README.md#rebuild-the-native-replay) compares their emitted code on the six desktop targets.

## Counting

The [driver](../bench/tokens.py) encodes each complete file separately with tiktoken 0.14.0 and o200k_base, including whitespace. It adds any separate law file. The task column also counts the shared brief once per submission. The last cost column divides the sum charged to all submissions, including failures, by the number passing all their cases. With zero passes the ratio is undefined. Here every submission passed, so the last two costs agree.

For example, plain Metal used 38 source tokens and 113 brief tokens in total. The cost with briefs is 151 / 3. A single failed task with the same text would raise the cost per pass to 151 / 2.

## Scope

Clamp accepts signed 64-bit arguments. Median and between take three nonnegative integers through one billion. Tests include repeated values, reversed endpoints, boundary values and deterministic pseudo-random triples. There are 10, 51 and 51 cases respectively. All require exact decimal output, a newline and a successful exit. These are finite checks on valid input, with no malformed-input parity requirement.

Metal supplies decimal I/O through its entry point. Other languages handle that work differently. The Rust examples use checked argument handling. Several shorter fixtures assume valid arguments. Strict uses the plain Metal functions plus one external law per program. The [timing pilot](measurements.md) uses a longer, parameterized strict implementation.

This pilot excludes build files, dependencies, tool calls, context, hidden reasoning, repairs, abandoned attempts and verification effort. The governed study requires a separate accounting of every assigned run, all participating agents, source, specifications, configuration, proof and dependency closure under multiple pinned tokenizers. A reference solution's length alone cannot establish that study's result.

## Eight CPU operations in one executable

The [eight-operation task](../evaluation/micro/candidate.md#program-size) uses [stream parsing](tasks.md#decimal-streams) and [stable record sorting](tasks.md#stable-record-sorting). Moving the sort into a checked operation reduced the task from [1,559 tokens](../bench/micro-lanes-programs.csv) to 1,106. Formatting Metal raises that to 1,287 with identical executables. The Rust file took 2,444 and the shared C file took 1,829. The [inventory](cpu-programs.csv) includes source hashes. Counts exclude runtime and library implementations, prompts and retries. An agent-efficiency comparison needs complete independent attempt histories.

# Clamp benchmark pilot

Exploratory only. The host, sampling, workload and cache setup do not qualify for M1 or a comparative claim. These timings cannot establish a 100× compilation result, even when an individual ratio is larger.

One local run on 2026-12-12 on an Intel Core i9-14900HX, x86-64 Linux. Every program receives a valid, canonical signed decimal i64 and prints its value limited to 0 through 100. These are medians for one small command-line application. [Raw observations](../bench/results.json) and [driver](../bench/measure.py) are included.

| Implementation | Build ms | Launch through exit µs | ELF bytes | Source tokens | RSS at output KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kern | 0.468 | 326.6 | 514 | 13 | 16 |
| Kern+laws | 9.131 | 304.7 | 623 | 89 | 20 |
| C | 27.629 | 569.7 | 14496 | 112 | 1988 |
| C++ | 165.805 | 1278.3 | 14480 | 126 | 4212 |
| Rust | 113.876 | 749.7 | 371592 | 98 | 2352 |
| Branches | 0.565 | 308.3 | 574 | 30 | 20 |
| Strict | 9.539 | 333.3 | 623 | 89 | 16 |
| Bend | 429.192 | 809.0 | 50064 | 255 | 2520 |
| Go | 58.595 | 1472.6 | 1601698 | 80 | 2532 |
| Lean | 347.717 | 2862.3 | 4484400 | 59 | 9304 |
| Swift | 295.878 | 2655.3 | 22368 | 44 | 9696 |
| Zig | 89.451 | 730.1 | 6008 | 130 | 2176 |
| Zero | 27.797 | 574.0 | 36296 | 116 | 1676 |
| Python | n/a | 9562.0 | n/a | 22 | 10052 |
| Ruby | n/a | 25984.7 | n/a | 19 | 13364 |
| Lua | n/a | 814.1 | n/a | 24 | 2680 |

Kern uses `min` and `max`. Branches expresses the same calculation with conditionals. Kern+laws adds a parameterized clamp, a precondition, a postcondition, idempotence and an impossibility claim. Strict challenges each external property against an arbitrary replacement function. The comparison programs have no proof workload. The 514-byte Kern executable includes decimal input, output and a startup checksum.

Rust took about 243 times as long to compile as plain Kern in this sample. With the full strict checks, the ratio was about 11.9. The strict build missed the 100 times goal. The 13-token Kern program benefits from implicit decimal input and output. Its proof-bearing counterpart takes 89 tokens. The [three-task token comparison](tokens.md) uses the short implementation with one additional law for its strict variant, so its strict counts differ from this table.

## Reproduction

Run `make compare` for the wider suite, or `make bench` for Kern, C, C++ and Rust. The wider suite installs Zig in the local virtual environment, uses available commands for the other languages, and writes `build/compare.json`. The compact suite writes `build/bench.json`. Put the extra toolchains on PATH. The [Zero 0.3.4 Linux musl x64 release](https://github.com/vercel-labs/zerolang/releases/tag/v0.3.4) was checked against release SHA-256 `f3b33204a559734e994f71400535fe047b2ede66a2c1dbea2a87a8ae5831fc50`. Set `GO` to the Go compiler path if your shell uses a version manager without a default toolchain.

The run used GCC/G++ 16.2.1, rustc 1.99.0, Go 1.26.11, Swift 6.4.3, Lean 4.34.0, Bend 2.0.40, Zig 0.17.1, Zero 0.3.4, Python 3.14.10, Ruby 3.4.13 and Lua 5.5.1. The Zero projection is imported before every compilation. Versions of source snapshots used for design can differ from installed toolchains.

## Method

- Seven fresh output builds after warmup in randomized order, with matching outputs checked at seven inputs including both i64 extremes. Compiler and linker startup count. Tool installation, dependency preparation, Kern bootstrap and the Rust dependency build are excluded. Toolchain caches can remain warm. The compact suite uses 15 builds.
- C and C++ use GCC with optimization and stripping. Rust uses optimized rustc with a prebuilt anyhow dependency. Swift uses `-O`, Go uses its usual optimizer and stripped output, and Zig uses ReleaseSmall with a fresh local cache. Lean emits C then uses leanc. Bend emits its default binary. Zero uses its tiny profile. The three script runtimes have no separate build or ELF measurement. The timings include differences between toolchains and runtime conventions.
- Process time covers spawning an executable, parsing one input, computing, writing to the null device and exiting. It uses 50 runs per case after warmup, or 100 for the compact suite. This does not isolate inner-loop performance.
- The [memory sampler](../bench/resident.py) takes seven separate measurements. A full pipe holds the child at its first output write. The sampler confirms a blocked pipe writer, reads Linux smaps_rollup, drains the pipe and checks the result. RSS includes shared resident pages. It is one point in time, distinct from peak use, compiler memory and incremental private memory. Hosts that hide wait channels or memory accounting can return unavailable readings.
- The token metric uses o200k_base on whole fixture files including whitespace, I/O and any separate laws. It excludes build files, libraries, graph artifacts and agent prompts. Error paths and valid input spellings outside the corpus differ. Zero's fixture handles canonical negative inputs before using its narrower parser. Bend accumulates a bounded positive result. Neither claims a general i64 parser.

## What remains unknown

No measured results for Haskell, D, Dart, Elixir, Julia, Mojo, Blood, HolyC, R or Cobalt. No claim of broad superiority follows from a single clamp workload. The [fault tests](../tests/resilience.py) measure specific failure classes. Ten wrong median implementations were accepted by ordinary safety checking and rejected with the independent laws. That score is distinct from an agent mistake rate. Measuring the latter requires matched tasks, models, effort, budgets, independent tests and repeated trials across languages.

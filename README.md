# Metal Lang

One layer above assembly. Built for agents.

Write down what a program should do. Metal Lang searches for an implementation, checks it against your rules and compiles it to native code or WebAssembly.

[Try Metal Lang](https://parkerrdev.github.io/metal-lang/) · [Language guide](docs/language.md) · [Try a proof](https://parkerrdev.github.io/metal-lang/#example)

<p align="center">
  <a href="https://parkerrdev.github.io/metal-lang/">
    <img src="https://api.microlink.io?url=https://parkerrdev.github.io/metal-lang/&amp;screenshot=true&amp;fullpage=true&amp;crop=center&amp;embed=screenshot.url" alt="parkerrdev.github.io/metal-lang" width="100%">
  </a>
</p>

[Watch the 2:15 film](https://parkerrdev.github.io/metal-lang/bank/)

[![Metal Lang benchmarks, proofs and a wing design](docs/bank/cover.webp)](https://parkerrdev.github.io/metal-lang/bank/)

<details>
<summary><b>Examples and benchmarks</b></summary>

[Project artwork](docs/bank/share.png) · [Project goals](docs/direction.md) · [Metal Lang for the web](docs/web.md) · [Benchmarks](https://parkerrdev.github.io/metal-lang/#compare)

Compare Metal Lang with [Blood](https://parkerrdev.github.io/metal-lang/?compare=Blood#compare) on command-line tasks, [ZeroLang](https://parkerrdev.github.io/metal-lang/?compare=ZeroLang#compare) and [Rust](https://parkerrdev.github.io/metal-lang/?compare=Rust#compare) on native builds, or [Bend](https://parkerrdev.github.io/metal-lang/?compare=Bend#compare) and [Lean](https://parkerrdev.github.io/metal-lang/?compare=Lean#compare) on proofs.

</details>

<details>
<summary><a name="give-your-agent-metal-lang"></a><b>Give your agent Metal Lang</b></summary>

Copy this prompt and add your task. The [skill guide](skills/README.md) connects your agent to the right examples and checks in the same session.

```text
Use Metal Lang for this task. Read skills/README.md in the project's Metal Lang checkout. If it's missing, fetch the guide here.

https://raw.githubusercontent.com/ParkerrDev/metal-lang/master/skills/README.md

Read the linked SKILL.md files for metal-lang-improve and any skills the task needs (metal-lang-write, metal-lang-synthesize, metal-lang-port or metal-lang-support-my-hardware). Use examples that match the project's Metal Lang version. Run the checks and report what passed, failed or went untested.
```

</details>

<details>
<summary><b>Build and check a program</b></summary>

## Build and run

**Metal Lang v0.1.0 is in development.** Save new programs as `.mlang`. Existing `.pig` and `.kn` files still work. [Watch the benchmark runs](https://parkerrdev.github.io/metal-lang/#benchmarks) or [try the function from the film](examples/abs.mlang).

The Metal Lang commands are `metallang`, `metallang-cross`, `metallangfmt` and `metallang-locate`. The older `slop` and `kern` commands still work with existing projects and verified modules.

On **x86-64 Linux** with Git, Python 3, GNU Make and GNU binutils, these commands install all five [agent skills](#agent-skills) for Codex and run a small program. Skip the installer line to use the skills directly from the checkout.

```sh
git clone --depth 1 https://github.com/ParkerrDev/metal-lang.git &&
cd metal-lang &&
python3 skills/install.py &&
make metallang &&
./metallang check examples/clamp.mlang --no-solver &&
./metallang build examples/clamp.mlang --no-solver -o build/clamp &&
./build/clamp 145
```

The [clamp program](examples/clamp.mlang) prints `100` for `145` and `0` for `-7`. It leaves values between 0 and 100 unchanged.

## What if the cap is 99?

A cap of `99` passes the [range check](examples/ceiling.laws.kn) because every answer still falls between 0 and 100. The [exact rule](examples/specs/clamp.kn) catches the mistake. Metal Lang gives your agent a [counterexample in JSON](docs/language.md#diagnostics-and-offsets) showing that the program turned `100` into `99`.

```diff
- fn main(x) = min(max(x,0),99)
+ fn main(x) = min(max(x,0),100)
```

<details>
<summary><b>Run both checks locally</b></summary>

`make solver` installs Z3 with [uv](https://docs.astral.sh/uv/). Metal Lang looks in `.venv/bin` first, then tries `/usr/bin/z3`. Compiled programs run without Z3.

```sh
make solver
printf 'fn main(x) = min(max(x,0),99)\n' > build/cap.kn
./metallang --json check build/cap.kn --laws examples/ceiling.laws.kn
./metallang --json check build/cap.kn --spec examples/specs/clamp.kn
```

The second check fails with `E34`. Change `99` in `build/cap.kn` to `100` and rerun the last command. Metal Lang can now prove the result correct for every signed 64-bit input.

</details>

<details>
<summary><b>Write laws and prove them</b></summary>

In the [longer clamp](examples/clamp.kn), `req` requires ordered bounds and `ens` keeps the result between them. The [laws](examples/laws.kn) say that clamping twice changes nothing further and that the result can never fall outside the range.

```metallang
fn clamp(x,lo,hi) req lo <= hi
  ens out >= lo && out <= hi =
  if x < lo { lo } else { if x > hi { hi } else { x } }

fn main(x) = clamp(x,0,100)

law stable(x) = main(main(x)) == main(x)
never outside(x) = main(x) < 0 || main(x) > 100
```

Return `x` instead of `hi` in the upper branch and Metal Lang rejects the build. With [uv](https://docs.astral.sh/uv/) installed, try the [examples](examples) from the repository root.

```sh
make solver
./metallang build examples/clamp.kn --laws examples/laws.kn -o build/clamp
./build/clamp 145
./metallang check examples/math.kn
./metallang build examples/sum.kn -o build/sum
./build/sum
```

The programs print `100` and `5050`. The [sum example](examples/sum.kn) proves a property at every step of a loop.

Try `./metallang check examples/toggle.kn` to prove that applying the same XOR mask twice restores the input and that flipping the low bit always changes it. These [bitwise checks](docs/word-checks.md) run locally by default.

[Check the Lights switch](docs/program-replay.md) in all six application kits. The native program checker follows calls and array accesses. A separate Lean proof shows the switch reaches exact rest in at most 37 idle updates.

For an independent check of emitted instructions, [replay a word module in Lean](docs/word-replay.md). The checker compares the native bytes with a separate specification. Lean can replay seven published examples without building Metal Lang. The [sensor proof](proofs/SensorLaw.lean) shows that when any two readings agree, the result equals that reading even if one stored copy is wrong at every protected read. The [odd number proof](proofs/OddLaw.lean) checks that the x86-64 and ARM64 implementations always return an odd signed word, including at both integer limits.

[Law coverage](docs/law-coverage.md) finds missing cases and rules that allow two answers. An [exact output specification](docs/language.md#exact-output-specifications) requires a unique result.

```sh
./metallang --json check bench/compact/clamp.kn --spec examples/specs/clamp.kn
```

To see an overflow, try an increment with no upper bound.

```sh
printf 'fn main(x) = x+1\n' > build/bad.kn
./metallang check build/bad.kn
```

Metal Lang reports `E30` with `v_x = 9223372036854775807`. Handle that input separately to avoid signed 64-bit overflow.

</details>

</details>

<details>
<summary><b>Program and shape search</b></summary>

## Evolve a program from examples

Give Metal Lang input and output pairs. Its [genetic search](synthesis) evolves short programs, compiles the best one and checks it against fresh examples. Add an independent specification to require a proof before Metal Lang publishes the executable.

```sh
make solver
./metallang synth search examples/synthesis/distance.train.kn \
  --holdout examples/synthesis/distance.test.kn \
  --spec examples/synthesis/distance.spec.kn -o build/distance-run
./build/distance-run/winner -8 5
```

The result is `13`. The [rule](examples/synthesis/distance.spec.kn) caps distance at one million and defines the result outside the input range. You can inspect the two instructions with `cat build/distance-run/tokens.kn`. Use a new output directory for each run.

## Evolve a shape for a purpose

Keep the span and area fixed. Let Metal Lang choose how a wing tapers to reduce modeled induced drag. The [geometry search](synthesis/geometry.md) starts from dimensions, writes a compact recipe and exports a triangle mesh you can inspect in a 3D editor.

```sh
make metallang metallang-cross
./metallang synth shape examples/synthesis/geometry/wing.kn --brief --seed 17 --budget 512 -o build/wing
```

For a different problem, [define the mesh](examples/synthesis/geometry/ring.kn) in Metal Lang and [score it](examples/synthesis/geometry/target.kn) by volume, dimensions, surface area or a simulator you supply.

</details>

<details>
<summary><a name="what-stops-a-build"></a><b>What stops a build?</b></summary>

We tried [six edits in Metal Lang and Rust](https://parkerrdev.github.io/metal-lang/#safety). Three risked arithmetic errors. The others ignored an input, discarded a value or reused a live name. **Metal Lang blocked all six by default.** Rust warned about two and built all six. With warnings denied, strict Clippy rules and shadowing checks, Rust also blocked all six. Both accepted every repair.

[Try the tie breaker](https://parkerrdev.github.io/metal-lang/#determinism) to see why a rule can still allow two winners. Metal Lang checks for a unique answer with `--spec`. Rust with Kani caught the same ambiguity when we added a uniqueness assertion.

[Reproduce the checks](bench/guardrails) · [Every result and tool version](bench/guardrails/results.md)

</details>

<details>
<summary><a name="agent-skills"></a><b>Agent skills</b></summary>

Use the [agent prompt](#give-your-agent-metal-lang) to get started or [look up the docs and examples for a task](skills/README.md).

| Skill | Ask your agent to |
| --- | --- |
| [`$metal-lang-write`](skills/metal-lang-write/SKILL.md) | Write a program and prove it matches a separate rule. |
| [`$metal-lang-synthesize`](skills/metal-lang-synthesize/SKILL.md) | Search for a checked solution while you work on the rest of the project. |
| [`$metal-lang-port`](skills/metal-lang-port/SKILL.md) | Port existing software and compare it with the original. |
| [`$metal-lang-support-my-hardware`](skills/metal-lang-support-my-hardware/SKILL.md) | Add a hardware target and test the generated code. |
| [`$metal-lang-improve`](skills/metal-lang-improve/SKILL.md) | Reproduce a project problem, test a fix and contribute it upstream. |

<details>
<summary><b>Install the skills</b></summary>

Every product skill includes `$metal-lang-improve`. Agents can test improvements to Metal Lang while they build your product, keeping the two changes separate.

From the checkout, run the installer and start a new session. It defaults to the Codex skills directory. Use `--dest PATH` for other agents.

```sh
python3 skills/install.py
```

For just the writing skill and its companion, run `python3 skills/install.py metal-lang-write`.

With your permission, `$metal-lang-improve` can automatically file a reproducible issue or open a draft pull request. Without publishing permission it keeps the draft local.

</details>

</details>

<details>
<summary><a name="what-runs-today"></a><b>What runs today</b></summary>

From x86-64 Linux, Metal Lang can [build console programs](native/desktop) for Linux, macOS and Windows on both x86-64 and ARM64. Seven programs passed [105 checks on each target](docs/desktop-replay.json).

| Example | What to try |
| --- | --- |
| [WebAssembly](docs/web.md) | [Run a shader](https://parkerrdev.github.io/metal-lang/web/) or [download the SDK](docs/downloads/metallang-web.zip) for files, byte streams, workers and offline demos. |
| [Rune](rune) | [Step through a switch animation](https://parkerrdev.github.io/metal-lang/#ports) or [try the Todo app](https://parkerrdev.github.io/metal-lang/?program=todo#ports) on Linux, macOS or Windows. |
| [Linux tools](utilities) | Search with `lgrep`, browse files with `lls` and `lfind`, or fetch a URL with `lfetch`. |
| [Geometry](forms) | Compile one outline into an icon, a solid and an offline drawing path. Query their coordinates. |
| [Sensors](examples/sensors.kn) | Take the median of three readings and protect it against a bit flip. |
| [Packets](examples/packet.kn) | Check a packet’s length before reading its last byte. |

Metal Lang is experimental. Its [proofs](docs/verification.md) cover specific properties, and [tasks](docs/tasks.md) also rely on runtime checks. Keep production secrets and untrusted code outside this prototype.

<details>
<summary><b>Examples and Linux downloads</b></summary>

### Run a desktop example

In the [partial Rune port](rune), Metal Lang handles layout, clicks, keyboard input, accessibility state and spring motion. On x86-64 Linux with Clang and GTK 4 development files, run `make solver hello` followed by `./build/rune-hello`. Click the Lights switch or press Space or Return.

Run `make solver todo` and `./build/rune-todo` to [try a scrolling list](rune/todo) with keyboard navigation and two animation modes.

Run `make rune-test` for the library and application tests and the Lean list proof. After `make cross`, run `python3 -B -m bench.desktop` to build the seven console programs, including the switch logic, for all six targets.

### Linux tools

Download the experimental bundle for [x86-64](https://parkerrdev.github.io/metal-lang/downloads/metallang-linux-x86_64.tar.gz) or [ARM64](https://parkerrdev.github.io/metal-lang/downloads/metallang-linux-aarch64.tar.gz). Each includes all four tools and their native test reports. The bundles are unsigned. Check the [SHA-256 hashes](docs/downloads/metallang-linux.sha256) and [source revision](evaluation/evidence/conformance-49016310363).

To build all four, install glibc 2.34 or newer and the OpenSSL development libraries, then run `make solver` and `make utilities`.

### Search a byte stream

```sh
make lgrep
printf "red\nblue\nRED" | build/lgrep -in red
```

This prints `1:red` and `3:RED`. The [search program](utilities/lgrep.kn) handles the stream, options, matching and output in Metal Lang. Source verification remains open.

### List and traverse directories

```sh
make build/lls build/lfind
build/lls -l examples
build/lfind -P utilities -name '*.kn' -print0
```

See [Metal Lang tasks](docs/tasks.md) for flags, byte handling and limits.

### Transfer files over HTTP and HTTPS

```sh
make solver
make lfetch
build/lfetch --help
make fetch-test
```

The [HTTP client](utilities/lfetch.kn) handles requests, response framing, redirects and upload replay. Metal Lang checks [body and redirect limits](docs/tasks.md#checked-functions-inside-a-task-program) at build time. HTTPS needs OpenSSL 3 and a CA store. `--bearer-stdin` sends a credential on the first HTTPS request only, never on redirects. See the [network guide](docs/network.md) and [credential limits](docs/tasks.md#opaque-bearer-input).

### Fault-tolerant data

```sh
./metallang build examples/sensors.kn --strict --laws examples/sensors.laws.kn -o build/sensors
./metallang audit build/sensors
./build/sensors 21 22 9223372036854775807
```

The result is `22`. The program keeps three copies of a local value and checks a proven invariant at runtime. The [fault model](docs/resilience.md) explains which errors it can handle.

</details>

<details>
<summary><b>Compiler, platforms and limits</b></summary>

The [compiler](src/driver.s) and runtime are written in [assembly](src/kern.s). The [offline installer](packaging) checks the source lock and installs both compilers, the formatter and source locator. Fetch Z3 once for offline installation.

For ARM64 Linux, run `make cross` on x86-64 and add `--target aarch64` to `./metallang-cross build`. See the [ARM guide](native/aarch64/README.md) and [native CPU tests](native/cpu/README.md).

### Query integer tables

The [sales example](examples/totals.kn) filters out a refund, groups the remaining sales by district and sorts by total. Its [independent specification](examples/specs/prices.kn) requires 8, 12 and 14 for the first three indices and -1 everywhere else.

```sh
./metallang build examples/totals.kn --spec examples/specs/prices.kn --order --no-solver -o build/totals
build/totals 1
```

The program prints `12`. The compiler evaluates the query before generating code. See [query syntax](forms/query.md), [token counts against SQLite](forms/query.md#query-token-study) and the [forms reader](forms) for mixed tables and storage. [Shared outlines](docs/language.md#native-geometry) compile directly.

### Format and debug source

Run `make fmt`, then `build/metallangfmt examples/clamp.kn`. The [formatter](native/fmt) writes to standard output. `--check` detects changes without rewriting the file. Use `./metallang symbols examples/clamp.kn` for [definitions and types](docs/language.md#definitions-and-types). The [GDB example](docs/language.md#debugging-a-task) shows a local value and its caller.

### Native instructions

An agent can write [eleven checked register operations](docs/language.md#native-instructions) in assembly or literal machine bytes on each CPU. Metal Lang checks the encoding and proves the result fits. Strict builds reject unrestricted raw functions.

Metal Lang emits position-independent ELF executables directly for pure functions and local tasks. Pure programs use the stack. Tasks also reserve bounded storage from Linux. Network tasks link an assembly host against glibc and OpenSSL.

### GPU programs

The [SM89 programs](native/gpu) include hand-encoded vector addition, reduction, prefix scan, matrix multiplication and a cumulative-change application. A [laptop GPU run](evaluation/evidence/sm89/receipt.json) compared 16 public outputs. Those tests still trust the driver, low-level code and adherence to the declared access plan.

### Language limits

Metal Lang supports integers, Booleans, enums, local fixed arrays, immutable integer tables and queries, contracts, arithmetic laws, bounded folds and [two parallel predicates](docs/language.md#parallel-predicates). It lacks a general heap, a source module system, shared mutable threads, general recursion and a stable ABI. See the [memory and trust model](docs/security.md) and [design references](docs/references.md).

</details>

<details>
<summary><b>Benchmarks and tests</b></summary>

### Experimental measurements

[Measure Metal Lang and its host](evaluation/observe/README.md) with `python3 -m evaluation.observe self -o build/self.json` after building the compiler. Review system load, throttling, power changes and missing counters before comparing timings. The [Language Index](https://parkerrdev.github.io/metal-lang/leaderboard.html) keeps individual workloads and source programs available for review.

Metal Lang’s [design goals](GOALS.md) include the speed of assembly, the brevity of Python and the safety of Rust. In the [original clamp study](docs/measurements.md#original-clamp-benchmark-pilot) on one Linux host, the [small program](bench/clamp.kn) compiled in a median 0.468 ms and produced a 514-byte ELF. The [longer version](examples/clamp.kn) with [strict laws](examples/laws.kn) took 9.539 ms.

The [token study](docs/tokens.md) counts source and task briefs for three tasks in 13 languages, including tokens per passing submission. Counting reasoning and retries requires [agent usage records](evaluation/agents).

[M0 remains open](evaluation/README.md). M1 requires four complete tools on two native CPUs, verified laws, hardware tests and independent evaluation. The [acceptance ledger](https://parkerrdev.github.io/metal-lang/status.html) records no M1 or stretch passes. The [measurements](docs/measurements.md) are experimental.

### Reproduce the checks

`make verify` runs Python tests, Lean proofs, a Bend verdict, branch mutation and ML-DSA-65 signature tests. It needs Z3, Python 3, Lean 4, Bend 2 and OpenSSL with ML-DSA-65 support. Tested versions include Lean 4.34.0, Bend 2.0.40 and OpenSSL 4.1.1. The compiler builds without those tools.

`make bench` also needs uv, GCC, G++, rustup, Cargo, rustfmt and Clippy. `make compare` adds Zig and the available comparison toolchains. `make tokens` runs the three-task suite. Local reports go in `build/`.

The [website](docs/index.html) is static. With Z3 installed, run `make site` to regenerate nine proof outcomes and charts from the recorded data. After `make tokens`, use `make site-check` with Node.js installed to check for stale data and test the scoring rules. Run `npx wrangler deploy` from the repository root to publish `docs/` to [parkerrdev.github.io/metal-lang](https://parkerrdev.github.io/metal-lang/).

</details>

</details>

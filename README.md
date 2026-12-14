# <img src="docs/mark.svg" alt="" width="32" height="32">ern

[Website](https://parkerrdev.github.io/kern/) · [Acceptance ledger](https://parkerrdev.github.io/kern/status.html) · [Language guide](docs/language.md) · [Examples](examples) · [Benchmarks](docs/measurements.md) · [Token counts](docs/tokens.md)

Kern is an experimental systems language built for AI agents. The agent is the programmer. Humans set the goal and review the rules. The agent writes compact code, runs the compiler and uses [JSON diagnostics](docs/language.md#diagnostics-and-offsets) to fix mistakes. Kern checks the stated laws before it builds a native executable. The compiler runs on x86-64 Linux. A [desktop builder](native/desktop) also targets Windows and macOS for pure console programs.

The targets are the speed of assembly, the brevity of Python and the safety of Rust. [Compare languages](https://parkerrdev.github.io/kern/#compare) or inspect [the measured limits](docs/measurements.md). The token pilot counts source and task briefs. Measuring the full cost of a correct result also requires [agent usage records](evaluation/agents).

An agent can keep the whole program in high-level Kern or specialize one operation for a CPU. [Checked instructions](docs/language.md#native-instructions) accept four register operations as assembly or literal bytes on each target. Kern checks the encoding and proves the result fits. Strict builds reject unrestricted raw functions. The compiler and runtime are written in assembly.

Kern emits position-independent ELF executables directly for pure functions and local tasks. Network tasks link an assembly host against glibc and OpenSSL. Compiled programs never need the proof solver. Pure programs use the stack. Tasks also reserve bounded storage from Linux.

```kern
fn clamp(x,lo,hi) req lo <= hi
  ens out >= lo && out <= hi =
  if x < lo { lo } else { if x > hi { hi } else { x } }

fn main(x) = clamp(x,0,100)

law stable(x) = main(main(x)) == main(x)
never outside(x) = main(x) < 0 || main(x) > 100
```

The two claims cover every signed 64-bit input. Changing the upper branch to return `x` breaks the contract. Kern stops before it writes an executable.

## Build and run

To try the four command-line tools without building the compiler, download the experimental Linux bundle for [x86-64](https://parkerrdev.github.io/kern/downloads/kern-linux-x86_64.tar.gz) or [ARM64](https://parkerrdev.github.io/kern/downloads/kern-linux-aarch64.tar.gz). Each contains `lgrep`, `lls`, `lfind`, `lfetch` and its native test reports. The bundles are unsigned. Check the [SHA-256 hashes](docs/downloads/SHA256SUMS) and [source revision](evaluation/evidence/conformance-49016310363). The transfer client needs glibc, OpenSSL 3 and a CA store for HTTPS. Its optional `--bearer-stdin` reads a single credential for the first authenticated HTTPS request and keeps it off redirects. See the [limits of secret handling](docs/tasks.md).

Give these commands to a coding agent on x86-64 Linux with Git, GNU Make and GNU binutils. The check reports its result as JSON on standard error. The program prints `100`.

```sh
git clone https://github.com/ParkerrDev/kern.git
cd kern
make
./kern --json check bench/clamp.kn --no-solver
./kern build bench/clamp.kn --no-solver -o build/clamp
./build/clamp 145
```

The [offline installer](packaging) checks an immutable source lock and publishes both compilers, the formatter and source locator together. You can also fetch the pinned solver once and install it offline.

For AArch64 Linux, build the cross-compiler on x86-64 with `make cross` and add `--target aarch64` to `./kern-cross build`. See the [ARM build and execution guide](native/aarch64/README.md).

For symbolic proofs, install the pinned Z3 executable locally with `uv`, or use an existing `/usr/bin/z3`. The compiler looks in `.venv/bin` beside its executable first.

```sh
make solver
./kern build examples/clamp.kn --laws examples/laws.kn -o build/clamp
./build/clamp 145
./kern check examples/math.kn
./kern build examples/sum.kn -o build/sum
./build/sum
```

The programs print `100` and `5050`. For a counterexample, try an increment with no upper bound.

```sh
printf 'fn main(x) = x+1\n' > build/bad.kn
./kern check build/bad.kn
```

Kern reports `E30` with `v_x = 9223372036854775807` in the solver model. Specify how to handle that input with an explicit branch.

Use an [exact output specification](docs/language.md#exact-output-specifications) to require one permitted result per input. A range check alone lets an agent cap the result at 99. This command catches that mistake and also rejects a rule that allows two answers.

```sh
./kern --json check bench/compact/clamp.kn --spec examples/specs/clamp.kn
```

Check whether existing laws permit two answers for the same input with [law coverage](docs/law-coverage.md). The checker prints a JSON witness and identifies which laws apply. It also reports inputs that no law covers.

## Run a desktop example

The [Rune port](rune) starts with the Lights switch. Its Kern functions compute layout, pointer hits, activation, accessible state and spring motion. With Clang and GTK 4 development files on x86-64 Linux, run `make solver hello` followed by `./build/rune-hello`. Use Space, Return or the pointer to toggle the switch.

Run `make rune-test` for the library tests and `python3 -B -m bench.desktop` after `make cross` for [five console programs on six targets](native/desktop). The console builds include the switch logic. The graphical host currently uses GTK on Linux.

## Format and debug source

Run `make fmt` and `build/kernfmt examples/clamp.kn`. The [assembly formatter](native/fmt) writes to standard output. Add `--check` to reject changes without rewriting a file. Use [JSON diagnostics and source maps](docs/language.md#diagnostics-and-offsets) for editor and debugger integration.

Run `./kern symbols examples/clamp.kn` for [definition positions and types](docs/language.md#definitions-and-types). The [GDB example](docs/language.md#debugging-a-task) stops inside a task and inspects the local value and its caller.

## Transfer files over HTTP and HTTPS

Install glibc 2.34 or newer and the OpenSSL development libraries. The compiler checks [body and redirect limits](docs/tasks.md#checked-functions-inside-a-task-program) in the HTTP client with the proof solver. Build all four tools with `make utilities`.

```sh
make solver
make lfetch
build/lfetch --help
make fetch-test
```

The [transfer program](utilities/lfetch.kn) implements requests, response framing, redirects and upload replay in Kern. See the [network guide](docs/network.md) for digest checks, atomic output, deadlines and the TLS trust boundary.

## List and traverse directories

```sh
make build/lls build/lfind
build/lls -l examples
build/lfind -P utilities -name '*.kn' -print0
```

See [Kern tasks](docs/tasks.md) for flags, byte handling and limits.

## Search a byte stream

```sh
make lgrep
printf "red\nblue\nRED" | build/lgrep -in red
```

This prints `1:red` and `3:RED`. The [search program](utilities/lgrep.kn) implements streaming input, option parsing, matching and output in Kern. Its [task subset](docs/tasks.md) checks failures at runtime. Source verification of this utility is open.

## GPU programs

The [SM89 programs](native/gpu) include a complete hand-encoded vector addition kernel, reduction, prefix scan, matrix multiplication and a cumulative-change application. The [physical run](evaluation/evidence/sm89/receipt.json) compared 16 public outputs on a laptop GPU. These checks leave driver behavior, low-level code and conformance to the declared access plan in the trusted base.

## Fault-tolerant data

```sh
./kern build examples/sensors.kn --strict --laws examples/sensors.laws.kn -o build/sensors
./kern audit build/sensors
./build/sensors 21 22 9223372036854775807
```

The result is `22`. The sensor program uses a median for noisy input, three replicas for a protected local and a runtime check of a proven invariant. See the [fault model](docs/resilience.md) for the conditions under which each mechanism works.

## Where to look

| Question | Starting point |
| --- | --- |
| What can I write? | [Language guide](docs/language.md) |
| How are invalid accesses prevented? | [Memory and trust model](docs/security.md) and [packet example](examples/packet.kn) |
| What ran on native ARM64? | [CPU assembly controls and scope](native/cpu/README.md) |
| How do I prove a loop? | [Sum with an invariant](examples/sum.kn) |
| What was formally checked? | [Verification scope](docs/verification.md) |
| How fast is it? | [Reproducible benchmark](docs/measurements.md) |
| Which sources informed the design? | [Pinned reference implementations](docs/references.md) |
| Where does the compiler start? | [Assembly entry point](src/driver.s) and [source layout](src/kern.s) |

## Experimental measurements

The first milestone, M1, requires four full command-line tools on two native CPU targets, verified laws, hardware tests and independent evaluation. **[M0 is still open](evaluation/README.md).** No M1 gate or stretch claim has passed. The following pilots are outside the acceptance study.

The [clamp program](bench/clamp.kn) compiled in a median 0.468 ms and produced a 514-byte ELF on one Linux host. The [longer version](examples/clamp.kn) with contracts and [strict laws](examples/laws.kn) took 9.539 ms. These numbers cover one tiny command-line program. See the [measurements and limitations](docs/measurements.md).

The [token suite](docs/tokens.md) runs three tasks in 13 languages. It reports source size, cost with a fixed brief and cost per submission passing the public cases. Each submission has to pass every case for its task. The count excludes reasoning and retries.

## Reproduce the checks

`make verify` runs the Python black-box tests, Lean proofs, Bend verdict, branch mutation and ML-DSA-65 signature tests. It needs Z3, Python 3, Lean 4, Bend 2 and an OpenSSL installation supporting ML-DSA-65. Tested with Lean 4.34.0, Bend 2.0.40 and OpenSSL 4.1.1. None of these tools build the compiler. `make bench` separately needs uv, GCC, G++, rustup, Cargo, rustfmt and Clippy. `make compare` adds Zig and the available comparison toolchains. `make tokens` runs the three-task suite. Both write local reports under `build/`.

The [website](docs/index.html) is static. After installing Z3, run `make site` to regenerate its nine recorded proof outcomes and chart data from the committed benchmark files. After `make tokens`, run `make site-check` with Node.js installed to check for stale data and test the scoring rules.

Kern currently supports integer and Boolean programs, local fixed arrays, contracts, arithmetic laws, bounded folds and [a pair of parallel predicates](docs/language.md#parallel-predicates). It has no general heap, user-defined data types, modules, shared mutable threads, general recursion or stable ABI. It is an early compiler with partial formal coverage. Keep production secrets and untrusted execution outside this prototype.

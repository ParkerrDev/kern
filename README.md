# <img src="docs/mark.svg" alt="" width="32" height="32">ern

[Website](https://parkerrdev.github.io/kern/) · [Acceptance ledger](https://parkerrdev.github.io/kern/status.html) · [Language guide](docs/language.md) · [Examples](examples) · [Benchmarks](docs/measurements.md) · [Token counts](docs/tokens.md)

Kern is the language above assembly. Its goal is to let AI agents write assembly for every processor safely and efficiently, and to hold that code to four guarantees: formally verified, bit-safe, memory-safe and quantum-safe. Each guarantee is partly built today; the [website](https://parkerrdev.github.io/kern/#guarantees) shows what holds and what is still open. Kern is experimental and targets x86-64 and AArch64 Linux. Its compiler and runtime are written entirely in assembly. It emits position-independent ELF executables directly for pure functions and local tasks. Network tasks link an assembly host against glibc and OpenSSL. Compiled programs never need the proof solver. Pure programs use the stack. Tasks also reserve bounded storage from Linux.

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

On x86-64 Linux, install Git, GNU Make and GNU binutils. The first example needs only the assembly compiler and prints `100`.

```sh
git clone https://github.com/ParkerrDev/kern.git
cd kern
make
./kern build bench/clamp.kn --no-solver -o build/clamp
./build/clamp 145
```

The [offline installer](packaging) checks an immutable source lock and publishes both compilers, the formatter and source locator together. You can also fetch the pinned solver once and install it offline.

For AArch64 Linux, build the cross-compiler on x86-64 with `make cross` and add `--target aarch64` to `./kern-cross build`. See the [ARM build and execution guide](native/aarch64/README.md).

Run `./kern check examples/induction.kn --no-solver` to prove [four laws of addition](examples/induction.kn) over all natural numbers. The [induction rules](docs/language.md#natural-induction) and [separate Lean replay](evaluation/proof_tasks/README.md#addition-in-three-languages) describe the scope of that check.

Run `./kern check examples/sequences.kn --no-solver` to check [list reversal, map and append](examples/sequences.kn) for arbitrary element types. The [list rules](docs/language.md#list-induction) explain the two cases. The [three-language comparison](evaluation/proof_tasks/README.md#lists-in-three-languages) includes a separate Lean replay of the exact propositions.

Run `./kern check examples/sets.kn --no-solver` to prove that combining a set with itself preserves its representation and that union keeps exactly the members of either input. The [paired recursion rules](docs/language.md#paired-recursion) work with unequal lists and natural indices. The [proof comparison](evaluation/proof_tasks/README.md#sets-in-three-languages) includes the independent definition checks.

Run `./kern check examples/clamp.kn --laws examples/laws.kn --strict --order --no-solver` to check the clamp contract, range and idempotence locally. The [order checker](docs/language.md#integer-order-proofs) can handle small integer comparisons and branches. Omit `--no-solver` to let Z3 handle unresolved scripts.

For other symbolic proofs, install the pinned Z3 executable locally with `uv`, or use an existing `/usr/bin/z3`. The compiler looks in `.venv/bin` beside its executable first.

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

Try a complete program with checked scheduling and indexing. Run `make pairdist` with the solver installed, then `build/pairdist kitten sitting kitten`. It prints the three edit distances in input order. See [how Kern chooses the cheaper direction](evaluation/distance/README.md#pair-direction) and the [race with C and Rust](docs/levenshtein-oriented.mp4).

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

[Required updates](docs/tasks.md#required-updates) let a task reserve a variable for a checked result. In the HTTP client, deleting `remaining=residual;` is a compile error. Run `make borrow-test` to replay the static model and exercise both targets.

The [transfer program](utilities/lfetch.kn) implements requests, response framing, redirects and upload replay in Kern. See the [network guide](docs/network.md) for digest checks, atomic output, deadlines and the TLS trust boundary.

## List and traverse directories

```sh
make build/lls build/lfind
build/lls -l examples
build/lfind -P utilities -name '*.kn' -print0
```

The source build of `lfind` uses up to 16 [worker processes](docs/tasks.md#worker-groups) on eligible directory walks. Small roots can [share pending subtrees](docs/tasks.md#sharing-work) among up to eight processes. Use `-j1` to run serially. See [traversal rules](docs/tasks.md#directories-and-traversal) and [measured costs](docs/blood.md#byte-search).

## Search a byte stream

```sh
make lgrep
printf "red\nblue\nRED" | build/lgrep -in red
```

This prints `1:red` and `3:RED`. The [search program](utilities/lgrep.kn) implements streaming input, option parsing, matching and output in Kern. Its [task subset](docs/tasks.md) checks failures at runtime. Source verification of this utility is open.

The source build of lgrep can search regular files concurrently and print matches in operand order. With at least 128 file operands and up to 1 MiB of pattern data it tries up to 16 workers. Use `-j1` for a serial search. The [selection rules](docs/tasks.md#lgrep) cover quiet mode, streams and explicit limits. See the [timings and memory costs](docs/blood.md#byte-search).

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
| How do I read a C record? | [Integer layouts](docs/language.md#integer-record-layouts) and [binary sample reader](examples/records.kn) |
| How do I catch a missing case? | [Enum and match rules](docs/language.md#enums-and-exhaustive-matches) and [shipment example](examples/shipment.kn) |
| How do I prove a loop? | [Sum with an invariant](examples/sum.kn) |
| Can an editor reuse a check? | [Private compiler sessions](docs/session.md) and [paired measurements](evaluation/builds/README.md#compiler-sessions) |
| Which assumptions does a law use? | [Review a conditional law](docs/language.md#conditional-laws) and [try the digit example](examples/digit.kn) |
| What was formally checked? | [Verification scope](docs/verification.md) |
| How do I optimize a CLI build? | [Task profiles](docs/tasks.md#optimized-profile), [build comparisons](evaluation/builds/README.md) and [building all four tools together](evaluation/builds/README.md#parallel-workspace) |
| How fast is it? | [Clamp pilot](docs/measurements.md), [Levenshtein race](evaluation/distance/README.md#pair-direction), [video](docs/levenshtein-oriented.mp4) and [Blood tools](docs/blood.md) |
| How do I use checked or wrapping unsigned arithmetic? | [Unsigned task words](docs/tasks.md#unsigned-words) and [numerical checks](evaluation/numeric/README.md) |
| How do I work with floats and inspect their bits? | [Task floating point](docs/tasks.md#floating-point) and [the binary32 and binary64 workload](evaluation/numeric/floating.kn) |
| How do I parse and encode signed integers? | [Decimal fields and bitcasts](docs/tasks.md#decimal-fields), [stream parsing](docs/tasks.md#decimal-streams) and a [line sum](examples/sumtext.kn) |
| How do I keep ties in input order? | [Stable record sorting](docs/tasks.md#stable-record-sorting) and the [priority example](examples/radix.kn) |
| How do I count keys without a heap? | [Bounded maps](docs/tasks.md#bounded-maps) and the [word counter](examples/count32.kn) |
| How do I compare two byte slices? | [Checked comparison](docs/tasks.md#checked-slice-operations), [ordering proofs](docs/verification.md#byte-comparison) and [repeated calls against glibc and previous Kern](evaluation/micro/candidate.md#repeated-byte-comparison) |
| How do I find the first matching byte? | [Byte search](docs/tasks.md#byte-search), [native routine](native/task/abi.md#forward-byte-search) and [repeated calls against glibc and previous Kern](evaluation/micro/candidate.md#repeated-byte-search) |
| How do I compare buffers or add binary words? | [Checked slice operations](docs/tasks.md#checked-slice-operations), [sum utility](examples/sum64.kn) and [six range laws](examples/slice_bounds.laws.kn) |
| Which CPU operations run in Kern? | [Eight operations and 30 public cases](evaluation/micro/candidate.md), [timings against Rust, GCC, Clang and the previous Kern](evaluation/micro/candidate.md#paired-cpu-comparison) |
| Which sources informed the design? | [Pinned reference implementations](docs/references.md) |
| Where does the compiler start? | [Assembly entry point](src/driver.s) and [source layout](src/kern.s) |

## Experimental measurements

The first milestone, M1, requires four full command-line tools on two native CPU targets, verified laws, hardware tests and independent evaluation. **[M0 is still open](evaluation/README.md).** No M1 gate or stretch claim has passed. The following pilots are outside the acceptance study.

Kern now accepts up to 32,768 declarations. On a [10,000-function build](docs/measurements.md#build-scaling), Kern took a median 17.183 ms and Rust took 775.637 ms. The paired ratio was 44.21× on one shared Linux machine with prepared dependencies and development settings. The 100,000-function input still exceeds Kern's source limit. The [interactive chart](https://parkerrdev.github.io/kern/#scale) also compares both compiler revisions on all four utilities.

In a [paired pilot](docs/measurements.md#strict-builds), compiling [clamp](examples/clamp.kn) with [strict laws](examples/laws.kn) to a new file took a median 0.878 ms with `--order` and 9.573 ms with Z3. Both checks produced the same 623-byte ELF. These timings cover a small example on one Linux host.

The [token suite](docs/tokens.md) runs three tasks in 13 languages. It reports source size, cost with a fixed brief and cost per submission passing the public cases. Each submission has to pass every case for its task. The count excludes reasoning and retries.

## Reproduce the checks

`make verify` runs the Python black-box tests, Lean proofs, Bend verdict, branch mutation and ML-DSA-65 signature tests. It needs Z3, Python 3, Lean 4 with leanchecker, Bend 2, Clang, qemu-aarch64-static and an OpenSSL installation supporting ML-DSA-65. Tested with Lean 4.34.0, Bend 2.0.40 and OpenSSL 4.1.1. None of these tools build the compiler. `make bench` separately needs uv, GCC, G++, rustup, Cargo, rustfmt and Clippy. `make compare` adds Zig and the available comparison toolchains. `make tokens` runs the three-task suite. Both write local reports under `build/`.

The [website](docs/index.html) is static. After installing Z3, run `make site` to regenerate its six contract checks, six induction checks and chart data from the committed benchmark files. After `make tokens`, run `make site-check` with Node.js installed to check for stale data and test the scoring rules.

Kern currently supports integers, Booleans, fieldless enums, exhaustive matching, local fixed arrays, [bounded maps](docs/tasks.md#bounded-maps) with [strided input](examples/join32.kn), [shared and exclusive task borrows](docs/tasks.md#borrowing-task-storage), contracts, arithmetic laws, bounded folds and [a pair of parallel predicates](docs/language.md#parallel-predicates). It has no general heap, user-defined records, modules, shared mutable threads, general recursion or stable ABI. It is an early compiler with partial formal coverage. Keep production secrets and untrusted execution outside this prototype.

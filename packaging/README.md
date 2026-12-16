# Offline Metal Lang toolchain

Run from the repository root on Linux x86-64. Choose a new or empty absolute prefix owned by your account. The default is `$HOME/.local/metallang`. Use the canonical path without symlinks. The installer never merges an existing toolchain.

```sh
prefix="$HOME/.local/metallang"
make -f packaging/Makefile verify
make -f packaging/Makefile install PREFIX="$prefix"
(cd "$prefix" && sha256sum --strict --check share/metallang/artifacts.sha256)

work=$(mktemp -d)
printf 'fn main(x) = x\n' > "$work/id.kn"
"$prefix/bin/metallangfmt" --check "$work/id.kn"
"$prefix/bin/metallang" build "$work/id.kn" --no-solver --map -o "$work/id"
"$work/id" -42
"$prefix/bin/metallang-locate" "$work/id.kn" "$work/id.kmap" "$work/id" 0xb0
"$prefix/bin/metallang" build "$work/id.kn" --no-solver --target wasm32 -o "$work/id.wasm"
"$prefix/bin/metallang-cross" build "$work/id.kn" --no-solver --target aarch64 -o "$work/id.arm"
readelf -h "$work/id.arm"
```

The x86-64 executable prints `-42`. The locator prints the source location and line. Check that the second executable reports AArch64. The same compiler can also emit [WebAssembly modules](../docs/web.md) without a cross linker. Both compiler binaries run on x86-64. Native AArch64 installation and execution need their own trials. This package contains neither a GPU extension nor a network linker or TLS provider. It covers the assembly toolchain and its embedded task runtime. The separate network adapter sources are included in the source lock.

The package also installs [program synthesis](../synthesis) under `bin/synthesis`. Only `metallang synth` uses the Python driver. Its `/usr/bin/env -S python3 -IB` launcher requires Python 3.10 or newer on `PATH`. The flags enable isolated mode and suppress bytecode writes. For search, install the solver profile below so generated arithmetic can discharge its proof obligations. The search engine and the selected program compile to native code.

## Optional solver

The sole network step is an explicit fetch of the [Z3 5.5.0.0 Linux x86-64 wheel](https://pypi.org/project/z3-solver/5.5.0.0/). The manifest pins its URL, SHA-256, archive member and executable SHA-256. The default cache is `build/package-cache`. To move to an offline host, copy that file and the locked checkout to the host, then point `CACHE` to its directory. A corrupt existing file fails verification and stays in place for inspection.

```sh
cache="$HOME/.cache/metallang"
make -f packaging/Makefile fetch CACHE="$cache"
```

The remaining steps work offline. Use a fresh prefix for the solver profile.

```sh
prefix="$HOME/.local/metallang-laws"
make -f packaging/Makefile verify SOLVER=1 CACHE="$cache"
make -f packaging/Makefile install SOLVER=1 CACHE="$cache" PREFIX="$prefix"
(cd "$prefix" && sha256sum --strict --check share/metallang/artifacts.sha256)
work=$(mktemp -d)
"$prefix/bin/metallang" build examples/clamp.kn --strict --laws examples/laws.kn -o "$work/clamp"
"$work/clamp" 101
```

The program prints `100`. The install extracts only the native executable to `bin/.venv/bin/z3` and includes the [MIT notice](https://github.com/Z3Prover/z3/blob/a73b5d76aeb833b3e5a7cc4be0d5d4a300994b6c/LICENSE.txt). No Python environment or package installer is needed. Z3 remains an external trusted solver. The compiler tries its sibling solver first and can fall back to `/usr/bin/z3` on an execution failure. That system binary is outside this lock. Verify the receipt, keep the installation private and record the actual provider for a proof run. Use `--no-solver` for programs requiring no solver queries.

## What the lock checks

[manifest](manifest) is a data file with one record per line. The installer validates the grammar, rejects duplicate or missing inputs, and checks the sorted source inventory against the compiler and runtime directories. [kern.lock](kern.lock) is a SHA-256 list of the root build recipe, package recipes, manifest, solver notice, synthesis sources and every listed assembly source or include. Its last record pins the generated AArch64 text section embedded by `metallang-cross`.

A checksum in the same checkout catches drift. An independent trusted digest is required to authenticate an untrusted copy. Before running any repository recipe, set `LOCK_SHA256` from that separate source and verify the lock and source entries with trusted host tools.

```sh
set -eu
: "${LOCK_SHA256:?supply an independently authenticated lock digest}"
printf '%s  packaging/kern.lock\n' "$LOCK_SHA256" | sha256sum --strict --check -
sed '$d' packaging/kern.lock | sha256sum --strict --check -
make -f packaging/Makefile verify LOCK_SHA256="$LOCK_SHA256"
```

Pass that same value to `install` and `fetch`. The ordinary build never refreshes a lock. The recipes, host tools, filesystem and OS are trusted. Use a private checkout and trusted absolute tool search paths.

The installer copies declared inputs to a private clean tree, hashes the copies, assembles the AArch64 template, requires a relocation-free object and checks the exact extracted bytes before embedding them. It uses the repository targets `metallang`, `metallang-cross`, `build/metallangfmt` and `build/metallang-locate`. It checks the inputs again after building, strips assembler debug paths, hashes installed files and publishes the staged directory with a single rename. A stale build in the original checkout cannot satisfy a dependency. Installed metadata under `share/kern` records the manifest, lock, checksum, selected tool versions and executable hashes, and a receipt for the installed files. Copy the receipt to separate trusted storage for later tamper checks.

The manifest sets minimum versions for GNU Make, GNU binutils, Clang with the AArch64 assembler, and GNU coreutils. Use a POSIX shell, GNU findutils, diffutils, awk, grep, sed and standard Linux utilities. The optional solver needs a compatible glibc system and unzip. Fetch needs curl and a trusted HTTPS certificate store. Host tool hashes are recorded at installation. These prerequisites and their transitive libraries remain outside the source lock.

Clang 23.1.5 with GNU binutils 2.47 produced the recorded template. A different release can meet the minimums and emit different bytes. The installer reports the expected and observed hashes and tool versions, then stops before constructing the cross-compiler. Use the original tools or review the changed instructions and their contracts before updating the lock.

## Maintainers

After an intentional source change, review the diff, add any new assembly paths to the sorted manifest, then run the following commands. The lock target refuses an external digest pin.

```sh
make -f packaging/Makefile lock
git diff -- packaging/manifest packaging/kern.lock packaging/kern.lock.sha256
make -f packaging/Makefile test
```

The external Python standard-library tests run offline and mutate private copies only. They compare three fresh local installs, execute the installed native tools, check both ELF architectures and source maps, and exercise lock, source, tool, archive and prefix failures. Two solver tests require a cached wheel. Pass `CACHE="$cache"` to the test target when using a custom directory. The tests are local development controls. Independent reproduction, separate native-target trials and complete utility dependency traces remain open.

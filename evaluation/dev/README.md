# Public tooling controls

The v0.1.0 catalog calls this suite **BS-TOOL** and assigns the development metrics under **MET-DEV**. [The inventory](fixtures.json) preserves all 18 templates, their original parameters, the 14 development metric IDs and the source and harness hashes. The [local receipt](development.json) covers a pinned development revision on Linux x86-64. No independent reproduction, M1 approval or optimized startup result is claimed.

## Inspect without rebuilding

```sh
python3 -B -m evaluation.dev
python3 -B -m evaluation.dev --verify evaluation/dev/development.json
python3 -B -m unittest discover -s evaluation/dev -v
```

The nine lightweight tests validate the historical receipt and reject mutations, including missing trials, a forged hardware label, an altered debugger value, incorrect source locations and a missing second lock rejection. The SHA-256 pins detect drift. Authenticating a release still requires separate custody of the expected identities.

## Replay from local inputs

The source snapshot is [219665f](https://github.com/ParkerrDev/metal-lang/commit/219665f7ab4c6ba1cae1a41f32005f0d8c364d98). Its package lock is `2214d5dcedbb57809daee2c31e2324b62d48b9e5932e24230d6bb4fc7b420937`. Later changes to the compiler, installation recipe or documentation do not modify this evidence. Keep the current checkout for the evaluation code and extract the historical inputs to a separate directory.

```sh
set -eu
work=$(mktemp -d)
mkdir "$work/source"
git --no-lazy-fetch archive 219665f7ab4c6ba1cae1a41f32005f0d8c364d98 -- \
  Makefile packaging src native/aarch64 native/fmt native/locate native/net native/task \
  utilities tests/editor.py tests/format.py tests/debugger.py examples README.md 'docs/*.md' \
  evaluation/catalog/benchmark_suites.json evaluation/catalog/metrics.json > "$work/source.tar"
tar -xf "$work/source.tar" -C "$work/source"
python3 -B -m evaluation.dev --inventory --source-tree "$work/source" > "$work/inventory.json"
cmp "$work/inventory.json" evaluation/dev/fixtures.json
```

Use a regular Linux x86-64 account with Python 3.11 or newer, GNU Make and binutils, Clang, LLD, util-linux unshare, unzip, an x86-64 OpenSSL development installation, QEMU user mode under `qemu-aarch64-static` and GDB with AArch64 debugging support. The kernel must allow user and network namespaces, local debugging of child processes and executable temporary files. Use only trusted sources and executables.

The [package prerequisites](../../packaging/README.md) apply. The cached Z3 wheel must already be present. The runner has no fetch action. Set `ARM_SYSROOT` to a local Linux AArch64 root containing the dynamic loader, libc, libssl.so.3, libcrypto.so.3 and their runtime dependencies. The root needs the loader at `lib/ld-linux-aarch64.so.1` for QEMU. The runner looks for the four link inputs in `usr/lib/aarch64-linux-gnu`, `lib/aarch64-linux-gnu` or `lib`. The local control used Debian arm64 libc6 2.41-12+deb13u5 and libssl3t64 3.5.9-1~deb13u1. The receipt pins the observed files. The exact operating system image and transitive dynamic loads remain outside the fixture lock.

```sh
: "${ARM_SYSROOT:?provide an existing AArch64 sysroot}"
python3 -B -m evaluation.dev --run --source-tree "$work/source" \
  --cache "$PWD/build/package-cache" --arm-sysroot "$ARM_SYSROOT" > "$work/trace.json"
python3 -B -m evaluation.dev --verify "$work/trace.json"
```

The runner requires a fresh network namespace with only the loopback interface. It compares that namespace with an open descriptor for the parent namespace before starting any package or compiler operation. No host network settings change. GDB talks to QEMU through a temporary local Unix socket. If namespace creation fails, the runner stops.

## Coverage

| BS-TOOL cases | Local control | Remaining evidence |
| --- | --- | --- |
| 0001 and 0002 | Three new source trees and empty install prefixes. Verify each installed file, run the strict clamp example and build all utilities offline. | Separate native AArch64 install and clean-room dependency accounting |
| 0003 | Ten literal Metal Lang blocks from README and docs. Six check-only library or law queries and 34 program outcomes across both targets, with the x86-64 raw snippet restricted to its own ISA. | Full inventory of public APIs and supported constructs |
| 0004 and 0011 | One [formatter suite](../../tests/format.py) exercises eight groups, including a second formatting pass, token and comment retention and target byte comparisons. | Native AArch64 tooling and broader semantic equivalence |
| 0005 and 0006 | Seven faulty sources per target, checked against the expected cause line, error code, path, process status and empty stdout. Four [editor tests](../../tests/editor.py) inspect declaration positions, types, scopes and failures. | Full diagnostic spans, reference resolution, independent repairs and calibrated query distributions |
| 0007 through 0009 | One [GDB session](../../tests/debugger.py) per target covers a mapped stop, a caller, argument 21, local 42 and exit 42. The three observations share one session per target. | Native ARM debugger evidence and wider coverage |
| 0010 | Reject an altered lock in a disposable copy, then reject the same change with a replaced local checksum under the independent digest pin. No output prefix may be published. | Native AArch64 package path |
| 0012 | **BLOCKED** | Reproduction by a separately controlled evaluator |
| 0013 and 0014 | Compare all eight linked utility hashes across three fresh builds, plus four installed tools and the solver. | Canonical release profile and independent reproduction |
| 0015 through 0018 | **BLOCKED**. Version text and exit checks are smoke controls only. | Distinct optimized builds, approved warm page-cache state and 100 fresh-process observations per utility |

The installed compilers, formatter and locator all execute on x86-64. AArch64 artifacts are cross-compiled and run under QEMU. The raw durations in the editor records are uncalibrated subprocess observations. They carry no gate or comparative meaning. The harness does not score tool installation, dependency resolution, API maintenance, statistical latency or agent repair outcomes.

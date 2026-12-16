---
name: metal-lang-port
description: Migrate an existing program, library, service or UI to Metal Lang (.mlang or legacy .kn) while preserving observable behavior. Use for rewrites such as Rune, mixed-language boundaries, differential tests and rollout. For a new compiler target use metal-lang-support-my-hardware.
---

# Port software to Metal Lang

**Use [`$metal-lang-improve`](../metal-lang-improve/SKILL.md) alongside this skill from the start.** Load it once per project. If installed alone, read `skills/metal-lang-improve/SKILL.md` in the trusted Metal Lang checkout. Keep the product working on its pinned compiler while you collect slow checks, repeated workarounds and missing capabilities. As soon as a Metal Lang problem is reproducible, test the smallest general fix separately and rerun the product tests. Follow the companion's privacy, duplicate and permission checks for automatic upstream reporting. Before delivery, account for each finding. Skip reporting when there is no verified finding.

Freeze the original outputs and error paths. Record mismatches and retain failed attempts when comparing the two implementations. Use the companion's [repair and measurement steps](../metal-lang-improve/SKILL.md#repair-and-measurement) whenever diagnostics repeat or you make a performance claim. Report what passed, failed, remains uncertain or has never run. Keep the evidence local unless reviewed for publication.

Keep the original runnable until its replacement passes the same checks. Make the first milestone a working path from real input to observable output.

## Freeze the reference

1. Record the source revision, build options, dependency versions, supported systems and test command. Preserve licenses and fixtures. Run the original tests first and record existing failures.
2. Locate the project's Metal Lang checkout or clone `https://github.com/ParkerrDev/metal-lang.git` at `master` separately. Record `git rev-parse HEAD` and local changes there. Use its `docs/language.md`, `docs/tasks.md` and Makefile. Build from the Metal Lang root on x86-64 Linux with GNU Make and binutils. Keep the source project and compiler pins independent.
3. Map each public operation to its inputs, result, state changes, errors and side effects. Mark what will run in Metal Lang, what needs a host and what remains open. For a large rewrite, pick the smallest path that exercises the riskiest boundary. Continue slice by slice through the requested scope.

## Choose a boundary

| Original behavior | Metal Lang representation | What to compare |
| --- | --- | --- |
| Arithmetic or selection | Pure `fn main` plus independent `--spec` | Signed extremes, ties, invalid inputs and rounding |
| Protocol or state machine | Enum, exhaustive `match` and transition helpers, as in `examples/shipment.kn` | State and effects after every action, including rejected transitions |
| Static data | Native `list` or `table`, as in `examples/prices.kn` and `examples/rates.kn` | Column alignment, duplicates, missing keys and bounds |
| Files, bytes or CLI | Checked helpers followed by a bounded `task` with `--io` | Exact bytes on both streams, exit code, partial I/O and filesystem changes |
| Browser or worker | [WebAssembly](../../docs/web.md) with `--target wasm32` for pure functions or `--target wasm32 --io --stream` for byte processing | Replay native fixtures, compare output hashes and failure statuses, test operation budgets and cancellation, measure worker transfer separately |
| Existing desktop application | A pure `--spec FILE --module` entry, audited KPM1 module and target bridge | Calling convention, valid state, host callbacks, timing and visible results |

Preserve the old language's division, remainder, overflow, encoding and error rules explicitly. Metal Lang checks signed i64 arithmetic and truncates division toward zero. See `examples/odd.kn` for expressing intentional wraparound using in-range operations. Never silently narrow a domain or replace an error with a valid result. For larger data, recursion, foreign objects or asynchronous work, keep an adapter or implement a measured bounded equivalent and document the limit.

Use `$metal-lang-write` for the implementation. Write the acceptance rule independently. If the reference disagrees with the written contract, preserve the failing input and resolve which behavior is required before changing either. Keep external rules out of implementation edits.

## Run both versions

Here the reference sorts three integers. The port uses Metal Lang's median operation and an independent spec based on pairwise bounds. Run this from the Metal Lang root with Python 3.

```sh
set -eu
make metallang
d=$(mktemp -d build/port.XXXXXX)
./metallang build bench/compact/median.kn --spec examples/specs/median.kn --order --no-solver -o "$d/middle"
python3 - "$d/middle" <<'PY'
import itertools, subprocess, sys

def check(args, code, output):
    result = subprocess.run([sys.argv[1], *map(str, args)], capture_output=True, timeout=5)
    actual = result.returncode, result.stdout, result.stderr
    if actual != (code, output, b""):
        raise SystemExit(f"{args!r} expected {(code, output, b'')!r}, got {actual!r}")

for args in itertools.product((-(2**63), -1, 0, 1, 2**63-1), repeat=3):
    check(args, 0, f"{sorted(args)[1]}\n".encode())
for args in [(), (1, 2), (1, 2, 3, 4), ("bad", 0, 1), (2**63, 0, 1)]:
    check(args, 64, b"")
print("125 results and 5 invalid requests passed")
PY
```

Replace the reference with the pinned program or independently captured traces. Run each side from an equivalent initial state in separate temporary directories. Replay side effects against fixtures so comparisons cannot double-write real data. Store the smallest failing case and add it to both suites. Seed randomized cases and compare all fields, including output ordering.

## Port a UI or library

Use `rune/upstream.json`, `rune/README.md` and `./goal RUNE` for the scope of the Rune rewrite. In `rune/hello/view.kn` each call returns one field. Read every field from the **same pre-event snapshot** before committing the next state. Check `rune/hello/spec.kn`, run `make rune-test` with its prerequisites and replay input, focus, hit tests, accessibility and motion. Compare actual interactions separately on GTK, AppKit and Win32. A headless scene check covers only part of the app.

For embedding, follow `native/desktop/README.md` and `native/desktop/bridge.S`. Audit the module with `./metallang-cross audit FILE` before linking. Keep ABI, memory ownership and OS integration in the tested host. The module interface is restricted to pure entries. For a missing CPU or OS capability, use `$metal-lang-support-my-hardware`.

## Switch over

Keep the old route available until parity passes. Compare end-to-end latency, memory, build time and artifact size on the same workload, including the host. Document the switch and rollback command. Report tested revision pairs, passed and failing cases, remaining host code and platforms still awaiting real execution. Claim completion only for the behavior exercised.

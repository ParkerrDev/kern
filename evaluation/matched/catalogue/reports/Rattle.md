# Rattle port

Module: `evaluation/matched/catalogue/rattle.py` (slug `rattle`, KEY `rattle`).

Rattle is not an agentlanguages.dev entry. It joined in edition 7 by request,
through the same module interface and rules as the catalogue ports.

## Toolchain

- Source: https://github.com/anthropics/rattle at
  `3237c1496bb7566637d2bacf51c67d8c984d4e56`, with its `antt` and `x86-model`
  neighbours from the same checkout. VERSION is recorded as `3237c149`.
- License: Apache-2.0.
- Tool: `tools/Rattle/rattle/build/rattle`, sha256
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. The
  project publishes no binary, so the compiler was bootstrapped with the
  repository's `bootstrap.sh`: Cargo builds AnTT, AnTT builds a first compiler,
  and the compiler rebuilds itself four times. Stages 4 and 5 matched byte for
  byte.
- Build driver: Bazel 9.3.1 through Bazelisk, with the nightly Rust toolchain
  of 2026-08-15 that Rattle's own module pins. Bazel builds AnTT, the proof
  checker, with it.

## Route (rule 7)

Rattle documents two ways to write a program. Plain Rattle asks for a written
proof at every arithmetic operator and index. The Rust dialect (a `.rs` root)
is the documented route for code without contracts: overflow, division by zero
and a bad index abort, and the build proves the crate memory safe with no
written proof. The port uses the dialect.

The build is the documented release build: a `rattle_binary` with `o3 = True`,
proved and compiled by Bazel through the repository's rules. The README also
describes `rattle build --unproved`, which skips every proof and gives no
guarantee. The port does not use it, because the proofs are what the language
is for.

## Build and launch

- Build (in the build folder): `bazel build :suite`, then the output named by
  `bazel cquery --output=files :suite` is copied to `suite`. The module writes
  `MODULE.bazel` (a local override to the checkout, plus the Rust toolchain
  block and `rules_rust` version copied from Rattle's own `MODULE.bazel`) and a
  `.bazelrc` with the `build` lines of Rattle's `.bazelrc`. rules_rust reads the
  toolchain from the root module only, so without this copy Bazel fetches a
  stable toolchain that Rattle does not use.
- The first build also checks Rattle's logic and standard library: 127 s here
  on 24 cores. A rebuild of the suite alone takes about 15 s.
- Launch: `suite <k> <inputs...>`. RUN_ENV is empty. The binary is a static
  PIE of 193,704 bytes.

## Check results

- `check rattle --extra`: built in 15.5 s, 0 failing launches, 18580 answers
  checked, slowest launch under 0.01 s (edit).
- All 96 kernels and the driver passed their safety proofs with no written
  proof. A kernel that failed would have stopped the build.

## Departures from the shared conventions

- Integers are `i64`. A string kernel takes `vs: &[u8]`, the bytes of the
  argument (`a.as_bytes()`), so `s[i]` is `vs[i as usize] as i64` and `len(s)`
  is `vs.len() as i64`, which is O(1) and stays inline.
- Declarations: `let` with a type at the first assignment, `let mut` when the
  name is stored again. The scratch table is `let mut vtable: [i64; 257] = [0; 257];`.
- The final `return` of each kernel is a tail expression, as `rattle_format`
  lays it out. Parentheses appear only where Rust's precedence would regroup
  the tree.
- `/` and `%` truncate, as in C. `&&` and `||` short-circuit.
- Driver: a `match` on k calls `q0` .. `q95`. Numeric inputs are parsed with
  `a.parse().unwrap()`, and answers are printed with `println!`.

## Compiler bugs found

None.

## For a reviewer

- Overflow checks stay on, because they are the dialect's default. The study's
  values fit in signed 64 bits, so no kernel reaches one.
- The `rattle` executable itself is not verified: it links AnTT and is built
  without checking proofs, as the project's README says. The proofs cover the
  programs it compiles.
- The Bazel output root lives in the tools folder, so the proofs of the logic
  and library are reused between builds. Network access is needed once, for
  the Rust toolchain archives, each checked against the hash in Rattle's
  module.

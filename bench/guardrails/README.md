# What stops a build?

We picked ten small edits to pure functions. Each has a repair. The [recorded results](results.md) cover the two compilers, stricter Rust lint settings and Rust proofs with Kani. The [homepage](https://parkerrdev.github.io/metal-lang/#safety) shows the six build checks separately from the examples that require written rules.

## Six edits with no external rules

| Build settings | Arithmetic hazards blocked | Coding rules enforced | Repairs accepted |
| --- | ---: | ---: | ---: |
| Metal Lang with Z3 available | 3 of 3 | 3 of 3 | 6 of 6 |
| Rust | 0 of 3 | 0 of 3 | 6 of 6 |
| Rust, warnings denied | 0 of 3 | 2 of 3 | 6 of 6 |
| Rust, strict Clippy policy | 3 of 3 | 2 of 3 | 6 of 6 |
| Same policy with shadowing denied | 3 of 3 | 3 of 3 | 6 of 6 |

The three arithmetic inputs were an unguarded increment at the largest signed 64-bit value, division by a possibly zero input and negation of the smallest signed value. Metal Lang returned a failing input for each. [Rust's overflow checks](https://doc.rust-lang.org/reference/expressions/operator-expr.html#overflow) can act at runtime. A successful compilation here says nothing about whether the program would finish normally. Kani independently found all three arithmetic hazards.

The other edits ignored a parameter, discarded a calculated value and [reused a live name](https://doc.rust-lang.org/book/ch03-01-variables-and-mutability.html#shadowing). Rust warned about the first two. Shadowing can be intentional and the example preserves the result. It tests a style policy.

Metal Lang checked concrete proof obligations. The [Clippy policy](../rust/Cargo.toml) can flag an operator without proving a failing input. The last row also denies `shadow_reuse`, `shadow_same` and `shadow_unrelated`. A warning counts as a stop only if the command fails. Both Rust compilations forbid unsafe code. The default run uses ordinary warning levels.

## One winner

Jobs 7 and 12 both have priority 5. With the first job winning ties, both languages returned 7 in one order and 12 in the other. With the lower ID winning ties, both returned 7 twice.

**Does arrival order matter?** Metal Lang can check the following law for every pair of signed 64-bit IDs and priorities. Kani checks the same equality with four symbolic inputs. Both rejected the first policy and accepted the repair.

```metallang
law stable(a,p,b,q) = main(a,p,b,q) == main(b,q,a,p)
```

**Is the rule precise enough?** Even the repaired implementation satisfies this incomplete rule.

```metallang
spec(a,p,b,q) = (p >= q && out == a) || (q >= p && out == b)
```

Metal Lang's [exact specification](../../docs/language.md#exact-output-specifications) checks that the implementation's answer is allowed and that there is no second legal answer. It reported `E69`. The first assertion below passes on its own. The last assertion gives [Kani](https://model-checking.github.io/kani/tutorial-first-steps.html) the same uniqueness obligation and fails on a tie between different IDs.

```rust
let allowed = |out: i64| (p >= q && out == a) || (q >= p && out == b);
assert!(allowed(answer));
let other: i64 = kani::any();
assert!(!allowed(other) || other == answer);
```

Require the smaller ID on ties and both proofs pass. A program can be deterministic for an ordered pair while depending on which job arrived first. This exercise checks order independence and uniqueness of the specified output. It makes no claim about scheduling, concurrent programs or reproducible binaries.

## Two shortcuts

The last two edits lower a required cap from 100 to 99 and exclude an inclusive lower endpoint. Both build without a rule in both languages, even under the tested Clippy policy. Metal Lang with an exact spec and Rust with explicit Kani assertions catch both. All four contract repairs pass.

## Replay

Use x86-64 Linux with Git, Python 3.10+, GNU Make, GNU binutils, uv, Rust with Clippy, and the [standalone Kani verifier](https://model-checking.github.io/kani/install-guide.html). See the [record](results.md) for versions. The recorded compiler came from [this revision](https://github.com/ParkerrDev/metal-lang/commit/69856b741dd4cbbdd8a4e8d8729eb76810da8442). Keep the benchmark files from the current checkout.

```sh
make metallang solver
python3 -B bench/guardrails/run.py --check
```

Omit `--check` to print a fresh report with tool versions and the compiler hash. The [runner](run.py) writes the [paired inputs](cases.py) to a temporary directory and gives every tool a separate run. Only the two tie breakers execute. An unexpected diagnostic, tool failure, timeout or rejected repair fails the replay. The comparison checks outcomes separately from tool versions.

These are selected examples. They do not estimate how frequently agents make mistakes or measure memory safety, ownership, concurrency or general language quality. There is no combined score.

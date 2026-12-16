# Can the same input have two legal outputs?

An agent implementing a clamp can return 99 for the input 100 and still prove the result is between 0 and 100. The [range law](../examples/ceiling.laws.kn) lets through many wrong answers. The [exact law](../bench/clamp.laws.kn) specifies which answer to return.

The [coverage checker](../tools/law_coverage.py) reads an existing file of `law` and `never` declarations. It looks for one input and two different signed 64-bit outputs that satisfy all applicable declarations. Run it from a checkout with the compiler and the pinned Python Z3 package.

```sh
make metallang solver
.venv/bin/python tools/law_coverage.py bench/compact/clamp.kn --laws examples/ceiling.laws.kn
.venv/bin/python tools/law_coverage.py bench/compact/clamp.kn --laws bench/clamp.laws.kn
.venv/bin/python tools/law_coverage.py examples/odd.kn --laws examples/odd.laws.kn
```

The first command after setup reports an ambiguity. One possible witness is input `[0]` with outputs `[0, 1]`. Both remaining checks find a unique output at every input. The last example combines three conditional equations and an impossibility claim about parity. No single equation covers all signed words.

| Exit | JSON status | Meaning |
| ---: | --- | --- |
| 0 | `unique` | Strict checking passed and the solver ruled out a second output. |
| 1 | `ambiguous` | `inputs` gives the argument tuple. `outputs` gives two answers allowed by the file. `applicable` lists active declarations in file order, starting at one. |
| 2 | `unverified` | Strict checking failed, the law shape was unsupported or the solver could not decide. Read the diagnostic on standard error. |

A successful or ambiguous check also identifies the exact program, laws and SMT query by SHA-256. Solvers can choose different valid witnesses. An empty `applicable` list identifies an uncovered input. For example, these laws both hold for `fn main(x)=x`.

```metallang
law left(x) req x<0 = main(x)==x
law right(y) req y>0 = main(y)==y
```

Neither applies at zero. Add `law zero(x) req x==0 = main(x)==0` to specify the missing result. If the list is nonempty, a rule applies but the combined rules still leave more than one answer.

## Replay the reasoning

The tool first asks Metal Lang to [check each external law in strict mode](language.md#strict-external-laws). This establishes that the submitted implementation supplies an allowed output. It then reads the compiler's strict challenges, keeps the input restrictions and substitutes two fresh signed words for the result of each direct call. It uses the same candidate answer across all laws at that input. The query asks whether the first answer can be less than the second. Any distinct pair can be ordered this way.

```sh
.venv/bin/python tools/law_coverage.py examples/odd.kn --laws examples/odd.laws.kn --smt > build/coverage.smt2
.venv/bin/z3 -in < build/coverage.smt2
lean -j1 -DwarningAsError=true proofs/LawCoverage.lean
.venv/bin/python -B tests/law_coverage.py
```

In export mode, exit zero means the query was written. The solver's `unsat` answer rules out disagreement. A `sat` answer permits two results. An unknown answer settles nothing. The [tests](../tests/law_coverage.py) replay witnesses with their exact input and output values fixed.

[The Lean proof](../proofs/LawCoverage.lean) shows that once a program satisfies the relation at every input, ruling out a pair of answers makes the relation equal to the program's graph. Conversely, a witness gives two total mathematical functions that both satisfy the rules and differ on that input alone. This reasoning requires rules that relate a single input tuple to its output.

## Scope

Each declaration must pass all its integer parameters to `main` exactly once per call, in a consistent order within that declaration. Repeated calls on the same tuple, renamed parameters, different argument order between declarations, input conditions and built-in arithmetic are supported. The checker declines nested calls, comparisons of different input tuples, implementation helpers and unsupported solver encodings. It considers the full signed 64-bit domain, including inputs outside any narrower law parameter types.

The checker trusts Metal Lang's strict verdict, the compiler's SMT export, the Python translation and Z3. Lean proves the mathematical reduction. It does not verify those tools or the emitted executable. A unique rule can still describe the wrong task. The check covers the return value of a pure entry point and says nothing about resource limits, I/O or termination of other programs.

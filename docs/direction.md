# One language for agents

An agent should be able to start with a shape, state a law about its dimensions, search for a program and inspect the evidence in Metal Lang. Each step should produce something the next step can use directly.

Consider a panel cut from a polygon. The [source](../examples/synthesis/profile.kn) defines an outline, a solid, a drawing path and a query over the mesh. A law checks the thickness. Three pure functions expose coordinates and a target value to the [search engine](../synthesis/engine.kn).

```sh
make metallang solver
./metallang synth search examples/synthesis/profile.kn \
  --holdout examples/synthesis/distance.test.kn \
  --spec examples/synthesis/distance.spec.kn -o build/panel-run
cat build/panel-run/run.kn examples/synthesis/audit.kn > build/panel-audit.kn
./metallang build build/panel-audit.kn -o build/panel-audit
build/panel-audit
```

The last program reads a table from the run, checks three laws and counts instructions in a list. A failed search leaves a report and a checkpoint. A successful run also produces a pure function, an editable token list and a native executable.

## What replacing a tool means

A replacement needs to handle a real workload, reproduce the required semantics, expose the failure cases and measure the cost. These are the current boundaries.

| Work | Available in Metal Lang | Next evidence needed |
| --- | --- | --- |
| Data carried in JSON, TOON or XML | [Lists, tables and queries](language.md#native-lists), reusable from code and laws | Native text, nested records and variants, explicit missing values, schema evolution and checked round trips through independent readers |
| Proofs written in Lean | [Laws, counterexamples, induction](language.md#natural-induction), exact output specifications and local order and bitwise checks | Larger proof libraries and independently replayable proofs for the compiler itself. Some checks still call Z3. Lean checks several compiler models. |
| Parallel computation in Bend | [Workers, ordered results and work sharing](tasks.md#worker-groups) | Equivalent parallel algorithms across CPU and GPU, with deterministic results and measured work, memory and scaling |
| Systems code in Rust and C | [Tasks](tasks.md), bounded buffers, checked arithmetic, borrowing, I/O and native modules | More ownership and effect guarantees, libraries, platform support and parity on complete applications |
| Assembly | [Checked instructions](language.md#native-instructions), target-specific ports, native x86-64 and AArch64 output | Wider instruction coverage and agreement between checked semantics and execution on physical hardware |
| Graphics and 3D languages | [Icons, solids, meshes and paths](language.md#native-geometry) whose coordinates participate in queries and laws | Curves, transforms, materials, assemblies and geometry tolerances checked against independent implementations |
| Program generation | [Genetic operators and evaluation](../synthesis) over pure integer functions, source reconstruction and proof gates | Typed operations for collections, control flow and geometry, with explicit resource bounds and evidence from unseen tasks |

## Rules for extending Metal Lang

1. **Make the declaration useful on its own.** A table of observations should compile, support queries and supply examples to search. A standalone data file grants no I/O permission.
2. **Give each value one meaning.** Reading, evaluating, proving and generating code must agree on shape, precision, overflow and exceptional cases. Version compact encodings when those meanings change.
3. **Keep the judge independent.** Freeze the evaluation metric, examples and specification before a search. Mutations can change the candidate. They cannot change its acceptance conditions.
4. **Keep external formats at the boundary.** Preserve compatibility with existing software through explicit imports and exports. Use Metal Lang declarations for new internal artifacts so the same compiler can check and use them.
5. **Measure the whole job.** Include conversion, checking, compilation, execution, memory, bytes, tokens, failed attempts and host conditions. Keep example fits separate from proofs and from independently reproduced results.

The compiler still has an assembly implementation. Python currently coordinates synthesis files and subprocesses. The [native engine](../synthesis/engine.kn) performs selection, mutation, crossover, evaluation and archiving. Extending the checked language and moving more of the toolchain into Metal Lang are separate pieces of work.

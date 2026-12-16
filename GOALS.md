# Metal goals

Metal aims to be the perfect programming language for agents. People set the desired behavior and review the evidence. Agents should be able to match or beat C on token cost, reach assembly-level performance where it matters and get stronger guarantees than Rust. Assembly and literal bytes are optional. The same independently specified behavior should hold on every supported CPU.

## First priority

Beat Blood on every matched benchmark. [The comparison](docs/blood-architecture.md) tracks the five available tools, the largest remaining gaps and what has to be measured once the compiler ships. Compare the current ZeroLang executable format separately from historical compiler results.

## Inspect the open work

The [latest local studies](https://parkerrdev.github.io/metal-lang/#recent) link each result to its evidence. Check the [summary tables](docs/examples/recent.kn) with `./metal check docs/examples/recent.kn`. The [JSON report](docs/recent.json) includes every peer median. Run `make -j1 site-check` to compare the published figures with the recorded trials.

```sh
./goal
./goal DATA
./goal RUNE
./goal X-SLOP100
./goal --json
./goal --require-complete
```

The command reads the [current priorities](docs/goals.json) together with the [evaluation ledger](docs/ledger.json). Use an ID to see demonstrated results, outstanding work and the relevant evidence. The status page searches both results and remaining work. The last command exits with status 1 if any project goal or contract target lacks a pass. The two lists overlap, so adding them together cannot give a completion percentage.

## What counts

- **Correct programs.** Measure escapes on independent agent tasks and negative cases. The 100-fold Rust target concerns incorrect solutions that survive the checks. Count refusals, false alarms and failures to complete separately.
- **Feedback and performance.** Measure clean and incremental builds, runtime, memory, startup and binary size under equivalent constraints. Report the slow cases. Track the 100-fold Rust build goal separately from the exploratory 10,000-fold targets for compiler feedback against Rust and execution speed against Python. Measure peak memory and executable size against every applicable peer, including C, C++, Zig, Rust, Blood, Lean and Bend.
- **Proof and resilience.** Specify accepted states and faults. Report checked properties, examples, counterexamples, the trusted code and unverified assumptions. Cover native instructions, memory, storage, correlated faults, anomalous data, release signing and key establishment separately.
- **Cost to an agent.** Use C as the ceiling for each matched program, task and correct result. Aim to beat C and report Go alongside it. Python parity is optional. Count source, laws, the brief, tools and all attempts. In the [48-program comparison](evaluation/field), Metal exceeded C on all 48 complete sources. The [five-job comparison](docs/tokens.md#five-jobs-in-one-program) measures a single combined program. Both measure source only. Keep tokenizer and model versions fixed during a comparison. Compare [all registered languages](https://parkerrdev.github.io/metal-lang/#compare), including [Blood](https://parkerrdev.github.io/metal-lang/?compare=Blood#compare), and identify unavailable measurements.
- **Data and design.** Compare [compact declarations](forms) with equivalent inputs using independent decoders, storage and execution tests. The [first format study](bench/forms) covers text representations of data, icons, solids and offline drawing paths. Separate studies compare [query tokens with SQLite](forms/query.md#query-token-study), [optimized SVG](bench/forms/svgo), [binary storage and decode times](bench/forms/binary.md) and [query time and peak Python allocations](bench/forms/binary.md#stored-queries).
- **Real applications.** Match all [Rune workspace members](rune/upstream.json) and their external behavior. Test the [compiler and generated programs](native/desktop), the linked [Lights](docs/lights-replay.json) and [Todo](docs/todo-replay.json) apps and [window interaction](rune) on each platform as separate capabilities.

The [status page](https://parkerrdev.github.io/metal-lang/status.html#goals) separates project priorities from contract 0.1.0. Reproducing a public result does not advance the independent evaluation.

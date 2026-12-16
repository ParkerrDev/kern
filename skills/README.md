# Metal Lang for agents

Read [metal-lang-improve](metal-lang-improve/SKILL.md) once, then open the skill and references for your task. Use the files directly in this session. Resolve links relative to this guide.

| Task | Skill | Start with |
| --- | --- | --- |
| Write or prove a program | [metal-lang-write](metal-lang-write/SKILL.md) | [Language](../docs/language.md), [example](../examples/prices.kn) and its [spec](../examples/specs/prices.kn) |
| Synthesize a function or 3D shape in the foreground or background | [metal-lang-synthesize](metal-lang-synthesize/SKILL.md) | [Search runner](metal-lang-synthesize/scripts/run.py), [example rule](../examples/specs/clamp.kn), [geometry](../synthesis/geometry.md) |
| Port existing software | [metal-lang-port](metal-lang-port/SKILL.md) | [Task programs and I/O](../docs/tasks.md), [Rune port](../rune/README.md) |
| Add or test a hardware target | [metal-lang-support-my-hardware](metal-lang-support-my-hardware/SKILL.md) | [Targets](../native/desktop/README.md), [target tests](../tests/targets.py) |
| Improve Metal Lang itself | [metal-lang-improve](metal-lang-improve/SKILL.md) | [Diagnostics](../docs/language.md#diagnostics-and-offsets), [verification](../docs/verification.md), [measurement](../evaluation/observe/README.md) |

## Check the compiler

Use the project's pinned Metal Lang checkout and its docs. For a new project, run `git clone --depth 1 https://github.com/ParkerrDev/metal-lang.git` in a fresh directory and enter `metal-lang`.

From the checkout root on x86-64 Linux with GNU Make and GNU binutils, check [clamp](../bench/clamp.kn) against its [spec](../examples/specs/clamp.kn) without an external solver.

```sh
make metallang
./metallang --json check bench/clamp.kn --spec examples/specs/clamp.kn --order --no-solver
```

Expect `"success":true`. Run the checks for the actual task too. Report failures and untested paths. Keep project details local and get permission before publishing issues or pull requests.

## Install for future sessions

Run `python3 skills/install.py` for all skills or `python3 skills/install.py metal-lang-write` for one skill and its companion. Each product skill includes `metal-lang-improve`.

The installer writes to `$CODEX_HOME/skills` or `~/.codex/skills`. Pass `--dest PATH` for another agent's skills directory. Start a new session to discover the installed skills.

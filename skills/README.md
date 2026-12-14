# SlopLang for agents

Read [slop-improve](slop-improve/SKILL.md) once, then open the skill and references for your task. Use the files directly in this session. Resolve links relative to this guide.

| Task | Skill | Start with |
| --- | --- | --- |
| Write or prove a program | [slop-write](slop-write/SKILL.md) | [Language](../docs/language.md), [example](../examples/prices.kn) and its [spec](../examples/specs/prices.kn) |
| Synthesize a function or 3D shape in the foreground or background | [slop-synthesize](slop-synthesize/SKILL.md) | [Search runner](slop-synthesize/scripts/run.py), [example rule](../examples/specs/clamp.kn), [geometry](../synthesis/geometry.md) |
| Port existing software | [slop-port](slop-port/SKILL.md) | [Task programs and I/O](../docs/tasks.md), [Rune port](../rune/README.md) |
| Add or test a hardware target | [slop-support-my-hardware](slop-support-my-hardware/SKILL.md) | [Targets](../native/desktop/README.md), [target tests](../tests/targets.py) |
| Improve SlopLang itself | [slop-improve](slop-improve/SKILL.md) | [Diagnostics](../docs/language.md#diagnostics-and-offsets), [verification](../docs/verification.md), [measurement](../evaluation/observe/README.md) |

## Check the compiler

Use the project's pinned SlopLang checkout and its docs. For a new project, run `git clone --depth 1 https://github.com/ParkerrDev/slop-lang.git` in a fresh directory and enter `slop-lang`.

From the checkout root on x86-64 Linux with GNU Make and GNU binutils, check [clamp](../bench/clamp.kn) against its [spec](../examples/specs/clamp.kn) without an external solver.

```sh
make slop
./slop --json check bench/clamp.kn --spec examples/specs/clamp.kn --order --no-solver
```

Expect `"success":true`. Run the checks for the actual task too. Report failures and untested paths. Keep project details local and get permission before publishing issues or pull requests.

## Install for future sessions

Run `python3 skills/install.py` for all skills or `python3 skills/install.py slop-write` for one skill and its companion. Each product skill includes `slop-improve`.

The installer writes to `$CODEX_HOME/skills` or `~/.codex/skills`. Pass `--dest PATH` for another agent's skills directory. Start a new session to discover the installed skills.

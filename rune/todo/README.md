# Rune Todo

This port of [Rune's Todo example](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/examples/todo/src/main.rs) runs on Linux, macOS and Windows. Metal Lang computes row changes, hit testing, keyboard focus, scrolling and animation. In the [current source build](app), a Metal Lang task stores the rows and assembles each frame. The platform hosts translate input and paint the resulting 360 by 240 point scene.

<img src="../../docs/todo.png" width="360" height="240" alt="The Linux Todo window starts with one of three tasks checked.">

## Try it

On x86-64 Linux, install GNU Make, binutils, Clang, Python 3.11 or newer, uv, pkg-config and GTK 4 development files. Run these commands from the repository root.

```sh
make solver todo
./build/rune-todo
```

Click a circle to complete a task. Add enough rows to fill the window, then scroll up and add another. The list follows new rows only when already at the bottom. Use Tab and Shift+Tab to move focus, then Space or Return to activate a control. Select **Timed curves** to switch from spring motion to a timed progress bar with row fades. Changes last for the session.

For display-free checks or a Linux PNG of the timed scene, run these commands.

```sh
./build/rune-todo --test
./build/rune-todo --scene timed --snap build/todo-timed.png
```

## Run on another desktop

Use the [task build instructions](app) for the current source on all six targets. The published kits below preserve the earlier version with row storage and display list construction in C. They serve as the reference for the new task.

Choose a [download](https://parkerrdev.github.io/metal-lang/?program=todo#ports) for x86-64 or ARM64 and compare the ZIP with [SHA256SUMS](../../docs/downloads/todo/SHA256SUMS). These experimental kits are unsigned. Matching a checksum detects a change relative to that list. It cannot establish the publisher's identity.

Extract the archive. In its directory, use Python 3 to check the inputs and run the linked scene without a window. On Linux and macOS the first replay also links the application locally.

| Target | Test | Launch |
| --- | --- | --- |
| Linux with Clang, pkg-config and GTK 4 development files | `python3 -B replay.py` | `./todo` |
| macOS with Xcode command line tools | `python3 -B replay.py` | `open Todo.app` |
| Windows | `python -B replay.py` | `.\Todo.exe` |

To prepare the kits from source on x86-64 Linux, install Clang, lld-link and llvm-dlltool alongside the compiler prerequisites. Choose an unused output directory.

```sh
make solver cross
python3 -B -m rune.todo.kits -o build/todo
python3 -B -m tools.todo_downloads build/todo --check
```

The last command compares all six kits with the published archives. The [recorded build](https://github.com/ParkerrDev/metal-lang/actions/runs/49228231673) used Ubuntu 24.04 and LLVM 18. Other toolchains can produce different bytes. The [results](../../docs/todo-replay.json) include the executable sizes after linking on each target. ZIP size, shared libraries and bundle resources are separate. Each CPU uses identical Metal Lang module bytes across the three operating systems.

## What the published kit tests establish

[The Metal Lang function](view.kn) takes an operation and six arguments. For an edit the arguments are row count, completed count, next ID, timing mode, control slot and the selected row's checked bit. Slot `2*i` toggles row `i`, and `2*i+1` removes it. The last pair adds a row and switches timing mode. The host reads all five output fields from the same snapshot before applying an edit.

* The [external specification](spec.kn) checks the 21 operations. The model also proves bounds on the counts and the next ID. The [tests](test_todo.py) change six parts of the implementation independently and require the checker to reject each version. They compare the generated code on both CPUs with a separate list simulation, a spring solution and sampled Bézier curves.
* Run `python3 -B -m tools.todo_replay` to check both native modules in all six kits against the specification and [five interaction claims](interaction.laws.kn). The [focus proof](../../proofs/TodoFocus.lean) shows that with a fixed list, Tab reaches every control before returning to its starting point. See the [replay instructions and assumptions](../../docs/program-replay.md#todo-focus-and-selection).
* The [Lean proof](../../proofs/Todo.lean) covers every finite sequence of permitted additions, removals and toggles in a list model. The stored counts agree with a recount, a selected row's bit satisfies the model guard, keys are unique and no deleted key can return. It assumes the host selects and updates the right rows. It does not prove the C implementation or the compiler.
* The [application test](selftest.h) runs the linked module, host transitions and display list. Each of the six targets replayed 22 tap sequences in each of Rune's two modes. The test compares settled row IDs and checked bits, timing mode, progress width, footer position and scroll offset with [upstream observations](reference.json). Width may differ by up to 0.005 points because the upstream tree rounds to hundredths. Separate checks exercise intermediate motion, canceled presses, keyboard focus and scrolling.

Run `make rune-test` with Lean 4 and `qemu-aarch64-static` for the full local suite. The upstream checkout is only needed to reproduce the observations. Set `RUNE` to a clean checkout of Rune at `6310d14246e7dc3955f74990ef5604388c18e086`. The recorded build used Rust 1.99.1.

```sh
out="$PWD/build/upstream-todo"
(cd "$RUNE" && CARGO_TARGET_DIR="$out" cargo +1.99.1 build --locked -p todo)
python3 -B -m rune.todo.reference "$RUNE" "$out/debug/todo"
```

## Remaining differences

Both versions trust [GTK](host.c), [AppKit](host.m) and [Win32](windows.c). The published kits also trust the C [row storage](scene.h) and [display list](draw.h). Interactive mouse and keyboard checks cover the x86-64 Linux window. The published kits passed native replay on all six targets without a display. The new task still needs that full native replay. Full OS accessibility trees and interactive checks on the other platforms remain open.

The list holds up to 65,536 active rows and stops allocating when the next 32-bit ID reaches 4,294,967,295. Rendering uses whole points and available system fonts. Row positions change immediately. Timed mode retains up to 16 fading exits behind surviving rows and approximates press scaling. Matching the recorded state does not establish pixel or frame equivalence.

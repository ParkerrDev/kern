# Todo in a Metal Lang task

A click enters Metal Lang as four integers. [State](state.kn) applies the edit to a keyed list, [drawing](draw.kn) prepares a frame and [events](events.kn) writes the reply. GTK, AppKit and Win32 own the window, input devices and clock. By default they also lay out text and paint. The [optional pixel renderer](../pixels) moves both steps into a second Metal Lang task. Each window has a separate task allocation.

## Build and run

For a local x86-64 Linux build, follow [Try it](../README.md#try-it). To prepare all six targets from x86-64 Linux, install the compiler prerequisites, Clang, lld-link and llvm-dlltool. Run these commands from the repository root with a fresh output directory.

```sh
make solver cross
python3 -B -m rune.todo.app.build -o build/todo-app
```

For one target, append an option such as `--target aarch64-macos`. Copy the corresponding directory to the target machine. Use a trusted copy. The input hashes detect changes relative to the included manifest. The kits are unsigned.

| Platform | Run the scene tests without a display | Launch |
| --- | --- | --- |
| Linux with Clang, pkg-config and GTK 4 development files | `python3 -B replay.py` | `./todo` |
| macOS with Xcode command line tools | `python3 -B replay.py` | `open Todo.app` |
| Windows | `python -B replay.py` | `.\Todo.exe` |

The first replay links the application on Linux and macOS. Windows includes the linked executable. Replay checks that the executable contains one exact copy of the task and runs the [scene tests](../selftest.h).

Add `--pixels` to the build command for the [two-task kits](../pixels/README.md#build-a-desktop-kit). These require `llvm-ar`. The display list proof and offline bundle below use the default kits. The optional build adds [window motion](../pixels/README.md#motion-between-clicks) to the event module. Operation 10 with x set to the scale selects its extended commands.

## What crosses the boundary

The [adapter](draw.h) sends one event per call to the [native stream bridge](../../../native/stream). It resets the descriptors and retains the task data between successful calls. The same module can read a sequence of events in one call. Each request has four little-endian 32-bit signed words `op x y animate`. Set unused fields to zero and choose 0 or 1 for animation. Initialize before any other event.

| Operation | Input |
| --- | --- |
| 0 | Initial mode in x, 0 for spring or 1 for timed |
| 1, 2, 3 | Press, drag or release at (x, y) |
| 4 | Cancel the press |
| 5 | Scroll by x points, up to 3,000,000 in either direction |
| 6 | Move keyboard focus by x, either -1 or 1, or activate with 0 |
| 7 | Advance by x microseconds (0 to 1,000,000) with fractional tick remainder y (0 to 999,999) |
| 8 | Hit test at (x, y) |
| 9 | Activate control x |
| 10 | Request the drawing commands |
| 11 | Read all active rows |

Operations 0 through 9 return the 56-byte `Info` record and the first 12 rows or fewer. The [layouts](state.kn) specify every field. Each row takes 16 bytes. Operation 10 returns a 32-bit count and up to 128 commands of 60 bytes each. Operation 11 returns exactly the active rows, without a header. An invalid operation, truncated event or out-of-range mode returns status 64. Discard the allocation and output on failure.

## Checks and limits

```sh
python3 -B -m tools.todo_task_replay build/todo-app --check
python3 -B -m tools.todo_bundle build/todo-app -o build/kern-todo.zip
python3 -B -m tools.todo_replay
python3 -B -m unittest rune.todo.test_app rune.todo.test_todo
.venv/bin/python -B -m bench.todo_text --check
.venv/bin/python -B -m bench.todo_rows --check
```

The local suite uses GTK 4, Unicorn and qemu-aarch64-static. The [comparison](../test_app.py) links the original x86-64 Linux kit to a reference driver. Both Linux task builds matched its 1,180,804 reply bytes over 2,114 requests, including 750 frames. On x86-64 Linux the suite compares both initial PNGs against the published kit using the same GTK build and fonts. A separate test fills all 65,536 rows and checks one additional insertion, then deletes the last, middle and first rows and checks every survivor. Tests also exercise both Windows executables and both macOS bridges under emulation. The [workflow](../../../.github/workflows/todo.yml) runs the linked applications on each native platform. Native results from the earlier kits apply only to those kits.

The [builder](build.py) checks the [pure model](../view.kn) against its external specification and [interaction laws](../interaction.laws.kn) on each CPU. It renames that entry to `scene`, compiles the same functions and laws with the task and audits the emitted KSM1 module. The independent [machine code checks](../../../docs/program-replay.md#the-model-inside-the-stateful-todo-app) replay the desktop proofs and compare the decoded model inside all six task kits, including the relocated tables. The [report](../../../docs/proofs/TodoTask.json) identifies the checked entries and ranges.

The [edit checker](../../../docs/program-replay.md#checking-a-native-todo-edit) follows both CPUs from entry to return in `activate`, including removal and progress bar updates. Given a consistent starting snapshot, it checks the stored rows, counters, animation state, focus and scrolling. Tests run 40 emulated calls and compare the entire allocation. The [input checker](../../../docs/program-replay.md#checking-todo-input) now follows all ten operations from `update`. It checks reset from arbitrary old memory, pointer capture, cancellation, keyboard navigation, scrolling, time, hit testing and direct activation. [Clock tests](../clock_cases.py) and input tests compare every byte after 226 more emulated calls. Apart from reset, the checks assume a consistent snapshot, including sufficient clock range.

The [stream checker](../../../docs/program-replay.md#checking-todo-events-and-replies) starts at the native entry. It checks event lengths, validation, dispatch, reply fields and row counts. The [stream tests](../stream_cases.py) compare callback arguments and bytes, inject failures and check changed code on both CPUs. The [bridge checker](../../../docs/program-replay.md#checking-the-native-stream-bridge) checks startup, checksum coverage, callback registration, read and write lengths, error codes and cursor updates in all six kits. The [bridge tests](../bridge_cases.py) run those instructions in emulation. The [startup tests](../checksum_cases.py) check that damaged modules return 65 before task entry. The proofs assume accurate CPU feature reports.

The [display list check](../../../docs/program-replay.md#checking-the-todo-display-list) covers all six drawing procedures. At most 93 records fit in one scene, including 16 departing rows and five visible rows. The [canvas tests](../canvas_cases.py) reach that bound, compare the bytes with the original host and exercise a one-byte output shortage. Platform event delivery and rendering remain outside the proof. The [offline archive](../../../docs/todo-offline.md) lets you replay the proofs without the compiler.

A [separate proof](../../../docs/program-replay.md#deleting-a-todo-row) shows that the byte move used for deletion implements the list edit, given the selected index, the new count and a consistent starting snapshot. The [row comparison](../../../docs/todo-rows.csv) builds the old field loop and `copyrows` with the same compiler. Each version grows the list to 8,192 rows, removes the first row 1,024 times, then dumps the survivors. All four Linux runs produced the same 2,399,040 reply bytes, with ARM64 under emulation. The new modules are 48 bytes smaller on x86-64 and 16 bytes smaller on ARM64. The full source with quoted captions uses 44 fewer `o200k_base` tokens.

The [token comparison](../../../docs/todo-text.csv) uses tiktoken 0.14.0 and checks that decimal and quoted captions produce identical module bytes on each CPU. With `o200k_base`, the caption list shrank from 160 to 52 tokens. With record copying, the whole program went from 6,511 to 6,403 tokens when the captions changed. These are source counts for this app. They exclude prompts, retries and tool output.

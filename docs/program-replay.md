# Check the Lights switch from its native code

An activation moves the switch through 16 points. Starting at the other end of the track, the recorded position reaches its destination after 33 idle updates. At update 36 the velocity is still 0.0001 points per second. At 37 the position and velocity are both at rest.

**37 is the exact worst case** for either endpoint. The bound holds from every valid state, including an interrupted move. It counts consecutive idle updates. A new user action can change the destination. Host scheduling and drawing time are outside this bound.

## Replay the six application kits

With Python 3.10 or later, Z3 5.5.0 and Lean 4.34.0 available, run these commands from the repository root. The checker looks for Z3 in `.venv/bin` and then on PATH. It reads the checked-in downloads as data. No compiler or GUI is required.

```sh
mkdir -p build
python3 -B -m tools.lights_replay --queries build/lights-queries
lean -j1 -t0 -DwarningAsError=true proofs/Lights.lean
```

Omit `--queries` to run again or choose a new directory. Each of the eight SMT-LIB files should produce `unsat` when submitted to Z3. Each query asks for a violation. The [report](proofs/Lights.json) records the digests of the independent [specification](../rune/hello/spec.kn), both modules, the queries and the separate Linux console executables.

The [kit checker](../tools/lights_replay.py) verifies the six [archive hashes](downloads/lights/SHA256SUMS) and the [recorded module digests](lights-replay.json). Linux and macOS ship the module and an object file for local linking. Windows ships a linked executable. For each CPU the same module must appear exactly once in every object or executable. This comparison leaves the platform host code outside the proof.

## What the queries check

The inputs are the switch state, position, velocity, event, requested field and two pointer coordinates. Each input ranges over every signed 64-bit value. In particular, the rule tests a rounded rectangle using mathematical squares even for extreme coordinates. The implementation first rejects off-screen points before multiplying. Each module has 13 functions. Nine are reachable from the entry point.

| Query | A counterexample would show |
| --- | --- |
| `safety` | An executed operation can overflow, divide by zero or index outside its local array, or a required specification expression is undefined. |
| `result` | The returned word violates the independent rule, including invalid requests and the nine field choices. |
| `unique` | Another signed word satisfies the rule for the same inputs. |
| `motion` | Reading the first three fields from one snapshot can disagree with the step used by the settling proof. |

The [decoder](../tools/program_decode.py) starts at byte 32 of KPM1, checks CRC32C and reads complete frames. It checks instruction boundaries, backward calls to earlier functions, tail argument placement and stack budgets. Branches must go forward inside the same function. [Symbolic execution](../tools/program_replay.py) carries both operands, initialized slots and the temporary stack. At a join, each value depends on the branch taken. A call runs in its own frame. Uninitialized values cannot be used. Arithmetic has separate signed bounds for each executed path. Division truncates toward zero. Signed remainder uses the same quotient, which must fit even when only the remainder is returned. Constant tables must be aligned, contiguous after padding and fully accounted for. Each lookup checks its index against the decoded length.

The [rule reader](../tools/program_logic.py) parses the specification separately. It supports scalar bindings, arithmetic, comparison chains, short-circuit Boolean expressions, conditionals, `int`, `min`, `max` and `clamp`. The checker creates fresh integer queries from the decoded code and the rule. It does not consume the compiler's solver queries or verdict. It rejects unsupported operations and inconclusive solver answers.

## Why the switch settles

[Lights.lean](../proofs/Lights.lean) proves that each idle update preserves valid position and velocity. A non-idle event may select either target while leaving the motion state alone. The theorem `after_events` covers any finite sequence of such updates followed by 37 or more idle updates. The two endpoint cases mirror each other.

For the zero endpoint, keep an upper bound on position `x` and another on `25*x + v`, where `v` is velocity. Separately bounding only position and velocity loses the correlation between them. After 27 updates, `x` lies between 0 and 23 in ten-thousandths of a point. The second quantity lies between −82 and 48. Lean checks the remaining ten updates with integer intervals, splitting the velocity range at the three largest positions. The theorem `sharp` checks both full moves at update 36. One unit of velocity remains in each direction.

The general [spring laws](../rune/motion/spring.laws.kn) allow intermediate targets and give a 250-update upper bound. The tighter result here applies to the two Lights endpoints.

## Check a fresh build

On x86-64 Linux with the [build dependencies](../README.md), run the following in a fresh output directory.

```sh
make metal cross
python3 -B -c 'from pathlib import Path; from rune.hello.build import compose; compose(Path("build"))'
for cpu in x86_64 aarch64
do
  ./metal-cross build build/lights.kn --target "$cpu" --spec rune/hello/spec.kn \
    --module -o "build/lights-$cpu.kpm"
  python3 -B -m native.desktop.build build/lights.kn --target "$cpu-linux" \
    --spec rune/hello/spec.kn --program-proof -o "build/lights-$cpu"
done
python3 -B -m tools.program_replay --spec rune/hello/spec.kn \
  --linux-image build/lights-x86_64 --linux-image build/lights-aarch64 \
  --queries build/program-queries build/lights-x86_64.kpm build/lights-aarch64.kpm
```

The generic command checks safety, result and uniqueness for each module. The Lights command adds motion. The builder checks before replacing the destination. On Linux it compares the complete function region and checks the [ELF mapping, command-line caller and checksum](word-replay.md#linux-console-callers). The caller must invoke the decoded entry function with the expected argument count. For macOS and Windows the linked image must contain the checked module exactly once.

For the [recorded console run](../native/desktop/README.md#rebuild-the-native-replay), use `python3 -B -m tools.ports build/recorded --word-proof --program-proof`. The [Lean word certificates](word-replay.md) cover 36 archived executables. The integer checker covers the six Lights executables. These are two distinct checks of the code inside the 42 files. This replay adds no new native runs.

## Todo focus and selection

Each Todo row has two controls. Two more follow the list. With three rows, Tab visits eight controls before returning to the first. With 65,536 rows, the cycle has 131,074 controls. Every control can be reached from any other in at most 131,073 presses while the list stays fixed.

Run the [Todo checker](../tools/todo_replay.py) with the same tools as Lights. This reads all six [kits](downloads/todo/SHA256SUMS) without launching a window.

```sh
python3 -B -m tools.todo_replay --queries build/todo-queries
```

Both CPU modules match the [recorded runs](todo-replay.json). The checker follows all 14 functions, including the five constant animation tables. It checks safety, agreement with the [21-operation specification](../rune/todo/spec.kn) and uniqueness of the result for every signed input tuple. It then checks five separate [Metal claims](../rune/todo/interaction.laws.kn).

| Claim | What the native calls establish |
| --- | --- |
| `navigation` | Tab and Shift+Tab wrap in opposite directions. From a focused control they undo each other. |
| `selection` | Revealing a slot keeps the scroll position in range and brings a row fully into view. A computed point inside the row or footer selects the focused control. |
| `edits` | Five reads from one snapshot either all reject the edit or give bounded counts, flags, serial number and a valid focus slot. |
| `stale` | A release with a different key cannot activate a control, even at the original slot. |
| `button` | A successful release returns the requested slot and preserves which of the two buttons was pressed. |

The [report](proofs/Todo.json) lists ten queries per CPU. The two `domain-` queries must return `sat`, showing that each explicit precondition admits inputs. The other eight must return `unsat`. Each asks for a failure. The uniqueness query assumes the actual result meets the specification, a fact proved separately first.

[TodoFocus.lean](../proofs/TodoFocus.lean) proves the exact period and reachability for the one-step navigation equation. It also uses the [list model](../proofs/Todo.lean) to show that after any number of later edits, neither a current row nor a footer can supply a deleted key. The correspondence between these mathematical models and the Metal laws requires review. The host must preserve the snapshot across field reads and supply the right keys. Drawing, operating system focus and event delivery remain outside the proof.

### The model inside the stateful Todo app

The [new app](../rune/todo/app) compiles the 14 pure functions together with a mutable task. The task moves the five animation tables and changes the instructions that address them. To check the model in all six new kits, use fresh output directories.

```sh
make solver cross
python3 -B -m rune.todo.app.build -o build/todo-app
python3 -B -m tools.todo_task_replay build/todo-app --check --queries build/todo-task-queries
```

The [checker](../tools/todo_task_replay.py) reruns the 20 solver queries against the pinned desktop models. It reads the new kits without running them. Each CPU must have identical KSM1 bytes in the three kits and exactly one copy in each Linux and macOS bridge object and Windows executable. The decoder follows each task's own relative addresses. The frames, instructions at each offset, control flow and loaded values must agree with the desktop model. This lets the same result apply to a call to the model entry under the same integer semantics.

The [report](proofs/TodoTask.json) records byte ranges with exclusive ends. The checker accepts Todo tasks up to 64 KiB. The last eight bytes hold the trailer.

| CPU | Pure code | Model entry | Five animation tables |
| --- | --- | --- | --- |
| x86-64 | [32, 7989) | 6590 | [23704, 24168) |
| ARM64 | [32, 11340) | 9388 | [35144, 35608) |

The pure model entry and the mutable edit entry have different calling conventions. The optional `--check` also compares the module and query hashes with the recorded build.

### Checking Todo input

Press the checkbox on the second row. If the first row disappears before release, the same checkbox is now on the first row. Releasing there must toggle it. Releasing on the replacement at the old position or on the same row's remove button must do nothing.

The [pointer check](../tools/todo_pointer.py) starts with coordinates and a consistent snapshot. It computes the expected control from rectangles clipped to the visible list and compares that with the native code, including its calls to `hit`, `identity`, `release`, `highlight` and `cancel`. A row hit must read the key from the right physical row. The two footer keys are -2 and -3. A miss uses -1.

A press must capture the slot and key. A drag can change highlighting while preserving that capture. A release must clear the capture and pass either the matching control or -1 to the checked edit. A match requires the original key and the same button within the pair. The caller must use the returned focus from task memory when keeping the highlight. The proof lets that focus vary freely, including when an insertion fails. [Lean](../proofs/TodoFocus.lean) proves the key bounds, uniqueness of a matching slot, the rule for a moved row and rejection of a deleted key after any later edit history in the list model.

The [update check](../tools/todo_update.py) covers all ten operations in [events.kn](../rune/todo/app/events.kn).

| Operation | Required behavior |
| --- | --- |
| 0 | Initialize the selected timing mode and reset active rows and animations. |
| 1, 2, 3 | Pass the original operation, both coordinates and the animation bit to the pointer handler. |
| 4 | Cancel the capture and reset the press animation. |
| 5 | Cancel, then scroll by the signed delta and stop at the viewport limits. |
| 6 | Cancel and switch to keyboard mode. Tab and Shift+Tab wrap and reveal the new focus. Enter activates the current focus. |
| 7 | Apply whole animation ticks while moving and store the fractional remainder. |
| 8 | Store the signed hit result in the correct four bytes of the reply. |
| 9 | Activate the supplied slot. |

The [executor](../tools/task_execution.py) checks the stack space needed by each caller and callee together. Each final transfer must have the right state and arguments and lead directly to a return. The callee proof checks its effects. The [report](proofs/TodoTask.json) includes all ten routes and the clock loop entry and exit.

[Input tests](../rune/todo/test_app.py) compare the entire allocation after 106 calls across both CPUs covering clipped buttons, stale and moved captures, keyboard wrap, scroll limits and the signed miss result. They reject ten structural changes and find counterexamples for 16 changes that still decode. An equivalent comparison using `op < 4` in place of `op <= 3` passes on both CPUs.

### Reset and elapsed time

A fresh window and a reset window must have the same three active rows, one checked item and no pending animation. The [reset checker](../tools/todo_reset.py) starts with arbitrary old contents. It follows the two native loops that clear 16 exit deadlines and initialize the three rows. It checks their start values, jumps, bounds, stores and unit increments, then checks all 22 scalars and nine live row fields. Unused rows and inactive exit payloads can keep their old contents.

The [clock checker](../tools/todo_clock.py) checks when animation is active. It verifies each native step against separate equations for spring motion, timed progress and button size, including truncation toward zero and saturation. The same [animation bounds](../tools/todo_invariants.py) apply to reset, edits, pointer input, cancellation and ticks. These include zero velocity in timed mode, frame indices from 0 to 15 and a press size from 0 to 10,000.

For an interval of `us` microseconds and incoming fraction `carry`, the native code must split `60*us + carry` into whole ticks and a remainder below 1,000,000. The checker reads both divisors from the instructions. It follows the loop's two exit tests, the register saves around the calls to `moving` and `tick`, the decrement, the backward jump and the four-byte remainder store. The loop takes at most 60 steps. It stops early when motion settles, but the remainder always comes from the full interval.

[Lean](../proofs/TodoClock.lean) proves that the loop preserves a valid state given the checked single-step conditions, stops only at rest or at the tick budget, and gives the same animation state and remainder when an interval is split without intervening input. The [clock tests](../rune/todo/clock_cases.py) compare every byte after eight resets and 112 clock calls in emulation. They reject 16 structural changes and find counterexamples for 20 valid encodings, including an altered time scale and a branch that used to fall outside the proof.

### Checking Todo events and replies

A request contains four little-endian signed 32-bit words. The [stream checker](../tools/todo_stream.py) follows each module from its entry address. It checks the read arguments, signed loads, call to `dispatch`, returned status and loop edge. The first read and each later read have different rules.

| Bytes read | First read | After a successful event |
| --- | --- | --- |
| 0 | Return 64 | Return 0 |
| 1 through 15 | Return 64 without loading any event fields | Same |
| 16 | Dispatch the four words in order | Same |

A nonzero status ends the loop before another read. [Lean](../proofs/TodoStream.lean) proves this rule after any successful prefix in the stream model. A partial final event fails even if every complete event succeeded. Earlier events can already have changed the allocation and output. Discard both after an error.

The [dispatch checker](../tools/todo_dispatch.py) starts with arbitrary event words. It checks the operation number, animation bit, initialization guard, mode, wheel, keyboard and clock ranges. Invalid events must return 64 without writing `Info`, calling a handler or sending bytes. Operations 0 through 9 set the carry to zero and the hit result to -1 before calling `update`. Only success reaches `reply`. Operation 10 passes control to the drawing entry. Operation 11 sends all live rows without a header.

The reply proof starts from the snapshot after an update. It checks the twelve stores to the 56-byte header, including the unsigned serial number and the result of the motion test. The hit result and carry stay in place. The first `min(count, 12)` rows follow the header, each taking 16 bytes. This limits the reply to 248 bytes. A separate row dump can reach 1,048,576 bytes. Both paths skip the row write when the list is empty.

[Stream tests](../rune/todo/stream_cases.py) run 108 cases across both CPUs, including all short read lengths, the maximum list size and callback failures. The checker rejects 18 malformed instruction sequences and finds counterexamples for 32 changes that still decode. It accepts both forms of the sample guard, `count > 12` and `count >= 13`. These tests recompute the module checksum after changing the code.

### Checking the Todo display list

A draw request can fill **93 records**. That is 5,584 bytes including the four-byte count. The host reserves 7,684 bytes for 128 records. If the output stream has only 5,583 bytes available for that largest frame, the bridge returns status 2 without writing a partial list.

| Part of the frame | Record count |
| --- | ---: |
| Background, progress track and optional fill | 2 or 3 |
| Set and restore the clip | 2 |
| Up to 16 rows fading out | 0 to 64 |
| Up to five visible rows | 0 to 20 |
| Footer labels | 2 |
| One focus indicator, on a row or in the footer | 0 to 2 |

Each live row starts 40 points after the previous one. Scrolling can bring the first row as high as point 1. The sixth would start at 201 or lower on screen, beyond the last allowed top of 188. Focus belongs to one slot. A checkbox ring takes two records and an underline takes one. An exiting row cannot receive either.

The [decoder](../tools/canvas_decode.py) reads the palette and six procedures from each native task. The [loop checker](../tools/canvas_loops.py) follows the registers through each saved call, resolves both text tables and compares the expressions, side effects and loop edges with the label, color and list recurrences. The [solver checks](../tools/todo_canvas.py) cover the seven little-endian words and 32 zeroed bytes of each record, row geometry, button colors, both opacity curves, the footer, the count and the final write. The reported stack bound includes calls made during drawing.

[Lean](../proofs/TodoCanvas.lean) checks the loop bounds and arithmetic separately. The decimal loop writes the digits from the highest place down. Parsing them recovers the original unsigned number. Each fixed caption fits in 15 bytes. The longest numbered caption, `Todo 4294967295`, also uses 15 bytes. The rest of its 32-byte field stays zero. The color calculation rounds each signed difference toward zero and keeps each channel in range.

The [tests](../rune/todo/canvas_cases.py) reach the bound through input events. They add 19 rows, remove 16 in one tick, focus a checkbox and scroll 39 points. On all eleven emulated bridge paths the result matches the [earlier host](../rune/todo/draw.h) byte for byte. The tests also compare the next 15 frames, exercise labels at the last record position and reject 26 changes with recomputed module checksums. Clamping at 312 instead of strictly above it still passes. Reversing the comparison produces a counterexample on both CPUs.

This covers the commands up to the stream write. It assumes a consistent list and scroll position, checked bits, live and departing keys below the next serial, birth times between zero and the current tick and active exit deadlines at most 15 ticks ahead. Departing row coordinates must fit a signed 32-bit field after adding up to 28. Platform text layout, rasterization and presentation need separate evidence.

### From drawing commands to pixels

The [optional renderer](../rune/todo/pixels) reads a drawing reply and writes an opaque BGRA frame at 360 by 240 or 720 by 480. Its [event module](../rune/todo/pixels/motion.kn) adds animation tracks to the default source. The native display-list proof above applies to the default kits. A full background is mandatory on every call, so a previous frame cannot show through an empty list. [Lean](../proofs/TodoPixels.lean) checks the arithmetic for record offsets, digit placement, mask samples, 8-bit blending and frame addresses. It also verifies that background expansion only reads initialized bytes and finishes in 17 or 19 copies.

The [reference driver](../rune/todo/pixels/reference.py) uses the earlier host for the commands and Rune for the complete text runs and scalar rendering. On x86-64 Linux and emulated Arm64 Linux, all 14 [RGBA hashes](../rune/todo/pixels/frames.json) matched after swapping the red and blue bytes. Twelve cases follow real event sequences. Two cover large serial numbers and clipping at the screen edges. Both Linux builds rejected 86 malformed packets without writing a frame.

A second comparison starts with the unmodified [Rune application](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/examples/todo/src/main.rs). The [snapshot driver](../rune/todo/pixels/snapshots.py) runs 22 tap sequences in both motion modes and at two scales. The event task receives the taps and clock updates. The window renderer receives the task's commands and fractional progress width. It positions text with separate masks at each scale. All 88 [raw RGBA digests](../rune/todo/pixels/snapshots.json) matched on each Linux CPU, covering 19,008,000 pixels per target. The text calibration uses an [independent alphabet](../rune/todo/pixels/oracle/probe.rs).

A third comparison [captures every frame](../rune/todo/pixels/animation.py) of checking, unchecking and changing timing modes. Short taps interrupt the press animation. The [24 sequences](../rune/todo/pixels/animation.json) include both scales and both modes. Per Linux CPU, 1,613 of 1,632 frames matched exactly. On the remaining 19 frames, 52 of the 352,512,000 pixels across the run differed by one level in an 8-bit channel. Lean checks that the fixed-point spring updates stay in range when a control reverses.

A fourth comparison covers [16 sequences of row edits](../rune/todo/pixels/README.md#adding-and-removing-rows). Metal [animates the list and its clip](../rune/todo/pixels/flow.kn), [composites each fading row](../rune/todo/pixels/layers.kn) and [integrates the font outlines](../rune/todo/pixels/outline.kn) while the text moves. On each Linux CPU, 524 of 1,088 frames matched exactly. Of 235,008,000 pixels, 11,631 differed by one color level. Both CPUs produced identical bytes. Lean checks the arithmetic for the curve tables, winding buffer and saved background strip.

The [moving-row input test](../rune/todo/pixels/README.md#clicking-a-moving-row) checks the interactive control under a pointer for 41 ticks after an edit. Both Linux builds matched Rune at all 2,833,920 sampled positions. The [original application](../rune/todo/pixels/interaction.py) also received 92 stationary clicks and 48 drags during motion. Both builds matched the resulting row keys, check marks and timing mode in all 140 cases. Lean checks the seven-row search bound and separation of hit regions under ordered shifts. The native input proof for the default kits does not cover this optional routing code.

The [desktop tests](../rune/todo/pixels/test_pixels.py) also compare two GTK snapshots, run the Windows self-tests in emulation and exercise both macOS rendering entries in emulation. The desktop replay samples four initial frames, four interrupted checkbox presses and two row edit frames. Exact pixel agreement, overlapping row edits and native display tests on all six targets remain open.

### Checking the native stream bridge

Consider an output buffer with 55 bytes left. A 56-byte header cannot fit. The write must return -28 without touching the output or advancing its cursor. If 56 bytes fit but the rows do not, the header is already in the buffer when the next write fails. The host must discard the result.

The [decoder](../tools/stream_decode.py) starts at the first bridge instruction in each Linux and macOS object and each Windows executable. It checks the saved registers and [checksum loops](../tools/stream_crc.py) against the actual module location and length. The x86-64 path tests the SSE4.2 bit with CPUID. On ARM64, the [image reader](../tools/stream_image.py) checks the Linux relocation for `getauxval` or follows the Windows call to the import for `IsProcessorFeaturePresent`. ARM64 macOS requires the CRC instructions. The portable command-line builds skip feature detection.

The [CRC proof](../proofs/StreamCRC.lean) checks that the portable shift and mask loop and [hardware model](../proofs/BridgeCRC.lean) agree on every byte sequence. The last four bytes store the complemented CRC-32C in little-endian order. Every valid module, including that word, leaves the same final residue. Any change confined to one span of at most 32 bits alters the residue, even if the span crosses into the checksum. This assumes a fixed length and counts bits from low to high within each byte. It gives no guarantee for scattered changes outside that span. CRC detects faults without repairing them or authenticating the program.

On a mismatch the bridge returns 65 before accessing task memory. On success it resolves the installed fault, read and write addresses and the call to the KSM1 entry. It checks the return status test, recovery stack load, clearing of the first four words and return sequence. The [report](proofs/TodoTask.json) records file offsets under `bridge.hosts`. Each CPU has identical callback bytes on all three systems. The registration code is checked separately in each file.

The [transfer checker](../tools/stream_replay.py) interprets the guards in execution order. It checks all bit patterns of the descriptor, task pointer, capacity, offset, requested length, stream pointer, limit and cursor. It compares the native carry, borrow and unsigned comparison tests against mathematical sums. A rejected call cannot reach the copy or cursor store.

| First failing check | Callback result |
| --- | --- |
| Task slice does not fit or its end address wraps | -22 |
| Descriptor differs from 0 for read or 1 for write | -9 |
| Stream extent is invalid or the cursor exceeds capacity | -22 |
| Remaining output space is too small | -28 |

A successful read transfers the shorter of the request and the available input. A successful write transfers every requested byte. Both advance the selected cursor by the amount transferred. The [loop proof](../proofs/StreamNative.lean) checks that x86-64 forward byte copies and ARM64 pairs followed by single bytes implement the same [memory update](../proofs/Stream.lean) for disjoint ranges.

The [startup tests](../rune/todo/checksum_cases.py) emulate six hardware paths and five fallbacks. They trace every checksum load, exercise 77 sessions and reject 99 damaged modules before entry. Separate small modules cover all eight byte remainders on x86-64 and both aligned remainders on ARM64. The decoder rejects 92 changes to startup instructions, symbols and imports.

The [bridge tests](../rune/todo/bridge_cases.py) exercise 324 direct transfers in emulation across all six kits. They compare the data addresses read and written, the bytes, the cursors and the result. The checker rejects 81 changes to instruction layout and finds counterexamples for 18 changes that still decode. Selecting either operand on equality in the read-length calculation passes on both CPUs. A separate copy task uses the same checks with the portable checksum path.

The combined replay runs 278 solver queries across both CPUs. [Offline instructions](todo-offline.md) give the breakdown and replay steps. Build an archive from a new set of six kits with the following command.

```sh
python3 -B -m tools.todo_bundle build/todo-app -o build/kern-todo.zip
```

The [packer](../tools/todo_bundle.py) compares kit input hashes and source, copies the checkers and pinned reference kits, then checks the staged files before writing the archive. It requires a fresh destination. The checksums are unsigned.

### Input assumptions

The [edit assumptions](#checking-a-native-todo-edit) still apply. Reset takes a mode bit and allows arbitrary previous state. Other operations require a consistent snapshot. Live keys are below the next key. The starting focus is -1 or a current slot and hover is a bit. Scroll deltas are within 3,000,000 points of zero. Keyboard steps are -1, 0 or 1. Direct calls to `update` accept signed 64-bit slots and coordinates. The stream supplies signed 32-bit values. Clock events accept 0 to 1,000,000 microseconds and a fraction from 0 to 999,999. The positive signed clock needs room for all requested whole ticks.

A zero clock marks a fresh allocation. The stream checks assume a nonwrapping private allocation and disjoint streams. A read copies the available prefix up to the requested size. A successful write copies its entire slice. The checker verifies the branch to the fault handler for negative callback results. The [bridge](../native/stream/bridge.S) check assumes a valid ABI call, correctly mapped buffers with truthful extents and unchanged code after linking. It trusts the CPU feature reports, the modeled CRC instructions and the loader. Platform event delivery, rendering, platform hosts and OS I/O remain outside the proof. The reported stack usage covers the checked task calls and excludes host code. The instruction model, decoder, solver translation and correspondence with Lean remain trusted.

### Checking a native Todo edit

The same replay checks one call to [activate](../rune/todo/app/state.kn) from its first instruction through return. It decodes both the edit and its calls to `remove_row` and `retarget`. The [task decoder](../tools/task_decode.py) reads the module bytes directly. The table gives byte offsets from the start of each KSM1 header. Both edit routines call the already decoded pure functions at their actual addresses.

| CPU | Progress update | Removal | Activation | Copy loop |
| --- | --- | --- | --- | --- |
| x86-64 | [9181, 9498) | [9498, 10275) | [10275, 12014) | 10199 |
| ARM64 | [13116, 13620) | [13620, 14844) | [14844, 17708) | 14696 |

The [symbolic replay](../tools/todo_edits.py) builds ten more solver queries per CPU. Eight require witnesses for insertion into an empty list, toggling, changing the timing mode, removing the first and last rows of a full list, hitting capacity, exhausting the key space and selecting an invalid slot. The other two search for counterexamples over the whole input domain.

* `safety` checks 350 conditions per CPU, including arithmetic, valid loads and stores, and the two copy ranges. It requires the model to read the selected row from the original snapshot.
* `state` checks the return status, count, completed count, next key, timing mode, focus, scroll offset, progress bar and animation records. It checks all three fields at an arbitrary physical row, including spare capacity. Every operation has to preserve the expected values even when the observed row is outside the active list.

The initial list and counts must agree. The selected key and bit come from that list. The old scroll offset must lie in the viewport range. The timing, keyboard and animation flags are bits. The exit cursor is below 16 and the nonnegative clock has room for 15 more ticks. The slot may be any signed 64-bit integer. Invalid controls and unavailable insertions must leave the state unchanged.

The machine model assumes correct semantics for the recognized instructions, a valid call with sufficient private stack, an exclusive nonwrapping arena disjoint from that stack, immutable code and tables, and a clear x86 direction flag. The checked deletion uses the forward copy path. The descending loop and ARM scalar tail cannot run under the proved bounds. The decoder skips their bodies. The input proof above checks the callers inside `update`. Earlier events, other task code and platform hosts must establish and preserve the input conditions.

The [app tests](../rune/todo/test_app.py) execute 40 calls from those activation addresses in emulation and compare every byte of the arena, including unused storage. They also recompute the checksum after changing the code. Across both CPUs the checker rejects 12 structural changes and finds counterexamples for ten changes that still decode. It accepts two equivalent tests of a boolean. The optional whole-module hash check remains separate.

### Deleting a Todo row

[The task](../rune/todo/app/state.kn) calls `copyrows(rows,i,rows,i+1,n-i)` with the new count `n`. The [Lean proof](../proofs/TodoRows.lean) uses the [byte move model](../proofs/ByteCopy.lean) and the [list history](../proofs/Todo.lean). Run `python3 -B -m tools.todo_replay` to check it alongside the focus proofs.

* `shift_bytes` shows that all 16 bytes of each surviving row come from the correct original position. This includes the timestamp.
* `shift_stored` reads the key and checked flag as little-endian 32-bit integers. A shift preserves their correspondence to the list with the selected element removed.
* `remove_rows` proves that any reachable removal fits the 65,536-row allocation and preserves the list invariants. It allows any ascending partition of the copied bytes, including an empty move at the end of a full array.

[TodoNative.lean](../proofs/TodoNative.lean) proves that the unsigned direction test selects forward copying, then shows that one-byte steps on x86-64 and 16-byte steps on ARM64 implement the same move, including the empty case. Each block must read its source before writing. Any physical row outside the moved span stays unchanged. The file also relates the field and preservation conditions for additions and toggles to list histories. Lean checks these mathematical statements separately. The instruction decoder, the translation into solver queries and the correspondence to the Lean model remain trusted.

[Native comparisons](todo-rows.csv) and [capacity tests](../rune/todo/test_app.py) exercise the compiled paths.

## Check your own laws

Use `--laws` with `--program-proof` on the desktop builder or with the standalone program checker. Both require an exact `--spec`. The builder compiles against the specification first, then the independent reader checks the optional laws against the emitted entry point before installing the executable. The compiler itself takes the two files in separate invocations.

```sh
./metal-cross check rune/todo/view.kn --strict --laws rune/todo/interaction.laws.kn --target x86_64
python3 -B -m native.desktop.build rune/todo/view.kn --target x86_64-linux \
  --spec rune/todo/spec.kn --program-proof --laws rune/todo/interaction.laws.kn \
  -o build/todo-console
```

The independent reader accepts up to 16 named `law` or `never` declarations per file, with up to eight signed inputs each. Every declaration must call `main`. Expressions can use earlier local bindings, nested calls, `if` and short-circuit operators. Arithmetic in a law uses mathematical integers. Every executed call must receive signed 64-bit arguments, and every executed native operation must stay in range. The file size limit is 8 KiB and the token limit is 3,072 for each of the two input files. Unsupported syntax fails the check. A weak law can still miss a defect.

## Limits

The instruction decoder, specification reader, execution model and Z3 are trusted for the program queries. Lean checks the mathematical motion proof separately. Matching its equations to the motion query still needs review. Both paths assume the instruction meanings, valid storage, the calling convention and a host that invokes the intended entry with a consistent state snapshot. They exclude compiler correctness in general, hardware errors, the startup routine, linker, loader, operating system and window behavior.

The KPM1 checker accepts at most eight modules of 16 KiB each, 64 functions, 256 slots per frame, eight entry arguments and 32,000 expanded operations. Unsupported encodings, loops, task I/O and unbounded recursion are outside this model. The [tests](../tests/program_replay.py) alter native results, indexes, control flow and metadata, recompute checksums and require rejection. The [Todo tests](../tests/todo_replay.py) change animation data, table addresses and bounds, and exercise invalid laws. Public tests and replay results are development evidence.

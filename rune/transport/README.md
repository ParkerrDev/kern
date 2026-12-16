# Control a cached animation

Seek to a time or frame, step in either direction, pause, resume, change speed or stop looping. One [Metal Lang session](../../native/stream#persistent-sessions) holds each view's state. Two views can share the same [decoded cache](../playback) and show different frames.

## Try it

Build on x86-64 Linux. Use a new output directory.

```sh
make -j1 kern-cross
python3 -B -m rune.transport.kits -o build/players --archive build/players.zip
python3 -B -m rune.transport rune/webp/fixtures/simple.webp --kits build/players
```

Enter one JSON array per line. Each reply includes the selected frame, playback state, media time, next deadline and suggested prefetch. The [offline guide](offline.md) lists the commands.

```json
[0, "paint", 0]
[10000000, "paint", 0.15]
[20000000, "pause"]
[80000000, "paint", 5]
[90000000, "play"]
[90000000, "paint", 5]
```

When the paint clock jumps to 5 seconds, the animation stays at 0.16 seconds. The last paint resumes frame 1 and schedules frame 2 for 5.04. The CLI reports state. An application can draw the selected texture directly.

## Paint a frame

The [Player](player.py) opens one controller process for the lifetime of the view. Pass a complete cache or attach one later. The example starts on the last frame even if the image has not finished decoding when the step arrives.

```python
from rune.mips.scene import prepare
from rune.transport.player import Player

def draw_last(scene, load_cache):
    with Player(None, ["build/players/x86_64-linux/control"]) as view:
        view.update("step", -1)
        view.attach(load_cache())
        state, texture = view.paint(0)
        scene = dict(scene, textures={"clip": texture})
        return prepare(scene, None, pages=True), state.deadline
```

Here `load_cache()` returns the result of [unpacking KAB1](../playback/protocol.py). The scene contains a named image draw for `clip`. A running application should keep the player open across paints. Pass an explicit `wall_ns` for deterministic events or let the player read the monotonic clock. The atlas clock is supplied to `paint` in seconds. Each controller owns its clock. Set `freeze` on all affected views to suspend them together.

## What Rune does

The [source](https://github.com/anomalyco/rune/tree/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-image/src/animated) has separate clocks for atlas paints and control edits between paints. The [reference capture](capture.py) compiles a [test adapter](oracle.rs) into the pinned image crate. It attaches a real controlled image backed by one-pixel placeholders, calls the upstream control and clock methods, and records the returned values. It checks that the painted frame and the control's current frame agree. These are observations of the library using specified timestamps. Desktop window events and timer delivery are outside this comparison.

The [record](reference.json) identifies source files and test inputs by SHA-256. The following observations use zero-based events from [the sequences](cases.py).

| Sequence and event | Observed behavior |
| --- | --- |
| `resume` 5 and 7 | Pausing leaves frame 1 at 0.16 seconds. Resuming schedules a redraw at 5.04. |
| `budget` 6 and 7 | Multiple rate changes leave the same media time of 0.5 seconds. Edits share the 250 ms wall-time budget since the last paint. |
| `atlas` 6 and 9 | The clock waits for a new paint on resume. Media time survives a jump to a billion seconds. |
| `pending-wrap` 0, 1 and 4 | A backward step reports frame 0 while loading, resolves to frame 2 on attachment and paints frame 2 first. |
| `pending-sum` 2 and 3 | Three large steps report frame 3 before attachment. The accumulated displacement selects frame 1 once the length is known. |

The port uses an [integer pair](pending.kn) for queued signed 128-bit steps, [binary64 anchors](clock.kn) for both clocks and a [binary32 rate](control.kn). The adapter and reference hashes are test inputs only. The new packet format and process boundary are Metal Lang implementation choices.

## Check the results

```sh
python3 -B -m unittest rune.transport.test_player
python3 -B tests/animation_proofs.py
python3 -B -m rune.transport.replay --kits build/players
python3 -B -m rune.transport.replay --kits build/players --qemu
python3 -B tests/transport_bridges.py build/players
```

To regenerate the reference independently, use a clean checkout of Rune at the pinned revision, Rust 1.99.1 and the locked Cargo dependencies.

```sh
RUSTUP_TOOLCHAIN=1.99.1 python3 -B -m rune.transport.capture --check --upstream path/to/rune
```

All six builds matched 7,629 snapshots from 83 sequences twice, with different request boundaries. The sequences include the 62 animation timelines, signed step extremes, paused and resumed clocks, delays before attachment and a 4,096-event run. Linux x86-64 ran locally. Arm64 Linux ran under QEMU. Unicorn exercised the four linked macOS and Windows stream entries with persistent task storage. Each handled 609 transactions across the two passes. These last four checks exclude the host pipe loop and OS startup. Native replay on five systems remains open.

On both Linux targets, two views shared cache storage while the first stepped through 12 GIF frames and the second stayed at frame zero. Metal Lang Paint reproduced every reference frame. Separate tests cover 65,536 frame ends in one message, invalid events, split input, short reads and output failures. The [Lean model](../../proofs/Transport.lean) checks 11 properties of integer step arithmetic and time budgets in exact ticks. It does not establish floating-point equivalence, compiler correctness, or correspondence between the model and the running code.

The controller requires all frames to fit in the eager cache. It exposes prefetch decisions without scheduling background decoding. Streaming eviction, source wake notifications, shared atlas scheduling and native event-loop integration remain open.

## Wire format

All fields are little-endian. Every [request and reply](protocol.py) has a u32 length prefix. The request body begins with `KTC1`, a u32 frame count and a u32 event count. Supply the cumulative binary64 frame ends once, before any paints. A zero frame count keeps the current timeline or leaves the image pending. A second nonempty timeline fails. A still can have one zero end time.

Each request accepts up to 4,096 events. Each event holds a u32 operation, four zero bytes, a u64 wall timestamp in nanoseconds below 2⁶³, and eight argument bytes. Operations 0 through 9 are inspect, paint, play, pause, seek, frame, step, rate, loop and freeze. Paint and seek take binary64 seconds, frame takes a u64 index, step takes an i64 delta, rate takes a binary32 value with four high zero bytes and the switches take zero or one. Unused arguments must be zero.

A reply begins with `KTR1` and a u32 count. Each 40-byte snapshot holds a u64 frame index, u32 flags for playing and looping, a binary32 rate, binary64 media time and deadline, a u32 prefetch index and a u32 clock phase. The low two flag bits encode playing and looping respectively. A missing prefetch is 4,294,967,295 and carries a zero deadline. Phases 0, 1 and 2 mean running, paused and waiting for a resume paint. Invalid requests exit with status 64 without publishing the failing batch.

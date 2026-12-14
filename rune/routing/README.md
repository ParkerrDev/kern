# Pointer capture and gesture routing

When a pointer leaves a button and comes back, the press can become active
again. Once scrolling cancels the press, moving back cannot restore it.
When a pinch moves across a sibling, the original accepting handler keeps
the gesture. Rune makes these decisions at different stages of input.

Run `python3 -B rune/routing/test_routing.py` after `make solver cross`
with `qemu-aarch64-static` installed. The [replay](test_routing.py) builds
five entry points with external laws for x86-64 and ARM64 Linux.

## A held press

[Capture](capture.kn) follows Rune's [held press](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/capture/press.rs).
Start with 0 for a new press or 1 for a possible double click's second
press. Replace the state with `held_step(state, event)` on each event.
Discard it on release.

| Event | Meaning |
| ---: | --- |
| 0, 1 | Move inside or outside the element |
| 2, 3 | Cancel for scroll or touch selection |
| 4, 5 | Leave or return to the window |

`held_read(state, delay, field)` reports whether a held press is inside (0),
visibly pressed (1), a first click candidate (2), a second click candidate
(3), cancelled (4) or outside the window (5). Set delay to 1 while waiting
for touch input to resolve into a press or scroll. Both functions return
-1 for invalid arguments. The host supplies hit tests, the initial
double-click decision and the delay flag. It still applies movement
thresholds and other release rules to the returned candidate.

The replay reads the native transition and observation tables once per CPU.
It walks every history through six events from both starting states against
the independent flags used in Rune's [capture tests](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/capture_hit_tests.rs).
Each of the 111,974 histories checks both values of delay.

## Gesture ownership

Use [gesture.kn](gesture.kn) independently for magnify, rotate and
touchscreen wheel events. The host associates each path with a stable
nonnegative number. Never reuse a number while events for that path
are pending. The initial owner is -1 (idle). An owner of -2 means the
gesture was declined. All three functions return -3 on invalid input.

A frame can contain several gestures before any handler runs.
[Queueing and dispatch](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/gesture.rs#L257-L326)
use different state because the winner of a queued begin is still unknown.

1. Start the frame's summary at 0 for idle, 1 for an owner or 2 for
   declined. Phases are begin (0), move (1), end (2) and unphased
   wheel magnification (3). Use `gesture_offer(summary, phase, chain, field)`
   with chain set to 1 if the hit chain is nonempty. Read field 0 for the
   action and field 1 for the new summary from the same input. Keep that
   summary for the next offer on this channel.
2. Apply each action to the frame queue or owner as shown below. Drain
   queued events in order. For each, `gesture_route(owner, phase)` selects
   the queued chain (-1), no handler (-2) or one path (nonnegative).
   Walk the chain from the innermost handler outward, stopping on acceptance.
3. Set the owner to `gesture_finish(owner, phase, taker)`. Pass the
   accepting path or -1 if no handler accepted, including when the owner
   disappeared. A move cannot transfer ownership. End releases it.
   Wheel magnification uses fresh candidates and preserves the lock.
   Reset all owners on pointer cancellation or stage clear.

| Action | Host operation |
| ---: | --- |
| 0 | Ignore |
| 1 | Enqueue with the hit chain |
| 2 | Enqueue with an empty chain |
| 3 | Set owner to declined immediately |
| 4 | Set owner to idle immediately |

The replay compares 12,288 four-event histories with a queue scan and
checks six dispatch traces, including the [nested pinch and sibling cases](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/touch_pinch_tests.rs#L545-L649).
The laws cover local decisions. Path lookup, coordinate conversion,
actual callbacks, queue storage and changes to the component tree remain
host responsibilities. The tests use a separate reference model, without
running the Rust application.

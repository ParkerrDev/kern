# Tooltips

Rune shows an element's `El::help` text after the pointer rests on it for
the open delay (0.5 seconds unless the look or the element sets another). A
press, scroll or key hides it until the pointer leaves the element, and
within the look's skip delay of one tooltip hiding, the next opens at once,
as a toolbar's do. Rune keeps this in one state machine, stepped once a frame
with what the pointer is over and on each dismissal:
[`help/machine.rs`](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/help/machine.rs).
`tip_step` ports it.

The pointer comes to rest on element 1 at (100, 50) points:

```metal
fn main(field) = tip_step(0,0,0,0,0,0, 2,1,6400,3200, 0, 500000, 0, field)
```

Field 0 is 2 (waiting) and field 6 asks for a frame at 500,000 microseconds.
The step at that time, with the pointer still there, gives state 3: the
tooltip shows.

## Interface

`tip_step(k, g, t, o, ax, ay, e, h, px, py, n, d, s, field)` takes the state,
the event, the open delay d and the skip delay s. Lengths are 1/64 point and
times microseconds. Invalid arguments return -2^62.

| State k | Meaning | Fields used |
| ---: | --- | --- |
| 0 | Idle | none |
| 1 | Warm: the next tooltip opens at once until t | t |
| 2 | Waiting since t for o on target g, resting near (ax, ay) | g, t, o, ax, ay |
| 3 | Open on target g since t | g, t |
| 4 | Suppressed on target g until the pointer leaves it | g |

| Event e | What the pointer is over | Uses |
| ---: | --- | --- |
| 0 | Away: out of the window, or a menu has it | |
| 1 | Nothing with help | |
| 2 | Help element h, reachable, at (px, py) | h, px, py |
| 3 | Help element h under a popup or modal it can't reach through | h |
| 4 | Help element h with keyboard focus (`HelpLook::on_focus`) | h |
| 5 | Help element h held open (`El::help_open`) | h |
| 6 | A dismissal: a press, scroll or key. It ignores n, d and s | |

Fields 0 to 5 are the new state (k, g, t, o, ax, ay), with unused fields 0.
Field 6 is the time to wake for the next frame, or -1, and field 7 is 1 when
the open tooltip closed and should fade out. Targets are positive host ids.
Timestamps in the state and input lie within 2^50, delays within 2^36 and
points within 2^40. If the skip delay extends past the last valid timestamp,
the stored warm deadline stops at that timestamp. It still includes the final
tick. Field 6 is a scheduling request and can fall beyond the clock range.

When tooltip 1 is open and the pointer moves to nothing at 0.8 seconds with a
0.3 second skip delay, the state becomes 1 (warm until 1,100,000) and field 7
is 1. Element 2 then opens at once at 0.9 seconds and waits at 1.2 seconds.

## Host

Keep the six state fields. Each frame, hit-test the help elements, pick the
event (a held-open element first, then the pointer, then keyboard focus) and
replace the state with the step's fields 0 to 5. Draw the tooltip of g while
the state is 3, fade out the old one when field 7 is 1, and request a frame
at field 6. Step with event 6 when a press, scroll or key arrives. A press
also puts the pointer where it went down, even after it left the window.

## Checks

`make rune-test` runs [test_help.py](test_help.py). It builds
[help.kn](help.kn) with [main.kn](main.kn) for x86-64 and ARM64 with the
strict [laws](help.laws.kn): rejection, the state and fade ranges, idle
leaving its fields empty, a dismissal hiding an open tooltip, a held-open
or newly focused element opening at once, a suppressed tooltip staying
suppressed while the pointer is away or its element keeps focus, a wait starting with its wake time, a zero delay opening
at once, a warm state opening at once and the rest slop keeping a wait.

The laws also bound the next state's timestamp and check the warm deadline.
Both targets pass that state into a second frame at the final tick, with
deadlines before, at and beyond it.

The test then replays [reference.txt](reference.txt), which
[replay.rs](replay.rs) prints by running Rune's own runtime as an example of
the `rune` crate at the pinned revision. Four help elements sit in a window:
two side by side, one with its own delay that scenes change mid-wait and one
that scenes hold open, plus a pressable element that can cover half of one.
500 scenes, with skip delays of 0, 0.125 and 0.3 seconds, move and jitter
the pointer, press, scroll, leave the window and toggle the cover and the
hold, with frames on the runtime's clock at multiples of 1/64 second. Metal
shows the same tooltip as Rune on all 19,622 frames, 7,752 of them showing
one. ARM64 replays every eighth scene.

Turning off the skip delay, making its end exclusive or expiring it at its
end, widening the rest slop to 3 points, ignoring a new delay, leaving
instead of suppressing a covered tooltip, dropping the suppression when the
pointer is away, dropping a wait on dismissal or dropping the open test's
microsecond of slack fails the test.

## Limits

- Rune compares f64 seconds with a microsecond of slack; Metal compares
  whole microseconds with the same slack. The replay's times are exact in
  both.
- Keyboard focus (event 4) is checked by laws only: the replay has no
  focus moves.
- Which element is over the pointer, held open or covered is the host's hit
  test. So are the tooltip's look, fade, placement (see
  [anchored overlays](../anchor)) and Rune's per-link and inline icon help.

# Click runs

Rune counts a run of presses the way AppKit's `clickCount` does. An
element's `Drag::clicks` is 1 for a press, then 2 and 3 (and on) for presses
on the same element each within the double-click interval and 4 points of the
one before. A text view selects words on 2 and lines on 3. These kernels
port that rule from Rune's
[press runs](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/press_run.rs).

An element is pressed at (100, 50) points, then again 0.3 seconds later 1.56
points to the right:

```metal
fn main() = click_count(1, 7, 0, 6400, 3200, 7, 300000, 6500, 3200, 500000)
```

The result is 2, a double click. The same press 0.9 seconds after the last
one gives 1.

## Interface

Lengths are 1/64 point and times are microseconds. Invalid arguments return -1.

| Function | Arguments | Result |
| --- | --- | --- |
| [`click_count`](clicks.kn) | count, last target, last time, last x, last y, target, now, x, y, interval | the press's count, or 0 for a press that reached no element |
| [`click_moved`](clicks.kn) | press x, press y, moved, x, y | 1 once the held press has left the slop, else 0 |

Targets are positive ids the host gives its elements; 0 is a press that hit
none. A count of 0 means no run. Counts stop at 2^20. Points lie within 2^40,
times within 2^50 and the interval between 0.05 and 5 seconds.

## Host

Keep the run (count, target, time and point of its last press) and the held
press (its point and the moved flag).

1. On a primary press, replace the run's count with `click_count(...)` and
   its target, time and point with the press's. Report the count as the
   press's clicks. Start the held press with moved 0.
2. On each move while held, and at the release point, update moved with
   `click_moved`. A release with moved 1 ends the run: set the count to 0.
3. A secondary click also ends the run.

Rune takes the interval from the system setting and uses 0.5 seconds when
the setting is missing or outside 0.05 to 5 seconds.

## Checks

`make rune-test` runs [test_clicks.py](test_clicks.py). It builds
[clicks.kn](clicks.kn) with [main.kn](main.kn) for x86-64 and ARM64 with
the strict [laws](clicks.laws.kn): rejection, a press on nothing, the first
press of a run, a late, far or other-element press starting again, a press
that continues the run, and the slop and stickiness of moved.

The test then replays [reference.txt](reference.txt), which
[replay.rs](replay.rs) prints by running Rune's own runtime as an example of
the `rune` crate at the pinned revision. Two `on_drag` pads sit side by side;
600 scenes press near the last press, at the shared edge, on empty space and
with the secondary button, then move and release, on the runtime's clock in
steps of 1/64 second clustered around the 0.5 second interval. Metal matches
all 4,458 reported counts (621 of them 2 or more, up to 5) through the host
loop above. ARM64 replays every eighth scene.

Changing the slop to 4.25 points, making the interval strict, letting moved
reset, ignoring the target or counting a press on nothing fails the test. So
does dropping any of the host's three ends, or a Euclidean slop, in a model
of the loop.

## Limits

- Only the mouse's primary button is replayed. Rune counts each button
  separately and touch taps at the lift, with a 40 point Euclidean slop. An
  element's `click_slop` widens the drag slop, which `click_moved` fixes at 4
  points; the run's slop stays 4 points.
- Rune also ends a run on a press blocked by a modal, a press that ends
  autoscroll, a press while another button is held and a press during a held
  press. Those are the host's.
- Rune compares f64 seconds; Metal compares whole microseconds. The replay's
  times are exact in both, including presses exactly 0.5 seconds apart.
- The headless runtime uses the 0.5 second default, so other intervals are
  checked by laws only.

# Easing and tweens

These kernels port Rune's timing curves from `rune-motion`: CSS
`cubic-bezier()` and `steps()` as `Easing` evaluates them, and the tween
layer that `Curve::tween` animates a value with. The host keeps the clock
and the layers. Metal turns elapsed time into an offset and a velocity, the
way Rune's f32 code does.

A panel slides into place on `Curve::tween(0.15, Easing::EASE_OUT)`. It
starts 100 points short of its target and 50 ms have passed.

```metal
fn main(field) = ease_tween(1, 0,0,622770258,1073741824, -6400, 0, 150000, 50000, field)
```

Field 0 gives -3275 (51.17 points still to go) and field 1 gives 54451
(850.8 points per second). The handles are EASE_OUT's (0, 0, 0.58, 1) in
units of 2^-30.

## Interface

Progress, handles, eased values and slopes are integers where 2^30 is 1.0.
Positions are any integer length (1/64 point in the tests), velocities that
length per second, and times microseconds. Invalid requests return -2^62.

| Function | Arguments | Result |
| --- | --- | --- |
| [`ease_cubic`](easing.kn) | x1, y1, x2, y2, progress, field | 0 eased progress, 1 slope dy/dx |
| [`ease_steps`](easing.kn) | progress, n, position, field | 0 numerator, 1 denominator of the eased progress |
| [`ease_tween`](easing.kn) | kind, p1 to p4, offset, velocity, duration, elapsed, field | 0 offset, 1 velocity |
| [`ease_f32`](easing.kn) | 0 to 2^60 | the value rounded to 24 significant bits, ties to even |

Handles x1 and x2 lie within 2^40 and clamp to [0, 1]; y1 and y2 lie within
4.0. Step positions 0 to 3 are jump-start, jump-end, jump-none and jump-both,
and n is 0 to 65535 (0 counts as 1). Tween kinds are 0 linear, 1
cubic-bezier(p1, p2, p3, p4) and 2 steps(p1, position p2). A tween offset
stays within 2^24, a velocity within 2^36 per second, and a duration is 0
(at rest) or 1 ms to 2^24 microseconds.

`steps(4, jump-end)` at 0.75 is `ease_steps(805306368, 4, 1, field)`: 3 over 4.

## Host

Rune's `Animated` keeps one layer per value. A layer starts at offset
`value - target` with the value's velocity and eases the offset to 0.

1. To animate to a new target at time t0, sample the current layer at t0,
   then start a layer with offset `value - target` and that velocity. An
   unchanged target keeps the current layer.
2. Each frame, the value is `target + ease_tween(..., now - t0, 0)` and its
   velocity is field 1.
3. Rune's animation store adds layers instead (tweens blend additively):
   keep each layer until its duration passes and sum their offsets.

## Rune's arithmetic

Rune evaluates in f32. Metal follows it where the f32 steps decide an
outcome and solves exactly elsewhere.

- Every input is rounded to an f32 first.
- Rune solves x(t) = x by Newton steps from t = x and stops when x(t) is
  within 1e-7 of x. Its first test accepts t = x itself, which near the
  ends of a curve with x1 = 0 or x2 = 1 lands where x' is under 1e-6, so the
  slope reads as 1000 with dy's sign (0 when dy is 0). Metal applies the
  same first test, then bisects to the root.
- At progress 0 and 1, the slope comes from Rune's f32 polynomial
  coefficients. Their rounding decides whether x2 just under 1 clamps, so
  Metal computes those f32 steps exactly in units of 2^-50.
- `steps()` floors the f32 product of progress and n, which can round up
  to the next whole step.
- A tween's progress is the f32 product of elapsed time and the f32
  reciprocal of its f32 duration. At the end this stays one f32 step below
  1.0 for some durations (584 of the 4,122 durations from 1 ms to 400 ms
  tried in development, 14%). There, a steps() tween parks one step short
  of its target until the next animation, and a curve with x2 = 1 keeps a
  clamped velocity of 1000 times offset over duration. Metal reproduces
  both: `ease_tween(2, 4,1,0,0, 6400, 0, 45014, 45014, 0)` leaves 1600.

## Checks

`make rune-test` runs [test_easing.py](test_easing.py). It builds
[easing.kn](easing.kn) with [main.kn](main.kn) for x86-64 and ARM64 with
the strict [laws](easing.laws.kn): rejection, both ends of a cubic, steps
staying within [0, 1] and landing at 1, jump-start's first step, tweens at
rest, a linear tween at its start and exact f32 rounding below 2^24.

The test then replays [reference.txt](reference.txt), which
[replay.rs](replay.rs) prints from the pinned revision as an example of the
`rune-motion` crate: 3,000 cubic evaluations (Rune's named curves, random
handles and edges at 0, 1, vertical tangents and the 1e-6 cutoff), 1,500
steps evaluations and 240 `Animated` scenes with up to two retargets each.

- Steps and f32 rounding match bit for bit.
- Cubic ends match Rune's f32 quotient to half an f32 step.
- Inside a cubic, Metal must land within 2^-25 of y(t) for a t whose x is
  within 2^-26 of the input, or at t = x when Rune's first test holds. Its
  slope must match within the error that its 2^-30 Bernstein weights allow.
- Rune's own value must lie within its error: its solver's 1e-7 stop and
  its f32 rounding, bounded by 2^-22 times the sum of the coefficient
  magnitudes. Slopes are compared the same way, except where x' comes
  within that error of 1e-6 and either reading is Rune's.
- The tween mirror starts every layer from Rune's own state at each
  retarget, then matches each sample's position within 2 units plus 2^-20
  of the layer's scale and its velocity within 2 units per second plus
  2^-16 of its scale, plus the error that rounding Rune's offset to a whole
  unit allows. Scenes whose velocity leaves the range must be rejected there.

x86-64 checks every case and ARM64 every eighth. Mutating the first Newton
test, the end progress, the tie rule, the steps product, the end-slope
emulation, the cross term's rounding, the clamp cutoff, the tween's carry
and velocity terms or jump-none's count fails the test. Dropping the low
bits of y or bisecting with `<` changes results by under 2^-27 and passes.

## Limits

- Inside a curve Metal finds the root where Rune's f32 Newton and
  bisection steps stop anywhere within 1e-7. Values differ within that
  error; a slope near the 1e-6 cutoff can clamp in one and not the other.
- CSS `linear()` (`Easing::Piecewise`), `is_monotonic_unit` and
  `flat_segment_end` are not ported.
- Delays, `Curve::tween_proportional`, keyframes, Hermite and the other
  curves are not covered. Springs are in [motion](../motion/spring.kn).

# Rune line fitting

[fit_line](fit.kn) adjusts the spaces and tracking of one measured line.
In Rune's example, `aaa bbb` measures 52 pixels and the target is 70.
Balanced mode adds 18 pixels to the gap. Strict mode adds 2.4 pixels and
leaves 15.6 pixels unfilled.

```metallang
fn main() = fit_line(520, 700, 1, 24, 10, 0, 1, 0)
```

The result is `156` in tenths of a pixel. Use any common integer unit for
all widths. The inputs, in order, are natural width, target width including
optical margins, adjustable space count, stretch and shrink limits per
space, total tracking budget, mode and output field. Count adjustable
spaces inside words too. The caller measures the text, supplies a shrink
limit no greater than the natural space, and multiplies the tracking limit
by the number of characters including gaps.

Mode 0 is balanced and 1 is strict. Add 2 for the last line. A short last
line stays at its natural width. Neither mode shrinks more than the budget.

| Field | Result |
| --- | --- |
| 0 | Remaining width, negative for overflow |
| 1 | Fitness from 0 (tight) to 3 (very loose) |
| 2 | 1 when balanced mode exceeds the preferred stretch, otherwise 0 |
| 3 | Numerator of the total adjustment to spaces |
| 4 | Numerator of the total adjustment to letters |
| 5 | Positive denominator shared by fields 3 and 4 |

Divide each total by its count to get an adjustment per space or character.
Skip empty runs. Retain the fractions until placing glyphs so rounding
doesn't accumulate. Widths and tracking range from 0 to 1,000,000,000
units, with a positive target. At most 10,000 spaces and 100,000 units per
stretch or shrink limit are supported. Invalid inputs return the minimum
signed 64-bit value.

## Scope and checks

This ports [Rune's fit and finish rules](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-justify/src/solve.rs#L44-L126)
for a supplied line. Break selection, optical measurement, costs and
emergency search remain open. Integer budgets and exact comparisons can
differ from Rune's floating point values near thresholds.

Run `python3 -B rune/justify/test_justify.py` after building `metallang-cross`
and installing Z3 and QEMU. The [tests](test_justify.py) replay line
outputs from the pinned [Rune fixtures](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-justify/src/tests.rs#L231-L309),
exercise limits and compare with rational arithmetic on both CPU targets.
Five [strict laws](fit.laws.kn) cover invalid inputs, leftover width,
fitness, conservation of width and proportional tracking. Four wrong
implementations must each produce a counterexample.

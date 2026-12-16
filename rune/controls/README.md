# Rune headless controls

[control.kn](control.kn) computes one field for one event. Call it with the
same input for every field you need, then commit the next state once.
The caller routes clicks and focused key events and renders the result.

```metallang
fn main(checked, disabled, event) = control(0, checked, disabled, 0, event, 2)
```

This switch returns its next state. With input `0 0 3`, Enter turns it on.
With `0 1 3`, the disabled switch stays off.

| Argument | Codes |
| --- | --- |
| `kind` | 0 switch, 1 toggle, 2 checkbox, 3 button |
| `checked` | 0 off, 1 on, 2 mixed for a checkbox |
| `disabled` | 1 removes focus and activation, 0 allows both |
| `aria_disabled` | 1 suppresses activation on a button while preserving focusability. Use 0 elsewhere. `disabled` takes precedence. |
| `event` | 0 idle, 1 click, 2 Space, 3 Enter |
| `field` | 0 focusable, 1 activates on this event, 2 next state, 3 accepts activation handlers, 4 accepts Enter, 5 role |

Flags return 0 or 1. The role codes are 0 for switch, 1 for button (including
toggle) and 2 for checkbox. Invalid codes or combinations return `-1`.

## Scope and checks

The behavior follows Rune's [default bindings](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-headless/src/controls.rs),
[keyboard and state test](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-headless/src/headless_tests.rs#L220-L333)
and [disabled handler test](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-headless/src/erased_tests.rs#L798-L831).
Rune leaves state changes to callbacks. This port uses the test's callbacks.
A button press leaves its pressed state unchanged. A mixed checkbox represents
an unchecked value with the indeterminate flag set. Click or Space checks it
and clears that flag. Enter has no effect on a checkbox. Custom handlers,
keyboard overrides, labels and accessibility tree construction remain with
the host.

From the repository root run `python3 -B rune/controls/test_controls.py`.
The test joins the library with [main.kn](main.kn), proves the [external laws](controls.laws.kn)
in strict mode, then compares x86-64 and emulated AArch64 output to a truth
table transcribed from Rune. It checks all 88 valid input combinations across
six fields and 30 invalid requests on each target. It requires `metallang-cross`,
Z3 and `qemu-aarch64-static`. It runs without a Rust checkout.

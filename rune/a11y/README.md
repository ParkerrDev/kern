# Rune accessibility properties

[a11y.kn](a11y.kn) reads one property of a resolved control. It has no
entry point or mutable state. For Rune's Lights switch, pass the same
on/off value used to draw the switch.

```metallang
fn main(on) = a11y(0, on, 0, 0, 0)
```

When Lights changes from off to on, both `aria-checked` and the native
toggle change from 0 to 1. The switch remains a leaf control, so a tree
builder can hide its decorative knob. A button bound to the same value
exposes `aria-pressed` instead.

## Interface

`a11y(role, checked, focus_selected, grouped, field)` takes five integers.
The first three role codes match [control](../controls/control.kn) field 5.
For an ordinary button without a pressed state, pass 3 for `checked`.

| Role code | Resolved control | Web destination for an explicit checked state |
| --- | --- | --- |
| 0 | switch | aria-checked |
| 1 | button | aria-pressed |
| 2, 3 | checkbox, radio | aria-checked |
| 4, 5, 6 | menuitem, menuitemcheckbox, menuitemradio | aria-checked |
| 7 | treeitem | aria-checked, independent of selection |
| 8, 9 | tab, option | aria-selected |
| 10, 11, 12, 13 | slider, combobox, scrollbar, spinbutton | omitted |

`checked` and state results use 0 for false, 1 for true, 2 for mixed and 3
for absent. `focus_selected` is Rune's selection flag. `grouped` indicates
membership in a focus group. Both flags take 0 or 1. A code outside its
range returns -1.

| Field | Property |
| --- | --- |
| 0, 1, 2 | Web aria-checked, aria-pressed, aria-selected |
| 3, 4 | AccessKit toggled, selected |
| 5 | Rune leaf control flag |
| 6 | Rune names this role from content when no explicit name exists |

A radio falls back to `focus_selected` when checked is absent. An explicit
checked value on a tab or option overrides focus selection. Only 1 selects
it. A tree item keeps its toggle and selection independent. With no explicit
selection, an unselected item outside a focus group reports false on the
web and omits native selection. These are the projection rules for the
supplied values. The function accepts all four state codes on every role,
including combinations the [headless controls](../controls) never produce.

## Scope and checks

The reference is Rune revision `6310d14246e7dc3955f74990ef5604388c18e086`.
The port covers [role traits](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/a11y/roles.rs),
[native checked and selected properties](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/a11y/node.rs#L521-L535)
and [web mirror properties](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/web/a11y/tree.rs#L426-L442)
for ordinary controls. It assumes the host has chosen a visible control
role. It excludes role string resolution, default buttons, editor roles,
explicit `a11y_selected` overrides, label extraction, tree construction,
focus traversal, action dispatch and platform adapters.

Run `python3 -B rune/a11y/test_a11y.py` from the repository root with
`metallang-cross`, Z3 and `qemu-aarch64-static` available. The test appends
[main.kn](main.kn), checks the [external laws](a11y.laws.kn) in strict
mode, and runs all 1,568 valid field requests and 20 invalid requests
on x86-64 and emulated AArch64. The expected results use a separate
Python table and fixtures transcribed from Rune's
[web controls](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/web/a11y_roles_tests.rs#L4-L97)
and [selection tests](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/a11y/checked_tests.rs).
The test runs without compiling Rune.

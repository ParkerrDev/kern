# Keyboard focus

[tab.kn](tab.kn) picks the next control for Tab or Shift+Tab. It scans
eligible controls once, keeping a candidate in one integer. The scan works
in either tree direction. The [selection laws](pick.laws.kn) check that
combining candidates is associative and commutative for a fixed anchor
and direction.

## Try the seven controls

[main.kn](main.kn) ports the [restricted keyboard example](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/focus/tab_always_tests.rs#L29-L109).
With full keyboard access off, Tab visits the field (0), Refresh (3),
one list row (4 or 5) and Close (6). With full access on, the ordinary
button (1) and Return button (2) follow the field. Row 4 starts selected.
Moving focus to row 5 makes that row the list's only Tab stop.

From the repository root with the compiler and Z3 installed, run

```sh
cat rune/focus/tab.kn rune/focus/main.kn > build/focus.kn
./metallang build build/focus.kn --strict --laws rune/focus/tab.laws.kn -o build/focus
./build/focus 0 0 0 0
./build/focus 0 0 1 0
./build/focus 0 1 0 1
```

The arguments are current node (or -1 for none), reverse, full keyboard
access and preserve host focus. The commands print 3, 1 and -5. The last
request is Shift+Tab from the first field, returning focus to the host.

## Use with a tree

1. Call `tab_key(order, node)` for the current focus or starting anchor.
   Use -1 when neither exists. `order` is a signed 32-bit Tab index.
   `node` is the unsigned 32-bit tree position. Rune sorts positive orders
   first, with tree position breaking ties. Zero and negative orders
   share rank 2147483647 with the largest positive order. A negative
   order can anchor a walk without becoming a stop.
2. Start `best` at -1. Call `tab_step(anchor, back, best, order, node,
   eligible, admitted)` for each ordinary node. Set `back` for Shift+Tab.
   `eligible` means focusable and inside the active scopes. Use
   `tab_admit` for the keyboard policy. Its flags are full keyboard access,
   app-wide control access, Option+Tab, input, native view taking Tab,
   key handler, always included, caret browsing, list group and group
   always included. List groups include listbox, list, tree and grid.
3. For each roving group, scan focusable members with `tab_member`,
   starting at -1. Focus wins over selection, then tree position decides.
   Nonnegative results encode the chosen node modulo 4294967296. Pass
   the result, the chosen node's order (0 for an empty group) and any
   focusable, focused negative-order member's node (otherwise -1) to
   `tab_group`. The negative member inherits the group's order. Apply
   the scope and keyboard filters to the representative, then combine
   its key with `best` using `tab_pick`.
4. Call `tab_target(anchor, back, best, preserve, modal, layer, focused)`.
   A modal trap or active key layer forces wrapping. Supply `focused`
   separately since a pointer can leave an anchor after focus disappears.

All flags take 0 or 1. A nonnegative destination is a tree position.

| Result | Host action |
| ---: | --- |
| -1 | Ignore this key |
| -2 | Reject malformed input |
| -3 | Consume the key in an empty modal |
| -4 | Request forward exit |
| -5 | Request backward exit |

The host resolves tree paths, visibility, disabled ancestors, group and
scope membership, and duplicate native views. It handles inline links
and caret rows before navigation, and applies scroll adjustments, exit
callbacks, redirects and native focus transfer afterwards.

## Verification

Run `python3 -B rune/focus/test_focus.py` with `metallang-cross`, Z3 and
`qemu-aarch64-static`. Each target checks strict external laws for the
seven operations and the composed example. The replay compares all 64
valid example requests, 28 group selections and 248 scope decisions
against an independent sorted walk and expected priorities. It also
checks malformed requests and the largest packed key.

These cases follow the pinned Rune [ordering](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/focus/query/tab.rs),
[Tab routing](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/focus/keys/tab.rs)
and [boundary examples](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune/src/runtime/input/focus/boundary_exit_tests.rs).
The replay runs without a Rust checkout or a window.

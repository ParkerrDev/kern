# Input method composition

For `日本語`, a cursor spanning bytes 5 to 1 lands on bytes 0 to 3 after
normalization. The first character is the conversion target. The rest of
the preedit stays marked until the input method commits or cancels it.

## Process an event

Call [`ime_step(old,event,n,secure,field)`](step.kn) for each field using
the same input snapshot. `old` is the current preedit length in UTF-8 bytes,
zero when idle. `n` is the incoming byte length for preedit and commit,
zero otherwise. Secure fields (`secure=1`) treat every valid event as cancel.

| Event | Action for an ordinary field |
| --- | --- |
| 0 | Replace marked text. An empty preedit clears it. |
| 1 | Commit the incoming text and clear the preedit. |
| 2 | Pass through the reconversion selection only while idle. |
| 3, 4 | Keep state when the input method is enabled or disabled. |
| 5 | Finish by committing the current preedit once. |
| 6 | Cancel without writing to the document. |

Field 0 returns the next preedit length. Field 1 returns an effect, with
0 for none, 1 for committing the incoming buffer, 2 for committing the old
buffer and 3 for selecting the supplied document range. Field 2 returns
1 when the host should wipe the old preedit. The host must also clear
committed and incoming buffers after use. Invalid inputs return `-1`.

## Normalize the preedit

The [cursor functions](cursor.kn) assume the host supplies a valid UTF-8
string of `n` bytes and accurate byte samples.

1. Call `ime_floor(n,p,here,back,prior)` for each cursor offset. Sample
   bytes at `p`, `p-1` and `p-2`, using `-1` before the buffer. At or
   beyond the end pass three `-1` values. A negative result is an error.
2. For each platform clause `[a,b)`, call
   `ime_take(n,i,previous,target,a,b,left,right)` with its one-based index,
   previous result (initially 0), target flag and bytes at the endpoints.
   Use `-1` for unavailable bytes. The result identifies the first target,
   0 if absent. A result of `-1` discards the entire list. Keep valid
   platform clauses unchanged. Without a target, use the nonempty ordered
   cursor range for conversion.
3. For a missing or discarded clause list, call
   `ime_clause(n,a,b,index,field)` with both floored offsets in either
   order, or `-1,-1` for an absent cursor. Indices 0 through 2 return the
   nonempty spans in order. Fields 0, 1 and 2 return start, exclusive end
   and target flag. A missing span or invalid input returns `-1`.

The host still owns text, actual erasure, input budgets, history, display
mapping, document windows and platform integration. The tests replay
[composition](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/ime.rs#L172-L273),
[cursor](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/ime_tests.rs#L166-L205),
[commit](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/tests.rs#L418-L432)
and [secure field](https://github.com/anomalyco/rune/blob/6310d14246e7dc3955f74990ef5604388c18e086/crates/rune-edit/src/secret_tests.rs#L167-L171)
cases. Run `python3 -B rune/ime/test_ime.py` with `metallang-cross`, Z3 and
`qemu-aarch64-static` to check both CPUs and four deliberately wrong implementations.

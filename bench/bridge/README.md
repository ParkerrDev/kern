# Rune integrity checks

Each call from a Rune host verifies the embedded module before executing it. This experiment changes how the [bridge](../../native/desktop/bridge.S) computes CRC32C. Both implementations read the full protected span on every call. The original loop processes one bit at a time. The new bridge detects CPU support and uses eight-byte instructions followed by single bytes, with the original loop as a fallback.

## Paired Linux timings

The [Lights](https://github.com/ParkerrDev/metal-lang/actions/runs/49228235579) and [Todo](https://github.com/ParkerrDev/metal-lang/actions/runs/49228231673) workflows ran at [1c6202c](https://github.com/ParkerrDev/metal-lang/commit/1c6202c7eb4918bed263f2a45c28d7f7213db7d1). [Raw measurements](../../docs/bridge.json) include the Linux job IDs, kernel, CPU identifiers, compiler, module hashes, object hashes and ordered batch times.

| Scene | Host CPU | Calls per update | Bitwise, µs | CPU CRC, µs | Median paired speedup | Observed range |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lights | x86-64 | 21 | 1,210.6 | 35.3 | 34.3× | 28.0 to 34.9× |
| Lights | ARM64 | 21 | 1,980.3 | 12.0 | 164.7× | 162.7 to 165.7× |
| Todo | x86-64 | 28 | 2,021.6 | 49.5 | 40.9× | 35.4 to 41.3× |
| Todo | ARM64 | 28 | 3,229.3 | 13.7 | 236.2× | 231.1 to 236.9× |

The [driver](time.c) calls the same host transitions as the apps. Lights starts off, receives a click and advances six ticks. Todo initializes three rows, presses and releases the second checkbox, advances six ticks and builds the display list. Each iteration checks the resulting state and each batch checks the number of calls. These are warm CPU timings before painting. They exclude window input delivery, drawing pixels, startup, compilation and linking. The two CPU families used different machines. Compare the two paths within each row.

[Staging](stage.py) pairs the Linux kit's actual object with a bitwise object containing the identical module. The bitwise object's text matched the earlier Linux kits at [d00cec0](https://github.com/ParkerrDev/metal-lang/commit/d00cec07569141cfd948adb0bb67f6eb0e194edc). The new bridge adds 96 bytes of x86-64 code for Lights, 80 for Todo and 64 bytes for each ARM64 app. Counting the entire linked Linux executable, including alignment and imports, [Lights](../../docs/lights-replay.json) grew by 104 bytes on x86-64 and 144 on ARM64. [Todo](../../docs/todo-replay.json) grew by 96 and 144 bytes respectively.

The [runner](run.py) pins one available logical CPU and links both objects into one process. One untimed bitwise update establishes the call count. Each implementation warms up for one batch. Each of 32 timed pairs contains two batches of 16 identical updates. Bitwise runs first in the first pair and the order alternates. The time columns are medians of batch durations divided by 16. The speedup is the median of the 32 within-pair bitwise to dispatched ratios. The last column gives the smallest and largest observed ratios. All four runners reported hardware CRC support. Performance on a fallback CPU remains unmeasured.

## Single-bit fault tests

The [Lean proof](../../proofs/BridgeCRC.lean) takes the instruction's reflected Castagnoli semantics as an assumption. It proves that word and byte loads produce the same decision as the bitwise recurrence, that the word loop stays inside the protected span and that two images differing by one bit cannot both pass. A changed input bit creates different states. Every later step with a shared input bit is injective, so the states cannot converge. Changing the stored checksum alone also breaks agreement.

The [campaign](faults.py) loads each Linux object's text into Unicorn 2.1.4 and supplies a positive feature probe. A healthy call must return the expected value. It then flips one bit at a time across the entire embedded module, including the header and stored checksum. Each call must return 65 before writing output, preserve the caller's registers and return to the expected address. The final restored module must succeed again.

| Module | Bytes | Single-bit changes rejected | Healthy controls |
| --- | ---: | ---: | ---: |
| Lights x86-64 | 6,706 | 53,648 | 2 |
| Lights ARM64 | 9,640 | 77,120 | 2 |
| Todo x86-64 | 8,464 | 67,712 | 2 |
| Todo ARM64 | 11,816 | 94,528 | 2 |

The [shorter test](../../tests/bridge_crc.py) traces reads under both probe results and varies the module length across all eight residues. The campaign covers software injection into the module before a call. It leaves the bridge itself, host, registers during execution and multi-bit failures outside its scope. CRC is a detection mechanism. These tests show neither correction nor publisher authentication. This public experiment contributes no independent evaluation score.

## Reproduce

On x86-64 Linux, use the [desktop prerequisites](../../native/desktop/README.md), LLVM tools including llvm-objcopy, Python with Unicorn and Lean 4. The fault campaign uses the committed kits by default.

```sh
make solver cross desktop-test
python3 -B -m bench.bridge.faults
python3 -B -m rune.hello.kits -o build/timing-lights
python3 -B -m rune.todo.kits -o build/timing-todo
python3 -B -m bench.bridge.stage build/timing-lights
python3 -B -m bench.bridge.stage build/timing-todo
```

Copy the two complete timing directories to each matching Linux machine with Clang, libc development headers and Python. Run from their parent directory.

```sh
target="$(uname -m)-linux"
python3 -B timing-lights/measure/"$target"/run.py
python3 -B timing-todo/measure/"$target"/run.py
```

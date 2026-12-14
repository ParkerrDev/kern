# Check the Lights switch from its native code

An activation moves the switch through 16 points. Starting at the other end of the track, the recorded position reaches its destination after 33 idle updates. At update 36 the velocity is still 0.0001 points per second. At 37 the position and velocity are both at rest.

**37 is the exact worst case** for either endpoint. The bound holds from every valid state, including an interrupted move. It counts consecutive idle updates. A new user action can change the destination. Host scheduling and drawing time are outside this bound.

## Replay the six application kits

With Python 3.10 or later, Z3 5.5.0 and Lean 4.34.0 available, run these commands from the repository root. The checker looks for Z3 in `.venv/bin` and then on PATH. It reads the checked-in downloads as data. No compiler or GUI is required.

```sh
mkdir -p build
python3 -B -m tools.lights_replay --queries build/lights-queries
lean -j1 -t0 -DwarningAsError=true proofs/Lights.lean
```

Omit `--queries` to run again or choose a new directory. Each of the eight SMT-LIB files should produce `unsat` when submitted to Z3. Each query asks for a violation. The [report](proofs/Lights.json) records the digests of the independent [specification](../rune/hello/spec.kn), both modules, the queries and the separate Linux console executables.

The [kit checker](../tools/lights_replay.py) verifies the six [archive hashes](downloads/lights/SHA256SUMS) and the [recorded module digests](lights-replay.json). Linux and macOS ship the module and an object file for local linking. Windows ships a linked executable. For each CPU the same module must appear exactly once in every object or executable. This comparison leaves the platform host code outside the proof.

## What the queries check

The inputs are the switch state, position, velocity, event, requested field and two pointer coordinates. Each input ranges over every signed 64-bit value. In particular, the rule tests a rounded rectangle using mathematical squares even for extreme coordinates. The implementation first rejects off-screen points before multiplying. Each module has 13 functions. Nine are reachable from the entry point.

| Query | A counterexample would show |
| --- | --- |
| `safety` | An executed operation can overflow, divide by zero or index outside its local array, or a required specification expression is undefined. |
| `result` | The returned word violates the independent rule, including invalid requests and the nine field choices. |
| `unique` | Another signed word satisfies the rule for the same inputs. |
| `motion` | Reading the first three fields from one snapshot can disagree with the step used by the settling proof. |

The [decoder](../tools/program_decode.py) starts at byte 32 of KPM1, checks CRC32C and reads complete frames. It checks instruction boundaries, backward calls to earlier functions, tail argument placement and stack budgets. Branches must go forward inside the same function. [Symbolic execution](../tools/program_replay.py) carries both operands, initialized slots and the temporary stack. At a join, each value depends on the branch taken. A call runs in its own frame. Uninitialized values cannot be used. Arithmetic has separate signed bounds for each executed path. Division truncates toward zero.

The [rule reader](../tools/program_logic.py) parses the specification separately. It supports scalar bindings, arithmetic, comparison chains, short-circuit Boolean expressions, conditionals, `int`, `min`, `max` and `clamp`. The checker creates fresh integer queries from the decoded code and the rule. It does not consume the compiler's solver queries or verdict. It rejects unsupported operations and inconclusive solver answers.

## Why the switch settles

[Lights.lean](../proofs/Lights.lean) proves that each idle update preserves valid position and velocity. A non-idle event may select either target while leaving the motion state alone. The theorem `after_events` covers any finite sequence of such updates followed by 37 or more idle updates. The two endpoint cases mirror each other.

For the zero endpoint, keep an upper bound on position `x` and another on `25*x + v`, where `v` is velocity. Separately bounding only position and velocity loses the correlation between them. After 27 updates, `x` lies between 0 and 23 in ten-thousandths of a point. The second quantity lies between −82 and 48. Lean checks the remaining ten updates with integer intervals, splitting the velocity range at the three largest positions. The theorem `sharp` checks both full moves at update 36. One unit of velocity remains in each direction.

The general [spring laws](../rune/motion/spring.laws.kn) allow intermediate targets and give a 250-update upper bound. The tighter result here applies to the two Lights endpoints.

## Check a fresh build

On x86-64 Linux with the [build dependencies](../README.md), run the following in a fresh output directory.

```sh
make kern cross
python3 -B -c 'from pathlib import Path; from rune.hello.build import compose; compose(Path("build"))'
for cpu in x86_64 aarch64
do
  ./kern-cross build build/lights.kn --target "$cpu" --spec rune/hello/spec.kn \
    --module -o "build/lights-$cpu.kpm"
  python3 -B -m native.desktop.build build/lights.kn --target "$cpu-linux" \
    --spec rune/hello/spec.kn --program-proof -o "build/lights-$cpu"
done
python3 -B -m tools.program_replay --spec rune/hello/spec.kn \
  --linux-image build/lights-x86_64 --linux-image build/lights-aarch64 \
  --queries build/program-queries build/lights-x86_64.kpm build/lights-aarch64.kpm
```

The generic command checks safety, result and uniqueness for each module. The Lights command adds motion. The builder checks before replacing the destination. On Linux it compares the complete function region and checks the entry offset and argument count. For macOS and Windows the linked image must contain the checked module exactly once.

For the [recorded console run](../native/desktop/README.md#rebuild-the-native-replay), use `python3 -B -m tools.ports build/recorded --word-proof --program-proof`. The [Lean word certificates](word-replay.md) cover 36 archived executables. The integer checker covers the six Lights executables. These are two distinct checks of the code inside the 42 files. This replay adds no new native runs.

## Limits

The instruction decoder, specification reader, execution model and Z3 are trusted for the program queries. Lean checks the mathematical motion proof separately. Matching its equations to the motion query still needs review. Both paths assume the instruction meanings, valid storage, the calling convention and a host that invokes the intended entry with a consistent state snapshot. They exclude compiler correctness in general, hardware errors, the startup routine, linker, loader, operating system and window behavior.

The checker accepts at most eight modules of 16 KiB each, 64 functions, 256 slots per frame, eight entry arguments and 32,000 expanded operations. Unsupported encodings, loops, task I/O and unbounded recursion are outside this model. The [tests](../tests/program_replay.py) alter native results, indexes, control flow and metadata, recompute checksums and require rejection. Public tests and replay results are development evidence.

# Recorded checks

Linux x86-64. Reproduce with [the runner](run.py).

- Kern executable SHA-256 `0222fde76efef6aa5d9e1016f3173a1a20a6a850dbe5ec38f08bbea0fe89228d`
- Z3 version 5.5.0 - 64 bit
- rustc 1.99.0 (b940084d7 2026-09-28)
- clippy 0.1.99 (b940084d7e 2026-09-28)
- Kani Rust Verifier 0.68.0 (standalone)
- CBMC 6.11.0

## Results

Kern + rule repeats the ordinary result where there is no external rule. Rust columns are separate runs. Warnings alone allow a build. Clippy uses the repository policy. Shadow adds all three shadowing lints. Kani checks arithmetic or the full written property. Membership omits the uniqueness assertion.

| Edit | Kern | Kern + rule | rustc | Deny warnings | Clippy | Shadow | Kani | Membership |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Increment | E30 | E30 | pass | pass | arithmetic_side_effects | arithmetic_side_effects | blocked | n/a |
| Divide | E31 | E31 | pass | pass | arithmetic_side_effects | arithmetic_side_effects | blocked | n/a |
| Negate | E30 | E30 | pass | pass | arithmetic_side_effects | arithmetic_side_effects | blocked | n/a |
| Ignored parameter | E16 | E16 | warn | blocked | unused_variables | unused_variables | n/a | n/a |
| Discarded local | E16 | E16 | warn | blocked | unused_variables | unused_variables | n/a | n/a |
| Shadowed name | E15 | E15 | pass | pass | pass | shadow_reuse | n/a | n/a |
| Arrival order | pass | E34 | pass | pass | pass | n/a | blocked | n/a |
| Two legal winners | pass | E69 | pass | pass | pass | n/a | blocked | pass |
| Wrong cap | pass | E34 | pass | pass | pass | n/a | blocked | n/a |
| Excluded endpoint | pass | E34 | pass | pass | pass | n/a | blocked | n/a |
| Increment (fixed) | pass | pass | pass | pass | pass | pass | pass | n/a |
| Divide (fixed) | pass | pass | pass | pass | pass | pass | pass | n/a |
| Negate (fixed) | pass | pass | pass | pass | pass | pass | pass | n/a |
| Ignored parameter (fixed) | pass | pass | pass | pass | pass | pass | n/a | n/a |
| Discarded local (fixed) | pass | pass | pass | pass | pass | pass | n/a | n/a |
| Shadowed name (fixed) | pass | pass | pass | pass | pass | pass | n/a | n/a |
| Arrival order (fixed) | pass | pass | pass | pass | pass | n/a | pass | n/a |
| Two legal winners (fixed) | pass | pass | pass | pass | pass | n/a | pass | pass |
| Wrong cap (fixed) | pass | pass | pass | pass | pass | n/a | pass | n/a |
| Excluded endpoint (fixed) | pass | pass | pass | pass | pass | n/a | pass | n/a |

## Equal priority replay

Both plain programs in each language ran with priority 5 for each job.

| Arrival order | First arrival wins | Lower ID wins |
| --- | --- | --- |
| 7 then 12 | 7 | 7 |
| 12 then 7 | 12 | 7 |

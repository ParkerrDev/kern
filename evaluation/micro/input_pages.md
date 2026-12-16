# Does page alignment help Metal Lang read large inputs?

The x86-64 task runtime maps zeroed storage in whole pages. A small scalar before a large input buffer can leave every 4,096-byte part of a file split across two destination pages. The [compiler experiment](history/input_pages.patch) aligns the first large byte buffer it recognizes as a read destination. It shifts later globals by the same amount. The maximum padding is 4,088 bytes per task, with a fallback to the original layout near the storage limit. A new scan of the task source and extra resident pages are possible costs.

Exploratory runs changed the two comparison operands, the input buffer and the copy loop separately. Moving the operands helped some offsets and hurt others. The whole-process improvement followed the input alignment. The candidate keeps both comparison operands and the reply at their previous addresses in this program. A timing difference alone cannot establish a page fault count or a cache effect.

## Programs and inputs

Build Metal Lang at `bd17bd7` with and without the patch. Use the existing [window sources and builders](window_comparisons.py). The [runner](input_pages.py) checks the two compiler hashes and all five prepared program hashes. The wire format, historical image keys, sources, argument order and output checks stay fixed. The input comes from a fresh anonymous memory file. Results need separate tests for pipes and disk.

* **Records** repeats all 13 improvements against prior Metal Lang and all three external losses on the primary clock in the [lookahead study](lookahead_results.md). Use seeds 97151357 and 31691827. These inputs are familiar and collection may be underway.
* **Operations** crosses the eight [public operations](generate.py) with 256, 4,096, 65,536, 262,144 and 1,048,576 bytes per operand. Use data seed 50814031 and schedule seeds 44104351 and 57392083. Compare and copy carry two operands. A comparison covers one full window and returns the sign plus one. The other seven use the standard replies. The [tests](test_input_pages.py) check shapes, answers and the exact set of earlier decisions. Check functionality before timing. Publish this protocol before collecting timings for this group.

## Decisions

The primary clock for this change covers process launch through exit. The second clock starts after input and operand setup and includes the start handshake. Check both on the same runs. Keep every regression against prior Metal Lang and every external loss visible. For each clock report the joint result against GCC C, Clang C and Rust. A joint win requires three wins. Any loss is a joint loss.

Use the [existing estimator](two_fields.py) for both schedules. After five warmups, each input sees all 120 launch orders twice. Check status and every reply. Within each group, clock and schedule, form simultaneous 95% bootstrap intervals for geometric mean time ratios across all cases and four peers. Take the envelope of single blocks and blocks of six. Faster requires the upper limit and both order medians below one in both schedules. Slower requires the lower limit and both medians above one in both. Other cases stay unresolved.

Keep host load, power readings, gaps and warnings with the results. Check resident memory separately at both markers with seeds 21987071 and 30567241, rotating each build through each position once per case and seed. Report compiler costs separately. This local experiment uses prepared programs and a host used for exploration. It cannot establish independent acceptance.

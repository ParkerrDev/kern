# Fresh cases for 48 existing tasks

Fix source selection and input generation before timing. Keep all six
languages, all eight families, and every program, including regressions.
Run the same versions in both sessions. Use Metal at 48ec0354. Keep the
original field sources and results separate.

The first measurement unit is a standalone program. Each task receives
40 deterministic inputs excluded from its original field set. Use the
same two session schedules for all six implementations. Every measured
build must return the correct total on those inputs. Check the final
image on each input separately and require the exact reply on every run.

Use six builds and 12 empty launches, 24 single inputs and 12 launches
at each of 256 and 4,096 arguments. Drop one warmup per phase and task
for every implementation. Keep installed caches warm and recreate the
output directory on every build. Balance position and ordered neighbors
within each cycle of six. Each batch uses every input either q or q+1
times. Sample the remainder without replacement, then shuffle.

Use median wall time for each task in each session. Include launch and
output. For comparisons, take the median of the within-block Metal/peer
ratios, then the geometric mean across the two sessions for each task.
Also report wins in both sessions, reversals and ties. Report the arithmetic
mean of task medians and geometric mean of task ratios, weighting tasks
equally. Count complete formatted sources with o200k_base as primary,
cl100k_base and p50k_base as sensitivity checks. Report executable file
size separately. Count final build bytes in each session.

Primary comparisons are the five timed phases and o200k_base against
each of five peers. Bootstrap eight whole families with replacement
10,000 times for descriptive 95% intervals on the geometric mean ratio.
Show the range when omitting each family and the two-sided sign-flip
test on eight family mean log ratios. Adjust the 30 tests together with
Holm's method. Do not treat launches, individual inputs, or the two
sessions as independent programs. The tasks have informed earlier
optimization. New strings do not create an independent benchmark.

# CPU-only CUDA host ABI regression tests

Run this command at the repository root on Linux x86-64.

```sh
python3 -B evaluation/gpu/host_controls/test_host.py
```

Requirements are GNU binutils, glibc, Python with NumPy, a C++17 compiler
for the independent matrix oracle, and ptxas with SM89 support to assemble
a real module payload. The tests require no NVIDIA driver or physical GPU.
They do not call nvidia-smi or change hardware settings.

[The runner](test_host.py) assembles [the production host source](../../../native/gpu/host.s)
into a temporary object. It links that object into a disposable shared
library with hidden, locally bound test call sites. It requires libc to be
the sole dynamic dependency and rejects any exported or unresolved driver
symbol. This library never enters the production link. The regular host
build links directly to libcuda and libc.

Each control uses a fresh process because the host ends with exit_group.
An assembly entry shim supplies the initial argument stack.
[The callbacks](callbacks.py) check the x86-64 calling convention through
the actual arguments of each driver call. They model allocation ranges,
handle ownership, launch dimensions, kernel parameter arrays, synchronization
and release order. The module bytes are treated as opaque input. The CPU
uses NumPy to compute the requested operations. Binary64 matrix products
and sums are exact integers under the declared input and size limits.
The external matrix oracle uses a separate integer implementation.

The suite compares the wire output, including the image echo, against
15 public numeric fixtures and one direct vector fixture. It separately
checks launch order, including all four resident matrix launches. Negative
controls cover 15 malformed streams, 10 simulated driver failures and
14 invalid images. Temporary objects, callbacks and outputs are discarded.
The suite publishes no benchmark or hardware receipt.

The model cannot attest to GPU behavior, kernel semantics, race freedom,
hardware resource usage, driver loading, scheduling or timing. Only the
separate [physical harness](../native.py) attempts actual device execution.

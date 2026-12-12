# Native Linux development run

[Run 49016310363](https://github.com/ParkerrDev/kern/actions/runs/49016310363) built [d117ab5](https://github.com/ParkerrDev/kern/tree/d117ab57e7ccc301837bf08388658860ea97b5f6) on the shared Ubuntu 24.04 workers. The [record](record.json) links the original raw log hashes to the [downloads](../../../docs/downloads) and their native utility reports.

The compressed logs retain the original JSON lines. `run` covers x86-64 checking, building and execution. `export` covers the same 602 inputs targeting AArch64. The 246 compile rejections have no executable. `replay` covers 776 invocations of the 356 runnable outputs on native Linux AArch64. It binds the cross-build log and each executable digest. All three logs recorded zero mismatches.

The four utility reports per target are separate focused tests. Each target ran 23 additional bearer transport checks against its own transfer binary. The x86-64 build host ran 32 compiler rejection checks across the two backends. In a separate program, GDB recovered the value 42 in the callee and the call site at line 7 on both targets.

Each archive also includes the transfer client's dynamic dependency list and observed TLS profiles. Both archives are unsigned. Their checksums detect accidental changes given a trusted copy of the hashes. A party able to replace this entire checkout could replace those hashes too.

Run `python3 -B tests/downloads.py` offline. To repeat packaging while the workflow artifacts are retained, run from the checkout root.

```sh
gh run download 49016310363 -R ParkerrDev/kern -D build/receipt-49016310363
python3 -B evaluation/deliver.py build/receipt-49016310363 build/repacked
diff -r docs/downloads build/repacked/docs/downloads
```

Compression can vary by zlib version. The builder uses fixed member order, permissions and timestamps, and never recompiles the utilities. These are public examples with shared hardware, visible tests and developer-controlled collection. Acceptance stays `NOT_RUN`.

These builds reject proxy credentials before connecting. See the [scoping regression](../proxy-header.json) for the failed observation and local repair.

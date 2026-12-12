# Superseded native Linux development run

This is a historical receipt. The transfer client forwarded proxy credentials to origins. The [regression](../proxy-header.json) records the mismatch. Use the [corrected build](../conformance-49013817989) for current downloads. Repackaging commands below refer to checkout c519399 only.

[Run 49012512862](https://github.com/ParkerrDev/kern/actions/runs/49012512862) built [0ec860c](https://github.com/ParkerrDev/kern/tree/0ec860c232bfdf66e64b96246dec4a44a676637c) on the shared Ubuntu 24.04 workers. The [record](record.json) links the original raw log hashes to the [downloads](../../../docs/downloads) and their native utility reports.

The compressed logs retain the original JSON lines. `run` covers x86-64 checking, building and execution. `export` covers the same 602 inputs targeting AArch64. The 246 compile rejections have no executable. `replay` covers 776 invocations of the 356 runnable outputs on native Linux AArch64. It binds the cross-build log and each executable digest. All three logs recorded zero mismatches.

The four utility reports per target are separate focused tests. Each archive also includes the transfer client's dynamic dependency list and observed TLS profiles. Both archives are unsigned. Their checksums detect accidental changes given a trusted copy of the hashes. A party able to replace this entire checkout could replace those hashes too.

Run `python3 -B tests/downloads.py` offline. To repeat packaging while the workflow artifacts are retained, run from the checkout root.

```sh
gh run download 49012512862 -R ParkerrDev/kern -D build/receipt-49012512862
python3 -B evaluation/deliver.py build/receipt-49012512862 build/repacked
diff -r docs/downloads build/repacked/docs/downloads
```

Compression can vary by zlib version. The builder uses fixed member order, permissions and timestamps, and never recompiles the utilities. These are public examples with shared hardware, visible tests and developer-controlled collection. Acceptance stays `NOT_RUN`.

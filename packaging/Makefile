# Invoke from the checkout root. Manifest and lock files are data only.
.DEFAULT_GOAL := verify
.PHONY: verify install fetch lock test
# Export options literally. Never substitute a path into shell source.
override PREFIX := $(value PREFIX)
override CACHE := $(value CACHE)
override SOLVER := $(value SOLVER)
override LOCK_SHA256 := $(value LOCK_SHA256)
export PREFIX CACHE SOLVER LOCK_SHA256
verify install fetch lock:
	@/bin/sh packaging/package.sh "$@"

test:
	python3 -B tests/package.py

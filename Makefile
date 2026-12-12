.PHONY: all solver clean
all: kern

kern: $(wildcard src/*.s) src/crc.inc native/task/runtime.s native/task/io-x86_64.s native/task/fs-x86_64.s native/aarch64/ops.inc
	mkdir -p build
	as --64 -g src/kern.s -o build/kern.o
	ld -z noexecstack build/kern.o -o kern

solver:
	uv venv --allow-existing .venv
	uv pip install z3-solver==5.5.0.0

clean:
	rm -rf build kern kern-cross

.PHONY: test proofs verify bench seal authenticate pq-test
test: kern
	python3 tests/compiler.py
	python3 tests/resilience.py

proofs: kern
	./kern build examples/clamp.kn --laws examples/laws.kn -o build/clamp
	lean proofs/Kern.lean
	lean proofs/Resilience.lean
	lean proofs/Clamp.lean
	BEND_NO_TELEMETRY=1 bend proofs/Ownership.bend --verdict

verify: test mutation pq-test machine-proof

bench: kern solver
	uv pip install tiktoken==0.14.0
	cd bench/rust && cargo fmt --check && cargo clippy --locked --all-targets --all-features -- -D warnings && cargo build --locked --release
	.venv/bin/python bench/measure.py

# Release operations are external to the compiler. The signing target has
# no way to forward --raw and always compiles against a separate laws file.
SOURCE ?= examples/clamp.kn
LAWS ?= examples/laws.kn
ARTIFACT ?= build/release
export SOURCE LAWS ARTIFACT SIGN_KEY VERIFY_KEY

seal: kern
	@set -eu; umask 077; \
	test -n "$$SIGN_KEY" && test -n "$$VERIFY_KEY" || { echo 'set SIGN_KEY and VERIFY_KEY'; exit 1; }; \
	work=$$(mktemp -d); trap 'rm -rf "$$work"' EXIT; \
	./kern build "$$SOURCE" --laws "$$LAWS" --strict -o "$$work/program"; \
	openssl pkey -pubin -in "$$VERIFY_KEY" -noout -text_pub | grep -Fxq 'ML-DSA-65 Public-Key:'; \
	openssl pkeyutl -sign -rawin -inkey "$$SIGN_KEY" -in "$$work/program" -out "$$work/sig"; \
	openssl pkeyutl -verify -rawin -pubin -inkey "$$VERIFY_KEY" -in "$$work/program" -sigfile "$$work/sig"; \
	mv -fT "$$work/program" "$$ARTIFACT"; mv -fT "$$work/sig" "$$ARTIFACT.sig"

authenticate:
	@set -eu; \
	test -n "$$VERIFY_KEY"; \
	openssl pkey -pubin -in "$$VERIFY_KEY" -noout -text_pub | grep -Fxq 'ML-DSA-65 Public-Key:'; \
	openssl pkeyutl -verify -rawin -pubin -inkey "$$VERIFY_KEY" -in "$$ARTIFACT" -sigfile "$$ARTIFACT.sig"

pq-test: kern
	@set -eu; umask 077; \
	work=$$(mktemp -d); trap 'rm -rf "$$work"' EXIT; \
	export ARTIFACT="$$work/clamp" SIGN_KEY="$$work/private" VERIFY_KEY="$$work/public"; \
	openssl genpkey -algorithm ML-DSA-65 -out "$$SIGN_KEY"; \
	openssl pkey -in "$$SIGN_KEY" -pubout -out "$$VERIFY_KEY"; \
	$(MAKE) --no-print-directory seal; \
	$(MAKE) --no-print-directory authenticate; \
	printf x >> "$$ARTIFACT"; \
	if $(MAKE) --no-print-directory authenticate >/dev/null 2>&1; then echo 'accepted a modified binary'; exit 1; fi; \
	if $(MAKE) --no-print-directory seal SOURCE=examples/raw.kn >/dev/null 2>&1; then echo 'signed raw code'; exit 1; fi; \
	echo 'modified executable and raw build rejected'

.PHONY: mutation
mutation: proofs
	@set -eu; work=$$(mktemp -d); trap 'rm -rf "$$work"' EXIT; \
	mkdir "$$work/build"; cp build/clamp "$$work/build/clamp"; \
	printf '\237' | dd of="$$work/build/clamp" conv=notrunc bs=1 seek=210 status=none; \
	if (cd "$$work" && lean "$(CURDIR)/proofs/Clamp.lean") >"$$work/log" 2>&1; then \
		echo 'Lean accepted a changed signed comparison'; exit 1; \
	fi; grep -q 'unsolved goals' "$$work/log" || { cat "$$work/log"; exit 1; }; \
	echo 'Lean rejected the changed comparison'

.PHONY: compare tokens prepare-comparison
prepare-comparison: kern solver
	uv pip install tiktoken==0.14.0 ziglang==0.17.1
	cd bench/rust && cargo fmt --check && cargo clippy --locked --all-targets --all-features -- -D warnings && cargo build --locked --release

compare: prepare-comparison
	.venv/bin/python bench/measure.py --compare

tokens: prepare-comparison
	.venv/bin/python bench/tokens.py --compare

.PHONY: site site-check
site: kern
	python3 tools/site.py

site-check: kern
	python3 tools/site.py --check
	node --check docs/data.js
	node --check docs/site.js
	node --check docs/status.js
	.venv/bin/python tests/benchmarks.py

.PHONY: evaluation-check full-evaluation-check
evaluation-check:
	python3 -m evaluation.contract
	python3 -m evaluation.ledger --check
	python3 -m unittest evaluation.test_control
	python3 -m unittest discover -s evaluation/stats
	python3 -m unittest discover -s evaluation/micro
	python3 evaluation/fixtures/test_fixtures.py evaluation/catalog/benchmark_suites.json
	python3 evaluation/gpu/test_gpu.py
	python3 -m evaluation.proof_tasks --all --manifest-only > /dev/null

full-evaluation-check: evaluation-check
	test -n "$(PACKAGE)"
	python3 -m evaluation.contract --full "$(PACKAGE)"
	uv run --project evaluation/records --frozen python evaluation/records/test_records.py "$(PACKAGE)"
	python3 evaluation/fixtures/test_fixtures.py evaluation/catalog/benchmark_suites.json --full

.PHONY: native-controls machine-proof
native-controls:
	python3 tests/native.py

machine-proof:
	python3 tests/machine.py

.PHONY: proof-controls
proof-controls:
	mkdir -p build
	python3 -m unittest discover -s evaluation/proof_tasks
	python3 -m evaluation.proof_tasks --all > build/proof-controls.jsonl

.PHONY: cross cross-test
cross: kern-cross

build/arm-templates.bin: native/aarch64/templates.s native/task/arm.s native/task/io-aarch64.s native/task/fs-aarch64.s native/aarch64/ops.inc
	mkdir -p build
	clang --target=aarch64-linux-gnu -c $< -o build/arm-templates.o
	LC_ALL=C readelf -rW build/arm-templates.o | grep -Fxq 'There are no relocations in this file.'
	objcopy -I elf64-little -O binary --only-section=.text build/arm-templates.o $@

kern-cross: $(wildcard src/*.s) src/crc.inc native/task/runtime.s native/task/io-x86_64.s native/task/fs-x86_64.s build/arm-templates.bin
	as --64 -g --defsym ENABLE_ARM=1 src/kern.s -o build/cross.o
	ld -z noexecstack build/cross.o -o $@

cross-test: kern kern-cross
	python3 -B tests/parallel.py
	python3 tests/targets.py --build --run x86_64
	python3 tests/targets.py --run aarch64 --emulate

.PHONY: fault-controls pq-controls
fault-controls:
	mkdir -p build
	python3 evaluation/faults/test_faults.py
	python3 evaluation/faults/campaign.py control > build/fault-controls.jsonl

pq-controls: kern
	python3 evaluation/pq/test_pq.py
	./kern build examples/clamp.kn --laws examples/laws.kn -o build/pq-example
	python3 evaluation/pq/check.py --vectors --artifact build/pq-example

.PHONY: lgrep task-test grep-test grep-catalog
lgrep: build/lgrep

build/lgrep: kern utilities/lgrep.kn
	./kern build utilities/lgrep.kn --io --no-solver -o $@

build/lgrep.arm: kern-cross utilities/lgrep.kn
	./kern-cross build utilities/lgrep.kn --io --target aarch64 --no-solver -o $@

task-test: kern kern-cross
	python3 tests/tasks.py
	python3 tests/task_io.py

grep-test: build/lgrep build/lgrep.arm
	python3 tests/lgrep.py build/lgrep --full
	python3 tests/lgrep.py build/lgrep.arm --emulate --full
	lean -t0 proofs/Search.lean

grep-catalog: build/lgrep
	python3 evaluation/fixtures/cli.py evaluation/catalog/benchmark_suites.json --suite BS-GREP --binary build/lgrep > build/dev-grep.jsonl

.PHONY: utilities fs-test fs-catalog
utilities: build/lgrep build/lls build/lfind build/lfetch

build/lls build/lfind: build/%: utilities/%.kn kern
	./kern build $< --io --no-solver -o $@

build/lls.arm build/lfind.arm: build/%.arm: utilities/%.kn kern-cross
	./kern-cross build $< --io --target aarch64 --no-solver -o $@

fs-test: build/lls build/lfind build/lls.arm build/lfind.arm
	python3 tests/task_fs.py
	python3 tests/lls.py build/lls --full
	python3 tests/lls.py build/lls.arm --full --emulate
	python3 tests/lfind.py build/lfind --full
	python3 tests/lfind.py build/lfind.arm --full --emulate

fs-catalog: build/lls build/lfind
	python3 evaluation/fixtures/cli.py evaluation/catalog/benchmark_suites.json --suite BS-LS --binary build/lls > build/dev-lls.jsonl
	python3 evaluation/fixtures/cli.py evaluation/catalog/benchmark_suites.json --suite BS-FIND --binary build/lfind > build/dev-lfind.jsonl

# Network tasks require the system dynamic loader and the provider libraries.
NET_X86 := $(addprefix build/,host-x86_64.o output-x86_64.o transport-x86_64.o)
NET_ARM := $(addprefix build/,host-aarch64.o output-aarch64.o transport-aarch64.o)
ARM_LIB ?= /usr/aarch64-linux-gnu/lib

.PHONY: lfetch
lfetch: build/lfetch

build/lfetch.x86_64.ktm: utilities/lfetch.kn kern
	./kern build $< --io --net -o $@

build/lfetch.aarch64.ktm: utilities/lfetch.kn kern-cross
	./kern-cross build $< --io --net --target aarch64 -o $@

build/host-x86_64.o: build/lfetch.x86_64.ktm src/crc.inc
build/host-aarch64.o: build/lfetch.aarch64.ktm

build/%-x86_64.o: native/net/%-x86_64.s
	mkdir -p build
	as --64 $< -o $@

build/%-aarch64.o: native/net/%-aarch64.s
	mkdir -p build
	clang --target=aarch64-linux-gnu -c $< -o $@

build/lfetch: $(NET_X86)
	ld -pie -z noexecstack -z relro -z now --dynamic-linker /lib64/ld-linux-x86-64.so.2 -o $@ $^ -lssl -lcrypto -lc

build/lfetch.arm: $(NET_ARM)
	ld.lld -m aarch64elf -pie -z noexecstack -z relro -z now --dynamic-linker /lib/ld-linux-aarch64.so.1 -o $@ $^ -L$(ARM_LIB) -l:libssl.so.3 -l:libcrypto.so.3 -l:libc.so.6

.PHONY: fetch-test fetch-catalog cli-test
fetch-test: build/lfetch kern-cross
	python3 -B tests/bearer.py build/lfetch --language
	python3 tests/identity.py build/lfetch
	python3 tests/tls_info.py build/lfetch
	python3 tests/lfetch.py build/lfetch
	python3 tests/deadlines.py build/lfetch
	python3 -B native/net/test_transport.py

fetch-catalog: build/lfetch
	python3 tests/http_catalog.py build/lfetch --output "build/dev-http-$$(date +%s%N).jsonl"

cli-test: utilities
	python3 tests/lgrep.py build/lgrep --full
	python3 tests/lls.py build/lls --full
	python3 tests/lfind.py build/lfind --full
	python3 tests/lfetch.py build/lfetch
	python3 tests/deadlines.py build/lfetch

.PHONY: fmt format-test agent-controls foundations
fmt: build/kernfmt

build/kernfmt: native/fmt/fmt.s
	mkdir -p build
	as --64 $< -o build/fmt.o
	ld -z noexecstack build/fmt.o -o $@

format-test: build/kernfmt kern kern-cross
	python3 tests/format.py

agent-controls:
	python3 -B -m unittest discover -s evaluation/agents
	python3 -B -m evaluation.agents control

foundations: kern kern-cross
	python3 -B tests/foundations.py

build/kern-locate: native/locate/locate.s src/crc.inc
	mkdir -p build
	as --64 $< -o build/locate.o
	ld -z noexecstack build/locate.o -o $@

.PHONY: debug-test debugger-test utility-proofs
debug-test: kern kern-cross build/kern-locate
	python3 tests/locate.py build/kern-locate --full
	python3 tests/debug.py
	python3 -B tests/editor.py

debugger-test: kern-cross build/kern-locate
	python3 -B tests/debugger.py x86_64 build/debug/x86_64 --export --run
	python3 -B tests/debugger.py aarch64 build/debug/aarch64 --export --emulate

utility-proofs: kern kern-cross
	python3 -B tests/parallel_proofs.py
	python3 -B tests/listing_proofs.py
	python3 -B tests/traversal_proofs.py
	python3 -B tests/transfer.py
	python3 -B tests/framing_proofs.py

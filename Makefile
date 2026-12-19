.PHONY: all solver clean
all: metal

COMPILER_SOURCES := $(wildcard src/*.s) src/crc.inc native/task/runtime.s native/task/float-x86_64.s native/task/workers-x86_64.s native/task/pool-x86_64.s native/task/io-x86_64.s native/task/fs-x86_64.s native/task/proc-x86_64.s native/task/files-x86_64.s native/task/json-x86_64.s native/aarch64/ops.inc

COMPILER_SOURCES += src/wasm_ops.inc native/task/codecs-x86_64.s native/task/json-spans-x86_64.s native/task/json-compact-x86_64.s

# Build each tool once. The original names keep existing scripts and measurements runnable.
metal metallang slop kern &: $(COMPILER_SOURCES)
	mkdir -p build
	as --64 -g src/kern.s -o build/kern.o
	ld -z noexecstack build/kern.o -o metal
	ln -f metal metallang
	ln -f metallang slop
	ln -f metallang kern

solver:
	uv venv --allow-existing .venv
	uv pip install z3-solver==5.5.0.0

clean:
	rm -rf build metal metal-cross metallang metallang-cross slop slop-cross kern kern-cross

.PHONY: wasm wasm-test wasm-browser wasm-bench wasm-paint
wasm: kern
	./kern build docs/web/ripples.kn --target wasm32 --batch -o build/ripples.wasm
	./kern build docs/web/ripples.kn --target wasm32 --batch --simd -o build/ripples-simd.wasm

wasm-test: kern
	node tests/wasm.mjs
	node tests/wasm_stream.mjs
	node tests/wasm_fixed.mjs
	node tests/wasm_findbytes.mjs
	python3 -B tests/word_spans.py
	node tests/find_skip.mjs wasm
	node tests/wasm_dropbefore.mjs
	node tests/wasm_chunks.mjs
	@if test -n "$${METALLANG_WABT:-$${SLOP_WABT:-$$KERN_WABT}}"; then python3 tools/wasm_ops.py --check; fi

wasm-paint: kern
	python3 -B -m rune.paint.build --target wasm32 -o build/paint.wasm
	python3 -B -m rune.paint.build --target wasm32 --blur-probe -o build/linear.wasm

wasm-browser: wasm-test
	python3 tests/wasm_browser.py
	python3 tests/wasm_paint.py
	python3 bench/web/paint.py --rounds 1 --engines $$(echo "$${METALLANG_WEB_ENGINES:-$${SLOP_WEB_ENGINES:-$${KERN_WEB_ENGINES:-chromium}}}" | tr ',' ' ')

wasm-bench: wasm-test
	python3 bench/web/bench.py
	python3 bench/web/paint.py

.PHONY: wasm-count
wasm-count: kern
	python3 bench/web/count.py

.PHONY: wasm-files
wasm-files: kern
	python3 bench/web/files.py

.PHONY: wasm-proofs
wasm-proofs:
	mkdir -p build
	lean -j1 -DwarningAsError=true -R proofs -o build/Rotation.olean proofs/Rotation.lean
	LEAN_PATH=build lean -j1 -DwarningAsError=true proofs/WasmSigned.lean
	lean -j1 -DwarningAsError=true proofs/WasmDivision.lean
	lean -j1 -DwarningAsError=true proofs/WasmCount.lean
	lean -j1 -DwarningAsError=true proofs/WasmChunks.lean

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

verify: test mutation select-test pq-test machine-proof micro-test order-test names-test tail-test raw-ports-test quorum-test spec-test list-test table-test geometry-test synth-test

.PHONY: synth-test
synth-test: kern kern-cross
	python3 -B tests/synth_launcher.py
	python3 -B -m unittest tests.synthesis tests.selfhost tests.evolution tests.shape evaluation.breeding.test_breeding

.PHONY: select-test
select-test: kern build/kern-locate
	python3 -B tests/select_word.py
	python3 -B tests/register_chain.py
	lean -j1 -DwarningAsError=true proofs/Select.lean

.PHONY: geometry-test
geometry-test: kern kern-cross build/kernfmt
	PYTHONPATH=. python3 -B tests/native_geometry.py
	python3 -B -m unittest tests.forms_icon tests.forms_solid tests.forms_path tests.forms_integration
	python3 -B -m unittest tests.mesh_proofs

.PHONY: table-test
table-test: kern kern-cross build/kernfmt
	PYTHONPATH=. python3 -B tests/native_tables.py
	PYTHONPATH=. python3 -B tests/native_queries.py
	python3 -B -m unittest tests.forms_table tests.forms_storage tests.forms_scan tests.forms_query tests.forms_persistence tests.forms_recovery
	lean -j1 -DwarningAsError=true proofs/Tables.lean
	lean -j1 -DwarningAsError=true proofs/Queries.lean
	lean -j1 -DwarningAsError=true proofs/TableStorage.lean
	lean -j1 -DwarningAsError=true proofs/TableRecovery.lean

.PHONY: list-test
list-test: kern kern-cross build/kernfmt
	python3 -B tests/task_data.py
	python3 -B tests/lists.py
	lean -j1 -DwarningAsError=true proofs/Lists.lean

.PHONY: spec-test
spec-test: kern kern-cross
	PYTHONPATH=. python3 -B tests/spec.py
	lean -j1 -DwarningAsError=true proofs/Specification.lean

.PHONY: quorum-test
quorum-test: kern kern-cross
	lean -j1 -DwarningAsError=true proofs/Quorum.lean
	python3 -B tests/quorum.py

.PHONY: raw-ports-test
raw-ports-test: kern kern-cross build/kernfmt
	python3 -B tests/raw_ports.py
	python3 -B tests/word_proofs.py
	python3 -B tests/word_models.py
	python3 -B -m tests.word_replay
	python3 -B -m tests.program_replay
	python3 -B -m tests.todo_replay

.PHONY: tail-test
tail-test: kern kern-cross build/kernfmt build/kern-locate
	PYTHONPATH=. python3 -B tests/tails.py
	lean -j1 -DwarningAsError=true proofs/TailCall.lean

.PHONY: names-test
names-test: kern kern-cross
	PYTHONPATH=. python3 -B tests/names.py
	lean -j1 -DwarningAsError=true proofs/NameIndex.lean

.PHONY: order-test
order-test: kern kern-cross
	PYTHONPATH=. python3 -B tests/order.py
	lean -j1 -DwarningAsError=true proofs/Order.lean

bench: kern solver
	uv pip install tiktoken==0.14.0
	cd bench/rust && cargo fmt --check && cargo clippy --locked --all-targets --all-features -- -D warnings && cargo build --locked --release
	.venv/bin/python bench/measure.py

# Release operations are external to the compiler. The signing target has
# no way to forward --raw and requires separate laws or an exact specification.
SOURCE ?= examples/clamp.kn
ifeq ($(origin SPEC),undefined)
LAWS ?= examples/laws.kn
else
LAWS ?=
export SPEC
endif
ARTIFACT ?= build/release
SEAL_TARGET ?= x86_64
export SOURCE LAWS ARTIFACT SIGN_KEY VERIFY_KEY SEAL_TARGET

# ELF64 little-endian, version 1, System V, ET_DYN and the selected CPU.
# Check the same private snapshot that OpenSSL signs or verifies.
define release_target
case "$$SEAL_TARGET" in \
  x86_64) compiler=./kern; machine=3e00 ;; \
  aarch64) compiler=./kern-cross; machine=b700 ;; \
  *) echo 'SEAL_TARGET must be x86_64 or aarch64' >&2; exit 1 ;; \
esac
endef
define release_header
header=$$(od -An -tx1 -N20 -v "$$work/program" | tr -d '[:space:]'); \
test "$$header" = "7f454c460201010000000000000000000300$$machine" || \
  { echo "unexpected Kern ELF target for $$SEAL_TARGET" >&2; exit 1; }
endef

seal: kern $(if $(filter aarch64,$(SEAL_TARGET)),kern-cross)
	@set -eu; umask 077; \
	$(release_target); \
	test -n "$$SIGN_KEY" && test -n "$$VERIFY_KEY" || { echo 'set SIGN_KEY and VERIFY_KEY'; exit 1; }; \
	if test '$(origin SPEC)' != undefined; then \
	  test -n "$$SPEC" && test -z "$$LAWS" || { echo 'set one of SPEC or LAWS' >&2; exit 1; }; \
	  set -- --spec "$$SPEC"; \
	else set -- --laws "$$LAWS" --strict; fi; \
	work=$$(mktemp -d); trap 'rm -rf "$$work"' EXIT; \
	"$$compiler" build "$$SOURCE" --target "$$SEAL_TARGET" "$$@" -o "$$work/program"; \
	./kern audit "$$work/program"; \
	$(release_header); \
	openssl pkey -pubin -in "$$VERIFY_KEY" -noout -text_pub | grep -Fxq 'ML-DSA-65 Public-Key:'; \
	openssl pkeyutl -sign -rawin -inkey "$$SIGN_KEY" -in "$$work/program" -out "$$work/sig"; \
	openssl pkeyutl -verify -rawin -pubin -inkey "$$VERIFY_KEY" -in "$$work/program" -sigfile "$$work/sig"; \
	mv -fT "$$work/program" "$$ARTIFACT"; mv -fT "$$work/sig" "$$ARTIFACT.sig"

authenticate:
	@set -eu; umask 077; \
	$(release_target); \
	test -n "$$VERIFY_KEY"; \
	work=$$(mktemp -d); trap 'rm -rf "$$work"' EXIT; \
	cp -- "$$ARTIFACT" "$$work/program"; \
	$(release_header); \
	openssl pkey -pubin -in "$$VERIFY_KEY" -noout -text_pub | grep -Fxq 'ML-DSA-65 Public-Key:'; \
	openssl pkeyutl -verify -rawin -pubin -inkey "$$VERIFY_KEY" -in "$$work/program" -sigfile "$$ARTIFACT.sig"

pq-test: kern kern-cross
	python3 -B tests/releases.py

# Change SETL to SETG and CMOVG to CMOVLE in separate copies.
.PHONY: mutation
mutation: proofs
	@set -eu; work=$$(mktemp -d); trap 'rm -rf "$$work"' EXIT; \
	mkdir "$$work/build"; \
	for change in 210:237 249:116; do \
		cp build/clamp "$$work/build/clamp"; \
		printf "%b" "\\0$${change#*:}" | dd of="$$work/build/clamp" conv=notrunc bs=1 seek=$${change%:*} status=none; \
		if (cd "$$work" && lean "$(CURDIR)/proofs/Clamp.lean") >"$$work/log" 2>&1; then \
			echo "Lean accepted changed instruction $$change"; exit 1; \
		fi; grep -q 'unsolved goals' "$$work/log" || { cat "$$work/log"; exit 1; }; \
	done; echo 'Lean rejected the changed comparison and conditional move'

.PHONY: compare tokens prepare-comparison
prepare-comparison: kern solver
	uv pip install tiktoken==0.14.0 ziglang==0.17.1
	cd bench/rust && cargo fmt --check && cargo clippy --locked --all-targets --all-features -- -D warnings && cargo build --locked --release

compare: prepare-comparison
	.venv/bin/python bench/measure.py --compare

tokens: prepare-comparison
	.venv/bin/python bench/tokens.py --compare

.PHONY: blood-bench blood-repeat blood-test
blood-bench: build/lgrep build/lfind
	python3 -m evaluation.blood.published --out build/blood.jsonl > /dev/null

blood-repeat: build/lgrep build/lfind
	python3 -m evaluation.blood.published --warmup 3 --runs 40 --seed 672349 --out build/blood-repeat.jsonl > /dev/null
	python3 -m evaluation.blood.uncertainty build/blood-repeat.jsonl > build/blood-intervals.json

blood-test:
	python3 -m unittest discover -s evaluation/blood

.PHONY: pairdist distance-oriented-test distance-oriented distance-oriented-video
pairdist: kern
	./kern build evaluation/distance/oriented.kn --io --opt -o build/pairdist

distance-oriented-test: kern kern-cross
	cd bench/rust && cargo fmt --check && cargo clippy --locked --all-targets --all-features -- -D warnings && cargo build --locked --release --bin oriented
	PYTHONPATH=. python3 -B tests/pair_distance.py

distance-oriented: prepare-comparison distance-oriented-test
	CC=clang .venv/bin/python -m evaluation.distance.oriented $(DISTANCE_FLAGS) --out build/distance-oriented.json

distance-oriented-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --oriented

.PHONY: distance-scan distance-scan-video
distance-scan: prepare-comparison distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --scan $(DISTANCE_FLAGS)

distance-scan-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --scan

.PHONY: distance-stream distance-stream-video
distance-stream: prepare-comparison distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --stream $(DISTANCE_FLAGS)

distance-stream-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --stream

.PHONY: distance-vector distance-vector-video
distance-vector: prepare-comparison distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --vector $(DISTANCE_FLAGS)

distance-vector-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --vector

.PHONY: distance-optimized distance-optimized-video blood-optimized
distance-optimized: prepare-comparison distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --optimized $(DISTANCE_FLAGS)

distance-optimized-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --optimized

BLOOD_OUT ?= build/blood-optimized.jsonl
blood-optimized: kern
	python3 -B -m evaluation.blood.pool --collect $(BLOOD_OUT)

.PHONY: distance-rotation distance-rotation-video
distance-rotation: prepare-comparison build/kern-head distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --rotation $(DISTANCE_FLAGS)

distance-rotation-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --rotation

.PHONY: distance-calls distance-calls-video
distance-calls: prepare-comparison build/kern-leaf distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --calls $(DISTANCE_FLAGS)

distance-calls-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --calls

.PHONY: distance-registers distance-registers-video
distance-registers: prepare-comparison build/kern-mirror distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus --registers $(DISTANCE_FLAGS)

distance-registers-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --registers

.PHONY: distance-bench distance-test distance-video distance-word-test distance-word-bench distance-word-builds distance-word-video distance-focus distance-focus-video
distance-focus: prepare-comparison build/kern-narrow distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.focus $(DISTANCE_FLAGS)

distance-focus-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --focus

distance-word-test: kern-cross build/kern-head build/kern-scalar build/kern-vector build/kern-stream
	cd bench/rust && cargo fmt --check && cargo clippy --locked --all-targets --all-features -- -D warnings && cargo build --locked --release --bin blocks
	PYTHONPATH=. python3 -B tests/word_distance.py

distance-word-bench: prepare-comparison distance-word-test
	CC=clang .venv/bin/python -m evaluation.distance.paired --words $(DISTANCE_FLAGS)

distance-word-builds: prepare-comparison
	CC=clang .venv/bin/python -m evaluation.distance.builds $(BUILD_FLAGS)

distance-word-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs --words


distance-bench: prepare-comparison
	CC=clang .venv/bin/python -m evaluation.distance.run $(DISTANCE_FLAGS)

distance-test: kern
	python3 -m unittest evaluation.distance.test_distance evaluation.distance.test_oriented
	node evaluation/distance/test-race.cjs

distance-video: site
	NODE_PATH="$(CURDIR)/build/race/node_modules" node evaluation/distance/export.cjs

.PHONY: site site-check
site: kern
	python3 tools/site.py
	python3 -m evaluation.distance.site
	python3 evaluation/leaderboard/publish.py

site-check: kern distance-test
	python3 evaluation/leaderboard/publish.py --check
	node --check docs/leaderboard.js
	node tests/leaderboard.cjs
	python3 -m evaluation.distance.site --check
	node --check docs/player.js
	node --check docs/workloads.js
	node --check docs/charts.js
	node --check docs/picker.js
	node tests/standings.cjs
	node tests/spring.cjs
	python3 tools/site.py --check
	node --check docs/data.js
	node --check docs/measurements.js
	node --check docs/site.js
	node --check docs/search.js
	node --check docs/status.js
	.venv/bin/python tests/benchmarks.py

.PHONY: evaluation-check full-evaluation-check
evaluation-check:
	python3 -m unittest evaluation.observe.test_observe
	python3 -m evaluation.contract
	python3 -m evaluation.ledger --check
	python3 -m unittest evaluation.test_control evaluation.test_schedules evaluation.test_profiles
	python3 -m unittest discover -s evaluation/conformance
	python3 -m unittest discover -s evaluation/stats
	python3 -m unittest discover -s evaluation/micro
	python3 -m unittest discover -s evaluation/numeric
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

.PHONY: micro-test
micro-test: kern-cross
	python3 -B tests/micro_candidate.py
	python3 -B -m unittest evaluation.micro.test_candidate

.PHONY: borrow-test
borrow-test: kern kern-cross
	python3 -B tests/writeback.py
	python3 -B tests/borrows.py
	lean -j1 -DwarningAsError=true proofs/TaskFlow.lean
	lean -j1 -DwarningAsError=true proofs/TaskAssignment.lean

machine-proof: kern kern-cross build/kern-scalar build/kern-vector build/kern-stream build/kern-frame build/kern-narrow build/kern-mirror build/kern-leaf build/kern-head borrow-test
	python3 tests/machine.py
	PYTHONPATH=. python3 -B tests/induction.py
	PYTHONPATH=. python3 -B tests/sequences.py
	PYTHONPATH=. python3 -B tests/sets.py
	python3 -B tests/shifts.py
	python3 -B tests/patterns.py
	python3 -B tests/loop_registers.py
	python3 -B tests/register_reuse.py
	python3 -B tests/call_registers.py
	PYTHONPATH=. python3 -B tests/rotation.py
	PYTHONPATH=. python3 -B tests/literal_remainder.py
	PYTHONPATH=. python3 -B tests/byte_offset.py
	PYTHONPATH=. python3 -B tests/checked_choice.py
	PYTHONPATH=. python3 -B tests/optimized.py
	PYTHONPATH=. python3 -B tests/arg_scan.py
	PYTHONPATH=. python3 -B tests/shift_registers.py
	PYTHONPATH=. python3 -B tests/vector.py
	PYTHONPATH=. python3 -B tests/assumptions.py
	PYTHONPATH=. python3 -B tests/session.py
	PYTHONPATH=. python3 -B tests/layouts.py
	python3 -B tests/unsigned.py
	PYTHONPATH=. python3 -B tests/floating.py
	python3 -B tests/indices.py

.PHONY: proof-controls
proof-controls:
	mkdir -p build
	python3 -m unittest discover -s evaluation/proof_tasks
	python3 -m evaluation.proof_tasks --all > build/proof-controls.jsonl

.PHONY: cross cross-test
cross: metal-cross

build/arm-templates.bin: native/aarch64/templates.s native/task/arm.s native/task/codecs-aarch64.s native/task/json-spans-aarch64.s native/task/json-compact-aarch64.s native/task/float-aarch64.s native/task/workers-aarch64.s native/task/pool-aarch64.s native/task/io-aarch64.s native/task/fs-aarch64.s native/task/proc-aarch64.s native/aarch64/ops.inc
	mkdir -p build
	clang --target=aarch64-linux-gnu -c $< -o build/arm-templates.o
	LC_ALL=C readelf -rW build/arm-templates.o | grep -Fxq 'There are no relocations in this file.'
	objcopy -I elf64-little -O binary --only-section=.text build/arm-templates.o $@

metal-cross metallang-cross slop-cross kern-cross &: $(COMPILER_SOURCES) build/arm-templates.bin
	as --64 -g --defsym ENABLE_ARM=1 src/kern.s -o build/cross.o
	ld -z noexecstack build/cross.o -o metal-cross
	ln -f metal-cross metallang-cross
	ln -f metallang-cross slop-cross
	ln -f metallang-cross kern-cross

# Replay the same compiler with one optimization disabled.
build/kern-stream: private PROFILE := FIXED_STREAM
build/kern-vector: private PROFILE := FIXED_SHIFT
build/kern-scalar: private PROFILE := SCALAR_ONLY
build/kern-frame: private PROFILE := FRAME_ONLY
build/kern-mirror: private PROFILE := MIRROR_FRAME
build/kern-head: private PROFILE := HEAD_TEST
build/kern-leaf: private PROFILE := LEAF_ONLY
build/kern-narrow: private PROFILE := BASE_LOOPS
CONTROL_NAMES := stream vector scalar frame mirror head leaf narrow
$(addprefix build/kern-,$(CONTROL_NAMES)): build/kern-%: kern-cross
	as --64 --defsym ENABLE_ARM=1 --defsym $(PROFILE)=1 src/kern.s -o build/$*.o
	ld -z noexecstack build/$*.o -o $@

.PHONY: stream-test
stream-test: kern-cross
	PYTHONPATH=. python3 -B tests/stream.py
	PYTHONPATH=. python3 -B tests/stream_abi.py
	lean -j1 -DwarningAsError=true proofs/Stream.lean

.PHONY: desktop-test rune-test hello todo
desktop-test: kern-cross
	PYTHONPATH=. python3 -B tests/desktop.py
	PYTHONPATH=. python3 -B tests/desktop_abi.py
	python3 -B -m tests.bridge_crc
	lean -j1 -DwarningAsError=true proofs/BridgeCRC.lean

rune-test: kern-cross
	lean -j1 -DwarningAsError=true proofs/Coverage.lean
	lean -j1 -DwarningAsError=true proofs/Scene.lean
	lean -j1 -DwarningAsError=true proofs/Blur.lean
	lean -j1 -DwarningAsError=true proofs/Image.lean
	lean -j1 -DwarningAsError=true proofs/Backdrop.lean
	lean -j1 -DwarningAsError=true proofs/PaintCapacity.lean
	lean -j1 -DwarningAsError=true proofs/MipChain.lean
	lean -j1 -DwarningAsError=true proofs/ImagePages.lean
	python3 -B rune/test.py
	lean -j1 -DwarningAsError=true proofs/Todo.lean

todo: kern-cross
	python3 -B -m rune.todo.build

hello: kern-cross
	python3 -B -m rune.hello.build

.PHONY: worker-test
worker-test: kern-cross build/lfind build/lfind.arm
	python3 -B tests/workers.py
	python3 -B tests/pool.py

cross-test: kern kern-cross worker-test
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
	./kern build utilities/lgrep.kn --io --workers --no-solver -o $@

build/lgrep.arm: kern-cross utilities/lgrep.kn
	./kern-cross build utilities/lgrep.kn --io --workers --target aarch64 --no-solver -o $@

task-test: kern kern-cross
	python3 -B tests/codec_ops.py
	python3 -B tests/crcbytes.py
	python3 -B tests/dirrecord.py
	PYTHONPATH=. python3 -B tests/decimals.py
	python3 tests/tasks.py
	python3 -B tests/task_flow.py
	python3 -B tests/assignment.py
	python3 tests/task_io.py
	node tests/find_skip.mjs native

.PHONY: text-test
text-test: kern kern-cross
	python3 -B tests/text.py

.PHONY: float-text-test
float-text-test: kern kern-cross
	python3 -B tests/float_text.py

.PHONY: proc-test
proc-test: kern kern-cross
	python3 -B tests/task_proc.py
	python3 -B tests/task_proc.py --arm

.PHONY: files-test
files-test: kern kern-cross
	python3 -B tests/task_files.py

.PHONY: json-test
json-test: kern kern-cross
	python3 -B native/task/json_spans.py --check
	python3 -B tests/json_spans.py
	python3 -B tests/json_objects.py
	python3 -B native/task/json.py --check
	python3 -B tests/task_json.py

grep-test: build/lgrep build/lgrep.arm
	python3 tests/lgrep.py build/lgrep --full
	python3 tests/lgrep.py build/lgrep.arm --emulate --full
	python3 -B tests/streaming.py lgrep
	lean -t0 proofs/Search.lean

grep-catalog: build/lgrep
	python3 evaluation/fixtures/cli.py evaluation/catalog/benchmark_suites.json --suite BS-GREP --binary build/lgrep > build/dev-grep.jsonl

.PHONY: ljson ljson-test
ljson: build/ljson

build/ljson: metallang utilities/ljson.kn
	mkdir -p build
	./metallang build utilities/ljson.kn --io --opt --no-solver -o $@

build/ljson.arm: metallang-cross utilities/ljson.kn
	./metallang-cross build utilities/ljson.kn --io --opt --no-solver --target aarch64 -o $@

ljson-test: build/ljson build/ljson.arm
	python3 -B tests/ljson.py build/ljson
	python3 -B tests/ljson.py build/ljson.arm --emulate

.PHONY: lfields fields-test
lfields: build/lfields

build/lfields: metallang utilities/lfields.kn
	./metallang build utilities/lfields.kn --io --opt --no-solver -o $@

build/lfields.arm: metallang-cross utilities/lfields.kn
	./metallang-cross build utilities/lfields.kn --io --opt --no-solver --target aarch64 -o $@

fields-test: build/lfields build/lfields.arm
	python3 -B tests/fields.py build/lfields --large
	python3 -B tests/fields.py build/lfields.arm --emulate --large

.PHONY: utilities fs-test fs-catalog
utilities: build/lgrep build/lfields build/ljson build/lls build/lfind build/ldu build/lfetch

.PHONY: ldu ldu-test
ldu: build/ldu

build/ldu: utilities/ldu.pig metallang
	./metallang build $< --io --workers --opt --no-solver -o $@

build/ldu.arm: utilities/ldu.pig metallang-cross
	./metallang-cross build $< --io --workers --opt --no-solver --target aarch64 -o $@

ldu-test: build/ldu build/ldu.arm
	python3 -B tests/ldu.py

build/lfind build/lfind.arm: TASK_FLAGS = --workers

build/lls build/lfind: build/%: utilities/%.kn kern
	./kern build $< --io $(TASK_FLAGS) --no-solver -o $@

build/lls.arm build/lfind.arm: build/%.arm: utilities/%.kn kern-cross
	./kern-cross build $< --io $(TASK_FLAGS) --target aarch64 --no-solver -o $@

fs-test: ldu-test build/lls build/lfind build/lls.arm build/lfind.arm
	python3 tests/task_fs.py
	python3 tests/lls.py build/lls --full
	python3 tests/lls.py build/lls.arm --full --emulate
	python3 tests/lfind.py build/lfind --full
	python3 tests/lfind.py build/lfind.arm --full --emulate
	python3 -B tests/streaming.py lfind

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
fmt: build/metalfmt

build/metalfmt build/metallangfmt build/slopfmt build/kernfmt &: native/fmt/fmt.s
	mkdir -p build
	as --64 $< -o build/fmt.o
	ld -z noexecstack build/fmt.o -o build/metalfmt
	ln -f build/metalfmt build/metallangfmt
	ln -f build/metallangfmt build/slopfmt
	ln -f build/metallangfmt build/kernfmt

format-test: build/kernfmt kern kern-cross
	python3 tests/format.py
	python3 -B tests/short.py

agent-controls:
	python3 -B -m unittest discover -s evaluation/agents
	python3 -B -m evaluation.agents control

foundations: kern kern-cross
	python3 -B tests/foundations.py

build/metal-locate build/metallang-locate build/slop-locate build/kern-locate &: native/locate/locate.s src/crc.inc
	mkdir -p build
	as --64 $< -o build/locate.o
	ld -z noexecstack build/locate.o -o build/metal-locate
	ln -f build/metal-locate build/metallang-locate
	ln -f build/metallang-locate build/slop-locate
	ln -f build/metallang-locate build/kern-locate

.PHONY: debug-test debugger-test utility-proofs
debug-test: kern kern-cross build/kern-locate
	python3 tests/locate.py build/kern-locate --full
	python3 tests/debug.py
	python3 -B tests/editor.py

debugger-test: kern-cross build/kern-locate
	python3 -B tests/debugger.py x86_64 build/debug/x86_64 --export --run
	python3 -B tests/debugger.py aarch64 build/debug/aarch64 --export --emulate

utility-proofs: kern kern-cross build/kern-frame build/kern-mirror build/kern-leaf build/kern-head
	python3 -B tests/search_proofs.py
	python3 -B tests/parallel_proofs.py
	python3 -B tests/listing_proofs.py
	python3 -B tests/traversal_proofs.py
	python3 -B tests/transfer.py
	python3 -B tests/framing_proofs.py
	python3 -B tests/secret_proofs.py

# Optional optimizing backend for statically linked stream tasks.
.PHONY: stream-object stream-object-test
stream-object: metallang-cross
	python3 -B native/aot/build.py "$(SOURCE)" --target "$(TARGET)" -o "$(OUTPUT)"
stream-object-test: metallang-cross
	python3 -B tests/stream_object.py

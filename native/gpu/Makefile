# Run from the repository root. The hand-authored image needs only binutils.
OUT ?= build/gpu
.PHONY: all inspect check physical
all: $(OUT)/direct.cubin $(OUT)/device.cubin $(OUT)/host

$(OUT):
	mkdir -p $@

$(OUT)/direct.cubin: native/gpu/add-sm89.s | $(OUT)
	as --64 $< -o $(OUT)/add.o
	objcopy -O binary -j .rodata $(OUT)/add.o $@

$(OUT)/device.cubin: native/gpu/kernels.ptx | $(OUT)
	ptxas -arch=sm_89 $< -o $@

$(OUT)/host: native/gpu/host.s | $(OUT)
	as --64 $< -o $(OUT)/host.o
	ld -pie -z noexecstack -z relro -z now --dynamic-linker /lib64/ld-linux-x86-64.so.2 -o $@ $(OUT)/host.o -lcuda -lc

inspect: all
	@set -e; for name in direct device; do \
	  cuobjdump -sass $(OUT)/$$name.cubin > $(OUT)/$$name.sass; \
	  nvdisasm $(OUT)/$$name.cubin > $(OUT)/$$name.dis; \
	  cuobjdump -res-usage $(OUT)/$$name.cubin > $(OUT)/$$name.resources; \
	done

check: inspect
	python3 evaluation/gpu/test_native.py $(OUT)

physical:
	python3 evaluation/gpu/native.py

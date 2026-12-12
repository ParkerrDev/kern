"""Private CPU-only process for the host ABI controls. No device calls."""
import ctypes as c
import os
from pathlib import Path
import sys
import traceback

import numpy as np

# Only the temporary test process loads these locally bound call sites.
# The production host and the vendor driver are absent from this process.
U64 = c.c_uint64
BASE = 0x123456780000
LIMIT = 1 << 20
NAMES = ("vector_add", "bounded_reduction", "prefix_scan", "add_offsets", "tiled_matmul")


def require(test, detail):
    if not test:
        raise AssertionError(detail)


def put(address, value, size=8):
    c.memmove(address, int(value).to_bytes(size, "little"), size)


def get(address, size=8):
    return int.from_bytes(c.string_at(address, size), "little")


def marker(text):
    os.write(2, f"CPU_ONLY {text}\n".encode())


def call(name, arity):
    def register(func):
        func.driver_abi = name, arity
        return func
    return register


class Model:
    def __init__(self, image, direct, fault):
        self.image = image
        self.direct = direct
        self.fault = fault
        self.live = []
        self.arena = np.zeros(3 * LIMIT + 9000, dtype=np.int32)
        self.pending = False
        self.functions = []
        self.group = []

    def view(self, address, length):
        offset = (address - BASE) // 4
        require(address % 4 == 0 and 0 <= offset and 0 < length <= LIMIT,
                ("invalid address or count", address, length))
        plane = offset // LIMIT
        end = (plane+1)*LIMIT if plane < 3 else len(self.arena)
        require(offset + length <= end, ("plane overrun", address, length))
        return self.arena[offset:offset+length]

    @call("cuInit", 1)
    def initialize(self, flags):
        marker("entered")
        require(flags == 0, flags)

    @call("cuDeviceGet", 2)
    def device(self, ptr, index):
        require(index == 0, index)
        put(ptr, 3, 4)

    @call("cuDeviceGetName", 3)
    def name(self, ptr, size, gpu):
        require(size == 256 and gpu == 3, (size, gpu))
        c.memmove(ptr, b"CPU_ONLY\0", 9)

    @call("cuDeviceGetAttribute", 3)
    def attribute(self, ptr, key, gpu):
        require(gpu == 3, gpu)
        put(ptr, {75: 8, 76: 0 if self.fault == "arch" else 9}[key], 4)

    @call("cuDevicePrimaryCtxRetain", 2)
    def retain(self, ptr, gpu):
        require(gpu == 3 and not self.live, gpu)
        self.live.append("context")
        put(ptr, 5)

    @call("cuDevicePrimaryCtxRelease_v2", 1)
    def release(self, gpu):
        require(gpu == 3 and self.live == ["context"], self.live)
        self.live.pop()
        marker("released")
        return int(self.fault == "release")

    @call("cuCtxSetCurrent", 1)
    def context(self, ptr):
        require(ptr in (0, 5), ptr)

    @call("cuMemGetInfo_v2", 2)
    def info(self, free, total):
        put(free, 1 if self.fault == "headroom" else 1 << 28)
        put(total, 1 << 29)

    @call("cuModuleLoadData", 2)
    def load(self, ptr, data):
        require(c.string_at(data, len(self.image)) == self.image, "submitted bytes")
        if self.fault == "load":
            return 1
        put(ptr, 6)
        self.live.append("module")

    @call("cuModuleUnload", 1)
    def unload(self, handle):
        require(handle == 6 and self.live.pop() == "module", handle)
        return int(self.fault == "unload")

    @call("cuMemAlloc_v2", 2)
    def allocate(self, ptr, size):
        require(size == self.arena.nbytes, size)
        if self.fault == "allocation":
            return 1
        self.live.append("memory")
        put(ptr, BASE)

    @call("cuMemFree_v2", 1)
    def free(self, ptr):
        require(not self.pending and ptr == BASE and self.live.pop() == "memory", ptr)
        return int(self.fault == "free")

    @call("cuModuleGetFunction", 3)
    def lookup(self, ptr, handle, raw_name):
        name = c.string_at(raw_name).decode()
        require(handle == 6 and name == NAMES[len(self.functions)], name)
        self.functions.append(name)
        put(ptr, NAMES.index(name) + 1)

    @call("cuFuncGetAttribute", 3)
    def resources(self, ptr, key, fn):
        require(1 <= fn <= len(self.functions), fn)
        put(ptr, {6: 80 if self.fault == "binary" else 89, 1: 4, 3: 8, 4: 12}[key], 4)

    @call("cuMemcpyHtoD_v2", 3)
    def upload(self, dst, src, size):
        require(size % 4 == 0 and dst in (BASE, BASE+LIMIT*4), (size, dst))
        require(self.functions == list(NAMES[:1] if self.direct else NAMES), self.functions)
        self.view(dst, size//4)[:] = np.frombuffer(c.string_at(src, size), dtype="<i4")
        self.pending = True

    @call("cuMemcpyDtoH_v2", 3)
    def download(self, dst, src, size):
        require(not self.pending and size % 4 == 0 and src == BASE+LIMIT*8, (src, size))
        c.memmove(dst, self.view(src, size//4).tobytes(), size)

    @call("cuMemsetD32_v2", 3)
    def fill(self, dst, value, n):
        require(value == 0xa5a5a5a5 and dst == BASE+LIMIT*8, (dst, value))
        self.view(dst, n).view(np.uint32)[:] = value

    @call("cuCtxSynchronize", 0)
    def synchronize(self):
        if self.fault == "sync":
            self.fault = ""
            return 1
        self.pending = False
        marker("launches " + "".join(map(str, self.group)))
        self.group.clear()

    @call("cuGetErrorName", 2)
    def error(self, code, ptr):
        return 1

    @call("cuLaunchKernel", 11)
    def launch(self, fn, x, y, z, bx, by, bz, shared, stream, args, extra):
        require(self.pending and z == bz == 1 and shared == stream == extra == 0,
                (fn, x, y, z, bx, by, bz, shared, stream, extra))
        require(1 <= fn <= len(self.functions), fn)
        if self.fault == "launch":
            return 1
        self.group.append(fn)
        pointers = 2 if fn in (2, 4) else 3
        values = [get(get(args + 8*i)) for i in range(pointers)]
        n = get(get(args + 8*pointers), 4)
        if fn == 5:
            require(x == y == n//16 and bx == by == 16 and n in (32, 256, 1024), n)
            a, b, d = [self.view(v, n*n).reshape(n, n) for v in values]
            # Every integer product and sum is exact in binary64 at these bounds.
            d[:] = a.astype(np.float64) @ b.astype(np.float64)
            return
        require(y == by == 1 and bx == 256 and x == (n+255)//256, (x, y, bx, by))
        if fn == 1:
            a, b, dst = [self.view(v, n) for v in values]
            dst[:] = a+b
        elif fn == 2:
            a, dst = values
            self.view(dst, x)[:] = np.add.reduceat(self.view(a, n), np.arange(0, n, 256))
        elif fn == 3:
            a, dst, totals = values
            prefix = self.view(a, n).cumsum()
            ends = prefix[np.minimum(np.arange(1, x+1)*256, n)-1]
            self.view(totals, x)[:] = np.diff(ends, prepend=0)
            self.view(dst, n)[:] = prefix - np.repeat(np.r_[0, ends[:-1]], 256)[:n]
        else:
            dst, offsets = values
            require(x > 1, x)
            prefix = self.view(offsets, x-1)
            self.view(dst, n)[:] += np.repeat(np.r_[0, prefix], 256)[:n].astype(np.int32)


def bridge(fn, arity):
    def callback(*args):
        try:
            return fn(*args) or 0
        except BaseException:
            traceback.print_exc()
            os._exit(87)
    return c.CFUNCTYPE(c.c_int, *[U64]*arity)(callback)


def main():
    if os.environ.get("KERN_HOST_CONTROL") != "CPU_ONLY":
        raise SystemExit("Use test_host.py")
    obj = c.CDLL("./controls.so")
    obj.abi_slots.restype = c.POINTER(c.c_void_p)
    slots = obj.abi_slots()
    names = Path("names").read_text().splitlines()
    model = Model(Path(sys.argv[1]).read_bytes(), len(sys.argv) == 3, os.environ["FAULT"])
    hooks = {}
    for method in vars(Model).values():
        if hasattr(method, "driver_abi"):
            name, count = method.driver_abi
            hook = bridge(getattr(model, method.__name__), count)
            hooks[name] = hook
            slots[names.index(name)] = c.cast(hook, c.c_void_p).value
    require(set(hooks) == set(names), "driver interface drift")
    obj.abi_invoke.argtypes = [U64, c.c_char_p, c.c_char_p]
    # _start exits this isolated process using exit_group.
    obj.abi_invoke(len(sys.argv), sys.argv[1].encode(),
                   sys.argv[2].encode() if len(sys.argv) == 3 else None)


if __name__ == "__main__":
    main()

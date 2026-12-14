"""Bind the checked bridge bytes to executable sections and ARM feature probes."""
import struct

from .module_replay import CPUS, require
from .program_decode import signed


class Image:
    def __init__(self, data, cpu, crc, end):
        self.data = data
        self.cpu = cpu
        self.crc = crc
        self.start = crc["start"]
        self.end = end

    def fields(self, fmt, at):
        require(0 <= at <= len(self.data)-struct.calcsize("<"+fmt), "short stream host")
        return struct.unpack_from("<"+fmt, self.data, at)

    def name(self, table, size, index, text):
        return (0 <= index and index+len(text)+1 <= size and table+size <= len(self.data)
                and self.data.startswith(text+b"\0", table+index))

    def elf(self):
        require(self.data.startswith(b"\x7fELF\x02\x01\x01") and self.fields("H", 16) == (1,)
                and CPUS.get(self.fields("H", 18)[0]) == self.cpu, "wrong ELF bridge")
        table, = self.fields("Q", 40)
        stride, count = self.fields("HH", 58)
        require(stride == 64 and 1 <= count <= 64, "bad ELF section table")
        sections = [self.fields("IIQQQQIIQQ", table+i*stride) for i in range(count)]
        text = [i for i, (_, kind, flags, _, base, size, *_) in enumerate(sections)
                if kind == 1 and flags & 6 == 6 and base == self.start < self.end <= base+size <= len(self.data)]
        require(len(text) == 1, "stream code outside ELF text")
        symbols = [i for i, s in enumerate(sections) if s[1] == 2]
        require(len(symbols) == 1, "bad ELF symbols")
        _, _, _, _, sym, length, link, _, _, step = sections[symbols[0]]
        require(step == 24 and length % step == 0 and length <= 4096*step and
                link < count and sections[link][1] == 3, "bad ELF symbol table")
        strings, string_bytes = sections[link][4:6]
        names = [self.fields("IBBHQQ", sym+i) for i in range(0, length, step)]
        entries = [row for row in names if self.name(strings, string_bytes, row[0], b"kern_stream")]
        require(len(entries) == 1 and entries[0][1:5] == (16, 0, text[0], 0), "wrong ELF stream entry")
        relocs = [r for r in sections if r[7] == text[0] and r[1] in (4, 9)]
        if self.crc["selection"] != "getauxval":
            require(not relocs, "unexpected bridge relocation")
            return
        require(len(relocs) == 1, "missing or extra ARM checksum relocation")
        _, kind, _, _, base, size, link, _, _, step = relocs[0]
        require(kind == 4 and step == size == 24 and link == symbols[0], "bad ARM relocation table")
        pc, info, addend = self.fields("QQq", base)
        index = info >> 32
        require(info & 0xffffffff == 283 and index < len(names) and addend == 0 and
                self.start+pc == self.crc["probe"] == self.crc["target"], "wrong ARM probe relocation")
        require(names[index][1:5] == (16, 0, 0, 0) and
                self.name(strings, string_bytes, names[index][0], b"getauxval"),
                "wrong ARM feature symbol")

    def macho(self):
        machine = 0x1000007 if self.cpu == "x86_64" else 0x100000c
        require(self.fields("II", 0) == (0xfeedfacf, machine) and self.fields("I", 12) == (1,)
                and self.fields("II", 32) == (25, 152) and self.fields("I", 96) == (1,),
                "wrong Mach-O bridge")
        name, segment, addr, size, base, _, _, reloc, flags = self.fields("16s16sQQIIIII", 104)
        require(name.rstrip(b"\0") == b"__text" and segment.rstrip(b"\0") == b"__TEXT" and
                flags & 0x80000000 and not reloc and base == self.start < self.end <= base+size <= len(self.data),
                "stream code outside Mach-O text")
        ncmd, total = self.fields("II", 16)
        require(1 <= ncmd <= 32 and 32+total <= base, "bad Mach-O load commands")
        pc, entries = 32, []
        for _ in range(ncmd):
            cmd, length = self.fields("II", pc)
            require(8 <= length <= 32+total-pc, "malformed Mach-O command")
            if cmd == 2:
                sym, count, strings, size = self.fields("IIII", pc+8)
                require(length == 24 and count <= 4096, "bad Mach-O symbol table")
                for i in range(count):
                    index, kind, sect, _, value = self.fields("IBBHQ", sym+16*i)
                    if self.name(strings, size, index, b"_kern_stream"):
                        entries.append((kind, sect, value))
            pc += length
        require(pc == 32+total and entries == [(15, 1, addr)], "wrong Mach-O stream entry")

    def pe(self):
        pe, = self.fields("I", 60)
        magic, machine, n = self.fields("4sHH", pe)
        require(self.data.startswith(b"MZ") and magic == b"PE\0\0" and 1 <= n <= 96 and
                machine == (0x8664 if self.cpu == "x86_64" else 0xaa64)
                and self.fields("H", pe+24) == (0x20b,), "wrong PE bridge")
        table = pe+24+self.fields("H", pe+20)[0]
        sections = [self.fields("8sIIII12xI", table+40*i) for i in range(n)]
        text = [(base, va, min(size, raw)) for name, size, va, raw, base, flags in sections
                if name.rstrip(b"\0") == b".text" and flags & 0x20000000 and
                base <= self.start < self.end <= base+min(size, raw) <= len(self.data)]
        require(len(text) == 1, "stream code outside PE text")
        if self.crc["selection"] == "IsProcessorFeaturePresent":
            self.pe_probe(pe+24, sections, *text[0])

    def pe_probe(self, header, sections, base, va, extent):
        # The BL target is a linker thunk. Resolve ADRP, LDR and BR to
        # the slot assigned to the feature query in the import table.
        target = self.crc["target"]
        require(base <= target <= base+extent-12 and (target-base) % 4 == 0, "bad ARM feature thunk")
        page, load, branch = self.fields("III", target)
        require(page & 0x9f00001f == 0x90000010 and load & 0xffc003ff == 0xf9400210
                and branch == 0xd61f0200, "bad ARM feature thunk code")
        delta = signed(((page >> 5 & 0x7ffff) << 2) | (page >> 29 & 3), 21)
        slot = ((va+target-base) // 4096 + delta)*4096 + (load >> 10 & 4095)*8

        def offset(rva, length):
            matches = [pos+rva-origin for _, size, origin, raw, pos, _ in sections
                       if origin <= rva and rva+length <= origin+min(raw, size) and pos+raw <= len(self.data)]
            require(len(matches) == 1, "invalid PE feature import range")
            return matches[0]

        directory, size = self.fields("II", header+120)
        require(self.fields("I", header+108)[0] >= 2 and 20 <= size <= 4096, "bad PE imports")
        entries, base = [], offset(directory, size)
        for i in range(size//20):
            lookup, _, _, name, address = self.fields("5I", base+20*i)
            if not name:
                break
            dll = offset(name, 1)
            if self.data[dll:dll+13].lower() != b"kernel32.dll\0":
                continue
            require(offset(name, 13) == dll, "truncated PE library name")
            for j in range(1024):
                rva, = self.fields("Q", offset(lookup+8*j, 8))
                if not rva:
                    break
                if address+8*j == slot:
                    require(self.fields("Q", offset(slot, 8))[0] == rva, "wrong PE import slot")
                    start = offset(rva+2, 26)
                    entries.append(self.data[start:start+26])
        require(entries == [b"IsProcessorFeaturePresent\0"], "wrong ARM feature import")

    def check(self, system):
        require((self.end-self.start) % (4 if self.cpu == "aarch64" else 1) == 0,
                "misaligned stream bridge")
        check = {"linux": self.elf, "macos": self.macho, "windows": self.pe}.get(system)
        require(check, "unknown bridge system")
        check()

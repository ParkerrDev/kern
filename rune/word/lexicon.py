"""Convert the checked ICU4X dictionary export to sorted UTF-8 for the task."""
from array import array
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run
import sys

EXPORT = "b2861de53de344eb092240157680c80194b8b4be2238d662a4cdd79153b0555c"


def chinese_japanese(data):
    # Walk the serialized ICU Char16Trie. A node with an intermediate
    # value is both a word and the beginning of longer entries.
    units = array("H", data)
    if sys.byteorder != "little":
        units.byteswap()

    def jump(pos, threshold, sentinel):
        lead = units[pos]
        if lead < threshold:
            return pos+1, lead
        if lead < sentinel:
            return pos+2, ((lead-threshold)<<16)+units[pos+1]
        return pos+3, (units[pos+1]<<16)+units[pos+2]

    stack = [(0, b"", 0)]
    while stack:
        pos, prefix, count = stack.pop()
        if count == 0:
            lead = units[pos]
            pos += 1
            if lead >= 64:
                yield prefix.decode("utf-16-le").encode()
                if lead >= 32768:
                    continue
                pos += (lead >= 0x4040)+(lead >= 0x7fc0)
                lead %= 64
            if lead >= 48:
                end = pos+lead-47
                stack.append((end, prefix+data[2*pos:2*end], 0))
                continue
            if lead == 0:
                lead = units[pos]
                pos += 1
            count = lead+1
        if count > 5:
            after, delta = jump(pos+1, 0xfc00, 0xffff)
            stack.append((after+delta, prefix, count//2))
            stack.append((after, prefix, count-count//2))
            continue
        for i in range(count):
            key = prefix+data[2*pos:2*pos+2]
            pos += 1
            if i+1 == count:
                stack.append((pos,key,0))
            elif units[pos] >= 32768:
                yield key.decode("utf-16-le").encode()
                tag = units[pos]%32768
                pos += 1+(tag >= 0x4000)+(tag >= 0x7fff)
            else:
                pos, delta = jump(pos,0x4000,0x7fff)
                stack.append((pos+delta,key,0))


def lexicon(exe):
    raw = run([exe],check=True,capture_output=True,timeout=60).stdout
    if sha256(raw).hexdigest() != EXPORT:
        raise ValueError("recheck the dictionary version and export")
    size, = unpack_from("<I",raw)
    entries = set(chinese_japanese(raw[4:4+size]))
    entries.update(raw[4+size:-1].split(b"\0"))
    if not all(0 < len(word) <= 256 and 0 not in word for word in entries):
        raise ValueError("invalid dictionary entry")
    return b"\0".join(sorted(entries))+b"\0"


if __name__ == "__main__":
    data = lexicon(sys.argv[1])
    Path(sys.argv[2]).write_bytes(data)
    print(data.count(0), "entries,", len(data), "bytes,", sha256(data).hexdigest())

"""Rebuild the two timed native images and check compact index fault controls."""
import json
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory

from evaluation.field_index.run import FLAGS, GROWING, HERE, ROOT, signature


def controls():
    # Distinct input keys with identical 18-bit hashes must remain distinct.
    inv = pow(11400714819323198485, -1, 2**64)
    keys = [((i*inv % 2**64) ^ 8).to_bytes(8, "little") for i in range(64)]
    chain = [k for k in keys if b"\t" not in k and b"\n" not in k]
    yield ("compare bytes", "cmpbytes(names,at,data,start,n)==0", "true", chain)

    # Revisit every key after multiple expansions, in reverse order.
    keys = [b"node-%06d" % i for i in range(4097)]
    yield ("saved hash", "shl(hash,24)+used", "shl(tag,24)+used", keys)
    yield ("home", "let hash=shr(cuts[i],24)", "let hash=shr(cuts[i],25)", keys)
    yield ("key id", "shl(bit(hash,16383),18)+i", "shl(bit(hash,16383),18)+i-1", keys)
    yield ("tag", "shl(bit(hash,16383),18)+i", "shl(bit(hash,8191),18)+i", keys)
    yield ("offset", "bit(cuts[key+1],16777215)", "bit(cuts[key+1],8388607)",
           [b"x"*(8*1024*1024), b""])


def compile_image(work, name, source):
    src = work/(name+".kn")
    src.write_bytes(source)
    exe = work/name
    run([ROOT/"kern", "build", src, *FLAGS, "-o", exe], check=True, timeout=20)
    return exe


def check(work):
    pins = json.loads((HERE/"compact1.json").read_text())["pins"]
    previous = check_output(["git", "show", GROWING+":utilities/lfields.kn"], cwd=ROOT)
    source = (ROOT/"utilities/lfields.kn").read_bytes()
    for name, key, data in (("old", "previous", previous), ("metal", "source", source)):
        exe = compile_image(work, name, data)
        if signature(data) != pins[key] or signature(exe.read_bytes()) != pins[name]:
            raise ValueError(f"{name} differs from the measured program")
    for label, find, change, keys in controls():
        if source.count(find.encode()) != 1:
            raise ValueError(f"ambiguous mutation for {label}")
        altered = compile_image(work, "changed", source.replace(find.encode(), change.encode()))
        raw = b"\n".join(keys+keys[::-1])
        expected = b"".join(k+b"\t2\n" for k in keys)
        for program in (work/"metal", altered):
            result = run([program, "count", "1"], input=raw, capture_output=True, timeout=15)
            if result.returncode not in (0, 2):
                raise ValueError(f"unexpected exit for {label}")
            valid = result.returncode == 0 and not result.stderr and result.stdout == expected
            if valid != (program != altered):
                raise ValueError(f"unexpected result for {label}")
        print("detected", label)


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT/"build") as folder:
        check(Path(folder))

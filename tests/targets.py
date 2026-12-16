"""Build both ISAs once, then run the exact images on their respective hosts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

LOW = -(2**63)
HIGH = 2**63 - 1
EDGE = [LOW, LOW+1, -257, -9, -7, -1, 0, 1, 2, 3, 4, 7, 99, 100, 101, 255, HIGH]
ROOT = Path("build/targets")
TARGETS = {"x86_64": 62, "aarch64": 183}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def cases():
    def example(name):
        return Path(f"examples/{name}.kn").read_text()
    def one(f):
        return [([str(v)], 0, f"{f(v)}\n") for v in EDGE]
    def single(args, result):
        return [([str(arg) for arg in args], 0, f"{result}\n")]
    invalid = [[], [""], ["1", "2"], ["-"], [" "], ["0x2"], ["+1"],
               [str(HIGH+1)], [str(LOW-1)], ["7"*500], ["1a"]]
    yield "echo", "fn main(x)=x", one(int) + [(args, 64, "") for args in invalid] + [
        (["-0"], 0, "0\n"), (["0"*80+"7"], 0, "7\n")]
    yield "clamp", example("clamp"), one(lambda x: max(0, min(100, x)))
    yield "array", example("array"), one(lambda x: (x+1)**2 if 0 <= x < 4 else 0)
    yield "odd", example("odd"), one(lambda x: (2*x+1-LOW) % (2**64)+LOW)
    yield "guarded", "fn main(x)=if x<0 || x>=4 {0} else {let a=[1,4,9,16]; a[x]}", one(
        lambda x: (x+1)**2 if 0 <= x < 4 else 0)
    yield "same_value", "fn main(x)={let y=x; if x!=0 {x/y+y%x} else {x-y}}", one(lambda x: int(x != 0))
    yield "square_div", "fn main(x)={let a=clamp(x,-3037000499,3037000499); if a!=0 {100/(a*a)} else {0}}", one(
        lambda x: 100//(x*x) if x else 0)
    yield "product_div", ("fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
                          "if a!=0 && b!=0 {100/(a*b)} else {0}}"), [
        ([str(a), str(b)], 0, f"{(100//abs(a*b)) * (-1 if a*b < 0 else 1) if a*b else 0}\n")
        for a in (-100, -2, -1, 0, 1, 100) for b in (-100, -1, 0, 1, 3, 100)]
    def signed_unit(x, y):
        if x in (0, -1) or y in (0, 1):
            return 0
        return abs(LOW)//abs(x*y) * (-1 if x*y < 0 else 1)
    yield "unit_div", ("fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
                       "if a!=0 && b!=0 && a!=-1 && b!=1 {-9223372036854775808/(-(a*b))} else {0}}"), [
        ([str(a), str(b)], 0, f"{signed_unit(a, b)}\n")
        for a in (-100, -2, -1, 0, 1, 100) for b in (-100, -1, 0, 1, 3, 100)]
    yield "diff_div", ("fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
                       "if a!=b {100/(a-b)} else {0}}"), [
        ([str(a), str(b)], 0, f"{(100//abs(a-b)) * (-1 if a < b else 1) if a != b else 0}\n")
        for a in (-100, -2, -1, 0, 1, 100) for b in (-100, -1, 0, 1, 3, 100)]
    yield "chain_gap", ("fn main(x,y,z)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
                        "let c=clamp(z,-100,100); if a<b<c {-9223372036854775808/(a-c)} else {0}}"), [
        ([str(a), str(b), str(c)], 0, f"{abs(LOW)//(c-a) if a<b<c else 0}\n")
        for a in (-100, -1, 0, 1, 100) for b in (-1, 0, 1) for c in (-100, -1, 0, 1, 100)]
    yield "translated", ("fn main(x,y,z)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
                         "let c=clamp(z,-100,100); if a==b && b!=c {100/(a-c-0)} else {0}}"), [
        ([str(a), str(b), str(c)], 0, f"{int(100/(a-c)) if a == b and b != c else 0}\n")
        for a in (-100, -1, 0, 1, 100) for b in (-1, 0, 1) for c in (-100, -1, 0, 1, 100)]
    yield "call_bounds", ("fn byte(x)=clamp(x,0,255) fn pack(x,y)=byte(x)+256*byte(y) "
                          "fn main(x)=65536*pack(x,255)+pack(255,x)"), one(
        lambda x: 0xff0000ff + 0x10100*max(0, min(255, x)))
    values = [0, *([-2, 4]*47), 0]
    blocks = ("list v{" + " ".join(map(str, values)) + "} "
              "fn a(i)=v[clamp(i,0,80)] fn b(i)=v[clamp(i,0,81)] "
              "fn c(i)=v[clamp(i,0,95)] fn main(i)=-9223372036854775808/v[clamp(i,1,94)]")
    yield "block_div", blocks, [
        ([str(i)], 0, f"{LOW//values[max(1, min(i, 94))]}\n") for i in [LOW, *range(96), HIGH]]
    yield "sum_guard", f"fn main(x,y)=if x>=0 && y>=0 && y<={HIGH}-x {{x+y}} else {{0}}", [
        ([str(x), str(y)], 0, f"{x+y if min(x,y)>=0 and x+y<=HIGH else 0}\n")
        for x in (LOW, -1, 0, 1, HIGH-1, HIGH) for y in (LOW, -1, 0, 1, 2, HIGH)]
    yield "column_div", ("list v{0 -2 3 0} fn main(i)=-9223372036854775808/v[clamp(i,1,2)]"), one(
        lambda i: 2**62 if i <= 1 else -(2**63//3))
    yield "chain_div", "fn main(x)=int(0<x<10/x)", one(lambda x: int(0 < x < 10//x))
    yield "or_index", "fn main(x)={let a=[2,4,8]; int(x<0 || x>=3 || a[x]==4)}", one(
        lambda x: int(x < 0 or x >= 3 or x == 1))
    yield "packet", example("packet"), one(lambda n: 22*n-10 if 1 <= n <= 4 else -1)
    yield "sum", example("sum"), single([], 5050)
    yield "parallel", example("parallel"), [
        ([str(x), str(y)], 0, f"{int(0 <= x < 100 and 0 <= y < 100)}\n")
        for x in (LOW, -1, 0, 99, 100, HIGH) for y in (-1, 0, 99, 100)]
    yield "sensors", example("sensors"), sum([
        single([a,b,c], sorted([a,b,c])[1]) for a,b,c in (
            (4,1,2), (LOW, HIGH, 0), (HIGH, HIGH, LOW), (0, LOW, LOW))], [])
    yield "anomaly", example("anomaly"), (
        single([1,2,3,5], 0) + single([1,2,3,6], 1) + single([1,2,3,HIGH], -1))
    quotient = lambda x: abs(x)//7 * (-1 if x >= 0 else 1)
    yield "quotient", "fn main(x)=x / -7", one(quotient)
    yield "remainder", "fn main(x)=x % -7", one(lambda x: x+7*quotient(x))
    yield "short", "fn main(x)=if !(x==0 || 10/x==0) {10/x} else {0}", one(
        lambda x: 0 if not x else (10//abs(x)) * (1 if x > 0 else -1))
    for name, op in (("split_quotient", "/"), ("split_remainder", "%")):
        rows = []
        for x in (LOW, LOW+1, -7, 0, 7, HIGH):
            for d in (LOW, -7, -2, -1, 0, 1, 2, HIGH):
                result = 7
                if d not in (-1, 0):
                    q = abs(x)//abs(d) * (-1 if (x < 0) != (d < 0) else 1)
                    result = q if op == "/" else x-q*d
                rows.extend(single([x, d], result))
        yield name, f"fn main(x,d)=if !(d==0 || d==-1) {{x{op}d}} else {{7}}", rows
    yield "negate", f"fn main(x)=if x!={LOW} {{-x}} else {{{HIGH}}}", one(
        lambda x: -x if x != LOW else HIGH)
    yield "literals", f"fn main(x)=if x==0 {{{LOW}}} else {{{HIGH}}}", one(
        lambda x: LOW if not x else HIGH)
    # Ensure the runtime finds the image base across multiple page boundaries.
    values = ",".join(map(str, range(256)))
    yield "full", f"fn main(x)={{let v=[{values}];v[min(255,max(x,0))]}}", one(
        lambda x: min(255, max(x, 0)))
    names = [f"a{i}" for i in range(32)]
    expr = names[0]
    for name in names[1:]:
        expr = f"max({expr},{name})"
    args = ",".join(names)
    yield "arity", f"fn f({args})={expr} fn main({args})=f({args})", single(range(32),31)
    yield "raw", None, single([21], 43) + single([-1], -1)


def build():
    for target, machine in TARGETS.items():
        folder = ROOT / target
        folder.mkdir(parents=True, exist_ok=True)
        manifest = {}
        flags = ["--target", target]
        for name, text, _ in cases():
            source = folder / f"{name}.kn"
            binary = folder / name
            opts = []
            if name in ("guarded", "odd", "chain_div", "or_index", "short", "same_value",
                        "square_div", "product_div", "unit_div", "diff_div", "chain_gap",
                        "translated", "call_bounds", "column_div", "block_div", "sum_guard",
                        "split_quotient", "split_remainder"):
                opts = ["--no-solver"]
            if name == "parallel":
                opts = ["--parallel"]
            if name == "raw":
                text = Path("examples/raw-arm.kn" if machine == 183 else "examples/raw.kn").read_text()
                opts = ["--raw"]
            if name in ("clamp", "sensors", "anomaly"):
                laws = "laws" if name == "clamp" else name + ".laws"
                opts = ["--strict", "--laws", f"examples/{laws}.kn"]
            source.write_text(text)
            command = ["build", source, *opts, "-o", binary]
            subprocess.run(["./kern-cross", *command, *flags], check=True, timeout=15)
            image = binary.read_bytes()
            require(image[:4] == b"\x7fELF" and int.from_bytes(image[18:20], "little") == machine, name)
            subprocess.run(["./kern", "audit", binary], check=True, capture_output=True)
            if machine == 62:
                entry = int.from_bytes(image[24:32], "little")
                rel = int.from_bytes(image[entry+3:entry+7], "little", signed=True)
                require(image[entry:entry+3] == b"\x48\x8d\x35" and entry+7+rel == 0,
                        f"wrong checksum base in {name}")
                subprocess.run(["./kern", *command], check=True, timeout=15)
                require(binary.read_bytes() == image, f"host emitter mismatch in {name}")
            manifest[name] = {"elf": sha(image), "source": sha(text.encode()), "size": len(image)}
        (folder / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")

    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "negative.kn"
        for text, options, diag in [
            ("fn main(x)=x+1", [], "E30"),
            ("fn main(x,y,z)=if x<y<z {z-x} else {0}", [], "E30"),
            ("fn main(x,y)=if x>y {x-y} else {0}", [], "E30"),
            ("fn main(x)={let a=clamp(x,-5,5); 100/(a*a)}", [], "E31"),
            ("fn main(x,y)={let a=clamp(x,-5,5); let b=clamp(y,-5,5); "
             "if a!=0 && b!=0 {-9223372036854775808/(a*b)} else {0}}", [], "E30"),
            ("fn main(x)={let a=[0];a[x]}", [], "E20"),
            ('raw fn main()=asm(0) "inc rax"', ["--raw"], "E60"),
            ('raw fn main()=bytes(0) "90"', ["--raw"], "E64"),
            ('raw fn main()=bytes(0) "00040091"', [], "E62")]:
            source.write_text(text)
            result = subprocess.run(["./kern-cross", "check", source, "--target", "aarch64",
                                     *options], capture_output=True, timeout=10)
            require(result.returncode == 1 and diag.encode() in result.stderr, (text, result))


def run(target, emulate):
    require(platform.system() == "Linux", "Linux required")
    require((emulate and target == "aarch64") or platform.machine() == target, "wrong host ISA")
    prefix = ["qemu-aarch64-static"] if emulate else []
    folder = ROOT / target
    data = (folder / "manifest.json").read_bytes()
    manifest = json.loads(data)
    results = []
    for name, _, trials in cases():
        program = folder / name
        image = program.read_bytes()
        require(sha(image) == manifest[name]["elf"], f"changed image: {program}")
        program.chmod(0o700)
        for args, status, out in trials:
            proc = subprocess.run([*prefix, program, *args], capture_output=True, timeout=5)
            require((proc.returncode, proc.stdout, proc.stderr) == (status, out.encode(), b""),
                    (name, args, proc, status, out))
            results.append([name, args, status, out])
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        damaged = Path(tmp) / "corrupt"
        data_bytes = bytearray((folder / "full").read_bytes())
        data_bytes[180] ^= 1
        damaged.write_bytes(data_bytes)
        damaged.chmod(0o700)
        proc = subprocess.run([*prefix, damaged, "1"], capture_output=True, timeout=5)
        require(proc.returncode == 65 and not proc.stdout, "CRC failed open")
        results.append(["full-bit-flip", ["1"], 65, ""])
    with open("/dev/full", "wb") as output:
        proc = subprocess.run([*prefix, folder / "echo", "1"], stdout=output, timeout=5)
        require(proc.returncode == 1, "missed output failure")
        results.append(["echo-output-failure", ["1"], 1, ""])
    report = {"host": platform.machine(), "kernel": os.uname().release, "target": target,
              "emulated": emulate, "manifest_sha256": sha(data), "scope": "public-development",
              "count": len(results), "cases": results}
    (folder / "run.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print(target, "emulated" if emulate else "native", len(results), "checks", sha(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--run", choices=TARGETS)
    parser.add_argument("--emulate", action="store_true")
    options = parser.parse_args()
    if not (options.build or options.run):
        parser.error("specify --build or --run TARGET")
    if options.build:
        build()
    if options.run:
        run(options.run, options.emulate)

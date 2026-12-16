"""Check narrow byte arithmetic, relocated bounds exits and outer traps."""
import operator
import subprocess
from pathlib import Path
import tempfile

from call_registers import replay_model
from loop_registers import HIGH, LOW, TRAP, compile_pair, execute, require


def program(expr, index=0, pad=0):
    locals_ = "".join(f"var k{i}=0;" for i in range(pad))
    uses = "".join(f"+k{i}" for i in range(pad))
    return f"""task {{
      buf data[256];
      proc f(n) {{
        {locals_}
        var j=n;
        while j<n+1 {{ return ({expr}){uses}; }}
        return 0;
      }}
      proc main() {{
        if read(0,data,0,256)!=256 {{ return 1; }}
        var i={index};
        while i<{max(256,index+1)} {{
          number(1,f(i)); byte(1,10);
          i+=1;
        }}
        return 0;
      }}
    }}"""


def check(work, expr, expected, **args):
    images = compile_pair(work, "x86_64", program(expr, **args), profiles=True)
    execute(images, [], expected, bytes(range(256)))
    return images[-1].read_bytes()



def frames(work):
    """Exercise the complete frame shapes, including statement exits."""
    template = """task {
      words a[3];
      words b[3];
      buf data[3];
      proc main() {
        var i=INDEX;
        var j=2;
        a[1]=VALUE;
        b[1]=9;
        data[1]=255;
        if data[1]!=255 || b[1]!=9 { return 1; }
        byte(1,65);
        BODY
        say(a[1]);
        say(a[j]);
        return 0;
      }
    }"""
    store = bytes.fromhex("49898cc7")
    word = bytes.fromhex("498b8ccf")
    byte = bytes.fromhex("410fb68c0f")

    def run(body, expected, marker=None, value=17, index=1):
        source = template.replace("INDEX", str(index)).replace("VALUE", str(value)).replace("BODY", body)
        images = compile_pair(work, "x86_64", source, profiles=True)
        for image in images:
            raw = image.read_bytes()
            if marker:
                require((marker in raw) == (image == images[-1]), (image, body))
            else:
                require(store not in raw, ("unexpected update", body))
            result = subprocess.run([image], capture_output=True, timeout=5)
            want = (2, b"A", TRAP) if expected is None else (0, b"A"+expected, b"")
            require((result.returncode, result.stdout, result.stderr) == want, (image, body, result))

    for op, fn in (("+", operator.add), ("-", operator.sub)):
        for k in (1, 7, 127):
            run(f"a[i]=a[i]{op}{k};", f"{fn(17,k)}\n0\n".encode(), store)
        run(f"a[i]=a[i]{op}1;", None, store, HIGH if op == "+" else LOW)
    for index in (-1, 3, HIGH, LOW):
        run("a[i]=a[i]+1;", None, store, index=index)
        run("say(42-a[i]);", None, word, index=index)
        run("say(42-(data[i]-53));", None, byte, index=index)
    for body, expected in (("a[j]=a[i]+1;", b"17\n18\n"), ("a[i]=b[i]+1;", b"10\n0\n"),
                           ("a[i]=a[i]*2;", b"34\n0\n"), ("a[i]=a[i]+128;", b"145\n0\n"),
                           ("a[i]=a[i]+j;", b"19\n0\n"), ("data[i]=data[i]+1;", None)):
        run(body, expected)
    for expr, result, marker in (("100-a[i]", 83, word), ("100/a[i]", 5, word),
                                 ("100%a[i]", 15, word), ("100*data[i]", 25500, byte),
                                 ("100-(data[i]-53)", -102, byte), ("100+(data[i]+127)", 482, byte)):
        run(f"say({expr});", f"{result}\n17\n0\n".encode(), marker)
    run(f"say({HIGH}+a[i]);", None, word)
    run(f"say({LOW}-(data[i]-53));", None, byte)
    run("say(5/(data[i]-1));", b"0\n17\n0\n", byte)


def tables(work):
    # All indices, both word types of the source language, plus a loan.
    for capacity in (255, 256, 257):
        for unsigned in (False, True):
            sort, val = (":u64", "u64(i)") if unsigned else ("", "i")
            source = f"""task {{
              buf data[258]; words w{sort}[{capacity}];
              proc main() {{
                if read(0,data,0,256)!=256 {{ return 1; }}
                var i=0;
                borrow view=data {{
                  while i<256 {{
                    w[view[i]]={val};
                    say(w[view[i]]);
                    say(w[255-i]);
                    i+=1;
                  }}
                }}
                return 0;
              }}
            }}"""
            images = compile_pair(work, "x86_64", source, profiles=True)
            # A reversed permutation catches accidentally using i itself.
            packet = bytes(reversed(range(256)))
            for exe in images:
                p = subprocess.run([exe], input=packet, capture_output=True, timeout=5)
                expected = (2, b"", TRAP) if capacity < 256 else (
                    0, b"".join(f"{i}\n".encode() for i in range(256) for _ in range(2)), b"")
                require((p.returncode, p.stdout, p.stderr) == expected, (exe, capacity, unsigned))
                data = exe.read_bytes()
                full = exe == images[-1] and capacity >= 256
                tail = capacity.to_bytes(4, "little") + b"\x0f\x83"
                # The independent 255-i read always retains its guard.
                require(data.count(b"\x48\x3d"+tail) == 2-int(full), (capacity, unsigned, exe))
                require(data.count(b"\x48\x81\xf9"+tail) == 1-int(full), (capacity, unsigned, exe))
    for body, status, output in (
        ("w[data[0]]=effect(); say(w[255]); say(w[0]);", 0, b"A37\n0\n"),
        ("w[data[1]]=effect();", 2, b""),
        ("w[data[0]+1]=effect();", 2, b"A"),
        ("w[-data[0]]=effect();", 2, b"A"),
        ("w[data[0]]=effect()+9223372036854775807;", 2, b"A"),
        ("say(w[data[0]+1]);", 2, b""),
        ("say(w[data[0]*2]);", 2, b""),
        ("say(w[-data[0]]);", 2, b""),
        ("say(w[data[1]]);", 2, b""),
        ("w[data[0]]=w[data[0]]+7; say(w[255]);", 0, b"7\n"),
    ):
        helper = "proc effect() { byte(1,65); data[0]=0; return 37; }" if "effect()" in body else ""
        source = f"""task {{
          buf data[1]; words w[256];
          {helper}
          proc main() {{ data[0]=255; {body} return w[1]; }}
        }}"""
        for exe in compile_pair(work, "x86_64", source, profiles=True):
            p = subprocess.run([exe], capture_output=True, timeout=5)
            expected = status, output, TRAP if status else b""
            require((p.returncode, p.stdout, p.stderr) == expected, (body, exe, p))


def accumulators(work):
    from checked_choice import REGISTERS

    def source(dst, idx, symbol, value=7, index=3, after=""):
        slots = [0]*10
        slots[dst], slots[idx] = value, "n"
        decl = "".join(f"var v{i}={v};" for i,v in enumerate(slots))
        intact = "".join(f"if v{i}!={v} {{return 41;}}" for i,v in enumerate(slots) if i != dst)
        return f"""task {{
          buf data[8];
          proc f(n) {{
            {decl}
            while n!=42 {{
              v{dst} {symbol}= data[v{idx}];
              {after}
              {intact}
              return v{dst};
            }}
            return 0;
          }}
          proc main() {{data[3]=255; say(f({index})); return 0;}}
        }}"""

    for dst, reg in enumerate(REGISTERS):
        for idx in range(10):
            for symbol, op, opcode in (("+", operator.add, 1), ("-", operator.sub, 41)):
                text = source(dst, idx, symbol)
                images = compile_pair(work, "x86_64", text, profiles=True)
                execute(images, [], f"{op(3 if dst == idx else 7,255)}\n".encode())
                update = bytes((0x48+reg//8, opcode, 0xc0+reg%8, 15, 128))
                raw = images[-1].read_bytes()
                require(update in raw, (dst, idx, symbol))
                end = raw.index(update)+9
                guard = end-31
                target = lambda at: at+int.from_bytes(raw[at-4:at], "little", signed=True)
                require(raw[guard+7:guard+9] == b"\x0f\x83" and
                        target(guard+13) == target(end), (dst, idx, symbol, "trap"))
    for body in (source(0, 1, "+", HIGH), source(8, 9, "-", LOW),
                 source(3, 7, "-", index=-1), source(1, 2, "+", index=8),
                 source(7, 7, "+", after="data[v7]=1;")):
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            execute(compile_pair(work, arch, body, profiles=True), runner, None)


def main(work):
    replay_model(work, "ByteOffset", {
        "": "paired framePair", "Quot.sound": "reuse", "propext, Quot.sound": "frameOffset savedByte byteLookup",
        "propext, Classical.choice, Quot.sound": "narrow relocate moveExit",
    })
    accumulators(work)
    tables(work)
    frames(work)
    for pad in range(6):
        for symbol, op in (("+", operator.add), ("-", operator.sub), ("*", operator.mul)):
            for c in (-129, -128, -1, 0, 1, 127, 128):
                expr = f"101 - (data[j] {symbol} {c})"
                expected = "".join(f"{101-op(b,c)}\n" for b in range(256)).encode()
                code = check(work, expr, expected, pad=pad)
                if symbol != "*" and -128 <= c <= 127:
                    inst = bytes((0x48, 0x83, 0xc1 if symbol == "+" else 0xe9, c & 255))
                    require(inst in code, (pad, expr))
    for i in (-1, 256):
        check(work, "101 - (data[j] - 53)", None, index=i)
    for expr in (f"{HIGH} + (data[j] + 1)", f"{LOW} + (data[j] - 1)",
                 f"({HIGH} + data[j]) + 1", f"({LOW} - data[j]) - 1",
                 f"({HIGH} + 1) + (data[j] - 1)", "5 / (data[j] - 0)"):
        check(work, expr, None)
    print("32256 byte arithmetic results and 8 traps per profile")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        main(Path(folder))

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


def main(work):
    replay_model(work, "ByteOffset", {
        "": "paired framePair", "Quot.sound": "reuse", "propext, Quot.sound": "frameOffset",
        "propext, Classical.choice, Quot.sound": "narrow relocate",
    })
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

"""Check narrow byte arithmetic, relocated bounds exits and outer traps."""
import operator
from pathlib import Path
import tempfile

from call_registers import replay_model
from loop_registers import HIGH, LOW, compile_pair, execute, require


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


def main(work):
    replay_model(work, "ByteOffset", {
        "": "paired", "propext, Classical.choice, Quot.sound": "narrow relocate",
    })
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

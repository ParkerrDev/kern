"""Guarded register assignments may reuse only complete checked expressions."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


def task(lhs, op, rhs, pad=0, body="v = EXPR;", x=3, v=4):
    locals_ = "".join(f"var k{i} = {i};" for i in range(pad))
    total = "".join(f" + k{i}" for i in range(pad))
    return f"""task {{
  words a[8];
  words b[8];
  proc f(n) {{
    {locals_}
    var v = {v};
    var x = {x};
    var j = 0;
    while j < n {{
      a[2] = 2;
      b[2] = 6;
      if {lhs} {op} v {{
        {body.replace("EXPR", rhs)}
      }}
      j = j+1;
    }}
    return v{total}+a[2]+b[2]+x-x;
  }}
  proc main() {{
    byte(1,65);
    number(1,f(2));
    return 0;
  }}
}}"""


class CheckedChoice(unittest.TestCase):
    def compare(self, source, folded, trap=False):
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            path = Path(tmp) / "choice.kn"
            path.write_text(source)
            exe = path.with_suffix("")
            for opt in (False, True):
                cmd = ["./metal", "build", path, "--io", "-o", exe]
                if opt:
                    cmd.append("--opt")
                subprocess.run(cmd, check=True, timeout=10)
                image = exe.read_bytes()
                subprocess.run([*cmd, "--map"], check=True, timeout=10)
                self.assertEqual(image, exe.read_bytes())
                instructions = re.findall(rb"[\x48\x4c]\x0f[\x4c-\x4f][\xc0-\xff]", image)
                self.assertEqual(len(instructions), int(folded and opt), source)
                p = subprocess.run([exe], capture_output=True, timeout=5)
                result = p.returncode, p.stdout, p.stderr
                if not opt:
                    self.assertEqual(p.returncode > 0, trap)
                    self.assertGreaterEqual(p.returncode, 0)
                    if trap:
                        self.assertEqual(p.stdout, b"A")
                    reference = result
                else:
                    self.assertEqual(reference, result, source)

    def test_registers_and_order(self):
        for pad in range(9):
            for op in ("<", "<=", ">", ">="):
                for lhs in ("x", "x+1", "a[x-1]+1"):
                    with self.subTest(pad=pad, op=op, lhs=lhs):
                        self.compare(task(lhs, op, lhs, pad), True)

    def test_mismatch(self):
        for rhs in ("b[x-1]+1", "a[x-2]+1", "a[x-1]+2", "a[x-1]-1", "a[v-1]+1"):
            self.compare(task("a[x-1]+1", "<", rhs), False)
        for body in ("a[2]=6; v=EXPR;", "x=x+1; v=EXPR;", "v=EXPR; v=v+1;"):
            self.compare(task("a[x-1]+1", "<", "a[x-1]+1", body=body), False)
        self.compare(task("x+1", "<", "x+1", pad=10), False)

    def test_trap_order(self):
        for expr, x in (("a[x-1]+1", 0), ("a[x-1]+1", 9), ("x+1", 2**63-1)):
            self.compare(task(expr, "<", expr, x=x), True, True)
        self.compare(task("x+1", "<", "a[x-1]+1", x=0), False, True)
        self.compare(task("x+1", ">", "a[x-1]+1", x=0), False)


if __name__ == "__main__":
    unittest.main()

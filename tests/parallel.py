"""Public controls for the single-split pure conjunction."""
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile
import unittest

PAIR = "fn main(x) = if both(x>=0,x<100) {1} else {0}"
FLAG = "--parallel"


class Pair(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "source.kn"
        self.output = Path(tmp.name) / "program"

    def build(self, code, target="x86_64", flags=(FLAG,), error=None):
        self.source.write_text(code + "\n")
        result = subprocess.run(["./kern-cross", "--json", "build", self.source,
                                 "--target", target, *flags, "-o", self.output],
                                capture_output=True, timeout=10)
        if error:
            self.assertEqual(result.returncode, 1, (code, result.stderr))
            message = json.loads(result.stderr)
            self.assertEqual(message["code"], error, (code, message))
            self.assertFalse(self.output.exists())
        else:
            self.assertEqual(result.returncode, 0, (code, result.stderr))

    def test_isolation(self):
        cases = [
            (PAIR, (), "E81"), (PAIR, (FLAG, FLAG), "E81"),
            (PAIR, (FLAG, "--io"), "E81"), (PAIR, (FLAG, "--raw"), "E81"),
            ("fn main() = 1", (FLAG,), "E81"),
            ("fn f(x):bool = both(x>0,x<3) fn main()=0", (FLAG,), "E81"),
            ("law bad(x)=both(x<2,x>=2)", (FLAG,), "E81"),
            ("task {proc main(){return 0;}}", (FLAG, "--io"), "E81"),
            (PAIR.replace("x>=0", "both(true,x>=0)"), (FLAG,), "E81"),
            (PAIR.replace("x>=0", "x"), (FLAG,), "E11"),
            (PAIR.replace("x<100", "x"), (FLAG,), "E11"),
            (PAIR.replace("x<100", "10/x>0"), (FLAG,), "E31"),
            (PAIR.replace("x>=0,x<100", "x!=0,10/x>0"), (FLAG,), "E31"),
            (PAIR.replace("if both", "if x>0 && both"), (FLAG,), "E81"),
            (PAIR + " law false_result(x)=main(x)==1", (FLAG,), "E34"),
            ("fn main()={let a=[1];if both({let b=a;b[0]>0},a[0]>0){1}else{0}}", (FLAG,), "E19"),
        ]
        for target in ("x86_64", "aarch64"):
            for code, flags, diagnostic in cases:
                with self.subTest(code=code, flags=flags, target=target):
                    self.build(code, target, flags, diagnostic)

    def test_snapshot(self):
        source = """fn main(x,y) = {
           let a = [x,y];
           let ok = both({let n=a[0]; n>0}, {let n=a[1]; n>0});
           if ok { a[0] } else { a[1] }
        }"""
        for target in ("x86_64", "aarch64"):
            self.build(source, target)
            prefix = [] if target == "x86_64" else ["qemu-aarch64-static"]
            for x in (-1, 0, 17):
                for y in (-7, 0, 3):
                    proc = subprocess.run([*prefix, self.output, str(x), str(y)], capture_output=True, timeout=5)
                    self.assertEqual(proc.returncode, 0)
                    self.assertEqual(proc.stdout, f"{x if x > 0 and y > 0 else y}\n".encode())
                    self.assertEqual(proc.stderr, b"")

    def test_runtime_errors(self):
        self.build(PAIR)
        # Limits and dispositions only change in our disposable exec child.
        def no_processes():
            resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))

        def auto_reap():
            signal.signal(signal.SIGCHLD, signal.SIG_IGN)

        for limitation in (auto_reap, no_processes):
            if limitation is no_processes and os.geteuid() == 0:
                continue
            proc = subprocess.run([self.output, "20"], preexec_fn=limitation, capture_output=True, timeout=5)
            self.assertEqual(proc.returncode, 74)
            self.assertEqual(proc.stdout, b"")


if __name__ == "__main__":
    unittest.main()

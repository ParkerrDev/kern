"""Compare compiled query data with SQLite, literal tables and independent laws."""
import json
import tempfile
import unittest
from pathlib import Path

from lists import CPUS, HIGH, LOW, ROOT, SPEC, run

from bench.query_tokens import trials
from forms import source, table

TOTALS = ROOT / "examples/totals.kn"
FLAGS = ("--order", "--no-solver")


class Queries(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name) / "source.kn"
        self.out = self.src.with_suffix(".elf")

    def build(self, text, cpu, *flags):
        self.src.write_text(text)
        run("./kern-cross", "build", self.src, "--target", cpu, "-o", self.out, *flags)
        return self.out.read_bytes()

    def reject(self, text, expected):
        with self.subTest(text=text[:200]):
            self.src.write_text(text)
            run("./kern", "check", self.src, error=expected)

    def compare(self, text, rows):
        assets, _ = source.parse(text)
        result = assets["q"].value
        self.assertEqual(result.rows, rows)
        # Dynamic indices put every selected word in the executable.
        # A literal table built from the SQLite rows must give identical bytes.
        if rows:
            read = "q_rows()"
            for i, col in enumerate(result.columns):
                read = f"if j=={i}{{q_{col}[i]}}else{{{read}}}"
            code = f"fn main(i,j)=if 0<=i<q_rows(){{{read}}}else{{q_rows()}}"
            literal = table.Table(result.columns, rows)
            expanded = f"table q{{{table.encode(literal)}}}\n" + code
            probes = {(0, 0): rows[0][0], (len(rows)-1, len(rows[0])-1): rows[-1][-1],
                      (len(rows), 0): len(rows)}
        else:
            code = "fn main()=q_rows()"
            expanded = "fn main()=0"
            probes = {(): 0}
        for cpu in CPUS:
            image = self.build(text + code, cpu, *FLAGS)
            runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
            for args, value in probes.items():
                self.assertEqual(run(*runner, self.out, *map(str, args)), f"{value}\n".encode())
            self.assertEqual(image, self.build(expanded, cpu, *FLAGS))

    def test_forms_pass_through(self):
        text = TOTALS.read_text().replace("fn main", "query top{totals ?count=2 *}\nfn main")
        lowered = source.lower(*source.parse(text))
        self.assertIn("query totals{sales ?fee>=0 district sum(fee) count() +sum_fee}", lowered)
        self.assertIn("query top{totals ?count=2 *}", lowered)
        for cpu in CPUS:
            self.assertEqual(self.build(text, cpu, "--spec", SPEC, *FLAGS),
                             self.build(lowered, cpu, "--spec", SPEC, *FLAGS))
        for body in ("x\n1} query q{t ?x!=~ x", "x y\n1 a} query q{t ?y=a x"):
            fallback = source.lower(*source.parse("table t{" + body + "}"))
            self.assertNotIn("query q", fallback)
            self.assertIn("list q_x{1}", fallback)

    def test_sqlite(self):
        for name, data, body, rows in trials():
            with self.subTest(size=len(data.rows), query=name):
                self.compare(f"table t{{{table.encode(data)}}}\nquery q{{{body}}}\n", rows)

    def test_chain_and_format(self):
        text = (f"table t{{if fn\n{HIGH} -9\n{LOW} 0\n^ -9\n23 0}}\n"
                "query a{t   * +if}\nquery b{a fn max(if) min(if) count() -fn}\n"
                f"query q{{b ?min_if>={LOW} ?max_if<={HIGH} fn max_if min_if count +count}}\n")
        rows = ((0, 23, LOW, 2), (-9, HIGH, LOW, 2))
        self.compare(text, rows)
        self.src.write_text(text)
        formatted = run("build/kernfmt", self.src).decode()
        self.compare(formatted, rows)
        self.src.write_text(formatted)
        run("build/kernfmt", "--check", self.src)
        symbols = [json.loads(s) for s in run("./kern", "symbols", self.src).splitlines()]
        self.assertEqual([(s["name"], s["count"]) for s in symbols if s["kind"] == "query"],
                         [("a", 4), ("b", 2), ("q", 2)])
        for s in symbols:
            self.assertTrue(formatted[s["byte"]:].startswith(s["name"]))

    def test_boundaries(self):
        names = " ".join(f"c{i}" for i in range(64))
        rows = [" ".join(str(64*i+j) for j in range(64)) for i in range(256)]
        prefix = "table t{" + names + "\n" + "\n".join(rows) + "}\n"
        text = prefix + "query q{t " + "?c0>=0 "*16 + "* -c63}\n"
        image = self.build(text + "fn main()=q_c63[0]-q_c0[255]", "x86_64", "--no-solver")
        self.assertEqual(run(self.out), b"16383\n")
        self.reject(text.replace("*", "?c0>=0 *"), "E01")
        self.reject(prefix + "query q{t " + names + " count()}", "E01")
        self.reject("table t{x\n1} query q{t " + " "*8192 + "*}", "E01")
        self.assertEqual(self.out.read_bytes(), image)

    def test_empty_result(self):
        prefix = "table t{x\n1} query a{t ?x<0 x count()} query b{a *} "
        self.compare(prefix + "query q{b count() count(x)} ", ((0, 0),))
        self.build(prefix + "fn main()=len(b)+len(a_x)+b_x_count()", "x86_64", *FLAGS)
        self.assertEqual(run(self.out), b"0\n")
        self.reject(prefix + "fn main()=b_x[0]", "E20")
        for op in ("sum", "min", "max"):
            self.reject(prefix + f"query q{{b {op}(x)}}", "E02")

    def test_spec(self):
        text = TOTALS.read_text()
        for cpu in CPUS:
            image = self.build(text, cpu, "--spec", SPEC, *FLAGS)
            runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
            for index, value in ((LOW, -1), (0, 8), (1, 12), (2, 14), (3, -1), (HIGH, -1)):
                self.assertEqual(run(*runner, self.out, str(index)), f"{value}\n".encode())
            self.src.write_text(text.replace("2 9", "2 8"))
            run("./kern-cross", "build", self.src, "--target", cpu,
                "--spec", SPEC, "-o", self.out, error="E34")
            self.assertEqual(self.out.read_bytes(), image)
            self.assertEqual(image, self.build((ROOT / "examples/prices.kn").read_text(), cpu, "--spec", SPEC))
        self.src.write_text("query a{sales *} law bad()=main(0)==8")
        run("./kern", "check", TOTALS, "--laws", self.src, error="E25")
        self.src.write_text("spec(i)=out==totals_sum_fee(0)")
        run("./kern", "check", TOTALS, "--spec", self.src, error="E17")

    def test_rejections(self):
        image = self.build("fn main()=42", "x86_64")
        for x, step in ((LOW, -1), (HIGH, 1)):
            # The final sum fits, but the second partial sum would overflow.
            self.src.write_text(f"table t{{x\n{x}\n{step}\n{-step}}} query q{{t sum(x)}} fn main()=q_sum_x[0]")
            run("./kern", "build", self.src, "-o", self.out, error="E30")
            self.assertEqual(self.out.read_bytes(), image)
        self.reject("list t{1} query q{t *}", "E17")
        self.reject("query q{q *}", "E17")
        self.reject("table t{" + "x"*61 + "\n1} query q{t sum(" + "x"*61 + ")}", "E03")
        for body, code in (
            ("t", "E02"), ("t -x", "E02"), ("t ?x<1", "E02"), ("t * x", "E02"),
            ("t * +x -x", "E02"), ("t count() +x", "E17"), ("t z", "E17"),
            ("t sum(z)", "E17"), ("t ?z=1 x", "E17"), ("t x x", "E15"),
            ("t x count() count()", "E15"), ("t sum(x) sum_x", "E15"),
            ("t ?x==1 x", "E02"), ("t ?x=-0 x", "E02"), ("t ?x=~ *", "E02"),
            ("t ?x=1x", "E02"), ("t *+x", "E02"), ("t ?x =1 *", "E02"),
            ("t sum()", "E02"), ("t median(x)", "E02"), ("t count( x)", "E02"),
        ):
            self.reject("table t{x sum_x\n1 2} query q{" + body + "}", code)


if __name__ == "__main__":
    unittest.main()

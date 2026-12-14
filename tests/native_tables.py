"""Check the native table reader against source values and the forms reader."""
import csv
import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from lists import CPUS, HIGH, LOW, ROOT, SPEC, run

from bench.form_tables import datasets
from forms import source, table

RATES = ROOT / "examples/rates.kn"


class Tables(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.file = Path(directory.name) / "t.kn"
        self.exe = self.file.with_suffix(".elf")

    def build(self, text, cpu, *flags):
        self.file.write_text(text)
        run("./kern-cross", "build", self.file, "--target", cpu, *flags, "-o", self.exe)
        return self.exe.read_bytes()

    def execute(self, cpu, args, expected):
        runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
        self.assertEqual(run(*runner, self.exe, *map(str, args)), f"{expected}\n".encode())

    def test_same_spec_and_image(self):
        original = RATES.read_text()
        translated = source.lower(*source.parse(original))
        for cpu in CPUS:
            with self.subTest(cpu=cpu):
                image = self.build(original, cpu, "--spec", SPEC, "--order", "--no-solver")
                self.assertEqual(image, self.build(translated, cpu, "--spec", SPEC))
                self.assertEqual(image, self.build((ROOT / "examples/prices.kn").read_text(),
                                                   cpu, "--spec", SPEC))
                for i, value in ((LOW, -1), (-1, -1), (0, 8), (1, 12), (2, 14), (3, -1), (HIGH, -1)):
                    self.execute(cpu, [i], value)
                self.file.write_text(original.replace("2 14", "2 13"))
                run("./kern-cross", "build", self.file, "--target", cpu,
                    "--spec", SPEC, "-o", self.exe, error="E34")
                self.assertEqual(self.exe.read_bytes(), image)

    def test_repeats_and_independent_tables(self):
        text = (f"table a{{k v\n{LOW} 0\n^ -4\n1 ^\n^ ^\n{HIGH} 9}}\r\n"
                "table b{k v\n23 45\n^ 47\n^ ^\n88 5\n7 ^}\n"
                "fn main(i,c)=if 0<=i<len(a) && i<b_rows() {"
                "if c==0{a_k[i]}else{if c==1{a_v(i)}else{if c==2{b_k[i]}else{b_v(i)}}}"
                "}else{0}")
        tables, _ = source.parse(text)
        rows = [x+y for x, y in zip(tables["a"].value.rows, tables["b"].value.rows, strict=True)]
        for cpu in CPUS:
            self.build(text, cpu)
            for i, row in enumerate(rows):
                for j, cell in enumerate(row):
                    self.execute(cpu, (i, j), cell)

    def test_published_numeric_tables(self):
        with (ROOT / "docs/form-tokens.csv").open(newline="") as report:
            hashes = {r["case"]: r["sha256"] for r in csv.DictReader(report)
                      if r["kind"] == "table" and r["format"] == "Kern"}
        coverage = {}
        for name, data in datasets():
            if not all(type(x) is int for row in data.rows for x in row):
                continue
            coverage[name] = len(data.columns) * len(data.rows)
            body = table.encode(data)
            self.assertEqual(sha256(body.encode()).hexdigest(), hashes[name])
            select = "-1"
            for j, col in reversed(list(enumerate(data.columns))):
                select = f"if j=={j} {{t_{col}[i]}} else {{{select}}}"
            text = f"table t{{{body}}}\nfn main(i,j)=if 0<=i<len(t) {{{select}}} else {{-1}}"
            for cpu in CPUS:
                with self.subTest(case=name, cpu=cpu):
                    self.build(text, cpu)
                    for i, row in enumerate(data.rows):
                        for j, value in enumerate(row):
                            self.execute(cpu, (i, j), value)
                    for args in ((-1, 0), (0, -1), (len(data.rows), 0), (0, len(data.columns))):
                        self.execute(cpu, args, -1)
        self.assertEqual(coverage, {"single": 1, "indices": 100, "wide": 128, "dense": 512})

    def test_maximum_shape_and_format(self):
        labels = ["fn", "if", "len", *(f"field_{i}" for i in range(3, 64))]
        rows = [" ".join(str(i*64+j) for j in range(64)) for i in range(256)]
        text = ("table t{" + "  ".join(labels) + "\n" + "\n".join(rows) + "}\n"
                "fn main()=t_field_63[255]-t_fn[0]+t_if[1]-t_len[2]")
        image = self.build(text, "x86_64", "--no-solver")
        self.execute("x86_64", [], 16383+65-130)
        formatted = run("build/kernfmt", self.file).decode()
        self.assertEqual(self.build(formatted, "x86_64", "--no-solver"), image)
        run("build/kernfmt", "--check", self.file)
        self.assertEqual(source.parse(formatted)[0], source.parse(text)[0])

    def test_symbols(self):
        self.file.write_text("list x{1}\n" + RATES.read_text() + "table b{fee\n7}")
        raw = self.file.read_bytes()
        entries = [json.loads(line) for line in run("./kern", "symbols", self.file).splitlines()]
        columns = [(row["owner"], row["name"], row["count"]) for row in entries
                   if row["kind"] == "column"]
        self.assertEqual(columns, [("rates", "district", 3), ("rates", "fee", 3), ("b", "fee", 1)])
        for row in entries:
            self.assertTrue(raw[row["byte"]:].startswith(row["name"].encode()))

    def test_rejections(self):
        for text in ("x y\n1", "x\n1 2", "x\n1\n\n2", "x\n1\n^2", "x y\n1 1\n2^",
                     "x\n1-2", "x\n~", "x\ntrue", "x\n^", "x\n00", "x\n-0", "x\n- 2",
                     "a b\n1 2\n3\n4 5", "x\n1.0"):
            self.reject(f"table t{{{text}}}", "E02")
        for program, error in [
            ("table a{x x\n0 1}", "E15"), ("table x{rows\n1}", "E15"),
            ("table a{x x_count\n0 1}", "E15"), ("table main{x\n0}", "E24"),
            ("table a{x\n1} fn main(i)=a_x[i]", "E20"),
            ("table a{x\n1} fn main()=a[0]", "E17"),
            ("table a{x\n1} fn main()=a_x(-1)", "E20"),
            ("table t{a\n1} list t_a{0}", "E15"), ("fn t()=1 table t{a\n1}", "E15"),
            ("table T{x\n0}", "E03"), ("table a{X\n0}", "E03"),
            ("table a{" + "x"*65 + "\n0}", "E03"),
            ("table a{x\n" + "0\n"*257 + "}", "E01"),
            ("table a{" + " ".join(f"x{i}" for i in range(65)) + "\n0}", "E01"),
            (f"table a{{x\n{HIGH+1}}}", "E13"),
            (f"table a{{x\n{HIGH}}} fn main()=a_x[0]+1", "E30"),
            (f"table a{{x\n{LOW}}} fn main()=a_x(0)-1", "E30"),
        ]:
            self.reject(program, error)

    def reject(self, text, diagnostic):
        with self.subTest(source=text):
            self.file.write_text(text)
            run("./kern", "check", self.file, error=diagnostic)

    def test_external_files(self):
        self.file.write_text("table t{x\n1} law a()=main(0)==t_x(0)")
        run("./kern", "check", RATES, "--laws", self.file, error="E25")
        self.file.write_text("spec(i)=out==rates_fee(i)")
        run("./kern", "check", RATES, "--spec", self.file, error="E17")


if __name__ == "__main__":
    unittest.main()

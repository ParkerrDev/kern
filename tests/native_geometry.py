"""Compare native geometry with the reference codecs and checked literal lists."""
import csv
import json
import random
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from lists import CPUS, HIGH, LOW, ROOT, run

from forms import icon, mesh, path, solid, source
from forms.mesh_proof import certificate

EXAMPLE = ROOT / "examples/profile.kn"
SPEC = ROOT / "examples/specs/profile.kn"
LOCAL = ("--order", "--no-solver")
TRIANGLE = "icon a{fP0 0 8 0 0 3}"


ALMOST_FULL = ("prism 1999999 -1000000 -1000000 1000000 -1000000 1000000 999999 "
               "999999 1000000 -1000000 1000000 at 0 0 -1000000")


def mesh_bodies():
    cases = {p.stem: p.read_text() for p in sorted((ROOT/"forms/solids").glob("*.solid"))}
    cases.update(unit="wedge 1 1 1", full="cube 2000000 at -1000000 -1000000 -1000000",
                 odd=ALMOST_FULL, translated="box 3 7 1 at -1000000 -1000000 999999 tilt 1999997 1999993",
                 maximum="prism 5 " + " ".join(f"{i} {i*i}" for i in range(128)),
                 closing="prism 7 0 0 0 5 6 5 6 2 6 0 0 0")
    rng = random.Random(74391)
    for i in range(48):
        n = rng.randrange(3, 24)
        ring = [(0, 0), (n, 0), *((j, rng.randint(1, 99)) for j in range(n, -1, -1))]
        if i%2:
            ring.reverse()
        start = rng.randrange(len(ring))
        coords = " ".join(f"{x} {y}" for x, y in ring[start:]+ring[:start])
        x, y, z, dx, dy = (rng.randint(-70000, 70000) for _ in range(5))
        cases[f"step{i}"] = f"prism {1+i} {coords} at {x} {y} {z} tilt {dx} {dy}"
    return cases


def readers(fields):
    native, literal = "-1", "-1"
    lists, probes = [], {}
    indexed = any(isinstance(value, tuple) for _, value in fields)
    for j, (field, value) in enumerate(fields):
        name = f"a_{field}"
        if isinstance(value, tuple):
            lists.append(f"list {name}{{{' '.join(map(str, value))}}}")
            left = right = f"if 0<=i<len({name}){{{name}[i]}}else{{-1}}"
            for i, cell in enumerate(value):
                probes[i, j] = cell
        else:
            left, right = f"{name}()", str(value)
            probes[(0, j) if indexed else (j,)] = value
        native = f"if j=={j}{{{left}}}else{{{native}}}"
        literal = f"if j=={j}{{{right}}}else{{{literal}}}"
    fn = "fn main(i,j)=" if indexed else "fn main(j)="
    return fn + native, "\n".join([*lists, fn + literal]), probes


class Geometry(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "geometry.kn"
        self.out = self.src.with_suffix(".elf")

    def build(self, text, cpu, *options):
        self.src.write_text(text)
        run("./kern-cross", "build", self.src, "--target", cpu, "-o", self.out, *options)
        run("./kern", "audit", self.out)
        return self.out.read_bytes()

    def execute(self, cpu, args, value):
        runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
        self.assertEqual(run(*runner, self.out, *map(str, args)), f"{value}\n".encode())

    def formatted(self, text):
        self.src.write_text(text)
        result = run("build/kernfmt", self.src)
        self.src.write_bytes(result)
        run("build/kernfmt", "--check", self.src)
        return result.decode()

    def test_published_declarations(self):
        with (ROOT / "docs/form-tokens.csv").open() as stream:
            expected = {(row["kind"], row["case"]): row["sha256"] for row in csv.DictReader(stream)
                        if row["format"] == "Kern named" and row["kind"] != "table"}
        for kind, pattern, codec, load in (("icon", "icons/*.svg", icon, icon.from_svg),
                                           ("solid", "solids/*.solid", solid, solid.parse),
                                           ("path", "paths/*.path", path, path.parse)):
            for file in sorted((ROOT / "forms").glob(pattern)):
                with self.subTest(case=file.name):
                    value = load(file.read_text())
                    named = f"{kind} a{{{codec.encode(value)}}}"
                    self.assertEqual(sha256(named.encode()).hexdigest(), expected.pop((kind, file.stem)))
                    fields = list(source._fields(source.Asset(kind, value)))
                    fn, expanded, probes = readers(fields)
                    program = named + "\n" + fn
                    formatted = self.formatted(program)
                    for cpu in CPUS:
                        image = self.build(expanded, cpu)
                        self.assertEqual(self.build(program, cpu), image)
                        self.assertEqual(self.build(formatted, cpu), image)
                        for args, cell in probes.items():
                            self.execute(cpu, args, cell)
        self.assertFalse(expected)

    def test_exported_mesh(self):
        example = (ROOT/"examples/mesh.kn").read_text()
        self.assertEqual(self.formatted(example), example)
        for cpu in CPUS:
            self.build(example, cpu, "--io")
            data = self.mesh_output(cpu)
            self.assertEqual(data, solid.obj(solid.extrude(((0, 0), (8, 0), (8, 3), (5, 3), (5, 6), (0, 6)), 4))+"\n")
            shape = solid.from_obj(data)
            self.assertEqual(shape.volume, 156)
            self.assertEqual(certificate(data, shape), (ROOT/"docs/proofs/Panel.lean").read_text())

        # The first comment records the compiler's three exact measurements.
        # Read the remaining OBJ independently, with no access to the source.
        task = "task {" + example.split("task {", 1)[1]
        task = task.replace("var i = 0;", "row(35,part_area2(),part_volume_whole(),part_volume_half()); var i=0;")
        cases = mesh_bodies()
        self.assertEqual(len(cases), 64)
        for name, body in cases.items():
            prior = None
            for cpu in CPUS:
                with self.subTest(name=name, cpu=cpu):
                    self.build(f"solid part{{{body}}}\n" + task, cpu, "--io", "--no-solver")
                    data = self.mesh_output(cpu)
                    m = mesh.parse_obj(data)
                    self.assertEqual(data.partition("\n")[0],
                                     f"# {m.area2} {m.volume_whole} {m.volume_half}")
                    expected = solid.parse(body)
                    self.assertEqual(data.partition("\n")[2], solid.obj(expected)+"\n")
                    self.assertEqual(solid.from_obj(data), expected)
                    if prior is not None:
                        self.assertEqual(data, prior)
                    prior = data

    def mesh_output(self, cpu):
        runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
        return run(*runner, self.out).decode("ascii")

    def test_exact_solid_queries(self):
        for body, area, height, whole, half in (
            ("wedge 1 1 1", 1, 1, 0, 1),
            ("wedge 9 5 3 tilt -4 1", 45, 3, 67, 1),
            ("cube 2000000 at -1000000 -1000000 -1000000", 8000000000000, 2000000,
             8000000000000000000, 0),
            (ALMOST_FULL, 7999999999999, 1999999, 7999995999999000000, 1),
        ):
            text = (f"solid block{{{body}}}\nfn main()=block_volume_whole()\n"
                    f"law exact()=main()=={whole} && block_volume_half()=={half}\n"
                    f"law base()=block_area2()=={area} && block_height()=={height}\n")
            args = source.parse(text)
            for cpu in CPUS:
                with self.subTest(cpu=cpu, body=body):
                    image = self.build(text, cpu, *LOCAL)
                    self.execute(cpu, [], whole)
                    self.assertEqual(image, self.build(text, cpu))
                    self.build(source.lower(*args, native_geometry=False), cpu, *LOCAL)
                    self.execute(cpu, [], whole)
                    self.src.write_text(text.replace(f"main()=={whole}", f"main()=={whole+1}"))
                    run("./kern-cross", "build", self.src, "--target", cpu,
                        "-o", self.out, "--order", error="E34")
                    self.execute(cpu, [], whole)
        self.reject("solid a{cube 1} fn a_volume_half()=1", "E15")

    def test_corrupt_mesh_is_not_published(self):
        # Isolate faults between emission and publication. Each compiler
        # must still accept a program without solids and keep the old ELF.
        work = self.src.parent
        folder = work/"src"
        folder.mkdir()
        fixture = (ROOT/"src/mesh.s").read_text()
        compiler = work/"compiler"
        original = self.build("fn main()=42", "x86_64")
        self.src.write_text("solid s{box 8 7 5 tilt 2 -1} fn main()=s_volume_whole()")
        for operation in (
            "inc qword ptr [geo_faces]", "neg qword ptr [mesh_area2]",
            "mov qword ptr [geo_a],256", "inc qword ptr [geo_c+8]",
            "inc qword ptr [geo_b+4*8]", "inc qword ptr [geo_x+4*8]",
            "inc qword ptr [geo_z]", "inc qword ptr [geo_z+4*8]",
            # A repeated cap pair preserves count and total area on this box.
            "mov rsi,offset geo_a; mov rdi,offset geo_a+16; movsq; movsq; "
            "mov rsi,offset geo_b; mov rdi,offset geo_b+16; movsq; movsq; "
            "mov rsi,offset geo_c; mov rdi,offset geo_c+16; movsq; movsq",
            "xor r15,1", "xor rbp,1",
        ):
            with self.subTest(operation=operation):
                anchor = "    call mesh_measure" if operation.startswith("xor") else "    call mesh_check_rings"
                self.assertEqual(fixture.count(anchor), 1)
                modified = fixture.replace(anchor, "    "+operation+"\n"+anchor)
                (folder/"mesh.s").write_text(modified)
                subprocess.run(["as", "--64", "-I", ROOT, ROOT/"src/kern.s", "-o", "fault.o"],
                               cwd=work, timeout=15, check=True)
                subprocess.run(["ld", "-z", "noexecstack", "fault.o", "-o", compiler],
                               cwd=work, timeout=15, check=True)
                run(compiler, "check", ROOT/"examples/square.kn", "--order")
                run(compiler, "build", self.src, "-o", self.out, error="E02")
                self.assertEqual(self.out.read_bytes(), original)

    def test_independent_spec(self):
        original = EXAMPLE.read_text()
        for cpu in CPUS:
            image = self.build(original, cpu, "--spec", SPEC)
            self.assertEqual(self.build(original, cpu, "--spec", SPEC, *LOCAL), image)
            for i, x in [*enumerate([0, 8, 8, 5, 5, 0, 0]), (LOW, -1), (-1, -1), (7, -1), (HIGH, -1)]:
                self.execute(cpu, [i], x)
            self.src.write_text(original.replace("8 0 8 3", "7 0 7 3"))
            run("./kern-cross", "check", self.src, "--target", cpu, *LOCAL)
            run("./kern-cross", "build", self.src, "--target", cpu, "--spec", SPEC,
                "--order", "-o", self.out, error="E34")
            self.assertEqual(self.out.read_bytes(), image)

    def test_panel_cap_areas(self):
        # The Lean clipping trace gives twice the signed area of each top
        # triangle. Recompute it from the compiler's actual face indices.
        text = EXAMPLE.read_text() + """
def cap(i) req 0<=i<8 = {
  let a=panel_a[i];
  let b=panel_b[i];
  let c=panel_c[i];
  (panel_x[b]-panel_x[a])*(panel_y[c]-panel_y[a])-
  (panel_y[b]-panel_y[a])*(panel_x[c]-panel_x[a])
}
law top() = cap(1)==48 && cap(3)==9 && cap(5)==6 && cap(7)==15
law base() = cap(0)==-48 && cap(2)==-9 && cap(4)==-6 && cap(6)==-15
law volume() = (cap(1)+cap(3)+cap(5)+cap(7))*extent_max_z[0]==2*156
"""
        for cpu in CPUS:
            self.assertEqual(self.build(text, cpu), self.build(EXAMPLE.read_text(), cpu))
        self.reject(text.replace("cap(3)==9", "cap(3)==8"), "E34")

    def test_symbols_and_queries(self):
        rows = [json.loads(line) for line in run("./kern", "symbols", EXAMPLE).splitlines()][:4]
        self.assertEqual([(r["kind"], r["line"], r["count"]) for r in rows],
                         [("icon", 1, 6), ("solid", 4, 12), ("path", 7, 7), ("query", 10, 1)])
        text = (TRIANGLE + "solid b{extrude a 0004} path p{follow a 0000600}\n"
                "query q{a max(x)} query r{b max(z)} query t{p ?mode=1 sum(feed)}\n"
                "fn main()=q_max_x[0]+r_max_z[0]+t_sum_feed[0]")
        lowered = source.lower(*source.parse(text))
        self.assertIn("query t{p", lowered)
        self.assertIn("solid b{extrude a 4}", lowered)
        for cpu in CPUS:
            self.assertEqual(self.build(text, cpu), self.build(lowered, cpu))
            self.execute(cpu, [], 1812)

    def test_maximum_faces_and_moves(self):
        points = " ".join(f"{i} {i*i}" for i in range(128))
        body = f"prism 5 {points} at -10 30 1 tilt 0 -2"
        faces = solid.parse(body).faces
        self.assertEqual(len(faces), 508)
        program = (f"solid a{{{body}}} fn main(i)=if 0<=i<a_faces(){{a_c[i]}}else{{-1}}"
                   " law bounds()=len(a)==256 && len(a_c)==508")
        packed = "path p{600 ^" + "000102"*256 + "} fn main()=p_z[255]"
        for cpu in CPUS:
            self.build(program, cpu)
            for i in [0, 255, 256, 507]:
                self.execute(cpu, [i], faces[i][2])
            self.execute(cpu, [508], -1)
            self.build(self.formatted(packed), cpu, *LOCAL)
            self.execute(cpu, [], 2)

    def test_boundaries(self):
        text = "icon a{@4096 4096 fs0001P0 0 4096 0 0 4096} fn main()=a_x[1]"
        self.build(self.formatted(text), CPUS[0])
        self.execute(CPUS[0], [], 4096)
        text = "solid a{cube" + " "*8186 + " 1} fn main()=a_faces()"
        self.build(text, CPUS[0])
        self.execute(CPUS[0], [], 12)
        self.reject(text.replace(" 1}", "  1}"), "E01")
        self.reject("path p{600 ^" + "000102"*257 + "}", "E01")

    def reject(self, text, code):
        with self.subTest(text=text[:100]):
            self.src.write_text(text)
            run("./kern", "check", self.src, error=code)

    def test_invalid(self):
        for text in ["icon a{@4097 8 P0 0 1 0 1 1}", "icon a{f!P00000}", "icon a{fP0 0 1 1}",
                     "solid a{cube 01}", "solid a{cube 1 tilt 1000000 0}",
                     "solid a{prism 3 0 0 8 8 8 0 0 8}", "solid a{prism 1 0 0 8 0 4 0 4 3}",
                     "solid a{prism 3 0 0 8 0 4 2 4 0 0 3}", "path p{0 1 2}", "path p{600 :001}",
                     "path p{600 !1 1,@0 1 2}", "path p{600 0 0,}", TRIANGLE + "path p{follow a 0}",
                     TRIANGLE + "solid b{extrude a 00000001}", TRIANGLE + "path p{follow a 1000001}"]:
            self.reject(text, "E02")
        for data in ["", "table a{x y\n0 0\n8 0\n0 3}", "icon a{fO4 4 2}", "solid a{cube 1}"]:
            self.reject(data + "solid b{extrude a 4}", "E17")
        self.reject(TRIANGLE + "fn a_rows()=0", "E15")
        self.reject(TRIANGLE + "fn main()=a_x[3]", "E20")
        self.reject("solid b{cube 2} fn main()=b_a[12]", "E20")
        self.reject("icon a{fO4 4 2} icon a{fO6 6 4}", "E15")


if __name__ == "__main__":
    unittest.main()

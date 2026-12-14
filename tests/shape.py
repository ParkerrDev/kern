"""Geometry search controls for the grid, optimizer, evaluator and exported mesh."""
from math import pi, sqrt
from pathlib import Path
import subprocess
import tempfile
import unittest

from synthesis import aero, data as kn, loft

EX = kn.KERN.parent / "examples/synthesis/geometry"


class Shapes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.out = self.work/"result"

    def call(self, model, *options, status=0, output=None):
        output = output or self.out
        proc = subprocess.run([kn.KERN, "synth", "shape", model, *options, "-o", output],
                              capture_output=True, timeout=40)
        self.assertEqual(proc.returncode, status, proc.stderr)
        self.assertNotIn(b"Traceback", proc.stderr)
        if not output.exists():
            self.assertNotEqual(status, 0)
            return {}
        self.assertEqual(proc.stdout, (output/"run.kn").read_bytes())
        data = kn.load(proc.stdout)
        self.assertEqual(kn.single(data, "verdict")["accepted"], int(status == 0))
        for ext in ("obj", "kn"):
            self.assertEqual((output/("winner."+ext)).exists(), status == 0)
        return data

    def tool(self, command):
        path = self.work/"evaluate"
        path.write_text("#!/bin/sh\nset -eu\n"+command+"\n")
        path.chmod(0o755)
        return path

    def test_grid(self):
        recipe = loft.Recipe.read((EX/"frame.kn").read_bytes())
        axes, start, count = recipe.grid()
        self.assertEqual((axes, start, count), ([11, 11], 85, 121))
        self.assertEqual(recipe.decode(start).values, recipe.values)
        self.assertEqual(len({recipe.decode(i).values for i in range(count)}), count)
        for index in (-1, count):
            with self.assertRaises(ValueError):
                recipe.decode(index)

    def test_bad_inputs(self):
        for bad in (b"list wing { 5 8 4 0 }", b"list params { 1 }\ntable vary {\nat lo hi step\n0 0 4 2\n}",
                    b"table body {\nx width floor roof\n0 5 4 2\n2 5 0 1\n}",
                    b"list wing { 12000 18000000 100 100 }\ntable vary {\nat lo hi step\n0 1 12000 1\n}"):
            with self.assertRaises(ValueError):
                loft.Recipe.read(bad)
        self.assertFalse(self.call(EX/"body.kn", status=1))
        self.assertFalse(self.call(EX/"wing.kn", "--budget", "0", status=1))
        self.assertFalse(self.call(EX/"frame.kn", status=1))

    def test_elliptic_limit(self):
        e = aero.efficiency(12, lambda x: 6/pi*sqrt(1-x*x), 24)
        self.assertAlmostEqual(e, 1, places=12)
        rect = loft.Recipe.read((EX/"wing.kn").read_bytes())
        self.assertGreater(aero.drag(rect), round(1e9*.36/(pi*8)))
        self.assertLess(abs(aero.drag(rect, 16)-aero.drag(rect, 64)), 1000)

    def test_wing_replay_and_archive(self):
        flags = ("--budget", "64", "--seed", "17")
        a = self.call(EX/"wing.kn", *flags)
        b = self.call(EX/"wing.kn", *flags, output=self.work/"again")
        self.assertEqual(a, b)
        self.assertLess(a["lifting"][0]["replay"], a["lifting"][0]["fine"])
        i = a["geometry"][0]["proposed"]
        for name, source, choices in (("genome", EX/"wing.kn", ("--id", str(i))),
                                      ("recipe", self.out/"winner.kn", ())):
            path = self.work/name
            kn.run(kn.KERN, "synth", "mesh", source, *choices, "-o", path)
            self.assertEqual(path.read_bytes(), (self.out/"winner.obj").read_bytes())

    def test_box_fit_and_topology(self):
        r = loft.Recipe.read((EX/"body.kn").read_bytes())
        mesh = loft.mesh(r)
        self.assertTrue(mesh.fits)
        self.assertGreater(mesh.measure(True)["volume"], 6000000000)
        too_wide = loft.Recipe("body", r.values, (1650, 3150, 2000, 320, 1250))
        self.assertFalse(loft.mesh(too_wide).fits)
        mesh.faces.pop()
        with self.assertRaises(ValueError):
            mesh.measure(True)

    def test_brief_can_feed_mesh_without_extracting_a_report(self):
        text = kn.run(kn.KERN, "synth", "shape", EX/"wing.kn", "--brief", "--budget", "8",
                      "-o", self.out)
        self.assertEqual(text, (self.out/"winner.kn").read_bytes())
        self.assertIn(b"table trials", (self.out/"run.kn").read_bytes())
        self.assertEqual(loft.Recipe.read(text).kind, "wing")
        veto = self.tool("echo 0 0 0")
        result = subprocess.run([kn.KERN, "synth", "shape", EX/"wing.kn", "--brief",
                                 "--budget", "1", "--confirm", veto, "-o", self.work/"veto"],
                                capture_output=True, timeout=15)
        self.assertEqual((result.returncode, result.stdout), (1, b""))
        self.assertFalse((self.work/"veto/winner.kn").exists())

    def test_kernel_cost_and_infeasible(self):
        data = self.call(EX/"body.kn", "--goal", EX/"shell.kn", "--budget", "32")
        row = data["measurements"][0]
        self.assertGreaterEqual(row["volume"], 6000000000)
        self.assertLess(row["skin"], data["trials"][0]["cost"])
        fail = self.work/"reject.kn"
        fail.write_text("fn main(skin)=if skin>0 { -1 } else { 0 }\n")
        data = self.call(EX/"body.kn", "--goal", fail, "--budget", "4",
                         output=self.work/"empty", status=1)
        self.assertEqual(data["geometry"][0]["feasible"], 0)

    def test_hollow_generator(self):
        data = self.call(EX/"frame.kn", "--goal", EX/"target.kn", "--generator", EX/"ring.kn",
                         "--method", "enumerate", "--budget", "150")
        self.assertEqual(data["geometry"][0]["exhaustive"], 1)
        self.assertEqual(data["geometry"][0]["visits"], 121)
        self.assertEqual(data["measurements"][0]["volume"], 128000)
        for t in data["trials"]:
            half, height = 40+2*(t["id"]%11), 10+2*(t["id"]//11)
            self.assertEqual(t["cost"], abs((4*half**2-3600)*height-128000))

    def test_invalid_generated_surface(self):
        recipe = loft.Recipe("params", (50, 20))
        source = (EX/"ring.kn").read_text()
        for broken in (source.replace("0 1 9 8", "0 1 19 8"),
                       source.replace("0 1 9 8", "8 9 1 0"),
                       source.replace("30<params", "55<params")):
            with self.assertRaises(ValueError):
                loft.mesh(recipe, broken)

    def test_external_veto(self):
        tool = self.tool('test -s "$1" && test -s "$2"\necho 0 11 12')
        data = self.call(EX/"wing.kn", "--budget", "4", "--confirm", tool, status=1)
        self.assertEqual(data["confirmation"][0]["feasible"], 0)

    def test_external_scores_and_bad_output(self):
        tool = self.tool('test -s "$1" && test -s "$2"\necho 1 9 14')
        data = self.call(EX/"wing.kn", "--budget", "4", "--method", "random", "--judge", tool)
        self.assertEqual(data["geometry"][0]["proposed"], data["trials"][0]["id"])
        self.assertEqual(len(data["frontier"]), data["geometry"][0]["unique"])
        self.tool("echo 1 nan 12")
        self.assertFalse(self.call(EX/"wing.kn", "--judge", tool, output=self.work/"bad", status=1))


if __name__ == "__main__":
    unittest.main()

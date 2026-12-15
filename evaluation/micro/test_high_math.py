"""Check the scalar program, direct and Arm controls, and high-word evidence."""
from collections import Counter
import copy
import csv
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.micro import digest, high_math as study, images, writer_results
from evaluation.micro.test_map_writer import check_native
from evaluation.contract import require


def check_images(work):
    """Compare unoptimized x86-64 and both Arm profiles in both modes."""
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)/"program"
        for mode in images.MODES:
            src = work/mode/"Slop/kernels.kn"
            for arch,opt in (("x86_64",False),("aarch64",False),("aarch64",True)):
                checks = []
                for name in ("Prior","Slop"):
                    command = [work/name/"slop-cross","build",src,"--io","--no-solver","--target",arch]
                    if opt:
                        command.append("--opt")
                    subprocess.run([*command,"-o",out],timeout=30,check=True)
                    checks.append(digest(out.read_bytes()))
                require(checks[0]==checks[1],"changed reference or Arm image")
                print(mode,arch,opt,checks[0])


class HighMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_inputs(self):
        with study.configured():
            writer_results.validate(self.data)
        meta = self.data["inputs"]
        self.assertEqual(self.data["sha256"],digest((study.ARCHIVE/"samples.xz").read_bytes()))
        self.assertEqual(meta["modules"],{f:digest((study.ROOT/f).read_bytes()) for f in study.MODULES})
        for mode in images.MODES:
            p = mode+"/"
            programs = meta["programs"]
            self.assertEqual(programs[p+"Prior"]["bytes"]-programs[p+"Slop"]["bytes"],24)
            for name in study.NAMES:
                changed = copy.deepcopy(programs)
                changed[p+name]["image"] = "0"*64
                with self.assertRaises(ValueError):
                    study.check_programs(changed)

    def test_table(self):
        with study.configured():
            table = writer_results.table(self.data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        rows = list(csv.DictReader(table.splitlines()))
        self.assertEqual(len(rows),912)
        lines = (study.ROOT/"high_math.md").read_text().splitlines()
        for category,size in (("Map",62),("Other",14)):
            keys = {k for (m,k),(v,_) in study.cases().items() if m=="process" and
                    (v.operation=="hash_map_lookup")==(category=="Map")}
            self.assertEqual(len(keys),size)
            for peer in ("Prior",*study.PEERS):
                selected = {(r["mode"],r["case"]):r for r in rows if r["peer"]==peer and r["case"] in keys}
                line = [category,"Slop",peer]
                for field,mode in (("time","prepared"),("time","process"),("instructions","process"),
                                   ("peak_kib","process"),("minor_faults","process")):
                    counts = Counter(selected[mode,k][field] for k in keys)
                    order = ("faster","open","slower") if field=="time" else ("lower","open","higher")
                    self.assertTrue(counts.keys()<=set(order))
                    line.append(" / ".join(str(counts[k]) for k in order))
                self.assertIn("| "+" | ".join(line)+" |",lines)


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    args = cli.parse_args()
    check_images(args.work.resolve())
    with study.configured():
        check_native()

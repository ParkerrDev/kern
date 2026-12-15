"""Check scalar map inputs, balanced orders, control vetoes and exported counts."""
from collections import Counter
import copy
import csv
import io
import json
from pathlib import Path
from struct import iter_unpack
import subprocess
import tempfile
import unittest

from evaluation.contract import require
from evaluation.micro import digest, generate, images, map_scalar as study
from evaluation.micro import map_scalar_results as result, map_spans, two_fields


class ScalarMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_programs(self):
        meta = self.data["inputs"]
        result.check_inputs(meta)
        for mode in images.MODES:
            programs = {n:meta["programs"][mode+"/"+n] for n in result.NAMES}
            self.assertEqual(programs["Slop"],programs["Check"])
            self.assertEqual(programs["Prior"]["bytes"]-programs["Slop"]["bytes"],72)
            self.assertEqual(len({programs[n]["image"] for n in study.COMPILERS}),4)
        for name in ("Prior","Check","batch","GCC"):
            altered = copy.deepcopy(meta)
            altered["programs"]["process/"+name]["image"] = "0"*64
            with self.assertRaises(ValueError):
                result.check_inputs(altered)

    def test_cases(self):
        cases = study.cases()
        hashes = self.data["inputs"]["cases"]
        previous = json.loads((map_spans.ARCHIVE/"programs.json").read_bytes())["inputs"]["cases"]
        self.assertEqual(len(cases),90)
        self.assertEqual(len(hashes),45)
        self.assertEqual(hashes | previous,hashes)
        maps = set()
        for (mode,label),(case,answer) in cases.items():
            self.assertEqual(hashes[label],[digest(case.packet),digest(answer)])
            self.assertEqual((case,answer),cases["process",label])
            if case.operation=="hash_map_lookup":
                maps.add(label)
        self.assertEqual(maps,set(previous)|set(study.EXTRA))
        self.assertEqual(len(maps),31)

    def test_collision_groups(self):
        for label in study.EXTRA:
            case,_ = map_spans.collision_case(label,256)
            rows = list(iter_unpack("<IIII",case.packet[generate.HEADER.size:]))
            keys = {k for k,_,_,_ in rows}
            counts = Counter(k%512 for k in keys)
            width = int(label)
            full,tail = divmod(256,width)
            self.assertEqual(sorted(counts.values()),([tail] if tail else [])+[width]*full)
            for _,_,a,b in rows:
                self.assertNotEqual(a in keys,b in keys)
                self.assertIn((b if a in keys else a) ^ (1<<31),keys)

    def test_schedules(self):
        before = (two_fields.NAMES,two_fields.BLOCKS)
        for group,(names,seeds) in study.GROUPS.items():
            report = self.data["reports"][group]
            self.assertEqual([o["seed"] for o in report["observations"]],list(seeds))
            expected = {f"{m}/{k}/{n}" for m,k in study.cases() for n in names[1:]}
            self.assertEqual(set(report["measurements"]),expected)
            self.assertEqual({k:two_fields.verdict(v) for k,v in report["measurements"].items()},
                             report["verdicts"])
            with map_spans.schedule(names):
                for seed in seeds:
                    orders = [o for b,_,_,o in two_fields.plan(seed,[("process","33")]) if b>=0]
                    self.assertEqual(len(orders),120)
                    self.assertEqual(len(set(orders)),120)
                    for peer in names[1:]:
                        self.assertEqual(sum(o.index("Kern")<o.index(peer) for o in orders),60)
            self.assertEqual((two_fields.NAMES,two_fields.BLOCKS),before)

    def test_archive(self):
        self.assertEqual(digest((study.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        for report in self.data["reports"].values():
            for record in report["observations"]:
                host = report["host"][str(record["seed"])]
                self.assertEqual(record,{k:host[k] if k!="seed" else record[k] for k in record})

    def test_counters(self):
        meta = self.data["inputs"]
        hardware = self.data["hardware"]
        result.check_counts(hardware,meta)
        self.assertEqual(sum(map(len,hardware["values"].values())),1480)
        altered = copy.deepcopy(hardware)
        altered["values"]["build/prepared/Check"][0] += 1
        with self.assertRaises(ValueError):
            result.check_counts(altered,meta)

    def test_table(self):
        values = copy.deepcopy(self.data["hardware"]["values"])
        reports = copy.deepcopy(self.data["reports"])
        table = result.table(reports,values)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        rows = list(csv.DictReader(io.StringIO(table)))
        self.assertEqual(len(rows),720)
        self.assertEqual(len({(r["mode"],r["case"],r["peer"]) for r in rows}),630)
        key = "process/33/"
        reports["parts"]["verdicts"][key+"Check"] = "open"
        reports["parts"]["verdicts"][key+"Prior"] = "faster"
        reports["peers"]["verdicts"][key+"Prior"] = "slower"
        self.assertEqual(result.decision(reports,key,"Prior"),"open")
        reports["peers"]["verdicts"][key+"Prior"] = "faster"
        self.assertEqual(result.decision(reports,key,"Prior"),"faster")
        reports["parts"]["verdicts"][key+"Check"] = "slower"
        values["run/33/Check"] = [1]*4
        rows = csv.DictReader(io.StringIO(result.table(reports,values)))
        affected = [r for r in rows if (r["mode"],r["case"])==("process","33")]
        self.assertEqual(len(affected),8)
        self.assertEqual({(r["time"],r["instructions"]) for r in affected},{("open","open")})


def check_native():
    """Exercise both profiles with the current compiler, independently of timing."""
    compiler = images.PROJECT/"slop-cross"
    tasks = [(k,pair) for (mode,k),pair in study.cases().items() if mode=="process"]
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"program"
        for target,runner in (("x86_64",[]),("aarch64",["qemu-aarch64-static"])):
            for options in ([],["--opt"]):
                cmd = [compiler,"build",images.SOURCES["Kern"],"--io","--no-solver","--target",target]
                subprocess.run([*cmd,*options,"-o",out],check=True,timeout=30)
                subprocess.run([compiler,"audit",out],check=True,timeout=30)
                for label,(case,answer) in tasks:
                    proc = subprocess.run([*runner,out,case.operation],input=case.packet,
                                          capture_output=True,timeout=30,check=True)
                    require((proc.stdout,proc.stderr)==(answer,b""),f"{target} {options} {label}")
                print(target,options,len(tasks),"complete replies matched")


if __name__=="__main__":
    check_native()

"""Verify the input inventory, counter controls and joint decisions for probe pairs."""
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
from evaluation.micro import digest, generate, images, map_pairs as study
from evaluation.micro import map_pair_results as result, map_resources as resources
from evaluation.micro import map_scalar, map_spans, two_fields


class MapPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_programs(self):
        meta = self.data["inputs"]
        result.check_inputs(meta)
        for mode in images.MODES:
            programs = {n:meta["programs"][mode+"/"+n] for n in result.NAMES}
            self.assertEqual(programs["Slop"],programs["Check"])
            prior = programs["Prior"]["bytes"]
            delta = {n:programs[n]["bytes"]-prior for n in study.COMPILERS}
            self.assertEqual(delta,{"Prior":0,"High":-8,"Pair":48,"Slop":40,"Earlier":72})
            self.assertEqual(len({programs[n]["image"] for n in study.COMPILERS}),5)
        for name in ("Prior","Earlier","Check","batch","Clang"):
            altered = copy.deepcopy(meta)
            altered["programs"]["process/"+name]["image"] = "0"*64
            with self.assertRaises(ValueError):
                result.check_inputs(altered)

    def test_cases(self):
        cases = study.cases()
        self.assertEqual(set(cases)-set(map_scalar.cases()),{(m,k) for m in images.MODES for k in study.EXTRA})
        self.assertEqual(len(cases),102)
        hashes = self.data["inputs"]["cases"]
        self.assertEqual(len(hashes),51)
        for (_,label),(case,answer) in cases.items():
            self.assertEqual(hashes[label],[digest(case.packet),digest(answer)])
        for label in study.EXTRA:
            case,_ = cases["process",label]
            rows = iter_unpack("<IIII",case.packet[generate.HEADER.size:])
            counts = Counter(k%131072 for k,_,_,_ in rows)
            width = int(label)
            full,tail = divmod(65536,width)
            self.assertEqual(sorted(counts.values()),([tail] if tail else [])+[width]*full)

    def test_schedules(self):
        self.assertEqual(digest((study.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        seeds_used = set()
        for group,(names,seeds) in result.GROUPS.items():
            report = self.data["reports"][group]
            self.assertEqual([o["seed"] for o in report["observations"]],list(seeds))
            for record in report["observations"]:
                host = report["host"][str(record["seed"])]
                self.assertEqual(record,{k:host[k] if k!="seed" else record[k] for k in record})
            expected = {f"{m}/{k}/{n}" for m,k in study.cases() for n in names[1:]}
            self.assertEqual(set(report["measurements"]),expected)
            self.assertEqual({k:two_fields.verdict(v) for k,v in report["measurements"].items()},
                             report["verdicts"])
            with map_spans.schedule(names):
                for seed in seeds:
                    self.assertNotIn(seed,seeds_used)
                    seeds_used.add(seed)
                    orders = [o for b,_,_,o in two_fields.plan(seed,[("process","33")]) if b>=0]
                    self.assertEqual(len(orders),120)
                    self.assertEqual(set(Counter(orders).values()),{1 if len(names)==5 else 20})
                    for peer in names[1:]:
                        self.assertEqual(sum(o.index("Kern")<o.index(peer) for o in orders),60)
        self.assertEqual(len(seeds_used),8)

    def test_counters(self):
        meta = self.data["inputs"]
        hardware = self.data["hardware"]
        result.check_counts(hardware,meta)
        self.assertEqual(sum(map(len,hardware["values"].values())),1884)
        altered = copy.deepcopy(hardware)
        altered["values"]["build/prepared/Check"][0] += 1
        with self.assertRaises(ValueError):
            result.check_counts(altered,meta)

    def test_resource_capture(self):
        data = json.loads((study.ARCHIVE/"resources.json").read_bytes())
        resources.validate(data,self.data["inputs"])
        self.assertEqual(sum(map(len,data["values"].values())),1884)
        modified = copy.deepcopy(data)
        modified["values"]["run/33/Slop"][0][0] += 1
        with self.assertRaises(ValueError):
            resources.validate(modified,self.data["inputs"])

    def test_resource_controls(self):
        record = b"\nKERN_TIME 10 11 1 0 1 30 4 0 1 0\n"
        self.assertEqual(resources.reading(record),[30,4,0])
        for bad in (b"",b"trace"+record,record+record,record[:-2]+b"1\n",record.replace(b"30",b"-1")):
            with self.assertRaises(ValueError):
                resources.reading(bad)
        flat = {str(n):[[9000000,10000,0]] for n in resources.SIZES}
        with self.assertRaises(ValueError):
            resources.bounds([flat,flat])
        rows = {"a/Slop":[[800,4,0]],"a/Check":[[800,4,0]],"a/Prior":[[1200,7,0]]}
        self.assertEqual(resources.direction(rows,"a","Prior",0,(0,50)),"lower")
        for limits in ((800,50),(0,200)):
            self.assertEqual(resources.direction(rows,"a","Prior",0,limits),"open")
        self.assertEqual(resources.direction(rows,"a","Prior",1,(0,200)),"lower")
        rows["a/Check"] = [[1100,10,0]]
        for field in (0,1):
            self.assertEqual(resources.direction(rows,"a","Prior",field,(0,50)),"open")

    def test_decisions(self):
        key = "process/33/"
        reports = copy.deepcopy(self.data["reports"])
        for group in ("parts","repeat"):
            reports[group]["verdicts"][key+"Check"] = "open"
        for peer,groups in (("Prior",("parts","bases","repeat")),("Earlier",("peers","bases"))):
            for g in groups:
                reports[g]["verdicts"][key+peer] = "faster"
            self.assertEqual(result.decision(reports,key,peer),"faster")
            for g in groups:
                reports[g]["verdicts"][key+peer] = "slower"
                self.assertEqual(result.decision(reports,key,peer),"open")
                reports[g]["verdicts"][key+peer] = "faster"
        for g in ("parts","repeat"):
            reports[g]["verdicts"][key+"Check"] = "faster"
            self.assertEqual(result.decision(reports,key,"Earlier"),"open")
            reports[g]["verdicts"][key+"Check"] = "open"

    def test_report(self):
        # Each peer can appear in several groups. Count a case only once,
        # after the decision shared by every row for that peer.
        table = (study.ARCHIVE/"comparisons.csv").read_text()
        rows = list(csv.DictReader(io.StringIO(table)))
        report = (study.ARCHIVE.parents[1]/"map_pairs.md").read_text()
        data = json.loads((study.ARCHIVE/"resources.json").read_bytes())
        limits = resources.validate(data,self.data["inputs"])
        samples = data["values"]

        def score(outcomes,order):
            counts = Counter(outcomes)
            self.assertTrue(counts.keys()<=set(order))
            return " / ".join(str(counts[key]) for key in order)

        timing = ("faster","open","slower")
        counts = ("lower","open","higher")
        for group,size in (("Map",37),("Other",14)):
            labels = {k for (mode,k),(case,_) in study.cases().items()
                      if mode=="process" and (case.operation=="hash_map_lookup")==(group=="Map")}
            self.assertEqual(len(labels),size)
            for name in ("Prior","Earlier","Pair","High",*study.PEERS):
                cases = {(r["mode"],r["case"]):r for r in rows if r["peer"]==name and r["case"] in labels}
                self.assertEqual(len(cases),2*size)
                line = [group,name]
                for mode in ("prepared","process"):
                    line.append(score((cases[mode,k]["time"] for k in labels),timing))
                line.append(score((cases["process",k]["instructions"] for k in labels),counts))
                for field in (0,1):
                    line.append(score((resources.direction(samples,"run/"+k,name,field,limits)
                                       for k in labels),counts))
                self.assertIn("| "+" | ".join(line)+" |",report.splitlines())

    def test_table(self):
        values = copy.deepcopy(self.data["hardware"]["values"])
        reports = copy.deepcopy(self.data["reports"])
        table = result.table(reports,values)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        rows = list(csv.DictReader(io.StringIO(table)))
        self.assertEqual(len(rows),1428)
        self.assertEqual(len({(r["mode"],r["case"],r["peer"]) for r in rows}),816)
        reports["repeat"]["verdicts"]["process/33/Check"] = "slower"
        values["run/33/Check"] = [1]*4
        rows = csv.DictReader(io.StringIO(result.table(reports,values)))
        affected = [r for r in rows if (r["mode"],r["case"])==("process","33")]
        self.assertEqual(len(affected),14)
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

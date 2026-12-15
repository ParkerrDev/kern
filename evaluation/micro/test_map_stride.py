"""Check the strided map comparison, its raw counters and current native output."""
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
from evaluation.micro import bounded_replay, bulk, digest, generate, images, map_pairs, map_spans, map_stride as study
from evaluation.micro import oracle, stride_counts as counters, stride_results as result, two_fields


class Bootstrap(unittest.TestCase):
    def test_equivalence(self):
        # Include tied data and a final batch smaller than either tail.
        with map_spans.schedule(study.GROUPS["readers"][0]):
            samples = {("prepared",str(k),"Check"):
                       [(1+(i*k)%31,1+(7*i*k)%19,i%2==0) for i in range(two_fields.BLOCKS)]
                       for k in range(7)}
            expected = two_fields.estimate(samples,73)
            for size in (121,137,1024,4096,16799,16800):
                self.assertEqual(bounded_replay.estimate(samples,73,size),expected)
            with self.assertRaises(ValueError):
                bounded_replay.estimate(samples,73,120)


class Stride(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_programs(self):
        result.validate(self.data)
        self.assertEqual(digest((study.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        meta = self.data["inputs"]
        for mode in images.MODES:
            row = {n:meta["programs"][mode+"/"+n] for n in study.NAMES}
            prior = row["Prior"]["bytes"]
            self.assertEqual({n:row[n]["bytes"]-prior for n in study.BUILDS},
                             {"Slop":-16,"Prior":0,"Check":-16,"Flat":-4,"Scalar":-312})
            self.assertNotEqual(row["Scalar"]["source"],row["Slop"]["source"])
        for name in ("Scalar","Prior","Clang","Check"):
            altered = copy.deepcopy(meta)
            altered["programs"]["prepared/"+name]["image"] = "0"*64
            with self.assertRaises(ValueError):
                result.check_inputs(altered)

    def test_cases(self):
        cases = study.cases()
        self.assertEqual(len(cases),114)
        self.assertEqual(set(cases)-set(map_pairs.cases()),{(m,k) for m in images.MODES for k in study.EXTRA})
        expected = {k:[digest(c.packet),digest(a)] for (_,k),(c,a) in cases.items()}
        self.assertEqual(self.data["inputs"]["cases"],expected)
        for label in study.EXTRA:
            case,answer = cases["process",label]
            self.assertEqual(cases["prepared",label],(case,answer))
            offset = 3 if label=="offset" else 0
            rows = list(iter_unpack("<IIII",case.packet[generate.HEADER.size+offset:]))
            self.assertEqual(len(rows),65536-int(bool(offset)))
            self.assertEqual(len({k for k,_,_,_ in rows}),4096)
            self.assertGreater(len({v for _,v,_,_ in rows}),64000)
            pairs = {(a,b) for _,_,a,b in rows}
            self.assertEqual(len(answer),1+10*len(rows))
            if label=="absent":
                self.assertEqual(answer,bytes(len(answer)))
            elif label=="repeat":
                self.assertEqual(pairs,{(29,71)})
                self.assertEqual(answer[1:],answer[1:11]*len(rows))
            elif label=="leading":
                self.assertFalse(any(answer[:-30]))
                self.assertEqual(answer[-30:],answer[-10:]*3)
                self.assertEqual(answer[-10::5],b"\x01\x01")
            else:
                self.assertGreater(len(pairs),4000)

    def test_schedules(self):
        used = set()
        for group,(names,seeds) in study.GROUPS.items():
            report = self.data["reports"][group]
            keys = {f"{m}/{k}/{n}" for m,k in study.cases() for n in names[1:]}
            self.assertEqual(set(report["measurements"]),keys)
            self.assertEqual({k:two_fields.verdict(v) for k,v in report["measurements"].items()},report["verdicts"])
            with map_spans.schedule(names):
                for seed in seeds:
                    self.assertNotIn(seed,used)
                    used.add(seed)
                    orders = [o for b,_,_,o in two_fields.plan(seed,[("prepared","zero1")]) if b>=0]
                    self.assertEqual(len(orders),120)
                    self.assertEqual(len(set(orders)),120)
                    for peer in names[1:]:
                        self.assertEqual(sum(o.index("Kern")<o.index(peer) for o in orders),60)

    def test_counters(self):
        for kind in ("memory","instructions"):
            data = copy.deepcopy(self.data[kind])
            self.assertEqual(sum(map(len,data["values"].values())),1864)
            if kind=="memory":
                data["controls"][1]["0"][1][0] += 1
            else:
                data["values"]["build/prepared/Prior"][0] += 1
            with self.assertRaises(ValueError):
                counters.validate(data,self.data["inputs"],kind)

    def test_controls(self):
        for group in study.GROUPS:
            reports = copy.deepcopy(self.data["reports"])
            for report in reports.values():
                report["verdicts"]["process/3/Check"] = "open"
            reports[group]["verdicts"]["process/3/Check"] = "faster"
            reports["readers"]["verdicts"]["process/3/Prior"] = "faster"
            reports["peers"]["verdicts"]["process/3/GCC"] = "slower"
            for name in ("Prior","GCC"):
                self.assertEqual(result.decision(reports,"process/3/",name),"open")
        data = copy.deepcopy(self.data)
        data["instructions"]["values"]["run/3/Check"] = [1]*4
        data["memory"]["values"]["run/3/Check"] = [[1,1,0]]*4
        rows = csv.DictReader(io.StringIO(result.table(data)))
        affected = [r for r in rows if (r["mode"],r["case"])==("process","3")]
        self.assertEqual(len(affected),8)
        for field in ("instructions","peak_kib","minor_faults"):
            self.assertEqual({r[field] for r in affected},{"open"})

    def test_report(self):
        table = result.table(self.data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        report = (study.ARCHIVE.parents[1]/"map_stride.md").read_text().splitlines()
        rows = list(csv.DictReader(io.StringIO(table)))
        self.assertEqual(len(rows),912)
        self.assertEqual(len({(r["mode"],r["case"],r["peer"]) for r in rows}),798)

        def score(items,order=("lower","open","higher")):
            counts = Counter(items)
            self.assertTrue(counts.keys()<=set(order))
            return " / ".join(str(counts[k]) for k in order)

        for group,size in (("Map",43),("Other",14)):
            labels = {k for (mode,k),(case,_) in study.cases().items()
                      if mode=="process" and (case.operation=="hash_map_lookup")==(group=="Map")}
            self.assertEqual(len(labels),size)
            for name in ("Prior","Flat","Scalar",*study.PEERS):
                subset = {(r["mode"],r["case"]):r for r in rows if r["peer"]==name and r["case"] in labels}
                self.assertEqual(len(subset),2*size)
                line = [group,name]
                for mode in ("prepared","process"):
                    line.append(score((subset[mode,k]["time"] for k in labels),("faster","open","slower")))
                for field in ("instructions","peak_kib","minor_faults"):
                    line.append(score(subset["process",k][field] for k in labels))
                self.assertIn("| "+" | ".join(line)+" |",report)


def check_native():
    """Independently of timing, compare both sources in both profiles on both targets."""
    compiler = images.PROJECT/"slop-cross"
    tasks = [(k,pair) for (mode,k),pair in study.cases().items() if mode=="process"]
    for n in (0,1,8,15,16,32):
        vec = generate.vector(str(n),"hash_map_lookup",b"pad"+bytes(n),offset=3)
        tasks.append((str(n),(vec,oracle.answer(vec.operation,vec.packet))))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"program"
        batch = Path(tmp)/"batch.kn"
        batch.write_text(bulk.source())
        for target,runner in (("x86_64",[]),("aarch64",["qemu-aarch64-static"])):
            for options in ([],["--opt"]):
                for src in (batch,images.SOURCES["Kern"]):
                    cmd = [compiler,"build",src,"--io","--no-solver","--target",target]
                    subprocess.run([*cmd,*options,"-o",out],check=True,timeout=30)
                    subprocess.run([compiler,"audit",out],check=True,timeout=30)
                    for label,(case,answer) in tasks:
                        proc = subprocess.run([*runner,out,case.operation],input=case.packet,
                                              capture_output=True,timeout=30,check=True)
                        require((proc.stdout,proc.stderr)==(answer,b""),f"{src.name} {target} {options} {label}")
                    print(src.name,target,options,len(tasks),"complete replies matched")


if __name__=="__main__":
    check_native()

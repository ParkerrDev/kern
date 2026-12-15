"""Test complete replies and the published scalar and batch writer comparisons."""
from collections import Counter, defaultdict
import copy
import csv
import io
from itertools import permutations
import json
import lzma
import math
from pathlib import Path
from struct import iter_unpack
import statistics
import subprocess
import tempfile
import unittest

from evaluation.contract import require
from evaluation.micro import bulk, digest, generate, images, map_stride, map_writer as study
from evaluation.micro import oracle, private_replay, stride_counts, two_fields, writer_results as results


class Writer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_inventory(self):
        results.validate(self.data)
        self.assertEqual(digest((study.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        meta = self.data["inputs"]
        for mode in images.MODES:
            row = {n:meta["programs"][mode+"/"+n] for n in study.NAMES}
            for name,(prior,copy_name) in study.CALLERS.items():
                self.assertEqual(row[name],row[copy_name])
                self.assertEqual(row[name]["bytes"]-row[prior]["bytes"],152)
                self.assertEqual(row[name]["source"],row[prior]["source"])
            self.assertNotEqual(row["Slop"]["source"],row["Batch"]["source"])
        for name in ("Prior","Check","Earlier","Twin","Clang","GCC","Rust"):
            programs = copy.deepcopy(meta["programs"])
            programs["process/"+name]["image"] = "0"*64
            with self.assertRaises(ValueError):
                study.check_programs(programs)

    def test_extra_rows(self):
        cases = study.cases()
        self.assertEqual(set(cases)-set(map_stride.cases()),{(m,k) for m in images.MODES for k in study.EXTRA})
        self.assertEqual(len(cases),126)
        q = 131072
        for label in study.EXTRA:
            case,answer = cases["process",label]
            self.assertEqual(cases["prepared",label],(case,answer))
            offset = 3 if label=="late-odd" else 0
            rows = list(iter_unpack("<IIII",case.packet[generate.HEADER.size+offset:]))
            self.assertEqual(len(rows),65536-int(bool(offset)))
            self.assertEqual(len(answer),1+10*len(rows))
            homes = {}
            first = None
            for i,(k,_,_,_) in enumerate(rows):
                if homes.setdefault(k%q,k)!=k:
                    first = i
                    break
            if label.startswith("late"):
                self.assertEqual(first,32768+int(bool(offset)))
            elif label.startswith("tag"):
                self.assertEqual(first,1)
                self.assertEqual({rows[0][0],rows[1][0]},{0,q})
                self.assertEqual(rows[int(label=="tag-last")][1],0)
            else:
                self.assertEqual(first,1)
                width = 8 if label=="edge-eight" else 9
                self.assertEqual(set(k%q for k,_,_,_ in rows),{q-width})
                self.assertEqual(len(set(k for k,_,_,_ in rows)),width+2)

    def test_orders(self):
        seen = set()
        before = two_fields.NAMES,two_fields.BLOCKS
        for names,seeds in study.GROUPS.values():
            with study.schedule(names):
                for seed in seeds:
                    self.assertNotIn(seed,seen)
                    seen.add(seed)
                    orders = Counter(order for b,_,_,order in two_fields.plan(seed,[("process","base")]) if b>=0)
                    self.assertEqual(orders,{p:3 for p in permutations(("Kern",*names[1:]))})
        self.assertEqual(before,(two_fields.NAMES,two_fields.BLOCKS))
        self.assertEqual(len(seen),8)

    def test_raw_ratios(self):
        # Compute the point estimates directly from the observations,
        # independent of the collector's pairing and bootstrap helpers.
        cases = study.cases()
        scores = ("prepared_ns","wall_ns")
        count = 0
        with lzma.open(study.ARCHIVE/"samples.xz","rb") as stream:
            for group,(names,seeds) in study.GROUPS.items():
                report = self.data["reports"][group]
                for index,seed in enumerate(seeds):
                    raw = stream.readline(private_replay.PROGRAM_LIMIT)
                    obs = report["observations"][index]
                    self.assertEqual((obs["seed"],obs["samples"]),(seed,digest(raw[:-1])))
                    rows = json.loads(raw)
                    seen = set()
                    values = defaultdict(list)
                    self.assertEqual(len(rows),len(cases)*(study.BLOCKS+two_fields.WARM))
                    for block,mode,key,items in rows:
                        self.assertTrue(-two_fields.WARM<=block<study.BLOCKS)
                        self.assertNotIn((block,mode,key),seen)
                        seen.add((block,mode,key))
                        order = [name for name,_ in items]
                        self.assertCountEqual(order,("Kern",*names[1:]))
                        durations = {}
                        for name,item in items:
                            count += 1
                            self.assertEqual((item["exit"],item["output"]),(0,self.data["inputs"]["cases"][key][1]))
                            durations[name] = item[scores[mode=="process"]]
                            self.assertGreater(durations[name],0)
                        if block<0:
                            continue
                        for peer in names[1:]:
                            ratio = durations["Kern"]/durations[peer]
                            values[f"{mode}/{key}/{peer}"].append((ratio,order.index("Kern")<order.index(peer)))
                    self.assertEqual(values.keys(),report["measurements"].keys())
                    for cell,pairs in values.items():
                        actual = report["measurements"][cell][index]
                        self.assertEqual(len(pairs),study.BLOCKS)
                        mean = math.exp(statistics.fmean(math.log(v) for v,_ in pairs))
                        self.assertAlmostEqual(mean,actual["ratio"],places=12)
                        for i,before in enumerate((True,False)):
                            subset = [v for v,b in pairs if b==before]
                            self.assertEqual(len(subset),study.BLOCKS//2)
                            self.assertEqual(statistics.median(subset),actual["order"][i])
            self.assertEqual(stream.read(1),b"")
        self.assertEqual(count,310464)

    def test_counters(self):
        for kind in ("instructions","memory"):
            altered = copy.deepcopy(self.data[kind])
            del altered["values"]["run/2/Twin"]
            with self.assertRaises(ValueError),results.counters() as meter:
                meter.validate(altered,self.data["inputs"],kind)
            self.assertIs(stride_counts.study,map_stride)

    def test_veto_both_schedules_and_counters(self):
        for caller,(_,twin) in study.CALLERS.items():
            data = copy.deepcopy(self.data)
            for group,(names,_) in study.GROUPS.items():
                if names[0]==caller and group.endswith("-peers"):
                    data["reports"][group]["verdicts"]["process/2/"+twin] = "faster"
            data["instructions"]["values"]["run/2/"+twin] = [1]*4
            data["memory"]["values"]["run/2/"+twin] = [[1,1,0]]*4
            rows = list(csv.DictReader(io.StringIO(results.table(data))))
            subset = [r for r in rows if (r["caller"],r["case"],r["mode"])==(caller,"2","process")]
            self.assertEqual(len(subset),6)
            for k in ("time","instructions","peak_kib","minor_faults"):
                self.assertEqual({r[k] for r in subset},{"open"})

    def test_report(self):
        table = results.table(self.data)
        self.assertEqual(table,(study.ARCHIVE/"comparisons.csv").read_text())
        report = (study.ARCHIVE.parents[1]/"map_writer.md").read_text().splitlines()
        rows = list(csv.DictReader(io.StringIO(table)))
        self.assertEqual(len(rows),1512)

        def score(items,order=("lower","open","higher")):
            counts = Counter(items)
            self.assertTrue(counts.keys()<=set(order))
            return " / ".join(str(counts[k]) for k in order)

        for group,size in (("Map",49),("Other",14)):
            labels = {k for (m,k),(case,_) in study.cases().items() if m=="process" and
                      (case.operation=="hash_map_lookup")==(group=="Map")}
            self.assertEqual(len(labels),size)
            for caller,(prior,_) in study.CALLERS.items():
                for peer in (prior,*study.PEERS):
                    subset = {(r["mode"],r["case"]):r for r in rows if r["caller"]==caller and
                              r["peer"]==peer and r["case"] in labels}
                    self.assertEqual(len(subset),2*size)
                    line = [group,caller,peer]
                    for mode in ("prepared","process"):
                        line.append(score((subset[mode,k]["time"] for k in labels),("faster","open","slower")))
                    for k in ("instructions","peak_kib","minor_faults"):
                        line.append(score(subset["process",label][k] for label in labels))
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

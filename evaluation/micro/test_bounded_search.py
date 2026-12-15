"""Check the field oracle, executable pins, trace sites and timing controls."""
from collections import Counter
import csv
from itertools import permutations
import json
from pathlib import Path
from struct import iter_unpack
import unittest

from evaluation.micro import bounded_search as study, bounded_helpers as helpers
from evaluation.micro import bounded_edges, bounded_order, digest, images, prefix_batches, scan_dispatch, two_fields
from evaluation.micro.oracle import HEADER
from evaluation.micro.test_private_cache import direction


def read(name):
    return json.loads((study.PUBLISHED/name).read_bytes())


def pin(name):
    return digest((study.PUBLISHED/name).read_bytes())


class BoundedSearch(unittest.TestCase):
    def test_programs(self):
        report = read("programs.json")
        self.assertEqual(report["sha256"],pin("samples.xz"))
        self.assertEqual(set(report["reports"]),{"2","3","4"})
        for count in study.LIMITS:
            cases = study.programs(count)
            row = report["reports"][str(count)]
            meta = row["inputs"]
            self.assertEqual(meta["study"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()})
            for (_,k),(req,answer) in cases.items():
                _,start,n,cap,right,key = HEADER.unpack_from(req.packet)
                width,hits = study.cases(count)[k]
                buf = req.packet[HEADER.size:]
                self.assertEqual((buf[start],n,cap,right),(count,1+width*count,len(buf),0))
                for i,hit in enumerate(hits):
                    p = start+1+i*width
                    first = buf[p:p+width].find(bytes([key]))
                    self.assertEqual(hit,width if first<0 else first)
                self.assertEqual(answer[0],0)
                self.assertEqual([x for x, in iter_unpack("<Q",answer[1:])],hits)
            for mode in images.MODES:
                for name in two_fields.NAMES:
                    expected = study.source(name,mode,count).encode()
                    self.assertEqual(meta["programs"][mode+"/"+name]["source"],digest(expected))
            expected = {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]}
            self.assertEqual(set(row["measurements"]),expected)
            self.assertEqual(row["verdicts"],{k:two_fields.verdict(v) for k,v in row["measurements"].items()})
            for seed,obs in zip(study.seeds(count),row["observations"],strict=True):
                self.assertEqual(obs["seed"],seed)
                for k in ("cpu","profile","ac","risks","changes","samples"):
                    self.assertEqual(row["host"][str(seed)][k],obs[k])

    def test_probes(self):
        trace = read("trace.json")
        reports = read("programs.json")["reports"]
        for count,limit in study.LIMITS.items():
            self.assertEqual(limit,131072//count)
            programs = reports[str(count)]["inputs"]["programs"]
            for mode in images.MODES:
                pair = trace[f"{count}/{mode}"]
                self.assertEqual(pair["Kern"]["immediate"],pair["Prior"]["immediate"])
                self.assertEqual(programs[mode+"/Kern"]["bytes"],programs[mode+"/Prior"]["bytes"])
                for name,threshold in (("Kern",limit+1),("Prior",8192)):
                    entry = pair[name]
                    self.assertEqual(entry["elf"],programs[mode+"/"+name]["image"])
                    self.assertEqual(entry["limit"],threshold)
                    if mode!="process":
                        continue
                    sites = entry["sites"]
                    self.assertEqual(set(sites),set(study.cases(count)))
                    start = sites["early"]["cpuid"]
                    self.assertEqual(len(start),1)
                    for k,(width,hits) in study.cases(count).items():
                        self.assertTrue(all(p<2033 or p>=2048 for p in hits))
                        detect = width>=threshold and max(hits)>=2048
                        cpuid,xcr = sites[k]["cpuid"],sites[k]["xgetbv"]
                        self.assertEqual((len(cpuid),len(xcr)),(4,1) if detect else (1,0))
                        self.assertEqual(cpuid.count(start[0]),1)
                        for pc in [v for v in cpuid if v!=start[0]]+xcr:
                            self.assertTrue(0<=int(pc,16)-entry["offset"]<entry["size"])

    def test_helpers(self):
        report,trace = read("helpers.json"),read("trace.json")
        self.assertEqual(report["sha256"],pin("helpers.xz"))
        pins = report["helpers"]
        self.assertEqual(set(pins),{key for *_,key in helpers.runs()})
        for n,slot,i,key in helpers.runs():
            meta = pins[key]
            self.assertEqual(meta["runner"],digest(Path(helpers.__file__).read_bytes()))
            self.assertEqual(meta["host"]["samples"],meta["samples"])
            plan = helpers.schedule(n,slot,i)
            self.assertEqual(digest(scan_dispatch.packet(plan)),meta["plan"])
            pair = trace[f"{n}/{images.MODES[i-1]}"]
            for position,entry in enumerate(meta["scans"]):
                name = "Prior" if slot!="identical" and prefix_batches.SLOTS[slot][position] else "Kern"
                self.assertEqual(entry,{k:v for k,v in pair[name].items() if k!="sites"})
            orders = {k:Counter() for k in helpers.grid(n)}
            for block,k,row in plan:
                self.assertEqual(row[2:6],helpers.grid(n)[k])
                if block>=0:
                    orders[k][row[-3:]] += 1
            for counts in orders.values():
                self.assertEqual(counts,{p:10 for p in permutations(range(3))})

    def table(self,name):
        with (study.PUBLISHED/name).open() as source:
            rows = list(csv.DictReader(source))
        keys = {k for n in study.LIMITS for k in helpers.grid(n)}
        self.assertEqual(len(rows),len(keys))
        self.assertEqual({"/".join(v[k] for k in ("batch","bytes","first")) for v in rows},keys)
        for row in rows:
            for peer in ("prior","libc"):
                expected = direction(row,peer) if direction(row,"identical")=="open" else "open"
                self.assertEqual(row[peer],expected)

    def test_table(self):
        self.table("helpers.csv")

    def test_order(self):
        base = read("helpers.json")["helpers"]
        report = read("order.json")
        self.assertEqual(report["sha256"],pin("order.xz"))
        self.assertEqual(set(base),set(report["helpers"]))
        for n,slot,i,key in helpers.runs():
            entry = report["helpers"][key]
            self.assertEqual(entry["runner"],digest(Path(bounded_order.__file__).read_bytes()))
            for field in ("binary","libc","cpu"):
                self.assertEqual(entry[field],base[key][field])
            self.assertEqual(entry["plans"]["shuffle"],base[key]["plan"])
            self.assertEqual(entry["samples"],entry["host"]["samples"])
            self.assertEqual(entry["order"],["shuffle","group"] if i==1 else ["group","shuffle"])
            plans = bounded_order.plans(n,slot,i)
            self.assertEqual(Counter(plans["shuffle"]),Counter(plans["group"]))
            self.assertNotEqual(plans["shuffle"],plans["group"])
            self.assertEqual(entry["plans"],{k:digest(scan_dispatch.packet(v)) for k,v in plans.items()})
        self.table("shuffle.csv")
        self.table("group.csv")

    def test_edge_programs(self):
        record = read("edges/programs.json")
        self.assertEqual(record["sha256"],pin("edges/samples.xz"))
        self.assertEqual(set(record["reports"]),{str(n) for n in study.LIMITS})
        primary = read("trace.json")
        losses = set()
        for table in ("helpers","shuffle","group"):
            with (study.PUBLISHED/(table+".csv")).open() as f:
                for r in csv.DictReader(f):
                    if r["prior"]=="slower":
                        losses.add((int(r["batch"][1:]),int(r["bytes"]),int(r["first"])))
        covered = set()
        for n,end in study.LIMITS.items():
            row = record["reports"][str(n)]
            trace = row["inputs"]["trace"]
            self.assertEqual(row["inputs"],dict(bounded_edges.metadata(study.PUBLISHED,n),trace=trace))
            self.assertEqual(trace["emulator"],primary["emulator"])
            grid = bounded_edges.cases(n)
            self.assertEqual(set(grid.values()),{(w,p) for w in (end,end+1,131072) for p in (128,2048)})
            self.assertEqual(set(trace["cases"]),set(grid))
            for (_,key),(req,answer) in bounded_edges.programs(n).items():
                width,hit = grid[key]
                covered.add((n,width,hit))
                _,start,length,_,right,needle = HEADER.unpack_from(req.packet)
                buf = req.packet[HEADER.size+start:HEADER.size+start+length]
                self.assertEqual((start,buf[0],len(buf),right,needle),(37,n,1+n*width,0,255))
                self.assertEqual(answer,b"\0"+hit.to_bytes(8,"little")*n)
                for i in range(n):
                    pos = 1+i*width
                    self.assertEqual(buf[pos:pos+width].find(bytes([needle])),hit)
                pair = trace["cases"][key]
                self.assertEqual(pair["Kern"]["visits"]==pair["Prior"]["visits"],width>end)
                for name,body in pair.items():
                    detect = hit==2048 and (name=="Prior" or width>end)
                    self.assertEqual((body["calls"],body["cpuid"]),(n,3 if detect else 0))
            expected = {f"{m}/{k}/{p}" for m,k in bounded_edges.programs(n) for p in two_fields.NAMES[1:]}
            self.assertEqual(set(row["measurements"]),expected)
            self.assertEqual(row["verdicts"],{k:two_fields.verdict(v) for k,v in row["measurements"].items()})
            for seed,obs in zip(study.seeds(n),row["observations"],strict=True):
                self.assertEqual(obs["seed"],seed)
                for k in ("cpu","profile","ac","risks","changes","samples"):
                    self.assertEqual(row["host"][str(seed)][k],obs[k])
        self.assertLessEqual(losses,covered)

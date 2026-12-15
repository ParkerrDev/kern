"""Check the record oracle, schedules, traces, host receipts and published classifications."""
from collections import Counter
import csv
from itertools import permutations
import json
from pathlib import Path
from struct import iter_unpack
import unittest

from evaluation.micro import digest, images, prefix_batches as batch, private_replay as archive
from evaluation.micro import scan_dispatch as study, scan_records as records, two_fields
from evaluation.micro.oracle import HEADER
from evaluation.micro.test_private_cache import direction


class RecordOracle(unittest.TestCase):
    def test_first_matches(self):
        for width in (0,1,256,8191,8192):
            hits = [width,0,width//2,max(0,width-1),min(width,128)]
            for key in (0,165,255):
                request,reply = records.payload(width,hits,63,key)
                _,start,n,cap,right,needle = HEADER.unpack_from(request.packet)
                data = request.packet[HEADER.size:]
                self.assertEqual((len(data),0,key),(cap,right,needle))
                self.assertEqual((data[start-1],data[start+n]),(key,key))
                self.assertEqual((data[start],n),(len(hits),1+width*len(hits)))
                expected = []
                for i in range(data[start]):
                    pos = start+1+i*width
                    hit = data[pos:pos+width].find(bytes([needle]))
                    expected.append(width if hit<0 else hit)
                self.assertEqual(expected,hits)
                self.assertEqual(reply[0],0)
                self.assertEqual([x for x, in iter_unpack("<Q",reply[1:])],hits)


class SearchDispatch(unittest.TestCase):
    folder = study.PUBLISHED

    def read(self,name):
        return json.loads((self.folder/name).read_bytes())

    def generator(self):
        return Path(records.__file__).read_bytes()

    def test_programs(self):
        report = self.read("programs.json")
        rows = records.programs()
        self.assertEqual(len(rows),32)
        self.assertEqual(report["inputs"]["study"],digest(self.generator()))
        self.assertEqual(report["inputs"]["cases"],{k:[digest(r.packet),digest(a)] for (_,k),(r,a) in rows.items()})
        self.assertEqual(tuple(r["seed"] for r in report["observations"]),records.SEEDS)
        expected = {f"{m}/{k}/{p}" for m,k in rows for p in two_fields.NAMES[1:]}
        self.assertEqual(set(report["verdicts"]),expected)
        self.assertEqual(set(report["measurements"]),expected)
        for k,v in report["measurements"].items():
            self.assertEqual(len(v),2)
            self.assertEqual(report["verdicts"][k],two_fields.verdict(v))
        for mode in images.MODES:
            inputs = report["inputs"]["programs"]
            self.assertEqual(inputs[mode+"/Kern"]["source"],inputs[mode+"/Prior"]["source"])
            self.assertEqual(inputs[mode+"/GCC"]["source"],inputs[mode+"/Clang"]["source"])

    def test_dispatch(self):
        trace = self.read("trace.json")
        programs = self.read("programs.json")["inputs"]["programs"]
        self.assertEqual(trace["Kern"]["offset"],trace["Prior"]["offset"])
        for name,limit in (("Prior",2),("Kern",4)):
            entry = trace[name]
            self.assertEqual(entry["elf"],programs["process/"+name]["image"])
            self.assertEqual(len(entry["sites"]),len(records.CASES))
            for count,width,p in records.CASES:
                row = entry["sites"][f"{count}-{width}-{p}"]
                # All long fields in these fixtures miss or answer before
                # the earliest possible end of the aligned SSE2 prefix.
                self.assertTrue(width<8192 or p<2033 or p==width)
                probe = width>=256 and p>=128 and (count>limit or width>=8192 and p==width)
                self.assertEqual((len(row["cpuid"]),len(row["xgetbv"])),(4,1) if probe else (1,0))
                startup = entry["sites"]["1-4096-128"]["cpuid"][0]
                self.assertEqual(row["cpuid"].count(startup),1)
                for pc in [v for v in row["cpuid"] if v!=startup]+row["xgetbv"]:
                    self.assertTrue(0<=int(pc,16)-entry["offset"]<entry["size"])

    def test_repeated_grid(self):
        grid = study.grid()
        base = {k:r for k,r in batch.cache_grid("repeat").items() if k.startswith("s/")}
        self.assertEqual(len(base),106)
        self.assertEqual({k:v for k,v in grid.items() if k.startswith("s/")},base)
        self.assertEqual(len(grid),len(set(grid.values())))
        with (self.folder/"helpers.csv").open() as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(grid),len(rows))
        self.assertEqual(set(grid),{"/".join(r[k] for k in ("batch","bytes","first")) for r in rows})
        for row in rows:
            for peer in ("prior","libc"):
                outcome = direction(row,peer) if direction(row,"identical")=="open" else "open"
                self.assertEqual(row[peer],outcome)

    def test_captures(self):
        manifest = self.read(archive.MANIFEST)
        self.assertEqual(manifest["sha256"],digest((self.folder/archive.DATA).read_bytes()))
        host = self.read("host.json")
        pins = dict(manifest["helpers"])
        self.assertEqual(set(pins),{k for _,_,k in archive.records("dispatch")})
        for slot,i,key in archive.records("dispatch"):
            plan = study.schedule(slot,i)
            self.assertEqual(digest(study.packet(plan)),pins[key]["plan"])
            self.assertEqual(digest(Path(study.__file__).read_bytes()),pins[key]["runner"])
            a,b = self.read("trace.json")["Kern"]["sha256"],self.read("trace.json")["Prior"]["sha256"]
            self.assertNotEqual(a,b)
            self.assertEqual([a if t==0 or slot=="identical" else b for t in batch.SLOTS[slot][:2]],
                             pins[key]["scans"])
            orders = {k:Counter() for k in study.grid()}
            for block,k,r in plan:
                if block>=0:
                    orders[k][r[-3:]] += 1
            for counts in orders.values():
                self.assertEqual(counts,{p:10 for p in permutations(range(3))})
        pins.update({str(x["seed"]):x for x in self.read("programs.json")["observations"]})
        self.assertEqual(set(host),set(pins))
        for k,v in pins.items():
            for field in ("cpu","ac","profile","samples","changes","risks"):
                self.assertEqual(host[k][field],v[field])
            self.assertGreaterEqual(host[k]["observations"],2)
            self.assertTrue(host[k]["metrics"]["cpu/busy_pct"]["n"])


class InitialDispatch(SearchDispatch):
    folder = study.PUBLISHED/"initial"

    def generator(self):
        src = super().generator()
        before,after = (self.folder/"source.patch").read_bytes().splitlines()[-2:]
        self.assertEqual((before[:1],after[:1]),(b"-",b"+"))
        self.assertEqual(src.count(before[1:]),1)
        return src.replace(before[1:],after[1:])

    def test_same_work(self):
        initial = self.read("programs.json")["inputs"]
        current = json.loads((study.PUBLISHED/"programs.json").read_bytes())["inputs"]
        for key in ("cases","compiler","prior","libc","tools","modules"):
            self.assertEqual(initial[key],current[key])
        for key,binary in current["programs"].items():
            if key.endswith("/Rust"):
                self.assertNotEqual(initial["programs"][key]["source"],binary["source"])
            else:
                self.assertEqual(initial["programs"][key],binary)
        self.assertEqual(self.read("trace.json"),json.loads((study.PUBLISHED/"trace.json").read_bytes()))
        other = json.loads((study.PUBLISHED/archive.MANIFEST).read_bytes())["helpers"]
        for name,record in self.read(archive.MANIFEST)["helpers"].items():
            for key in ("scans","plan","probe","runner","libc","cpu"):
                self.assertEqual(record[key],other[name][key])

"""Check exact program inputs, probe paths, placement and interval decisions."""
from collections import Counter
import csv
from itertools import permutations
import json
from pathlib import Path
import unittest

from evaluation.micro import bounded_helpers, digest, images, prefix_batches as batch
from evaluation.micro import restart_helpers as helpers, scan_dispatch, scan_restart as study, two_fields
from evaluation.micro.oracle import HEADER
from evaluation.micro.test_private_cache import direction


def read(folder,filename="programs.json"):
    return json.loads((study.PUBLISHED.parent/folder/filename).read_bytes())


def pin(name):
    return digest((study.PUBLISHED/name).read_bytes())


class ScanRestart(unittest.TestCase):
    def test_rebuilt_programs(self):
        archive = read("scan_restart")
        self.assertEqual(archive["sha256"],pin("samples.xz"))
        self.assertEqual(set(archive["reports"]),{"0","2","3","4"})
        for n in study.COUNTS:
            r = archive["reports"][str(n)]
            earlier = read("bounded_search")["reports"][str(n)] if n else read("third_group")
            meta = r["inputs"]
            self.assertEqual(meta["runner"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(meta["libc"],earlier["inputs"]["libc"])
            for mode in images.MODES:
                for name in two_fields.NAMES[1:]:
                    old = "Kern" if name=="Prior" else name
                    self.assertEqual(meta["programs"][mode+"/"+name],earlier["inputs"]["programs"][mode+"/"+old])
                pair = [meta["programs"][mode+"/"+k] for k in ("Kern","Prior")]
                self.assertEqual([pair[0][k] for k in ("source","bytes")],[pair[1][k] for k in ("source","bytes")])
                self.assertNotEqual(pair[0]["image"],pair[1]["image"])
            rows = study.programs(n)
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in rows.items()})
            self.assertEqual({f"{m}/{k}/{p}" for m,k in rows for p in two_fields.NAMES[1:]},set(r["measurements"]))
            self.assertEqual({k:two_fields.verdict(v) for k,v in r["measurements"].items()},r["verdicts"])
            for seed,h in zip(study.seeds(n),r["observations"],strict=True):
                self.assertEqual(h["seed"],seed)
                for key in ("cpu","profile","ac","risks","changes","samples"):
                    self.assertEqual(h[key],r["host"][str(seed)][key])

    def test_trace_and_answers(self):
        results = read("scan_restart")["reports"]
        for n in study.COUNTS:
            meta = results[str(n)]["inputs"]
            trace = meta["trace"]["scans"]
            for mode in images.MODES:
                pair = [trace[mode+"/"+k] for k in ("Kern","Prior")]
                self.assertEqual(pair[0]["offset"],pair[1]["offset"])
                for who,entry in zip(("Kern","Prior"),pair,strict=True):
                    self.assertEqual(entry["size"],1005)
                    self.assertEqual(entry["elf"],meta["programs"][mode+"/"+who]["image"])
            for (_,k),(req,answer) in study.programs(n).items():
                count,width,hit = (n,*study.cases(n)[k]) if n else map(int,k.split("-"))
                _,start,length,_,right,key = HEADER.unpack_from(req.packet)
                body = req.packet[HEADER.size+start:HEADER.size+start+length]
                self.assertEqual((len(body),body[0],right),(1+count*width,count,0))
                for i in range(count):
                    begin = 1+i*width
                    pos = body[begin:begin+width].find(bytes([key]))
                    self.assertEqual(width if pos<0 else pos,hit)
                self.assertEqual(answer,b"\0"+hit.to_bytes(8,"little")*count)
                limit = study.base.LIMITS[n]+1 if n else 8192
                probe = width>=limit and hit>=2048 or count>4 and width>=256 and hit>=192
                for name in ("Kern","Prior"):
                    site = trace["process/"+name]["sites"][k]
                    self.assertEqual((site["calls"],site["cpuid"],site["xgetbv"]),
                                     (count,3,1) if probe else (count,0,0))

    def test_placements(self):
        programs = read("scan_restart")["reports"]
        data = read("scan_restart","helpers.json")
        self.assertEqual(data["sha256"],pin("helpers.xz"))
        self.assertEqual(set(data["helpers"]),{key for *_,key in helpers.jobs()})
        for n,slot,i,key in helpers.jobs():
            meta = data["helpers"][key]
            inputs = programs[str(n)]["inputs"]
            self.assertEqual(meta["runner"],digest(Path(helpers.__file__).read_bytes()))
            self.assertEqual(meta["libc"],inputs["libc"])
            self.assertEqual(meta["harness"],digest((batch.ROOT/"prefix_batches.c").read_bytes()))
            self.assertEqual(meta["host"]["samples"],meta["samples"])
            a,b = meta["scans"]
            self.assertEqual(b["offset"]-a["offset"],8192)
            for entry,target in zip((a,b),batch.SLOTS[slot][:2],strict=True):
                name = "Prior" if slot!="identical" and target else "Kern"
                self.assertEqual(entry["program"],images.MODES[i-1]+"/"+name)
                code = inputs["trace"]["scans"][entry["program"]]
                self.assertEqual(entry["sha256"],code["sha256"])
                self.assertEqual(entry["offset"]%4096,code["offset"]%4096)
            grid = helpers.cases(n)
            plan = helpers.schedule(n,slot,i)
            self.assertEqual(digest(scan_dispatch.packet(plan)),meta["plan"])
            orders = {k:Counter() for k in grid}
            for block,k,row in plan:
                self.assertEqual(row[2:6],grid[k])
                if block>=0:
                    orders[k][row[-3:]] += 1
            for counts in orders.values():
                self.assertEqual(counts,{p:10 for p in permutations(range(3))})

    def test_outcomes(self):
        with (study.PUBLISHED/"helpers.csv").open() as f:
            rows = list(csv.DictReader(f))
        expected = {key for n in study.COUNTS for key in helpers.cases(n)}
        self.assertEqual(len(rows),len(expected))
        self.assertEqual({"/".join(r[k] for k in ("batch","bytes","first")) for r in rows},expected)
        for n in study.base.LIMITS:
            self.assertTrue(bounded_helpers.grid(n).items()<=helpers.cases(n).items())
        for row in rows:
            for peer in ("prior","libc"):
                result = direction(row,peer) if direction(row,"identical")=="open" else "open"
                self.assertEqual(row[peer],result)

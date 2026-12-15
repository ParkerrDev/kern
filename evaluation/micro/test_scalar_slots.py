"""Check the scalar displacement study against the archived programs and controls."""
import csv
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, images, scalar_slots as study, scan_restart
from evaluation.micro import single_search, slot_counts, slot_results, two_fields


def read(folder):
    return json.loads((folder/"programs.json").read_bytes())


class ScalarSlots(unittest.TestCase):
    def test_images(self):
        data = read(study.PUBLISHED)
        prior = read(scan_restart.PUBLISHED)["reports"]
        self.assertEqual(data["sha256"],digest((study.PUBLISHED/"samples.xz").read_bytes()))
        self.assertEqual(set(data["reports"]),{label for g in study.GROUPS for label,_,_ in study.jobs(g)})
        for group in study.GROUPS:
            meta = data["reports"][group]["inputs"]
            self.assertEqual(meta["script"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(set(meta["unchanged"]),{m+"/"+a for m in images.MODES for a in ("x86_64","aarch64")})
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in study.cases(group).items()})
            for mode in images.MODES:
                current,old = (meta["programs"][mode+"/"+k] for k in ("Kern","Prior"))
                self.assertEqual(current["source"],old["source"])
                self.assertLess(current["bytes"],old["bytes"])
                if group!="operations":
                    base = prior["0" if group=="loop" else group[-1]]["inputs"]
                    for name in two_fields.NAMES[1:]:
                        who = "Kern" if name=="Prior" else name
                        self.assertEqual(meta["programs"][mode+"/"+name],base["programs"][mode+"/"+who])

    def test_counts(self):
        reports = read(study.PUBLISHED)["reports"]
        for group in study.GROUPS:
            meta = reports[group]["inputs"]
            trace = meta["trace"]["counts"]
            expected = {k for _,k in study.cases(group) if group!="operations" or k.endswith("-4096")}
            self.assertEqual(set(trace),expected)
            for key,pair in trace.items():
                a,b = pair["Prior"],pair["Kern"]
                if group=="operations":
                    reads,writes = 1,1
                else:
                    n = (len(study.scan_loops.CASES[key][1]) if key in study.scan_loops.CASES
                         else int(key.split("-")[0])) if group=="loop" else int(group[-1])
                    reads,writes = 2*n+1,n
                for name,item in pair.items():
                    self.assertEqual((item["reads"],item["writes"]),(reads,writes))
                    size = meta["programs"]["process/"+name]["bytes"]
                    self.assertEqual(8*item["words"]+item["tail"],size-4)
                    self.assertLess(item["tail"],8)
                startup = 4*(a["words"]-b["words"])+5*(a["tail"]-b["tail"])
                self.assertEqual(a["startup"]-b["startup"],startup)
                self.assertEqual(a["total"]-b["total"],reads+writes+startup)

    def test_pairing(self):
        reports = read(study.PUBLISHED)["reports"]
        for group in study.GROUPS:
            for label,seeds,copies in study.jobs(group):
                r = reports[label]
                names = tuple(single_search.COPIES) if copies else two_fields.NAMES
                keys = {f"{m}/{k}/{p}" for m,k in study.inputs(group,copies) for p in names[1:]}
                self.assertEqual(set(r["measurements"]),keys)
                self.assertEqual({k:two_fields.verdict(v) for k,v in r["measurements"].items()},r["verdicts"])
                for index,(seed,h) in enumerate(zip(seeds,r["observations"],strict=True)):
                    self.assertEqual(seed,h["seed"])
                    for k in ("profile","ac","changes","risks","samples","cpu"):
                        self.assertEqual(h[k],r["host"][str(seed)][k])
                    modes = ("prepared",) if copies else images.MODES
                    slots = [study.slot_name(m,p,index,copies) for m in modes for p in names]
                    self.assertEqual({len(s) for s in slots},{2})
                    self.assertEqual(len(slots),len(set(slots)))
                    self.assertEqual(slots[:5],["1" + n if copies else "0" + n
                                                 for n in ("43210" if index else "01234")])

    def test_control_veto(self):
        key = "prepared/item"
        call = {"verdicts":{key+"/Prior":"faster",key+"/GCC":"slower"}}
        checks = {"verdicts":{key+"/Same":"open",key+"/Twin":"open"},"outcomes":{"item":"faster"}}
        self.assertEqual(slot_results.verdict(call,checks,key,"Prior"),"faster")
        checks["outcomes"]["item"] = "open"
        self.assertEqual(slot_results.verdict(call,checks,key,"Prior"),"open")
        self.assertEqual(slot_results.verdict(call,checks,key,"GCC"),"slower")
        for peer in ("Same","Twin"):
            checks["verdicts"][key+"/"+peer] = "slower"
            self.assertEqual(slot_results.verdict(call,checks,key,"GCC"),"open")
            checks["verdicts"][key+"/"+peer] = "open"

    def test_hardware_counts(self):
        slot_counts.replay(slot_counts.OUTPUT)
        records = json.loads(slot_counts.OUTPUT.read_bytes())
        reports = read(study.PUBLISHED)["reports"]
        for group in study.GROUPS:
            meta = reports[group]["inputs"]
            for label,compiler in (("Kern",meta["tools"]["kern-cross"]["sha256"]),("Prior",meta["prior"])):
                self.assertEqual(records["inputs"]["tools"][label+"/slop-cross"],compiler)
        self.assertEqual(records["host"]["cpu"],records["inputs"]["cpu"])
        self.assertEqual(sum(map(len,records["counts"].values())),1800)

    def test_reject_partial_hardware_counters(self):
        active = "18999,,cpu_core/instructions/u,35166,100.00,,"
        other = "<not counted>,,cpu_atom/instructions/u,0,0.00,,"
        self.assertEqual(slot_counts.reading([other,active]),("cpu_core/instructions/u",18999))
        for rows in ([active,active],[other],[active.replace("100.00","99.50")],
                     [active.replace("instructions","cycles")],[active.replace("35166","0")]):
            with self.assertRaises(ValueError):
                slot_counts.reading(rows)

    def test_table(self):
        reports = read(study.PUBLISHED)["reports"]
        path = study.PUBLISHED/"comparisons.csv"
        self.assertEqual(path.read_text(),slot_results.table(reports))
        with path.open() as source:
            self.assertEqual(len(list(csv.DictReader(source))),82*2*4)

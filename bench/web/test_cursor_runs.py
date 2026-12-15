"""Exercise recovery fixtures and replay invariants for rolling cursor runs."""
from copy import deepcopy
import gzip
import json
import unittest

import cursor_report as report


def reference(pattern):
    """Independent last-64 sum and FNV over zero-based little-endian words."""
    mask = (1<<32)-1
    seed = 0x154a7
    history = [0]*64
    pos = total = rejected = 0
    h32 = h64 = 2166136261
    for i in range(report.old.ROWS+4):
        if i>=report.old.ROWS:
            value = -123456789
        else:
            seed ^= (seed<<13)&mask
            seed ^= seed>>17
            seed ^= (seed<<5)&mask
            bad = i%2048 in (0,4,8) if pattern=="pulse" else seed<1<<28
            if bad:
                value = -1
                rejected += 1
            else:
                total -= history[pos]
                history[pos] = seed%65536
                total += history[pos]
                pos = (pos+1)%64
                value = total
        h32 = ((h32^(value&mask))*16777619)&mask
        if i<report.old.ROWS+2:
            h64 = ((h64^(value&mask))*16777619)&mask
            h64 = ((h64^((value>>32)&mask))*16777619)&mask
    return rejected,h32,h64


class Cursor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.webkit = report.validate()
        cls.code = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))

    def test_answers(self):
        for key in ("pulse","sparse"):
            self.assertEqual(reference(key),(report.REJECTED[key],report.HASHES["i32"][key],
                                             report.HASHES["i64"][key]))

    def test_archive(self):
        report.published()
        rows = list(report.comparisons(self.runs))
        self.assertEqual(len(rows),56)
        for row in rows:
            if row[-1]:
                self.assertEqual(row[3:-2],["uncertain"]*len(report.FIELDS))
        scored = exploratory = samples = 0
        for trials in self.runs.values():
            for tag,run in trials.items():
                count = len(report.TAGS[tag].NAMES)
                rounds = count*len(report.TAGS[tag].KEYS)*len(run["engines"]["forward"])*2
                if tag in ("first","second"):
                    scored += rounds
                else:
                    exploratory += rounds
                samples += count*rounds
        self.assertEqual((scored,exploratory,samples),(3136,704,49536))

    def test_binaries(self):
        for issue in ("prior","grouped","strategy","listing","webkit","function"):
            builds,opt = deepcopy(self.builds),deepcopy(self.webkit)
            meta = builds["i64"]
            if issue in ("prior","grouped"):
                meta["modules"][issue.title()]["bytes"] -= 1
            elif issue=="strategy":
                meta["generated"]["bytes"] -= 1
            elif issue=="listing":
                meta["modules"]["C bytes"]["maps"]["batch"]["listing"] = "0"*64
            elif issue=="function":
                opt["i64"]["C bytes"]["index"] += 1
            else:
                opt["i64"]["Slop"]["lines"].pop()
            with self.assertRaises(ValueError):
                report.check_build(builds,self.code,opt)

    def test_raw(self):
        for word,group in self.runs.items():
            for tag,data in group.items():
                for issue in ("answer","guard","count","zero","source","order","control","outlier"):
                    trial = deepcopy(data)
                    key = "sparse" if "sparse" in report.TAGS[tag].KEYS else "scattered"
                    row = trial["engines"]["reverse"]["node"]["results"][key]
                    if issue=="answer":
                        row["hash"] ^= 1
                    elif issue=="guard":
                        row["checkedWords"] -= 1
                    elif issue=="count":
                        row["rejected"] += 1
                    elif issue=="zero":
                        row["samples"]["C select"].append(0)
                    elif issue=="source":
                        trial["sources"].clear()
                    elif issue=="order":
                        trial["orders"]["forward"][0].reverse()
                    elif issue=="control":
                        trial["modules"]["C select"]["base"] = 0
                    else:
                        row["samples"]["C select"][0] = float("inf")
                    with self.assertRaises(ValueError):
                        report.check_run(word,tag,trial,self.builds[word],{})

    def test_controls(self):
        row = dict.fromkeys(report.b.NAMES,4)
        row.update(Slop=2,**{"Slop B":2,"C bytes":1})
        self.assertEqual(report.verdict([row],report.w.PEERS,report.b),"lead")
        self.assertEqual(report.verdict([row],report.b.PEERS,report.b),"loss")
        row["C select B"] = 5
        self.assertEqual(report.verdict([row],report.b.PEERS,report.b),"uncertain")


if __name__=="__main__":
    unittest.main()

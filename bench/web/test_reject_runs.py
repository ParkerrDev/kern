"""Exercise rejection fixtures and replay invariants for rolling sums."""
from copy import deepcopy
import gzip
import json
import unittest

import reject_report as report
from byte_report import verdict


def answers(pattern):
    """Compute the expected two word hashes with independent xorshift and ring state."""
    mask = 0xffffffff
    seed = 0x154a7
    recent = [0]*64
    slot = total = bad = 0
    h32 = h64 = 2166136261
    for i in range(2097155+4):
        seed ^= seed*8192 & mask
        seed ^= seed//131072
        seed ^= seed*32 & mask
        if i>=2097155:
            result = -123456789
        elif pattern=="above" or i%37<19:
            result = -1
            bad += 1
        else:
            value = seed&65535
            total += value-recent[slot]
            result = total
            recent[slot] = value
            slot = (slot+1)%64
        h32 = ((h32^(result&mask))*16777619)&mask
        if i<2097155+2:
            h64 = ((h64^(result&mask))*16777619)&mask
            h64 = ((h64^((result>>32)&mask))*16777619)&mask
    return bad,h32,h64


class Rejections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.webkit = report.validate()
        cls.code = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))

    def test_answers(self):
        for key in ("above","intervals"):
            expected = report.REJECTED[key], report.HASHES["i32"][key], report.HASHES["i64"][key]
            self.assertEqual(answers(key),expected)

    def test_intervals(self):
        # Cross-check the model with actual four-word OR and AND tests.
        for second,long in [(4,256),(16,1024)]:
            retry = stop = checked = spans = 0
            for i in range(0,report.old.ROWS-3,4):
                if i>=stop:
                    a,b,c,d = [(65536 if j%37<19 else 0) + (j&65535) for j in range(i,i+4)]
                    if a|b|c|d <= 65535:
                        retry = 0
                        continue
                    if a&b&c&d > 65535:
                        continue
                    retry += 1
                    if retry==3:
                        retry = 0
                        spans += 1
                        stop = (i|(long-1))+1
                    elif retry==2:
                        stop = (i|(second-1))+1
                checked += 4
            self.assertEqual(report.interval_paths(second,long),(checked,spans))

    def test_archive(self):
        report.published()
        rows = list(report.comparisons(self.runs))
        self.assertEqual(len(rows),72)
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
        self.assertEqual((scored,exploratory,samples),(4032,768,62592))

    def test_binaries(self):
        for issue in ("prior","probe","strategy","listing","webkit","function"):
            builds,opt = deepcopy(self.builds),deepcopy(self.webkit)
            meta = builds["i64"]
            if issue in ("prior","probe"):
                meta["modules"]["Byte" if issue=="probe" else "Prior"]["bytes"] -= 1
            elif issue=="strategy":
                meta["generated"]["bytes"] -= 1
            elif issue=="listing":
                meta["modules"]["C runs"]["maps"]["batch"]["listing"] = "0"*64
            elif issue=="function":
                opt["i64"]["C runs"]["index"] += 1
            else:
                opt["i64"]["Slop"]["lines"].pop()
            with self.assertRaises(ValueError):
                report.check_build(builds,self.code,opt)

    def test_raw(self):
        for word,group in self.runs.items():
            for tag,data in group.items():
                for issue in ("answer","guard","count","zero","source","order","control","outlier"):
                    trial = deepcopy(data)
                    key = "sparse" if "sparse" in report.TAGS[tag].KEYS else "edges"
                    row = trial["engines"]["reverse"]["node"]["results"][key]
                    if issue=="answer":
                        row["hash"] ^= 1
                    elif issue=="guard":
                        row["checkedWords"] -= 1
                    elif issue=="count":
                        row["rejected"] += 1
                    elif issue=="zero":
                        row["samples"]["C groups"].append(0)
                    elif issue=="source":
                        trial["sources"].clear()
                    elif issue=="order":
                        trial["orders"]["forward"][0].reverse()
                    elif issue=="control":
                        trial["modules"]["C groups"]["base"] = 0
                    else:
                        row["samples"]["C groups"][0] = float("inf")
                    with self.assertRaises(ValueError):
                        report.check_run(word,tag,trial,self.builds[word],{})

    def test_fill_relocation(self):
        fn = self.builds["i32"]["modules"]["Fill"]["maps"]["batch"]
        expected = self.code[fn["listing"]]
        line = next(i for i,s in enumerate(expected) if "<fill-page>" in s)
        for page in ("555abc123","563404123"):
            raw = expected.copy()
            raw[line] = raw[line].replace("<fill-page>+0x","0x"+page)
            self.assertEqual(report.relocate_fill(raw),expected)
        raw[line] = raw[line][:-3]+"001"
        self.assertNotEqual(report.relocate_fill(raw),expected)
        raw[line+4] = raw[line+4].replace("call rax","call rbx")
        with self.assertRaises(ValueError):
            report.relocate_fill(raw)
        with self.assertRaises(ValueError):
            report.relocate_fill(raw+raw)

    def test_controls(self):
        row = dict.fromkeys(report.b.NAMES,4)
        row.update(Slop=2,**{"Slop B":2,"C runs":1,"C runs B":1})
        self.assertEqual(verdict([row],report.c.PEERS,report.b),"lead")
        self.assertEqual(verdict([row],report.b.PEERS,report.b),"loss")
        tie = dict(row,**{"C runs":2,"C runs B":2})
        self.assertEqual(verdict([tie],report.b.PEERS,report.b),"tie")
        self.assertEqual(verdict([row,tie],report.b.PEERS,report.b),"uncertain")
        row["C runs B"] = 2
        self.assertEqual(verdict([row],report.b.PEERS,report.b),"uncertain")


if __name__=="__main__":
    unittest.main()

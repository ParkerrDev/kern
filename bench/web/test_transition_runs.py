"""Exercise transition fixtures and replay invariants for rolling sums."""
from copy import deepcopy
import gzip
import json
import unittest

import transition_report as report
from byte_report import verdict


def answers(pattern):
    """Compute both output hashes independently and retain the rejection flags."""
    seed = 0x154a7
    mask = 0xffffffff
    rows = 2097155
    recent = [0]*64
    rejected = bytearray(rows)
    left = slot = total = 0
    high = False
    h32 = h64 = 2166136261
    for i in range(rows+4):
        if i>=rows:
            result = -123456789
        else:
            seed ^= seed*8192 & mask
            seed ^= seed//131072
            seed ^= seed*32 & mask
            if pattern=="irregular":
                if left==0:
                    high = not high
                    left = 1+seed//(1<<27)
                left -= 1
            else:
                high = i%21<11 if pattern=="short" else i%37<19
            if high:
                rejected[i] = 1
                result = -1
            else:
                value = seed%65536
                total += value-recent[slot]
                result = total
                recent[slot] = value
                slot = (slot+1)%64
        h32 = ((h32^(result&mask))*16777619)&mask
        if i<rows+2:
            h64 = ((h64^(result&mask))*16777619)&mask
            h64 = ((h64^((result>>32)&mask))*16777619)&mask
    return (sum(rejected),h32,h64),rejected


def model(rejected,reset):
    # These three patterns always set bit 16 on errors. Every group
    # containing only errors passes the AND test at either width.
    short = long = checked = misses = stop = 0
    for i in range(0,len(rejected)-3,4):
        if i>=stop:
            count = sum(rejected[i:i+4])
            if count in (0,4):
                if count==0 or reset:
                    misses = 0
                continue
            misses += 1
            if misses==2:
                short += 1
                stop = (i//16+1)*16
            elif misses==3:
                long += 1
                misses = 0
                stop = (i//1024+1)*1024
        checked += 4
    return [short,long,checked]


class Transitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.webkit = report.validate()
        cls.code = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))

    def test_answers_and_paths(self):
        paths = report.read(report.ROOT/"trace.json")
        for key in ("intervals","short","irregular"):
            expected = report.REJECTED[key], report.HASHES["i32"][key], report.HASHES["i64"][key]
            totals,flags = answers(key)
            self.assertEqual(totals,expected)
            for name in ("Prior","Slop"):
                counts = model(flags,name=="Slop")
                for word in report.old.WIDTHS:
                    self.assertEqual(paths[word][key][name],counts)

    def test_trace(self):
        for issue in ("width","short","count","program"):
            traces = report.read(report.ROOT/"trace.json")
            if issue=="width":
                traces["i64"]["intervals"]["Slop"][2] += 4
            else:
                for data in traces.values():
                    if issue=="short":
                        data["intervals"]["Slop"] = [0,1,4]
                    elif issue=="count":
                        data["short"]["Slop"][2] += 1
                    else:
                        del data["valid"]["Prior"]
            with self.assertRaises(ValueError):
                report.trace.check(traces)

    def test_archive(self):
        report.published()
        self.assertIn("eight exploratory or sixteen final samples",report.render())
        rows = list(report.comparisons(self.runs))
        self.assertEqual(len(rows),88)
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
        self.assertEqual((scored,exploratory,samples),(5632,1024,98304))

    def test_binaries(self):
        for issue in ("prior","probe","strategy","listing","webkit","function"):
            builds,opt = deepcopy(self.builds),deepcopy(self.webkit)
            meta = builds["i64"]
            if issue in ("prior","probe"):
                meta["modules"]["Tagged" if issue=="probe" else "Prior"]["bytes"] -= 1
            elif issue=="strategy":
                meta["generated"]["bytes"] -= 1
            elif issue=="listing":
                meta["modules"]["C tagged"]["maps"]["batch"]["listing"] = "0"*64
            elif issue=="function":
                opt["i64"]["C tagged"]["index"] += 1
            else:
                opt["i64"]["Slop"]["lines"].pop()
            with self.assertRaises(ValueError):
                report.check_build(builds,self.code,opt)

    def test_webkit_orders(self):
        for word,regs in (("i32",("567","56a","%r12","%r15","%r11")),
                          ("i64",("523","526","%rdi","%r11","%rsi"))):
            actual = deepcopy(self.webkit)
            capture = actual[word]["C reset"]
            lines = capture["lines"]
            mov,at,left,right,dest = regs
            if capture["digest"]==report.RESET_ORDERS[word][1]:
                left,right = right,left
            i = lines.index(f"{mov} mov {left}, {dest}")
            self.assertEqual(lines[i+1],f"{at} and {right}, {dest}")
            lines[i:i+2] = [f"{mov} mov {right}, {dest}", f"{at} and {left}, {dest}"]
            capture["digest"] = report.jsc.digest(lines)
            report.check_webkit(self.builds,self.webkit,actual)
            lines[i+1] = f"{at} and {right}, {dest}"
            with self.assertRaises(ValueError):
                report.check_webkit(self.builds,self.webkit,actual)
            capture["digest"] = report.jsc.digest(lines)
            with self.assertRaises(ValueError):
                report.check_webkit(self.builds,self.webkit,actual)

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

    def test_observer(self):
        for issue in ("missing","overlap","length"):
            times = report.read(report.ROOT/"elapsed.json")
            case = times["i64"]["first"]
            if issue=="missing":
                case.pop()
            elif issue=="overlap":
                case[1][0] = case[0][1]-1
            else:
                case[0][1] = case[0][0]+1
            with self.assertRaises(ValueError):
                list(report.durations(self.runs,times))

    def test_controls(self):
        row = dict.fromkeys(report.b.NAMES,4)
        row.update(Slop=2,**{"Slop B":2,"C tagged":1,"C tagged B":1})
        self.assertEqual(verdict([row],report.b.prev.PEERS,report.b),"lead")
        self.assertEqual(verdict([row],report.b.PEERS,report.b),"loss")
        tie = dict(row,**{"C tagged":2,"C tagged B":2})
        self.assertEqual(verdict([tie],report.b.PEERS,report.b),"tie")
        self.assertEqual(verdict([row,tie],report.b.PEERS,report.b),"uncertain")
        row["C tagged B"] = 2
        self.assertEqual(verdict([row],report.b.PEERS,report.b),"uncertain")


if __name__=="__main__":
    unittest.main()

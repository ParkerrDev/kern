"""Check independent inputs, output hashes, branches and schedule controls."""
from copy import deepcopy
import gzip
import json
import unittest

import window_span_report as report
from test_transition_runs import answers as earlier_answers
from byte_report import verdict


def answers(key,rows=2097155):
    """Independent fixtures with a shift register for the last 64 valid readings."""
    from collections import deque
    ring = deque([0]*64)
    seed,mask = 0x154a7,0xffffffff
    left = total = 0
    noise = False
    rejected = bytearray(rows)
    a = b = 2166136261
    for i in range(rows+4):
        if i>=rows:
            result = -123456789
        else:
            seed ^= seed*8192 & mask
            seed ^= seed//131072
            seed ^= seed*32 & mask
            offset = i%8192
            hit = seed<1<<30
            if key=="drift":
                if not left:
                    noise = not noise
                    left = 257+seed//(1<<20)
                left -= 1
                bad = noise and hit
            elif key=="switch":
                bad = hit if offset<192 else (offset-192)%37<19
            elif key=="islands":
                bad = i%4096 in range(0,48,4)
            elif key=="bands":
                bad = offset<1536 and hit
            else:
                raise ValueError(key)
            if bad:
                rejected[i] = 1
                result = -1
            else:
                ring.append(seed%65536)
                total += ring[-1]-ring.popleft()
                result = total
        a = ((a^(result&mask))*16777619)&mask
        if i<rows+2:
            b = ((b^(result&mask))*16777619)&mask
            b = ((b^((result>>32)&mask))*16777619)&mask
    return (sum(rejected),a,b),rejected


def model(flags,current):
    """Count consecutive misses in rows, with no packed fields or byte tags."""
    end = len(flags)//4*4
    short = initial = prior = recent = checked = 0
    row = misses = deadline = 0
    while row<end:
        count = sum(flags[row:row+4])
        if count in (0,4):
            misses = 0
            row += 4
            continue
        misses += 1
        if misses==1:
            span = 4
        elif current and row<deadline:
            span = 2048
            recent += 1
        elif misses==2:
            span = 16
            short += 1
        elif current:
            span = 256
            initial += 1
        else:
            span = 1024
            prior += 1
        stop = min((row//span+1)*span,end)
        if span>16:
            misses = 0
            deadline = stop+2048
        checked += stop-row
        row = stop
    return [short,initial,prior,recent,checked]


class WindowSpans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.webkit = report.validate()
        cls.code = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))

    def test_answers_and_paths(self):
        paths = report.read(report.ROOT/"trace.json")
        for key in ("islands","switch","bands","drift","irregular","short"):
            expected = report.REJECTED[key],report.HASHES["i32"][key],report.HASHES["i64"][key]
            totals,flags = (earlier_answers if key in ("irregular","short") else answers)(key)
            self.assertEqual(totals,expected)
            for name in ("Prior","Slop"):
                counts = model(flags,name=="Slop")
                for word in report.old.WIDTHS:
                    self.assertEqual(paths[word][key][name],counts)

    def test_exact_deadline(self):
        for gap in (2036,2040,2044,2048,2052):
            flags = bytearray(4101)
            for i in [0,4,16,256+gap,260+gap]:
                flags[i] = 1
            short,initial,_,recent,_ = model(flags,True)
            self.assertEqual(initial,1)
            self.assertEqual(recent,int(gap+4<2048))
            self.assertEqual(short+recent,2)

    def test_trace(self):
        for issue in ("width","short","count","program"):
            traces = report.read(report.ROOT/"trace.json")
            if issue=="width":
                traces["i64"]["intervals"]["Slop"][2] += 4
            else:
                for data in traces.values():
                    if issue=="short":
                        data["intervals"]["Slop"] = [0,0,0,1,4]
                    elif issue=="count":
                        data["short"]["Slop"][2] += 1
                    else:
                        del data["valid"]["Prior"]
            with self.assertRaises(ValueError):
                report.trace.check(traces)

    def test_archive(self):
        report.published()
        self.assertIn("eight exploratory or eighteen final samples",report.render())
        rows = list(report.comparisons(self.runs))
        self.assertEqual(len(rows),120)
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
        self.assertEqual((scored,exploratory,samples),(8640,3200,181120))
        for name in report.SETUP:
            setup = report.read(report.ROOT/"setup"/name)
            for engines in setup["engines"].values():
                for engine in engines.values():
                    for result in engine["results"].values():
                        exploratory += len(result["samples"])
                        samples += sum(map(len,result["samples"].values()))
        self.assertEqual((scored+exploratory,exploratory,samples),(12544,3904,186752))

    def test_binaries(self):
        for issue in ("prior","probe","strategy","listing","webkit","function"):
            builds,opt = deepcopy(self.builds),deepcopy(self.webkit)
            meta = builds["i64"]
            if issue in ("prior","probe"):
                meta["modules"]["High" if issue=="probe" else "Prior"]["bytes"] -= 1
            elif issue=="strategy":
                meta["generated"]["bytes"] -= 1
            elif issue=="listing":
                meta["modules"]["C recent"]["maps"]["batch"]["listing"] = "0"*64
            elif issue=="function":
                opt["i64"]["C recent"]["index"] += 1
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
                        row["samples"]["Zig"].append(0)
                    elif issue=="source":
                        trial["sources"].clear()
                    elif issue=="order":
                        trial["orders"]["forward"][0].reverse()
                    elif issue=="control":
                        trial["modules"]["Zig"]["base"] = 0
                    else:
                        row["samples"]["Zig"][0] = float("inf")
                    with self.assertRaises(ValueError):
                        report.check_run(word,tag,trial,self.builds[word],{})

    def test_interrupted(self):
        text = (report.ROOT/"setup"/report.INTERRUPTED).read_text()
        report.check_interrupted(text)
        for bad in (text.split("\n",1)[1],text.rsplit("\n",2)[0],
                    text.replace("forward","reverse",1),text.replace("forward","forward nan",1)):
            with self.assertRaises(ValueError):
                report.check_interrupted(bad)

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
                list(report.prev.durations(self.runs,times,report.TAGS))

    def test_controls(self):
        row = dict.fromkeys(report.b.NAMES,4)
        row.update(Slop=2,**{"Slop B":2,"C recent":1,"C recent B":1})
        self.assertEqual(verdict([row],report.b.prev.PEERS,report.b),"lead")
        self.assertEqual(verdict([row],report.b.PEERS,report.b),"loss")
        tie = dict(row,**{"C recent":2,"C recent B":2})
        self.assertEqual(verdict([tie],report.b.PEERS,report.b),"tie")
        self.assertEqual(verdict([row,tie],report.b.PEERS,report.b),"uncertain")
        row["C recent B"] = 2
        self.assertEqual(verdict([row],report.b.PEERS,report.b),"uncertain")


if __name__=="__main__":
    unittest.main()

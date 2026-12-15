"""Check all layout permutations and reject changes to the wide study."""
from copy import deepcopy
import unittest

import wide_report as report
from wide_layouts import block,gather


class WideStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builds,cls.trials,_ = report.validate()

    def test_report(self):
        report.published()

    def test_trials(self):
        for study in report.b.STUDIES:
            group = self.trials[study]
            modules = self.builds[study]["modules"]
            for edit in ("missing","guard","order","answer","control","compiler","engine"):
                trial = deepcopy(group[-1])
                row = trial["engines"]["reverse"]["node"]["results"]["len32f64"]
                if edit=="missing":
                    row["samples"]["Prior copy"].pop()
                elif edit=="guard":
                    row["checkedBytes"] -= 16
                elif edit=="order":
                    trial["orders"]["reverse"][1].reverse()
                elif edit=="answer":
                    row["hash"] ^= 1
                elif edit=="control":
                    trial["modules"]["Prior copy"]["sha256"] = "0"*64
                elif edit=="compiler":
                    trial["sources"]["driver"]["sha256"] = "a"*64
                else:
                    trial["engines"]["forward"]["node"]["version"] = "other"
                with self.assertRaises(ValueError):
                    report.check_run(trial,study,modules,{})

    def test_measurable_times(self):
        for study in self.trials:
            trial = deepcopy(self.trials[study][0])
            key = "len5f32" if study in report.EXTRA else "len8f32"
            engine = "node" if study=="layouts" else "chromium"
            row = trial["engines"]["reverse"][engine]["results"][key]
            row["samples"]["Prior"][0] = 0
            with self.assertRaises(ValueError):
                if study in report.EXTRA:
                    report.check_repeat(trial,self.builds["compiled"]["modules"],{},report.EXTRA[study])
                else:
                    report.check_run(trial,study,self.builds[study]["modules"],{})

    def test_chromium_controls(self):
        modules = self.builds["compiled"]["modules"]
        for study in ("eager","offset"):
            data = deepcopy(self.trials[study][0])
            with self.assertRaises(ValueError):
                report.check_repeat(data,modules,{},report.repeat)
            data["modules"]["AssemblyScript"]["base"] += 64
            with self.assertRaises(ValueError):
                report.check_repeat(data,modules,{},report.EXTRA[study])

    def test_selected_schedules(self):
        for i,trial in enumerate(report.comparison_trials(self.trials)):
            for side,group in trial["engines"].items():
                for engine,row in group.items():
                    for key in report.b.KEYS:
                        study = "repeat" if key=="len5f32" else "compiled"
                        original = self.trials[study][i]["engines"][side][engine]["results"]
                        self.assertEqual(row["results"][key],original[key])

    def test_blocks(self):
        # Simulate selectors on byte indices. Every block must cover each
        # requested row and column exactly once and stay inside the group.
        for n in range(5,33):
            for w in (4,8):
                step = 16//w
                for unpack in (False,True):
                    for start in range(0,n-n%step,step):
                        regs,stack = {},[]
                        for op in block(n,w,start,unpack):
                            if op.startswith("v128.load "):
                                offset = int(op.split("=")[1].split()[0])
                                self.assertLessEqual(offset+16,n*16)
                                stack.append(list(range(offset,offset+16)))
                            elif op.startswith("local.set "):
                                regs[int(op.split()[1])] = stack.pop()
                            elif op.startswith("local.get ") and op!="local.get 1":
                                stack.append(regs[int(op.split()[1])])
                            elif op.startswith("i8x16.shuffle "):
                                a,b = stack[-2:]
                                stack[-2:] = [[(a+b)[int(k)] for k in op.split()[1:]]]
                        self.assertEqual(stack,[])
                        for col in range(start,start+step):
                            expected = [w*(row*n+col)+j for row in range(step) for j in range(w)]
                            self.assertEqual(regs[3+col],expected)
                    for field in range(n-n%step,n):
                        offsets = [int(op.split("=")[1].split()[0]) for op in gather(n,w,field) if "offset=" in op]
                        self.assertEqual(offsets,[(i*n+field)*w for i in range(step)])
                        self.assertLessEqual(offsets[-1]+w,n*16)


if __name__=="__main__":
    unittest.main()

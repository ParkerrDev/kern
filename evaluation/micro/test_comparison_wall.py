"""Check the boundary, schedules and provenance of process-time comparisons."""
import io
import unittest

from evaluation.micro import canonical, comparison_wall as wall, digest, two_fields, word_summary


class ProcessComparisons(unittest.TestCase):
    def sample(self):
        cases = {("prepared","x"):(None,b"answer"),("process","x"):(None,b"answer")}
        rows = []
        for block,mode,key,order in two_fields.plan(67,cases):
            times = []
            for peer in order:
                total = 200 if peer=="Kern" else 100
                inside = 20 if peer=="Kern" else 50
                values = dict(wall_ns=total,prepared_ns=inside if mode=="prepared" else None,
                              exit=0,output=digest(b"answer"))
                times.append([peer,values])
            rows.append([block,mode,key,times])
        return cases,rows

    def test_boundary_and_warmups(self):
        cases,rows = self.sample()
        for block,mode,_,items in rows:
            if block<0:
                for _,item in items:
                    item["wall_ns"] = 3000
        samples,shares = wall.wall_pairs(rows,cases,67)
        self.assertEqual(len(samples),8)
        self.assertEqual(len(shares),5)
        self.assertEqual(shares["prepared/x/Kern"],0.1)
        self.assertEqual(shares["prepared/x/Prior"],0.5)
        for pairs in samples.values():
            self.assertEqual(len(pairs),240)
            self.assertEqual(sum(before for _,_,before in pairs),120)
            self.assertEqual({(x,y) for x,y,_ in pairs},{(200,100)})

    def test_invalid_durations(self):
        for mode,k,v in (("prepared","wall_ns",0),("prepared","wall_ns",True),
                         ("prepared","prepared_ns",1000),("prepared","prepared_ns",None),
                         ("process","prepared_ns",1),("process","wall_ns",-1)):
            with self.subTest(mode=mode,key=k,value=v):
                cases,rows = self.sample()
                row = next(r for r in rows if r[1]==mode)
                row[3][0][1][k] = v
                with self.assertRaisesRegex(ValueError,"duration"):
                    wall.wall_pairs(rows,cases,67)

    def test_schedule_and_outputs(self):
        cases,rows = self.sample()
        with self.assertRaisesRegex(ValueError,"wrong order"):
            wall.wall_pairs(rows[1:],cases,67)
        rows[-1][-1][-1][1]["output"] = digest(b"wrong")
        with self.assertRaisesRegex(ValueError,"wrong answer"):
            wall.wall_pairs(rows,cases,67)

    def test_binding(self):
        cases,rows = self.sample()
        raw = canonical(rows)
        note = dict(samples=digest(raw),seed=67)
        for payload,seed in ((raw,67),(raw+b" \n",67),(raw+b"\n",42)):
            with self.assertRaisesRegex(ValueError,"changed raw schedule"):
                wall.schedule(io.BytesIO(payload),cases,seed,note)

    def test_published(self):
        studies = wall.load()
        measured = 0
        for name,report in studies.items():
            prior = wall.paired(report,name)
            self.assertEqual(set(report["measurements"]),set(prior["measurements"]))
            self.assertEqual(set(report["measurements"]),set(report["verdicts"]))
            measured += len(report["measurements"])
            for key,rows in report["measurements"].items():
                self.assertEqual(len(rows),2)
                self.assertEqual(report["verdicts"][key],two_fields.verdict(rows))
                if key.startswith("process/"):
                    self.assertEqual(rows,prior["measurements"][key])
                else:
                    for total,inner in zip(rows,prior["measurements"][key],strict=True):
                        for duration in ("kern_ns","peer_ns"):
                            self.assertGreaterEqual(total[duration],inner[duration])
        self.assertEqual(measured,496*4)
        self.assertEqual(sum(wall.transitions(studies,word_summary.STUDIES).values()),304)
        page = (wall.ROOT/"comparison_wall.md").read_text()
        for table in wall.tables(studies):
            self.assertIn(table,page)

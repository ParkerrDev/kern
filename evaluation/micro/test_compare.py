"""Regenerate every interval and fail on altered builds, trials or schedules."""
import copy
import unittest

from evaluation.micro import check_tables, compare


class PublicComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record,cls.summary = compare.read()

    def test_previous_comparison(self):
        latest = self.record
        for revision in ("lex","radix","lanes","probe","gather","seek","fields","decimal","maps","slices","fold"):
            with self.subTest(revision=revision):
                latest = self.check_previous(revision,latest)

    def check_previous(self,revision,latest):
        previous,summary = compare.read(revision=revision)
        self.assertEqual(previous["plan"]["recipes"],latest["plan"]["recipes"])
        self.assertEqual(previous["checks"],latest["checks"])
        if revision in ("fields","probe","radix","lex"):
            for mode in compare.images.MODES:
                old,new = previous["images"][mode]["Kern"],latest["images"][mode]["Kern"]
                self.assertEqual(new["source"],old["source"])
                self.assertNotEqual(new["sha256"],old["sha256"])
        for mode in compare.images.MODES:
            old = previous["images"][mode]
            new = latest["images"][mode]
            self.assertEqual(new["Previous"],old["Kern"])
            for peer in ("GCC","Clang","Rust"):
                self.assertEqual(old[peer],new[peer])
        self.assertEqual(summary["family_size"],192)
        check_tables.check_archive(revision,previous,summary)
        return previous

    def test_complete(self):
        self.assertEqual(self.summary["family_size"],192)
        self.assertFalse(self.summary["scored"])
        self.assertNotIn("aggregate",self.summary)
        self.assertEqual(len(self.record["rows"]),1584)
        for mode,count in (("process",465),("prepared",322)):
            for program in compare.images.SOURCES:
                self.assertEqual(len(self.record["checks"][mode][program]),count)
            for key in compare.CORE:
                for peer in compare.PEERS:
                    cell = self.summary["cells"][f"{mode}/{key}/{peer}"]
                    for side in ("candidate","baseline"):
                        self.assertEqual(cell[side]["n"],30)
                    self.assertIsNotNone(cell["simultaneous95"])

    def test_reject_corruption(self):
        record = copy.deepcopy(self.record)
        rows = record["rows"]
        observed = rows[-1]["trials"][0]
        timed = next(r for r in rows if r["mode"]=="prepared")["trials"][0]
        for target,key,value in (
            (record["plan"],"scored",True), (record["plan"]["flags"],"c",["-O0"]),
            (record["images"]["process"]["Rust"],"sha256","0"*64),
            (record["checks"]["process"],"GCC",{}), (record,"rows",rows[:-1]),
            (rows[-1],"block",1),(rows[0],"trials",rows[0]["trials"][::-1]),
            (rows[30],"case",rows[30]["case"]+"x"),(observed,"exit",1),
            (observed,"user_us",-1),(observed,"wall_ns",True),(observed,"output",""),
            (timed,"prepared_ns",timed["wall_ns"]),(timed,"prepared_ns",None),
        ):
            original = target[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                target[key] = value
                compare.cells(record)
            target[key] = original

    def test_empty_or_failed_process(self):
        from evaluation.micro.measure import trial
        item, expected = next(iter(compare.requests()[1].values()))
        for binary in ("/usr/bin/true","/usr/bin/false"):
            for mode in (False,True):
                with self.assertRaises(ValueError):
                    trial(binary,item,expected,mode)

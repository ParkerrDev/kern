"""Reject changes to the supplemental timing family, including unscored warmups."""
import copy
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from evaluation.micro import check_tables, compare, decimals


class DecimalWidths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.summary = decimals.replay()

    def test_plan(self):
        self.assertIs(self.summary["scored"],False)
        self.assertEqual(self.summary["family_size"],40)
        self.assertNotIn("aggregate",self.summary)
        self.assertEqual(len(self.record["rows"]),330)
        self.assertEqual(self.record["plan"]["fields"],49152)
        self.assertEqual(len(self.record["plan"]["fixtures"]),5)
        for mode in decimals.MODES:
            for case in decimals.CASES:
                for peer in decimals.PROGRAMS[1:]:
                    cell = self.summary["cells"][f"{mode}/{case}/{peer}"]
                    self.assertEqual((cell["candidate"]["n"],cell["baseline"]["n"]),(30,30))

    def test_previous(self):
        latest = self.record
        for revision in ("radix","lanes","probe","gather","seek","fields","decimal"):
            with self.subTest(revision=revision):
                latest = self.check_previous(revision,latest)

    def check_previous(self,revision,latest):
        previous,summary = decimals.replay(revision=revision)
        self.assertEqual(summary["family_size"],40)
        plan = previous["plan"]
        dimensions = {name:dict(distribution=name,fields=plan["fields"],input_bytes=item["input_bytes"])
                      for name,item in plan["fixtures"].items()}
        path = compare.BENCH/f"{revision}-widths.csv"
        check_tables.check_rows(path,summary,dimensions)
        with TemporaryDirectory() as directory:
            bad = Path(directory)/path.name
            lines = path.read_text().splitlines()
            for field in range(5,12):
                cells = lines[-1].split(",")
                cells[field] = "0"
                bad.write_text("\n".join([*lines[:-1],",".join(cells)]))
                with self.subTest(column=field), self.assertRaises(ValueError):
                    check_tables.check_rows(bad,summary,dimensions)
            bad.write_text("\n".join([*lines[:-1],lines[1]]))
            with self.assertRaisesRegex(ValueError,"repeated"):
                check_tables.check_rows(bad,summary,dimensions)
        for key in ("fixtures","seed","blocks","warmups","programs","modes","fields"):
            self.assertEqual(latest["plan"][key],previous["plan"][key])
        for mode in decimals.MODES:
            old,new = previous["images"][mode],latest["images"][mode]
            self.assertEqual(new["Previous"],old["Kern"])
            for peer in ("Rust","GCC","Clang"):
                self.assertEqual(new[peer],old[peer])
        with self.assertRaises(ValueError):
            decimals.validate(previous)
        return previous

    def test_distribution(self):
        limits = list(decimals.values("limits"))
        self.assertEqual(limits[:2],[-2**63,2**63-1])
        self.assertEqual(list(decimals.values("counter")),list(range(49152)))
        self.assertEqual({len(str(abs(n))) for n in decimals.values("mixed")},set(range(1,20)))
        for name in decimals.CASES:
            item,output,size = decimals.request(name)
            self.assertEqual((len(item.packet),len(output)),(size+48,49152*8+1))

    def test_reject_changes(self):
        record = copy.deepcopy(self.record)
        warm = record["rows"][0]
        last = record["rows"][-1]
        for node,key,bad in (
            (record["plan"],"scored",True), (record["plan"],"fields",1),
            (record["plan"]["fixtures"]["limits"],"output","0"*64),
            (record["images"]["prepared"]["Previous"],"bytes",1),
            (warm,"block",0), (warm["trials"][0],"output","0"*64),
            (last,"trials",last["trials"][::-1]), (last["trials"][0],"exit",1),
            (last["trials"][0],"wall_ns",0), (record,"rows",record["rows"][:-1])):
            saved = node[key]
            with self.subTest(field=key), self.assertRaises(ValueError):
                node[key] = bad
                decimals.validate(record)
            node[key] = saved

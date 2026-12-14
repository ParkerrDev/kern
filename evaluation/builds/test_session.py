"""Guard the unscored paired session experiment against dropped or changed results."""
import json
from pathlib import Path
import unittest

from evaluation.builds import session
from evaluation.contract import digest


class Pairs(unittest.TestCase):
    def test_public_run(self):
        root = Path(__file__).resolve().parent
        report = json.loads((root/"session-pairs.json").read_bytes())
        session.validate(report)
        with self.assertRaisesRegex(ValueError, "source identity"):
            session.validate(report | {"inputs":report["inputs"] | {
                "utilities/lfind.kn":digest((session.ROOT/"utilities/lfind.kn").read_bytes())}})
        stamp = report["inputs"]
        host = json.loads((root.parent/"evidence/cache.json").read_bytes())[0]
        self.assertEqual(stamp["compiler"], host["compiler_sha256"])
        self.assertEqual(stamp["cache"], digest((root.parent/"conformance/cache.py").read_bytes()))
        self.assertEqual(stamp["solver"], next(line.split()[-1] for line in
                         (root.parents[1]/"packaging/manifest").read_text().splitlines() if line.startswith("member ")))
        rows = report["observations"]
        self.assertEqual(len(rows), 180)
        self.assertEqual(sum(r["session"]["proof"][-1]=="hit" for r in rows), 90)
        for obj,key,change in ((rows[0]["session"],"pair_ns",1), (report,"scored",True),
                               (report,"observations",rows[:-1]), (rows[2],"block",28),
                               (rows[1]["standalone"],"image","0"*64),
                               (rows[2]["session"],"proof",["hit","hit"])):
            old,obj[key] = obj[key],change
            with self.assertRaises(ValueError):
                session.validate(report)
            obj[key] = old

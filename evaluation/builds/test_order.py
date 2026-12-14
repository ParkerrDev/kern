"""Keep failed checks, changed builds and reordered blocks out of the plot."""
from copy import deepcopy
import json
import unittest

from evaluation.builds import order


class OrderBuilds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(order.REPORT.read_bytes())

    def test_study(self):
        self.assertEqual(order.digest(order.REPORT.read_bytes()),
                         "5ee7a3da38a0c6c8630c404920e64ddca8cd86b0105a7fa63a6d6d29d4bce07c")
        report = order.analyze(self.data)
        self.assertEqual(report["family_size"],10)
        self.assertFalse(self.data["plan"]["scored"])
        trials = [x for x in self.data["trials"] if x["block"]>=0]
        self.assertEqual(sum(len(x["order"]) for x in trials),540)
        for row in report["cells"].values():
            self.assertEqual(row["candidate"]["n"],30)
            self.assertEqual(row["baseline"]["n"],30)

    def test_driver_identity(self):
        with self.assertRaisesRegex(ValueError,"source changed"):
            order.analyze(self.data, fresh=True)
        fresh = dict(self.data, inputs=order.inputs(fresh=True))
        for path in ("bench/rust/Cargo.toml", "evaluation/stats/timings.py"):
            live = order.digest((order.ROOT/path).read_bytes())
            self.assertEqual(fresh["inputs"][path], live)
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "source changed"):
                order.analyze(dict(self.data, inputs=self.data["inputs"] | {path: live}))
        with self.assertRaisesRegex(ValueError,"source changed"):
            order.analyze(fresh)
        self.assertEqual(order.analyze(fresh, fresh=True), order.analyze(self.data))

    def test_invalid(self):
        for key,value in (("answers",["0\n"]),("exits",[1]),("bytes",0),("image","0"*64),
                          ("wall_ns",0),("command",["kern","build"]),("existing",None)):
            data = deepcopy(self.data)
            data["trials"][0]["runs"]["order"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                order.analyze(data)
        for mutate in (lambda x:x["trials"].pop(),lambda x:x["trials"][0]["order"].reverse(),
                       lambda x:x["plan"].update(scored=True),lambda x:x["inputs"].pop(order.RUST),
                       lambda x:x["tools"].update(z3="1"*64)):
            data = deepcopy(self.data)
            mutate(data)
            with self.assertRaises(ValueError):
                order.analyze(data)

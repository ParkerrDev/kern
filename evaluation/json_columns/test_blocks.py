"""Replay packed exports and keep the earlier comparisons byte-identical."""
import json
import unittest

from evaluation.json_columns import blocks, run, strings
from evaluation.json_columns.test_strings import StringArchive


class TestBlocks(StringArchive, unittest.TestCase):
    study = blocks
    prefix = "blocks"
    seeds = (16828, 16829)
    sizes = {"blocks": 256, "dense": 128, "ranges": 8192, "mixed": 256}
    jobs = 23
    intervals = 276
    bound = .02
    digests = {
        "blood": run.BJQ, "old": strings.SOURCE_SHA,
        "source": "4fd776e29aeec576d39f1ab2c4d14045eb99c77cbc8db7d46f94fdeb939bab9a",
        "compiler": "d5810191c9012e8cab0132e8907fdbb30ded0542d5d89502e7a07062cf2d4c22",
        "metal": "82d6c31634f160ebcd96ccb44ea9e14df2cba098486d4e4fe02943a7d83a481c",
        "previous": "0db9e6bd71cdc5d73d58fce8c53b31817789d52832a42619f32fd80d864aab95",
    }

    def test_prior(self):
        old = json.loads((run.HERE/"strings1.json").read_text())
        for session in self.sessions:
            self.assertEqual(session["pins"]["previous"], old["pins"]["metal"])
            self.assertEqual(session["pins"]["old"], old["pins"]["source"])
            for name in strings.FIELDS:
                self.assertEqual(session["pins"][name], old["pins"][name])
            for key, signature in old["outputs"].items():
                self.assertEqual(session["outputs"][key], signature)
                for tool, cmd in old["commands"][key].items():
                    self.assertEqual(session["commands"][key][tool], cmd)
            for calls in session["commands"].values():
                self.assertEqual(calls["previous"], ["/previous", *calls["metal"][1:]])

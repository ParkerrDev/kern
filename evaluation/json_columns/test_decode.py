"""Check every command, trial, digest and ratio for the escape decoder."""
import json
import unittest

from evaluation.json_columns import blocks, decode, run
from evaluation.json_columns.test_strings import StringArchive


class TestInitial(StringArchive, unittest.TestCase):
    study = decode
    prefix = "initial"
    seeds = (16830, 16831)
    sizes = {"blocks": 256, "dense": 128, "ranges": 8192, "mixed": 256,
             "simple": 128, "escapes": 128}
    jobs = 29
    intervals = 348
    bound = .021
    digests = {
        "blood": run.BJQ, "old": blocks.SOURCE_SHA,
        "source": "76d6893b0199b2bec9ef33f165979255c4a6b3da6d25d8766d7a9d464efba104",
        "compiler": "be3e80c61a0a1e10b58846f29ff5d839c396835456c6f1d1bafda67211269c35",
        "metal": "9a00932cffce4af2817fd2226928e4f0e2b9eb6e8e783ae670576e4878939e8f",
        "previous": "82d6c31634f160ebcd96ccb44ea9e14df2cba098486d4e4fe02943a7d83a481c",
    }

    def test_prior(self):
        old = json.loads((run.HERE/"blocks1.json").read_text())
        for session in self.sessions:
            self.assertEqual(session["pins"]["previous"], old["pins"]["metal"])
            self.assertEqual(session["pins"]["old"], old["pins"]["source"])
            for name in blocks.FIELDS:
                self.assertEqual(session["pins"][name], old["pins"][name])
            for key, signature in old["outputs"].items():
                self.assertEqual(session["outputs"][key], signature)
                self.assertEqual(session["commands"][key], old["commands"][key])
            for calls in session["commands"].values():
                self.assertEqual(calls["previous"], ["/previous", *calls["metal"][1:]])


class TestDecode(TestInitial):
    prefix = "decode"
    seeds = (16832, 16833)
    digests = {
        **TestInitial.digests,
        "source": "49525840538922e044bbd0517e13e27f17cc2ae65e259715bf7f5724770bf426",
        "metal": "a9ca2e4213a45e525846d7cde2ab21ca2a9be4efc0c525bbeceec064e2114499",
    }

    def test_same_work(self):
        initial = json.loads((run.HERE/"initial1.json").read_text())
        for session in self.sessions:
            self.assertEqual(session["commands"], initial["commands"])
            self.assertEqual(session["outputs"], initial["outputs"])
            for key, pin in initial["pins"].items():
                if key not in {"source", "metal"}:
                    self.assertEqual(session["pins"][key], pin)

"""Verify coverage and rejection of truncated, reordered or altered map trials."""
from unittest import TestCase
from unittest.mock import patch

from evaluation.micro import bulk, digest


class Bulk(TestCase):
    def test_packets(self):
        items = bulk.requests()
        self.assertEqual(len(items), 13)
        self.assertEqual(len({digest(v.packet) for v, _ in items.values()}), 13)
        self.assertEqual(items["zero1"][1], items["zero32"][1])
        self.assertNotEqual(items["zero32"][1], items["small"][1])
        self.assertEqual(len(items["unaligned"][1]), 1+10*(bulk.ROWS-1))
        self.assertEqual(bulk.source().count("get32s("), 1)
        self.assertEqual(bulk.source().count("proc lookup("), 1)

    @patch.object(bulk, "WARMUPS", 1)
    @patch.object(bulk, "BLOCKS", 2)
    def test_exact_pairs(self):
        packets = {k: [digest(i.packet), digest(out)] for k, (i, out) in bulk.requests().items()}
        trials = []
        record = dict(metadata=dict(plan=dict(seed=5243, packets=packets)), trials=trials)
        for block, mode, key, order in bulk.schedule(5243):
            for name in order:
                trials.append(dict(group=mode+"/"+key, block=block, case=name, completed=True,
                    output=packets[key][1], exit=0, wall_ns=50, user_us=0, system_us=0,
                    prepared_ns=40 if mode=="prepared" else None, maxrss_kib=128))
        cells = bulk.pairs(record)
        self.assertEqual(len(cells), 104)
        for rows in cells.values():
            self.assertEqual([r["block"] for r in rows], ["0", "1"])
        for key, value in (("exit", 1), ("completed", False), ("output", ""), ("wall_ns", 0)):
            with self.subTest(key=key):
                old = trials[0][key]
                trials[0][key] = value
                with self.assertRaises(ValueError):
                    bulk.pairs(record)
                trials[0][key] = old
        trials[0], trials[1] = trials[1], trials[0]
        with self.assertRaises(ValueError):
            bulk.pairs(record)
        trials[0], trials[1] = trials[1], trials[0]
        for data in (trials[:-1], trials+trials[:1]):
            with self.assertRaises(ValueError):
                bulk.pairs(dict(record, trials=data))

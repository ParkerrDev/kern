"""Placement controls must not turn adapter effects into runtime wins."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from evaluation.micro import copy_batch as batch, copy_positions as positions


class CopyPositions(TestCase):
    @patch.object(batch, "SIZES", (64,))
    @patch.object(batch, "BLOCKS", 6)
    def test_physical_to_logical_order(self):
        for mode, ids in (("swapped", (1,0,2)), ("identical", (0,1,2))):
            packet = positions.payload(451, "standard", mode)
            rows = []
            for line in packet.splitlines():
                physical = int(line.split()[-1])
                loops = 524288//64
                rows.append(line+f" {loops} {(ids[physical]+1)*loops}".encode())
            raw = b"\n".join(rows)
            pairs = batch.pairs(451, positions.remap(raw, mode))
            for key, series in pairs.items():
                self.assertEqual({row["candidate"] for row in series}, {1})
                self.assertEqual({row["baseline"] for row in series},
                                 {3 if key.endswith("libc") else 2})
            with self.assertRaises(ValueError):
                batch.pairs(451, positions.remap(raw, "identical" if mode=="swapped" else "swapped"))
        for bad in (b"0 64 0 -1 8192 4", b"0 64 0 3 8192 4", b"0 64 0 2"):
            with self.assertRaises(ValueError):
                list(positions.remap(bad, "swapped"))

    def test_slot_bytes_and_spacing(self):
        slots = dict(current_copy=11, previous_copy=75)
        a, b = b"alpha", b"beta"
        with TemporaryDirectory() as tmp, patch.object(positions, "addresses", return_value=slots):
            folder = Path(tmp)
            for first, second in ((a,b), (b,a), (b,b)):
                for gap in (63,64,65):
                    (folder/"batch").write_bytes(first.ljust(gap,b" ")+second)
                    if gap==64:
                        positions.validate(folder, (first,second), slots, 11)
                    else:
                        with self.assertRaises(ValueError):
                            positions.validate(folder, (first,second), slots, 11)
            for bad in ((b,a), (a,b), (b,b)):
                with self.assertRaises(ValueError):
                    positions.validate(folder, bad, slots, 10)
            (folder/"batch").write_bytes(a.ljust(64,b" ")+b)
            with self.assertRaises(ValueError):
                positions.validate(folder, (b,a), slots, 11)
            with self.assertRaises(ValueError):
                positions.validate(folder, (a,b), dict(slots, data=9000), 11)

    def test_matched_control(self):
        images = dict.fromkeys(["current_copy.bin", "previous_copy.bin",
                                "process/Kern/program", "previous/process/Kern/program"], "a")
        plan = dict(control="edges", family="short", seed=19, offset=0)
        a = dict(images=images, plan=plan, tools={}, host={})
        b = dict(a, plan=dict(plan, seed=73, offset=53))
        positions.paired_inputs([a,b])
        for changed in (dict(seed=19), dict(seed=19+positions.DELTA["swapped"]),
                        dict(offset=0), dict(control="other"), dict(family="bursts")):
            with self.assertRaises(ValueError):
                positions.paired_inputs([a, dict(b, plan=b["plan"]|changed)])
        for key, value in (("images", images|{"current_copy.bin":"b"}), ("tools",{"nm":"b"}),
                           ("host", {"cpu":"other"})):
            with self.assertRaises(ValueError):
                positions.paired_inputs([a, b|{key:value}])

    def test_repeated_interval_rule(self):
        prev, libc = "128/up3/Previous", "128/up3/libc"
        fast, slow, unresolved = [dict(simultaneous95=v) for v in ((0.5,0.8),(1.1,1.2),(0.9,1))]
        base = {prev:fast, libc:slow}
        same = {prev:unresolved, libc:slow}
        results = dict(original=[base,base], swapped=[base,base], identical=[same,same])
        r = positions.classify(results)
        self.assertEqual((r[prev]["outcome"],r[libc]["outcome"]), ("faster","slower"))
        for mode in ("swapped", "original"):
            result = positions.classify(results|{mode:[base,{prev:slow,libc:unresolved}]})
            self.assertEqual({v["outcome"] for v in result.values()}, {"open"})
        for flagged in (fast, slow):
            control = {prev:flagged,libc:fast}
            result = positions.classify(results|{"identical":[control,control]})
            self.assertEqual({v["outcome"] for v in result.values()}, {"open"})
        for bad in ([], [same], [same,{prev:slow}], [same,same,same]):
            with self.assertRaises(ValueError):
                positions.classify(results|{"identical":bad})

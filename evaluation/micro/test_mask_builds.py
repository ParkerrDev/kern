"""Keep the constant-mask report tied to all six inputs and build orders."""
import copy
from unittest import TestCase

from evaluation.micro import ROOT, canonical, digest, mask_builds as builds, mask_sizes, two_fields


class MaskBuilds(TestCase):
    def test_sizes_and_times(self):
        self.assertEqual(digest(builds.ARCHIVE.read_bytes()),
                         "db36bdced0a0c715b80a3836026c131de0e7818bdecf2086043ac863308a203f")
        data = builds.read()
        text = (ROOT/"literal_masks.md").read_text()
        self.assertIn(builds.table(data),text)
        rows = [(tag,data["images"][tag]) for tag in mask_sizes.NAMES]
        self.assertIn(mask_sizes.table(rows),text)
        self.assertEqual([v["after"]-v["before"] for _,v in rows],[-112,-12,-8,-20,0,-4])
        for _,v in rows:
            self.assertTrue(all(len(v[k])==64 for k in ("source","original","adjusted","plain")))
        for r in data["runs"]:
            self.assertEqual(len(r["rows"]),1464)
            self.assertEqual((r["stamp"]["cpu"],r["host"]["observer"]),(10,[6]))
            self.assertIn("cpu_throttle_counter_increased",r["host"]["risks"])
            self.assertIn("cpu_pressure_over_5pct",r["host"]["risks"])
        for values in builds.replay(data).values():
            self.assertEqual(len(values),2)
            self.assertEqual(two_fields.verdict(values),"open")

    def test_bad_pair(self):
        data = builds.read()
        for mutation,message in (("image","wrong output"),("order","different order"),
                                 ("time","wrong output")):
            damaged = copy.deepcopy(data)
            r = damaged["runs"][0]
            row = r["rows"][0][2]
            if mutation=="image":
                row[0][2] = row[1][2] = "x"
            elif mutation=="order":
                row.reverse()
            else:
                row[0][1] = 0
            r["stamp"]["rows"] = digest(canonical(r["rows"]))
            with self.assertRaisesRegex(ValueError,message):
                builds.replay(damaged)

"""Check that public timings, helper workloads and verdicts remain consistent."""
from collections import Counter
import csv
from itertools import permutations
import json
from pathlib import Path
import unittest

from evaluation.micro import digest, prefix_batches as batch, private_cache as study
from evaluation.micro import private_repeats as repeats, private_replay as replay, two_fields

HERE = Path(__file__).parent


def direction(row,peer):
    low,high = (float(row[peer+k]) for k in ("_low","_high"))
    if not 0<low<=high:
        raise ValueError("invalid interval")
    return "faster" if high<1 else "slower" if low>1 else "open"


class PrivateCache(unittest.TestCase):
    def test_programs(self):
        cases = study.programs()
        report = json.loads((HERE/"private_cache.json").read_bytes())
        self.assertEqual(len(cases),48)
        self.assertEqual(report["inputs"]["study"],digest(Path(study.__file__).read_bytes()))
        self.assertEqual(report["inputs"]["cases"],{k:[digest(v.packet),digest(a)]
                                                   for (_,k),(v,a) in cases.items()})
        keys = {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]}
        self.assertEqual(set(report["measurements"]),keys)
        self.assertEqual(tuple(r["seed"] for r in report["observations"]),study.SEEDS)
        for key,rows in report["measurements"].items():
            self.assertEqual(len(rows),2)
            self.assertEqual(report["verdicts"][key],two_fields.verdict(rows))

    def test_helper_intervals(self):
        for profile in replay.PROFILES:
            grid = batch.cache_grid("fresh" if profile=="pair" else profile)
            with (replay.PUBLISHED/f"{profile}.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),len(grid))
            self.assertEqual(set(grid),{"/".join(r[k] for k in ("batch","bytes","first")) for r in rows})
            for row in rows:
                for peer in ("prior","libc"):
                    wanted = direction(row,peer) if direction(row,"identical")=="open" else "open"
                    self.assertEqual(wanted,row[peer],(profile,row))

    def test_order_and_counts(self):
        fresh,once,repeat = [batch.cache_grid(tag) for tag in ("fresh","once","repeat")]
        self.assertEqual(set(fresh),set(once))
        self.assertEqual(set(once),set(repeat))
        for key in once:
            self.assertEqual(once[key],(*fresh[key][:3],1))
            self.assertEqual(repeat[key],(*fresh[key][:3],4))
            self.assertTrue(4<=fresh[key][-1]<=64)
        plan = replay.schedule("fresh","original",1)
        orders = Counter(r[7:] for b,k,r in plan if b>=0 and k=="s/256/128")
        self.assertEqual(orders,Counter({k:10 for k in permutations(range(3))}))

    def test_archive(self):
        manifest = json.loads((replay.PUBLISHED/replay.MANIFEST).read_bytes())
        self.assertEqual(manifest["sha256"],digest((replay.PUBLISHED/replay.DATA).read_bytes()))
        nodes = {k for p in replay.PROFILES for _,_,k in replay.records(p)}
        self.assertEqual(set(manifest["helpers"]),nodes)
        self.assertTrue(all(v["runner"]==digest(Path(batch.__file__).read_bytes())
                            for v in manifest["helpers"].values()))
        plan = [(0,"test",(0,0,256,128,11,4,0,2,1,0))]
        good = b"0 2 57\n0 1 38\n0 0 83\n"
        data = replay.pack_times(good,plan)
        self.assertEqual(replay.unpack_times(data,plan),good)
        for bad in (good[7:],good.replace(b"0 2",b"0 1"),good+b"0 2 70\n"):
            with self.assertRaises(ValueError):
                replay.pack_times(bad,plan)
        with self.assertRaises(ValueError):
            replay.unpack_times(data[:-1],plan)

    def test_changed_slots(self):
        old = bytes.fromhex("f0410fb011 f0410fb00b f0410fb00b 458611 41860b 90 00000000")
        new = bytes.fromhex("6690418811 669041880b 669041880b 458811 41880b 90 12345678")
        repeats.changed_slots(old,new)
        for bad in (old,new[1:],new[:-5]+b"abcde",new.replace(b"\x88",b"\x86",1)):
            with self.assertRaises(ValueError):
                repeats.changed_slots(old,bad)

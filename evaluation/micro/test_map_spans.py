"""Check map fixtures, program identities, paired decisions and counter coverage."""
from collections import Counter
import copy
import csv
import io
import json
from pathlib import Path
from struct import iter_unpack
import unittest

from evaluation.micro import digest, images, map_paths, map_reader, map_spans as study
from evaluation.micro import map_span_results as result, two_fields


class MapSpans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_programs(self):
        meta = self.data["inputs"]
        previous = json.loads((map_paths.ARCHIVE/"programs.json").read_bytes())["inputs"]
        self.assertEqual(meta["study"],digest(Path(study.__file__).read_bytes()))
        self.assertEqual(meta["versions"]["Batch"][0],study.TARGET)
        self.assertEqual(meta["versions"]["Reader"][0],map_reader.TARGET)
        self.assertEqual(meta["follow"],digest(Path(map_reader.__file__).read_bytes()))
        self.assertEqual(meta["cases"] | previous["cases"],meta["cases"])
        self.assertEqual(set(meta["cases"]),set(previous["cases"])|set(study.EXTRA))
        for mode in images.MODES:
            programs = {p:meta["programs"][mode+"/"+p] for p in result.NAMES}
            for name in ("Bulk","Combined","Scalar","Clang","GCC","Rust"):
                old = study.ALIAS.get(name,name)
                self.assertEqual(programs[name],previous["programs"][mode+"/"+old])
            self.assertEqual(programs["OriginalCopy"],programs["Scalar"])
            for value,prior,twin in (("Reader","Bulk","Check"),("Batch","Bulk","Copy"),("Single","Scalar","Twin")):
                self.assertEqual(programs[value],programs[twin])
                self.assertEqual(programs[value]["source"],programs[prior]["source"])
                self.assertLess(programs[value]["bytes"],programs[prior]["bytes"])
            self.assertEqual(programs["Vector"]["source"],programs["Batch"]["source"])
            self.assertNotEqual(programs["Vector"]["image"],programs["Batch"]["image"])

    def test_collision_inputs(self):
        for label in study.EXTRA:
            case,_ = study.collision_case(label,256)
            rows = list(iter_unpack("<IIII",case.packet[study.generate.HEADER.size:]))
            keys = {k for k,_,_,_ in rows}
            self.assertEqual(len(keys),256)
            for _,_,a,b in rows:
                self.assertNotEqual(a in keys,b in keys)
                self.assertIn((b if a in keys else a) ^ (1<<31),keys)
            counts = Counter(k%512 for k in keys)
            if label=="wrap":
                self.assertEqual(counts[509],32)
            elif label=="sparse":
                self.assertEqual(counts[0],2)
                self.assertEqual(len(counts),255)
            elif label.isdecimal():
                width = int(label)
                full,tail = divmod(256,width)
                self.assertEqual(sorted(counts.values()),([tail] if tail else [])+[width]*full)

    def test_controls(self):
        meta = self.data["inputs"]
        result.check_inputs(meta)
        for _,duplicate in result.CONTROLS.values():
            altered = copy.deepcopy(meta)
            altered["programs"]["process/"+duplicate]["image"] = "0"*64
            with self.assertRaises(ValueError):
                result.check_inputs(altered)

    def test_schedule(self):
        before = (two_fields.NAMES,two_fields.BLOCKS)
        cases = [(m,k) for m in images.MODES for k in self.data["inputs"]["cases"]]
        self.assertEqual(len(cases),50)
        for group,(names,seeds) in map_reader.GROUPS.items():
            r = self.data["reports"][group]
            self.assertEqual([o["seed"] for o in r["observations"]],list(seeds))
            expected = {f"{m}/{k}/{n}" for m,k in cases for n in names[1:]}
            self.assertEqual(set(r["measurements"]),expected)
            self.assertEqual({k:two_fields.verdict(v) for k,v in r["measurements"].items()},r["verdicts"])
            with study.schedule(names):
                orders = [order for block,_,_,order in two_fields.plan(seeds[0],cases[:1]) if block>=0]
                self.assertEqual(len(orders),120)
                self.assertEqual(len({orders.count(o) for o in set(orders)}),1)
                for peer in names[1:]:
                    self.assertEqual(sum(o.index("Kern")<o.index(peer) for o in orders),60)
            self.assertEqual((two_fields.NAMES,two_fields.BLOCKS),before)

    def test_archive(self):
        self.assertEqual(digest((study.ARCHIVE/"samples.xz").read_bytes()),self.data["sha256"])
        for group in self.data["reports"].values():
            for record in group["observations"]:
                host = group["host"][str(record["seed"])]
                self.assertEqual(record,{k:host[k] if k!="seed" else record[k] for k in record})

    def test_hardware(self):
        data = self.data["hardware"]
        result.check_counts(data,self.data["inputs"])
        self.assertEqual(sum(map(len,data["values"].values())),1472)
        altered = copy.deepcopy(data)
        altered["values"]["build/prepared/Copy"].pop()
        with self.assertRaises(ValueError):
            result.check_counts(altered,self.data["inputs"])

    def test_table(self):
        values = copy.deepcopy(self.data["hardware"]["values"])
        reports = copy.deepcopy(self.data["reports"])
        text = result.table(reports,values)
        self.assertEqual(text,(study.ARCHIVE/"comparisons.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(io.StringIO(text)))),1150)
        for target,(group,twin) in result.CONTROLS.items():
            reports[group]["verdicts"]["process/chain/"+twin] = "faster"
            peers = group if group=="original-peers" else group+"-peers"
            reports[peers]["verdicts"]["process/chain/GCC"] = "slower"
            values["run/chain/"+twin] = [1]*result.ITERATIONS
            rows = csv.DictReader(io.StringIO(result.table(reports,values)))
            affected = [r for r in rows if (r["mode"],r["case"],r["program"])==("process","chain",target)]
            self.assertEqual(len(affected),{"Batch":7,"Single":5,"Reader":7,"Scalar":4}[target])
            self.assertEqual({(r["time"],r["instructions"]) for r in affected},{("open","open")})

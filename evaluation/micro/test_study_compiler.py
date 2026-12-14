"""A newer proof checker must not change the archived CPU studies."""
from pathlib import Path
import tempfile
import unittest

from evaluation.micro import (ROOT, compare, decimals, digest, images, lex_batch,
                              map_workloads, ordering, rebuild, scan_batch)


class StudyCompiler(unittest.TestCase):
    def test_fresh_study_inputs(self):
        for study in (decimals,map_workloads,ordering):
            with self.subTest(name=study.__name__):
                archived = study.plan()
                fresh = study.plan(fresh=True)
                name = Path(study.__file__).name
                old = ROOT/"history"/study.REVISION/name
                self.assertEqual(archived["sources"][name],digest(old.read_bytes()))
                expected = {name:digest((ROOT/name).read_bytes()),
                            "../stats/timings.py":digest((ROOT/"../stats/timings.py").read_bytes()),
                            "rebuild.py":digest((ROOT/"rebuild.py").read_bytes())}
                self.assertNotEqual(expected[name],archived["sources"][name])
                self.assertEqual(fresh,dict(archived,sources=archived["sources"] | expected))
                with self.assertRaises(ValueError):
                    study.plan("radix",fresh=True)

    def test_collector_and_inputs(self):
        for study in (compare, lex_batch, scan_batch):
            with self.subTest(name=study.__name__):
                archived = study.plan()
                fresh = study.plan(fresh=True)
                key = "scripts" if study == compare else "sources"
                self.assertFalse(compare.live_collector(archived[key]))
                self.assertTrue(compare.live_collector(fresh[key]))
                for path in ("../stats/timings.py", "compare.py", Path(study.__file__).name):
                    self.assertEqual(fresh[key][path], digest((ROOT/path).read_bytes()))
                    self.assertNotEqual(archived[key][path], fresh[key][path])
                if study == compare:
                    manifest = "bench/rust/Cargo.toml"
                    examples = sorted((images.RUST/"examples").rglob("*.rs"))
                    self.assertTrue(examples)
                    for path in examples:
                        example = str(path.relative_to(images.PROJECT))
                        self.assertNotIn(example, archived["inputs"])
                        self.assertEqual(fresh["inputs"][example], digest(path.read_bytes()))
                    self.assertEqual(archived[key]["images.py"], digest((ROOT/"history/edges/images.py").read_bytes()))
                    self.assertEqual(fresh[key]["images.py"], digest((ROOT/"images.py").read_bytes()))
                    self.assertEqual(fresh["inputs"], images.inputs())
                    self.assertNotEqual(fresh["inputs"][manifest], archived["inputs"][manifest])

    def test_archived_compiler(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = rebuild.study_compiler(Path(tmp), "lex")
            self.assertEqual(path,Path(tmp)/"kern-cross")
            self.assertTrue(path.is_file())
            self.assertNotEqual(path,images.PROJECT/"kern-cross")
            with self.assertRaises(FileExistsError):
                rebuild.study_compiler(Path(tmp),"lex")

"""A newer proof checker must not change the archived CPU studies."""
from pathlib import Path
import tempfile
import unittest

from evaluation.micro import ROOT, decimals, digest, images, map_workloads, ordering, rebuild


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
                            "rebuild.py":digest((ROOT/"rebuild.py").read_bytes())}
                self.assertNotEqual(expected[name],archived["sources"][name])
                self.assertEqual(fresh,dict(archived,sources=archived["sources"] | expected))
                with self.assertRaises(ValueError):
                    study.plan("radix",fresh=True)

    def test_archived_compiler(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = rebuild.study_compiler(Path(tmp), "lex")
            self.assertEqual(path,Path(tmp)/"kern-cross")
            self.assertTrue(path.is_file())
            self.assertNotEqual(path,images.PROJECT/"kern-cross")
            with self.assertRaises(FileExistsError):
                rebuild.study_compiler(Path(tmp),"lex")

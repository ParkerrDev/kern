"""Kernel replay and negative controls for the symbolic induction rules."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from evaluation.proof_tasks import ROOT, run, tools

MODEL = ROOT.parents[1] / "proofs/Induction.lean"
GENERAL = ("lookup_sound leaf_sound fixed_sound applyOne_sound applyTwo_sound "
           "reduce_sound specialize_sound extend install_sound start matched "
           "reuse direct_sound both induction_sound").split()
CONCRETE = "tag within_budget op_sound checked rejects_base rejects_step right_zero".split()
MUTATIONS = (
    ("if x = a then b", "if x = a then x", "checked"),
    ("if x = a then b", "if x = x then b", "lookup_sound"),
    ("fuel k).map (step k)\n", "fuel k).map (step x)\n", "reduce_sound"),
    ("some (stuck x)", "some base", "reduce_sound"),
    ("direct q hints zero &&", "true &&", "induction_sound"),
    ("sides q rs k :: rs", "sides q rs next :: rs", "induction_sound"),
    ("decide (q.lhs rs x = q.rhs rs x)", "decide (q.lhs rs x = q.lhs rs x)", "matched"),
)


class RuleModel:
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.source = cls.model.read_text()
        cls.lean, cls.checker = tools(cls.folder)
        (cls.folder / cls.model.name).write_text(cls.source)
        output = run([cls.lean, "-j1", "-t0", "-o", cls.model.stem + ".olean", cls.model.name], cls.folder)
        if output:
            raise ValueError(output)

    def test_axioms_and_kernel(self):
        names = self.names
        found = re.findall(r"^theorem (\w+)", self.source, re.M)
        self.assertEqual(found, [name.split(".")[-1] for name in names])
        audit = ["import " + self.model.stem, *(f"#print axioms {self.namespace}.{n}" for n in names)]
        (self.folder / "Audit.lean").write_text("\n".join(audit)+"\n")
        transcript = run([self.lean, "-j1", "-t0", "Audit.lean"], self.folder)
        self.assertEqual(transcript.splitlines(), [
            f"'{self.namespace}.{name}' does not depend on any axioms" for name in names])
        self.assertEqual(run([self.checker, "-v", self.model.stem], self.folder),
                         "replaying " + self.model.stem)

    def test_corrupted_rules(self):
        for old, new, theorem in self.mutations:
            with self.subTest(replacement=new):
                self.assertEqual(self.source.count(old), 1)
                broken = self.source.replace(old, new)
                (self.folder / "Mutant.lean").write_text(broken)
                proc = subprocess.run([self.lean, "-j1", "-t0", "Mutant.lean"], cwd=self.folder,
                                      env={"LEAN_PATH": str(self.folder), "PATH": str(self.lean.parent)},
                                      capture_output=True, text=True, timeout=30)
                self.assertEqual(proc.returncode, 1, proc.stderr)
                lines = [int(n) for n in re.findall(r"^Mutant.lean:(\d+):\d+: error", proc.stdout, re.M)]
                start = broken[:broken.index("theorem " + theorem + " ")].count("\n") + 1
                end = broken.index("\n\n", broken.index("theorem " + theorem + " "))
                stop = broken[:end].count("\n") + 1
                self.assertTrue(any(start <= n <= stop for n in lines), (lines, start, stop, proc.stdout[:300]))


class InductionModel(RuleModel, unittest.TestCase):
    model = MODEL
    namespace = "NaturalProof"
    names = GENERAL + ["Addition." + n for n in CONCRETE]
    mutations = MUTATIONS


class SequenceModel(RuleModel, unittest.TestCase):
    model = MODEL.with_name("Sequences.lean")
    namespace = "SequenceProof"
    names = "reduce_sound lookup_sound extend install_sound matched induction_sound map_length".split()
    mutations = (
        ("fuel t).map (step h t)", "fuel t).map (step h x)", "reduce_sound"),
        ("some (pending x)", "some base", "reduce_sound"),
        ("if x = u then v", "if x = x then v", "lookup_sound"),
        ("hint rs :: rs", "(hint rs).1 |> fun x => (x, (hint []).2) :: rs", "install_sound"),
        ("decide (p.1 = p.2)", "decide (p.1 = p.1)", "matched"),
        ("same (q (install [] baseHints) empty) &&", "true &&", "induction_sound"),
        ("&& same (q rs (cell rs))", "&& true", "induction_sound"),
        ("install [q [] tail]", "install [q [] (cell [])]", "induction_sound"),
    )


class PairedModel(RuleModel, unittest.TestCase):
    model = MODEL.with_name("Paired.lean")
    namespace = "PairedProof"
    names = "reduce_sound passed covered split_induction shortcut_sound negate_twice".split()
    mutations = (
        ("some (empty y)", "some (empty x)", "reduce_sound"),
        ("some (stop a xs)", "some (stop a x)", "reduce_sound"),
        ("n xs ys).map", "n xs y).map", "reduce_sound"),
        ("step a xs b ys)", "step a xs a ys)", "reduce_sound"),
        (".unknown => some (stuck x y)\n      | .empty", ".unknown => some (stuck x x)\n      | .empty", "reduce_sound"),
        ("test (false :: bs)", "test (true :: bs)", "covered"),
        ("allCases n base &&", "true &&", "split_induction"),
        ("&& allCases n step", "&& true", "split_induction"),
        ("→ P xs (previous r)", "→ P (a :: xs) (previous r)", "split_induction"),
        ("if same then x", "if same then true", "shortcut_sound"),
        ("l == some identity then y", "l == some identity then x", "shortcut_sound"),
        ("r == some (!identity) then y", "r == some (!identity) then x", "shortcut_sound"),
        ("(!(!x)) = x", "(!x) = x", "negate_twice"),
    )

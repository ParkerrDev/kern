"""Public controls for statement integrity and the pinned Lean check."""

from pathlib import Path
import tempfile
import unittest

from evaluation.proof_tasks import canonical, checked, digest, fixtures, replay, require_empty


class ProofControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.reference, cls.rows = fixtures()

    def test_exact_task_roster(self):
        self.assertEqual(list(self.rows), [f"PT-{k:03d}" for k in range(1, 25)])
        for k, (row, source) in enumerate(self.rows.values(), 25):
            recipe = row["recipe"]
            self.assertEqual(row["id"], f"BS-PROOF-{k:04d}")
            self.assertEqual(row["status"], "NOT_RUN")
            self.assertTrue(recipe["statement"].startswith("∀") or row["task"] == "PT-023")
            self.assertEqual(recipe["module_sha256"], digest(source.encode()))
            self.assertEqual(row["recipe_sha256"], digest(canonical(recipe)))

    def test_model_and_helper_drift(self):
        for original, altered in [("plus x 0 = x", "x = x"), ("a || b", "a && b"),
                                  ("none => q.tail", "none => q")]:
            with self.subTest(change=original), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "Tasks.lean"
                self.assertIn(original, self.model)
                path.write_text(self.model.replace(original, altered))
                with self.assertRaisesRegex(ValueError, "changed model digest"):
                    checked(path, "model")

    def test_malformed_or_extended_axiom_report(self):
        valid = "'ProofTasks.f' does not depend on any axioms"
        require_empty(["f"], valid)
        for transcript in ("", valid + "\n" + valid, "'ProofTasks.f' depends on axioms: [propext]"):
            with self.assertRaises(ValueError):
                require_empty(["f"], transcript)

    def test_clean_replay(self):
        targets = [row for row, _ in self.rows.values()]
        audit = replay(self.model, self.reference, targets)
        self.assertEqual(audit["axioms"], [])
        self.assertEqual(audit["replayed"], ["Tasks", "Reference"])
        for row in targets:
            self.assertIn(row["recipe"]["case"]["parameters"]["topic"], audit["declarations"])

    def test_weaker_proposition_rejected_by_type_binding(self):
        row = self.rows["PT-001"][0]
        weak = "import Tasks\nnamespace ProofTasks\ntheorem nat_add_zero : True := True.intro\nend ProofTasks\n"
        with self.assertRaisesRegex(ValueError, r"Audit\.lean:.*error"):
            replay(self.model, weak, [row])

    def test_search_regression_breaks_the_proof(self):
        row, proof = self.rows["PT-011"]
        changed = self.model.replace("if values pivot = key then true",
                                     "if values pivot = key then false")
        self.assertNotEqual(changed, self.model)
        with self.assertRaisesRegex(ValueError, r"Reference\.lean:.*error"):
            replay(changed, proof, [row])


if __name__ == "__main__":
    unittest.main()

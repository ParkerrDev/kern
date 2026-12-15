"""Small reference checks that work without the two upstream data archives."""
import unittest

from evaluation.cli import catalog_inputs as source, folding


class Catalog(unittest.TestCase):
    def test_reference(self):
        records = ["Kayak\n", "Σ ς σ\n", "xße\n", "東京\n", "banana\n", "xße\n"]
        mapping = folding.reference()
        for words in (["kayaK", "K", "ayak"], ["σ", "ς"], ["ANA", "nan", "ANA"],
                      ["東京", "ẞE"], ["sse"], ["Kay", "ẞ", "京", "σ", "bana"]):
            keys = [word.translate(mapping) for word in words]
            for inverse in (False, True):
                expected = [row.encode() for row in records
                            if any(key in row.translate(mapping) for key in keys) != inverse]
                self.assertEqual(list(source.matching(records, words, mapping, inverse)), expected)

    def test_files(self):
        words = ["m", "e", "w", "b", "e"]
        self.assertEqual(source.choose(words, 2, "x"), source.choose(words[::-1], 4, "x")[:2])
        for bad in (["", "one"], ["a", "a"], ["b\nc", "a"], ["a", "b\r"]):
            with self.assertRaises(ValueError):
                source.choose(bad, 2, "x")

    def test_same_request(self):
        for key, group in source.commands().items():
            self.assertEqual(group["stdin"], source.JOBS[key][0])
            for name in ("SlopLang", "Blood", "ripgrep", "Previous"):
                args = group[name]
                self.assertEqual(args[args.index("-j1"):], group["SlopLang"][2:])
                self.assertEqual(args[-2:], ["-f", "/patterns/" + key])
                self.assertEqual("-v" in args, key == "exclude")
                self.assertEqual("--unicode" in args, name in ("SlopLang", "Previous"))

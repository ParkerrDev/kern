"""Guard the exploratory comparison and website against stale or misleading output."""
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, "bench")
from tokens import BRIEFS, ENCODING, IO, score, vectors


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links = set(), []

    def handle_starttag(self, tag, items):
        attrs = dict(items)
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise ValueError("Duplicate id " + attrs["id"])
            self.ids.add(attrs["id"])
        self.links.extend(attrs[key] for key in ("href", "src") if key in attrs)


class Pilot(unittest.TestCase):
    def test_no_free_failure(self):
        fail = dict(brief=12, source=8, passed=False)
        self.assertIsNone(score([fail])["result"])
        pair = score([fail, dict(brief=12, source=18, passed=True)])
        self.assertEqual((pair["program"], pair["task"], pair["result"]), (13, 25, 50))

    def test_counts(self):
        report = json.loads(Path("bench/tokens.json").read_text())
        self.assertEqual(report["encoding"], ENCODING.name)
        self.assertEqual(len(report["scores"]), 14)
        for task, text in BRIEFS.items():
            brief = report["briefs"][task]
            self.assertEqual(brief["text"], text + IO)
            self.assertEqual(len(list(vectors(task))), brief["cases"])
        for name, row in report["scores"].items():
            with self.subTest(name=name):
                self.assertEqual(set(row["tasks"]), set(BRIEFS))
                self.assertEqual(row["passed"], 3)
                for task, submission in row["tasks"].items():
                    source = sum(len(ENCODING.encode(Path(p).read_text())) for p in submission["files"])
                    self.assertEqual(source, submission["source"])
                    self.assertEqual(len(ENCODING.encode(BRIEFS[task]+IO)), submission["brief"])
                self.assertEqual(score(list(row["tasks"].values())),
                                 {key: value for key, value in row.items() if key != "tasks"})

    def test_page(self):
        page = Page()
        page.feed(Path("docs/index.html").read_text())
        repo = "https://github.com/ParkerrDev/kern"
        for link in page.links:
            if link.startswith("#"):
                self.assertIn(link[1:], page.ids)
            elif link.startswith(repo):
                if "/master/" in link:
                    self.assertTrue(Path(link.split("/master/")[1].split("#")[0]).exists(), link)
            else:
                self.assertTrue((Path("docs") / link).is_file(), link)


if __name__ == "__main__":
    unittest.main()

"""Check drawing interchange, extrusion inputs and renderer parity."""
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from forms.icon import NS, encode, from_svg, parse, svg

CORPUS = Path(__file__).resolve().parents[1] / "forms/icons"


def document(content, attrs=""):
    return f'<svg xmlns="{NS}" viewBox="0 0 24 24" {attrs}>{content}</svg>'


class Icons(unittest.TestCase):
    def test_encoding(self):
        play = parse("fP6 3 21 12 6 21")
        self.assertEqual(play, from_svg((CORPUS / "play.svg").read_text()))
        self.assertEqual(encode(play), "f!P060321120621")
        self.assertEqual(play.polygon, ((6, 3), (21, 12), (6, 21)))
        self.assertEqual(play, parse("fM6 3L21 12 6 21Z"))
        self.assertEqual(play, parse(encode(play)))
        self.assertEqual(encode(play, packed=False), "fP6 3 21 12 6 21")
        large = parse("@1024 1400M99 125V1400")
        self.assertEqual(large, parse(encode(large)))
        self.assertNotIn("!", encode(large))

    def test_contours(self):
        stairs = parse("M2 2H9 12V7H20V15H2Z")
        self.assertEqual(stairs.polygon, ((2, 2), (9, 2), (12, 2), (12, 7), (20, 7), (20, 15), (2, 15)))
        self.assertEqual(parse("R3 4 8 5").polygon, ((3, 4), (11, 4), (11, 9), (3, 9)))
        self.assertEqual(parse("M0 0 6 0 0 6 0 0Z").polygon, ((0, 0), (6, 0), (0, 6)))
        for text in ("M0 0H6V6", "M0 0H6V6ZM1 1V2H2Z", "M0 0Q1 1 2 1Z", "O3 3 2", "R1 1 8 8 1",
                     "fP0 0 1 0 1 1|O3 3 1"):
            self.assertIsNone(parse(text).polygon)

    def test_paint_order_and_curves(self):
        picture = parse("@40 20 f123s2,45080aR1 1 38 18 8|b1M2 2Q8 2 9 18C21 8 22 14 27 12")
        root = ET.fromstring(svg(picture))
        self.assertEqual(root.attrib["viewBox"], "0 0 40 20")
        self.assertEqual(root[0].attrib["fill"], "#123")
        self.assertEqual(root[0].attrib["stroke"], "#45080a")
        self.assertEqual(root[0].attrib["rx"], "8")
        self.assertEqual(root[1].attrib["d"], "M2 2Q8 2 9 18C21 8 22 14 27 12")
        self.assertEqual(picture, parse(encode(picture)))
        self.assertEqual(picture, from_svg(svg(picture)))

    def test_shape_import(self):
        line = '<line x1="1" y1="4" x2="20" y2="19"/>'
        poly = '<polyline points="1,4 20,19"/>'
        for shape in (line, poly):
            self.assertEqual(from_svg(document(shape, 'fill="none" stroke="black"')), parse("b1M1 4 20 19"))
        tri = '<polygon points="1,3 8,12 19,7" fill="#AaBBcc"/>'
        self.assertEqual(from_svg(document(tri)), parse("fabcP1 3 8 12 19 7"))

    def test_incomplete_or_outside(self):
        bad = ("", "f", "M5 2", "M5 2Z", "Z", "P1 2 2 3", "P3 3 4 5 2", "M1 2C3 4 5",
               "M1 2V3ZM0 1", "M1 1L", "M1 1 2 2ZV3", "M1 2,,3 4", "M1,2Q5 4 30 4",
               "O3 3 4", "O2 2 0", "O1 1", "R1 2 24 5", "R2 2 5 5 3", "R1 2 3",
               "@4097 1O1 1 1", "@12 20M1 2H13", "@20 12M1 2 9 13", "s0O5 5 3",
               "!P002434", "!P000013", "!M0201H1", "!O01 01 01", "f12345O2 2 2",
               "s2,abcdeM1 1 2 2", "M2 3L5 7|", "|".join(["O2 2 1"]*65),
               "M0 0" + "V1"*512, " "*65537, "M1 1 2 𝟜")
        for text in bad:
            with self.subTest(value=text[:32]), self.assertRaises(ValueError):
                parse(text)

    def test_reject_lossy_import(self):
        bad = ("<svg/>", "<svg", "<!DOCTYPE svg>" + document(""), document("<g/>"),
               document('<path d="M4 9l1 1"/>'), document('<circle cx="2" cy="2" r="1" stroke="red"/>'),
               document('<path d="M0 0H9" transform="rotate(45)"/>'), document('<rect width="5"/>'),
               document('<polygon points="1 1 2 1 2 2"/>', 'opacity=".5"'),
               document('<path fill="#000" d="M1 1 2 2"/>', 'fill="unknown"'),
               document('<path d="M0 0H9"><title>Title</title></path>'), document('<path d="M1 2H4"/>text'),
               document('<path fill="none" d="M0 0H4"/>'), document('<path d="M1 2H3" stroke-width="0"/>'))
        for text in bad:
            with self.subTest(value=text), self.assertRaises(ValueError):
                from_svg(text)

    def test_svg_fixtures(self):
        for fixture in sorted(CORPUS.glob("*.svg")):
            with self.subTest(name=fixture.stem):
                icon = from_svg(fixture.read_text())
                for packed in (False, True):
                    body = encode(icon, packed=packed)
                    self.assertEqual(parse(body), icon)
                    self.assertEqual(from_svg(svg(parse(body))), icon)

    @unittest.skipUnless(shutil.which("rsvg-convert"), "librsvg unavailable")
    def test_same_pixels(self):
        def render(source):
            return subprocess.check_output(["rsvg-convert", "-w", "96", "-h", "96"],
                                           input=source.encode(), timeout=5)

        for fixture in sorted(CORPUS.glob("*.svg")):
            with self.subTest(name=fixture.stem):
                source = fixture.read_text()
                emitted = svg(parse(encode(from_svg(source))))
                self.assertEqual(render(source), render(emitted))


if __name__ == "__main__":
    unittest.main()

"""Controls for the trace reader, including omitted and altered instructions."""
from pathlib import Path
import tempfile
import unittest

from .count import START, check_trace, measure


class Count(unittest.TestCase):
    def test_trace(self):
        # A no-op followed by a return.
        code = bytes.fromhex("1f2003d5c0035fd6")
        def step(pc, word):
            return f"0x{pc:x}:  \nOBJD-T: {word}\nTrace 0: block [0/{pc:x}/0/0]\n"
        entry = step(START, "1f2003d5")
        end = step(START+4, "c0035fd6")
        self.assertEqual(check_trace(entry+end, code), 2)
        for text in (entry, end, end+entry, entry+entry+end, entry+end+end,
                     entry.replace("1f20", "1f21")+end, entry+step(START+8, "c0035fd6"),
                     entry+end.replace("Trace 0", "Missing"), entry+end+"Trace ?"):
            with self.assertRaises(ValueError):
                check_trace(text, code)

    def test_wrong_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "unrecognized"):
                measure(Path(tmp), "current", b"not the measured file", [])

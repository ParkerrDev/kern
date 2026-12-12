"""Public build, envelope, negative and evidence checks. No device launch."""
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

import native
import trial as t


class Native(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        for name in ("direct", "device"):
            for ext in ("cubin", "dis", "sass"):
                shutil.copy(BUILD / (name + "." + ext), self.out)
        self.direct = self.out / "direct.cubin"

    def test_artifacts(self):
        for name in ("device", "direct"):
            raw = native.inspect(self.out, name)
            text = (self.out / (name + ".sass")).read_text()
            # Decode all instruction words from the retained native listing.
            words = re.findall(r"/\* 0x([a-f0-9]{16}) \*/", text)
            self.assertGreater(len(words), 30)
            if name == "direct":
                self.assertEqual(len(words), 64)
                payload = b"".join(struct.pack("<Q", int(w, 16)) for w in words)
                self.assertEqual(raw.count(payload), 1)
                self.assertIn("ISETP.GE.U32.AND P0, PT, R8, c[0x0][0x178], PT", text)
                self.assertTrue(text.index("@P0 EXIT") < text.index("LDG."))
                for mnemonic, count in [("IMAD.WIDE.U32", 3), ("LDG.E", 2),
                                        ("IADD3", 1), ("STG.E", 1)]:
                    self.assertEqual(text.count(mnemonic), count)

    def test_stale_native_evidence(self):
        raw = bytearray(self.direct.read_bytes())
        for index in (0, 49, 127, 1024, 1140, len(raw)-1):
            raw[index] ^= 1
            self.direct.write_bytes(raw)
            with self.assertRaises(ValueError):
                native.inspect(self.out, "direct")
            raw[index] ^= 1
        self.direct.write_bytes(raw)
        (self.out / "direct.sass").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            native.inspect(self.out, "direct")

    def test_loader_guard(self):
        for bad in (b"", b"ELF", bytes(64), bytes(1048577)):
            self.direct.write_bytes(bad)
            p = subprocess.run([BUILD / "host", self.direct, "direct"],
                               input=b"", capture_output=True, timeout=5)
            self.assertEqual((p.returncode, p.stdout), (1, b""))
            self.assertIn(b"expected a bounded ELF64", p.stderr)
        p = subprocess.run([BUILD / "host"], capture_output=True, timeout=5)
        self.assertEqual(p.returncode, 64)

    def test_packets_and_evidence(self):
        row = t.fixture(t.cases()[13], self.out, None)
        self.assertEqual((row["case_id"], row["elements"]), ("BS-GPU-0014", 4099))
        raw = self.direct.read_bytes()
        packet = native.stream(self.out, [row])
        self.assertEqual(struct.unpack_from("<III", packet), (1, 1, 4099))
        self.assertEqual(len(packet), 12 + 4099 * 8)
        out = (self.out / "BS-GPU-0014.expected").read_bytes()
        for bad in (raw[1:] + out, raw + out[:-1], raw + out + b"!", raw + bytes(len(out))):
            with self.assertRaises(ValueError):
                native.check_results(self.out, raw, bad, [row])
        matched = native.check_results(self.out, raw, raw + out, [row])
        self.assertEqual(matched[row["case_id"]]["actual_digest"], t.digest(out))
        (self.out / "BS-GPU-0014.in").write_bytes(b"")
        with self.assertRaises(ValueError):
            native.stream(self.out, [row])

    def test_launch_coverage(self):
        for n in [1, 31, 32, 255, 256, 257, 4099, 65539, 1048576]:
            groups = (n+255)//256
            words = 0
            for group in range(groups):
                for lane in range(256):
                    i = group*256+lane
                    if i < n:
                        self.assertEqual(i, words)
                        self.assertLessEqual(4*i+4, n*4)
                        words += 1
            self.assertEqual(words, n)


if __name__ == "__main__":
    BUILD = Path(sys.argv.pop(1)) if len(sys.argv) > 1 else Path("build/gpu")
    unittest.main(verbosity=2)

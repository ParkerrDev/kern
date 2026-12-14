"""Check the dependency change, modeled recurrence and assembled helpers."""
from copy import deepcopy
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import unittest

from evaluation.builds import dependency as dep, digest, read, runner


class DependencyUpdate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads(dep.REPORT.read_bytes())

    def test_transition(self):
        self.assertEqual(dep.verify(self.raw),dict(status="NOT_RUN",scored=False,updates=4,builds=8,
                                                   http_checks=720))
        for row in self.raw["runs"]:
            before,after = row["prime"],row["attempt"]
            self.assertEqual(before["files"].keys(),after["files"].keys())
            changed = {k for k,v in before["files"].items() if v!=after["files"][k]}
            self.assertEqual(changed,{dep.SOURCE,dep.OBJECT,dep.EXE})
            self.assertEqual(before["build"]["artifact"]["module"],after["build"]["artifact"]["module"])

    def test_earlier_builds(self):
        self.check_transition("edges", "4637095b7b0962af11153138beeb5343e7b6b68ade78aab1c0fa5256e61a90ba")
        self.check_transition("names", "917312cfad5884224a8848f83d70f42ba51f1415ca56f25669212558fc735fba")
        self.check_transition("tails", "f5025670e3c1f9579f54142e180f01dc49e89be388c9b263f416a7ea27c21a3d")

    def check_transition(self, revision, pin):
        history = dep.REPORT.parent / "history"
        raw = (history / f"{revision}-dependency-update.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), pin)
        prior = json.loads(raw)
        for k, suffix in (("plans", "plans"), ("reference", "development")):
            original = (history / f"{revision}-{suffix}.json").read_bytes()
            self.assertEqual(sha256(original).hexdigest(), prior[k])
        self.assertEqual(json.loads(original)["compiler_sha256"], prior["compiler"])
        self.assertNotEqual(prior["compiler"], self.raw["compiler"])
        for old, new in zip(prior["runs"], self.raw["runs"], strict=True):
            for key in ("block", "case", "profile", "plan"):
                self.assertEqual(old[key], new[key])
            for stage in ("prime", "attempt"):
                a, b = old[stage], new[stage]
                self.assertEqual(a["files"]["kern"]["sha256"], prior["compiler"])
                self.assertEqual(a["files"] | {"kern": b["files"]["kern"]}, b["files"])
                for key in ("artifact", "link_inputs", "oracle"):
                    self.assertEqual(a["build"][key], b["build"][key])

    def test_reject_resealed(self):
        def retained(row):
            row["invalidated"][dep.OBJECT] = row["prime"]["files"][dep.OBJECT]

        def skipped(row):
            row["attempt"]["build"]["commands"].pop(2)

        def stale(row):
            row["attempt"] = row["prime"]

        def closure(row):
            row["attempt"]["dependencies"] = row["attempt"]["dependencies"].replace("src/crc.inc","")

        def extra(row):
            row["edited"]["utilities/lfetch.kn"]["bytes"] += 1

        def link(row):
            row["attempt"]["build"]["link_inputs"] = row["prime"]["build"]["link_inputs"]

        def wrong_oracle(row):
            row["attempt"]["build"]["oracle"] = row["prime"]["build"]["oracle"]

        def changed_profile(row):
            row["profile"] = "optimized"

        for change in (retained,skipped,stale,closure,extra,link,wrong_oracle,changed_profile):
            record = deepcopy(self.raw)
            change(record["runs"][0])
            record.pop("digest")
            record["digest"] = digest(record)
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                dep.verify(record)
        for change in (lambda r:r["runs"].pop(),lambda r:r["runs"].reverse(),
                       lambda r:r["fixtures"].clear(),lambda r:r.update(scored=True)):
            record = deepcopy(self.raw)
            change(record)
            record.pop("digest")
            record["digest"] = digest(record)
            with self.assertRaises(ValueError):
                dep.verify(record)

    def test_model(self):
        # Match each lookup constant to the corresponding Lean branch.
        assembly = read(dep.ALTERNATE).decode()
        model = read(dep.MODEL).decode().split("def entry ",1)[1].split("def nibble ",1)[0]
        self.assertEqual(re.findall(r"if i == (\d+)",model),list(map(str,range(15))))
        entries = re.findall(r"0x[0-9a-f]{8}",model)
        self.assertEqual(len(entries),16)
        self.assertEqual(re.findall(r"0x[0-9a-f]{8}",assembly),entries)
        dep.proof()

    @staticmethod
    def assemble(directory,name):
        source = directory/"test.s"
        path = directory/"checksum.so"
        stem = read(name).decode()
        source.write_text(".intel_syntax noprefix\n"+stem+"""
.text
.global checksum
checksum:
    lea rax,[rdi+rsi]
    mov rsi,rdi
    mov rdi,rax
    crc32c
    ret
""")
        subprocess.run(["as","--64",source,"-o",directory/"crc.o"],check=True,timeout=10)
        subprocess.run(["ld","-shared","-z","noexecstack",directory/"crc.o","-o",path],
                       check=True,timeout=10)
        fn = ctypes.CDLL(str(path)).checksum
        fn.argtypes = [ctypes.c_char_p,ctypes.c_size_t]
        fn.restype = ctypes.c_uint32
        return fn

    @unittest.skipUnless(platform.machine()=="x86_64" and platform.system()=="Linux","x86-64 assembly")
    def test_machine(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            old = self.assemble(Path(a),dep.SOURCE)
            new = self.assemble(Path(b),dep.ALTERNATE)
            self.assertEqual(runner.crc32c(b"123456789"),0xe3069283)
            for raw in (b"",b"123456789",bytes(range(256))*257):
                self.check_crc(raw,old,new)
            for n in range(256):
                self.check_crc(bytes([n]),old,new)
            for n in range(65536):
                self.check_crc(n.to_bytes(2,"little"),old,new)

    def check_crc(self,data,old,new):
        expected = runner.crc32c(data)
        self.assertEqual(old(data,len(data)),expected)
        self.assertEqual(new(data,len(data)),expected)

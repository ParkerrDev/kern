"""Verify the third group, unchanged controls and mixed-record study."""
import json
from pathlib import Path
from struct import iter_unpack

from evaluation.micro import digest, images, scan_dispatch, scan_records, third_group, two_fields
from evaluation.micro import test_scan_dispatch as previous
from evaluation.micro.oracle import HEADER


class ThirdGroup(previous.SearchDispatch):
    folder = third_group.PUBLISHED

    def test_controls(self):
        old = json.loads((scan_dispatch.PUBLISHED/"programs.json").read_bytes())["inputs"]
        new = self.read("programs.json")["inputs"]
        for entry in (new,old):
            self.assertEqual(entry["tools"]["kern-cross"]["sha256"],entry["compiler"])
        self.assertEqual(new["tools"],{**old["tools"],"kern-cross":new["tools"]["kern-cross"]})
        for key in ("modules","libc","study","cases"):
            self.assertEqual(new[key],old[key])
        for mode in images.MODES:
            for name in ("GCC","Clang","Rust","Prior"):
                prior = "Kern" if name=="Prior" else name
                self.assertEqual(new["programs"][mode+"/"+name],old["programs"][mode+"/"+prior])

    def test_dispatch(self):
        trace = self.read("trace.json")
        base = json.loads((scan_dispatch.PUBLISHED/"trace.json").read_bytes())
        self.assertEqual(trace["Prior"],base["Kern"])
        entry = trace["Kern"]
        self.assertEqual(entry["elf"],self.read("programs.json")["inputs"]["programs"]["process/Kern"]["image"])
        self.assertEqual(entry["offset"],trace["Prior"]["offset"])
        self.assertEqual(set(entry["sites"]),set(trace["Prior"]["sites"]))
        start = entry["sites"]["1-4096-128"]
        full = entry["sites"]["5-8191-8191"]
        self.assertEqual((len(start["cpuid"]),start["xgetbv"]),(1,[]))
        self.assertEqual((len(set(full["cpuid"])),len(full["cpuid"]),len(full["xgetbv"])),(4,4,1))
        self.assertIn(start["cpuid"][0],full["cpuid"])
        for pc in [v for v in full["cpuid"] if v not in start["cpuid"]]+full["xgetbv"]:
            self.assertTrue(0<=int(pc,16)-entry["offset"]<entry["size"])
        for count,width,p in scan_records.CASES:
            self.assertTrue(width<8192 or p<2033 or p==width)
            probe = width>=256 and ((count>4 and p>=192) or (width>=8192 and p==width))
            self.assertEqual(entry["sites"][f"{count}-{width}-{p}"],full if probe else start)

    def test_varied(self):
        report = self.read("varied.json")
        rows = third_group.programs()
        for k,v in self.read("programs.json")["inputs"].items():
            if k!="cases":
                self.assertEqual(report["inputs"][k],v)
        self.assertEqual(report["inputs"]["variation"],digest(Path(third_group.__file__).read_bytes()))
        self.assertEqual(report["inputs"]["cases"],{k:[digest(r.packet),digest(a)] for (_,k),(r,a) in rows.items()})
        for (_,name),(req,reply) in rows.items():
            width,offset,key,hits = third_group.CASES[name]
            _,start,n,cap,right,needle = HEADER.unpack_from(req.packet)
            body = req.packet[HEADER.size:]
            self.assertEqual((start,cap,right,needle),(offset,len(body),0,key))
            self.assertEqual((body[start],n),(len(hits),1+len(hits)*width))
            for i,hit in enumerate(hits):
                pos = start+1+i*width
                at = body[pos:pos+width].find(bytes([needle]))
                self.assertEqual(width if at<0 else at,hit)
            self.assertEqual(reply[0],0)
            self.assertEqual(tuple(v for v, in iter_unpack("<Q",reply[1:])),hits)
        expected = {f"{m}/{k}/{p}" for m,k in rows for p in two_fields.NAMES[1:]}
        self.assertEqual(set(report["measurements"]),expected)
        self.assertEqual(report["verdicts"],{k:two_fields.verdict(v) for k,v in report["measurements"].items()})
        for seed,notes in zip(third_group.SEEDS,report["observations"],strict=True):
            self.assertEqual(seed,notes["seed"])
            host = report["host"][str(seed)]
            self.assertGreaterEqual(host["observations"],2)
            for k in ("cpu","samples","ac","profile","risks","changes"):
                self.assertEqual(host[k],notes[k])

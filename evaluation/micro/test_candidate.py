"""Replay the frozen public recipes independently of the Kern candidate."""
import json
import unittest

from evaluation.micro import ROOT, catalog, digest, fixture, manifest, summary


class PublicKernels(unittest.TestCase):
    def test_observations(self):
        runs = json.loads((ROOT.parent/"evidence/micro-words.json").read_bytes())
        current = json.loads((ROOT.parent/"evidence/micro-scalars.json").read_bytes())
        for old,new in zip(runs,current,strict=True):
            self.assertEqual(old["cases"],new["cases"])
            self.assertEqual(old["args"],new["args"])
            self.assertEqual(old["target"],new["target"])
        latest = json.loads((ROOT.parent/"evidence/micro-registers.json").read_bytes())
        for old,new in zip(current,latest,strict=True):
            self.assertEqual(old["cases"],new["cases"])
            self.assertEqual(old["target"],new["target"])
        calls = json.loads((ROOT.parent/"evidence/micro-calls.json").read_bytes())
        for old,new in zip(latest,calls,strict=True):
            self.assertEqual(old["cases"], new["cases"])
            self.assertEqual(old["target"], new["target"])
            self.assertGreater(new["bytes"], 0)
        axioms = json.loads((ROOT.parent/"evidence/micro-axioms.json").read_bytes())
        for old,new in zip(calls,axioms,strict=True):
            self.assertEqual(new, dict(old, hashes={**old["hashes"], "kern-cross":new["hashes"]["kern-cross"]}))
        session = json.loads((ROOT.parent/"evidence/micro-session.json").read_bytes())
        for old,new in zip(axioms,session,strict=True):
            self.assertEqual(new, dict(old, hashes={**old["hashes"], "kern-cross":new["hashes"]["kern-cross"]}))
        layouts = json.loads((ROOT.parent/"evidence/micro-layouts.json").read_bytes())
        for old,new in zip(session,layouts,strict=True):
            self.assertEqual(new, dict(old, hashes={**old["hashes"], "kern-cross":new["hashes"]["kern-cross"]}))
        rotation = json.loads((ROOT.parent/"evidence/micro-rotation.json").read_bytes())
        for old, new in zip(layouts, rotation, strict=True):
            hashes = old["hashes"] | {k: new["hashes"][k] for k in ("kern-cross", "kernels")}
            self.assertGreater(new["bytes"], 0)
            self.assertEqual(new, dict(old, hashes=hashes, bytes=new["bytes"]))
        optimized = json.loads((ROOT.parent/"evidence/micro-optimized.json").read_bytes())
        vector = json.loads((ROOT.parent/"evidence/micro-vector.json").read_bytes())
        stream = json.loads((ROOT.parent/"evidence/micro-stream.json").read_bytes())
        induction = json.loads((ROOT.parent/"evidence/micro-induction.json").read_bytes())
        for before, after in ((optimized, vector), (vector, stream), (stream, induction)):
            for prior, observed in zip(before, after, strict=True):
                hashes = prior["hashes"] | {"kern-cross":observed["hashes"]["kern-cross"]}
                self.assertEqual(observed, dict(prior, hashes=hashes))
        scan = json.loads((ROOT.parent/"evidence/micro-scan.json").read_bytes())
        programs = {
            "x86_64": (8816, "951283d17b28f8ce3de9f346eb7a7579dba7b8d892adeea010d4c36abf7ad88c"),
            "aarch64": (12192, "d68f09741802d133fc27c6c3e520efd073f08f621381d60df62fc5f4a327e7dc"),
        }
        for prior, observed in zip(induction, scan, strict=True):
            size, image = programs[prior["target"]]
            hashes = prior["hashes"] | {"kern-cross":observed["hashes"]["kern-cross"], "kernels":image}
            self.assertEqual(observed, dict(prior, hashes=hashes, bytes=size))
        seq = json.loads((ROOT.parent/"evidence/micro-seq.json").read_bytes())
        for old,new in zip(scan,seq,strict=True):
            hashes = old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}
            self.assertEqual(new, dict(old, hashes=hashes))
        pool = json.loads((ROOT.parent/"evidence/micro-pool.json").read_bytes())
        for old,new in zip(seq,pool,strict=True):
            hashes = old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}
            self.assertEqual(new, dict(old, hashes=hashes))
        fold = json.loads((ROOT.parent/"evidence/micro-fold.json").read_bytes())
        self.assertEqual([r["target"] for r in fold], ["x86_64","aarch64"])
        for old,new in zip(pool,fold,strict=True):
            self.assertEqual(old["hashes"]["kernels.kn"], digest((ROOT/"history/pool/kernels.kn").read_bytes()))
            hashes = old["hashes"] | {"kernels.kn":digest((ROOT/"history/fold/kernels.kn").read_bytes()),
                                      "kernels":new["hashes"]["kernels"]}
            self.assertRegex(hashes["kernels"], r"^[0-9a-f]{64}$")
            self.assertNotEqual(old["hashes"]["kernels"], hashes["kernels"])
            self.assertGreater(new["bytes"], 0)
            self.assertEqual(new, dict(old, hashes=hashes, bytes=new["bytes"]))
        slices = json.loads((ROOT.parent/"evidence/micro-slices.json").read_bytes())
        maps = json.loads((ROOT.parent/"evidence/micro-maps.json").read_bytes())
        decimal = json.loads((ROOT.parent/"evidence/micro-decimal.json").read_bytes())
        fields = json.loads((ROOT.parent/"evidence/micro-fields.json").read_bytes())
        seek = json.loads((ROOT.parent/"evidence/micro-seek.json").read_bytes())
        gather = json.loads((ROOT.parent/"evidence/micro-gather.json").read_bytes())
        probe = json.loads((ROOT.parent/"evidence/micro-probe.json").read_bytes())
        lanes = json.loads((ROOT.parent/"evidence/micro-lanes.json").read_bytes())
        owed = json.loads((ROOT.parent/"evidence/micro-owed.json").read_bytes())
        for old,new in zip(lanes,owed,strict=True):
            self.assertNotEqual(old["hashes"]["kern-cross"],new["hashes"]["kern-cross"])
            self.assertEqual(new,dict(old,hashes=old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}))
        radix = json.loads((ROOT.parent/"evidence/micro-radix.json").read_bytes())
        lex = json.loads((ROOT.parent/"evidence/micro-lex.json").read_bytes())
        for before,after,path in ((fold,slices,"history/slices/kernels.kn"),
                                  (slices,maps,"history/maps/kernels.kn"), (maps,decimal,"history/decimal/kernels.kn"),
                                  (decimal,fields,"history/fields/kernels.kn"), (fields,seek,"history/seek/kernels.kn"),
                                  (seek,gather,"history/gather/kernels.kn"),
                                  (gather,probe,"history/probe/kernels.kn"),
                                  (probe,lanes,"history/lanes/kernels.kn"), (lanes,radix,"history/radix/kernels.kn"), (radix,lex,"kernels.kn")):
            for old,new in zip(before,after,strict=True):
                hashes = old["hashes"] | {"kernels.kn":digest((ROOT/path).read_bytes())}
                for name in ("kernels","kern-cross"):
                    if after is lanes and name=="kernels" and old["target"]=="aarch64":
                        self.assertEqual((hashes[name],old["bytes"]),(new["hashes"][name],new["bytes"]))
                    else:
                        self.assertNotEqual(hashes[name],new["hashes"][name])
                    self.assertRegex(new["hashes"][name],r"^[0-9a-f]{64}$")
                    hashes[name] = new["hashes"][name]
                self.assertGreater(new["bytes"],0)
                self.assertEqual(new,dict(old,hashes=hashes,bytes=new["bytes"]))
        bits = json.loads((ROOT.parent/"evidence/micro-bits.json").read_bytes())
        for old,new in zip(lex,bits,strict=True):
            self.assertNotEqual(old["hashes"]["kern-cross"],new["hashes"]["kern-cross"])
            self.assertEqual(new,dict(old,hashes=old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}))
        order = json.loads((ROOT.parent/"evidence/micro-order.json").read_bytes())
        for old,new in zip(bits,order,strict=True):
            self.assertNotEqual(old["hashes"]["kern-cross"],new["hashes"]["kern-cross"])
            self.assertEqual(new,dict(old,hashes=old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}))
        edges = json.loads((ROOT.parent/"evidence/micro-edges.json").read_bytes())
        for old,new in zip(order,edges,strict=True):
            x86 = old["target"] == "x86_64"
            hashes = new["hashes"]
            self.assertNotEqual(old["hashes"]["kern-cross"],hashes["kern-cross"])
            self.assertEqual(old["hashes"]["kernels"] != hashes["kernels"], x86)
            updates = {key:hashes[key] for key in ("kern-cross","kernels")}
            self.assertEqual(new,dict(old,hashes=old["hashes"] | updates,
                                      bytes=old["bytes"]+(280 if x86 else 0)))
        names = json.loads((ROOT.parent/"evidence/micro-names.json").read_bytes())
        for old,new in zip(edges,names,strict=True):
            self.assertNotEqual(old["hashes"]["kern-cross"],new["hashes"]["kern-cross"])
            self.assertEqual(new,dict(old,hashes=old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}))
        tails = json.loads((ROOT.parent/"evidence/micro-tails.json").read_bytes())
        for old,new in zip(names,tails,strict=True):
            self.assertNotEqual(old["hashes"]["kern-cross"],new["hashes"]["kern-cross"])
            self.assertEqual(new,dict(old,hashes=old["hashes"] | {"kern-cross":new["hashes"]["kern-cross"]}))
        for old,new in zip(rotation, optimized, strict=True):
            hashes = old["hashes"] | {k:new["hashes"][k] for k in ("kern-cross", "kernels")}
            hashes["candidate.py"] = digest((ROOT/"candidate.py").read_bytes())
            self.assertGreater(new["bytes"], 0)
            self.assertNotEqual(new["hashes"]["kernels"], old["hashes"]["kernels"])
            self.assertEqual(new, dict(old, hashes=hashes, args=[*old["args"],"--opt"], bytes=new["bytes"]))
        previous = json.loads((ROOT.parent/"evidence/micro-loops.json").read_bytes())
        self.assertEqual([r["target"] for r in previous], ["x86_64","aarch64"])
        for old,new in zip(previous,runs,strict=True):
            self.assertEqual(old["cases"],new["cases"])
            self.assertIs(old["scored"],False)
            self.assertEqual(old["status"],"NOT_RUN")
            self.assertEqual(old["purpose"],"public-development")
            self.assertEqual(old["host"],"x86_64")
            self.assertEqual(old["emulated"],new["emulated"])
            self.assertEqual(old["args"],new["args"])
            self.assertEqual(old["hashes"]["kernels.kn"],
                             "60715cf858c94bc0902f5341b74d37cdd08f45c75b37b5e9222d40d9a8540209")
            self.assertEqual(old["hashes"]["candidate.py"],new["hashes"]["candidate.py"])
            for name in ("kern-cross","kernels",*(["qemu-aarch64-static"] if old["emulated"] else [])):
                self.assertRegex(old["hashes"][name],r"^[0-9a-f]{64}$")
        cases = [c for c in catalog() if c["suite_id"] == "BS-MICRO"]
        self.assertEqual(len(cases), 30)
        self.assertEqual([run["target"] for run in runs], ["x86_64", "aarch64"])
        expected = []
        for case in cases:
            vectors = fixture(case)
            rows = [dict(label=v.label, operation=v.operation, input=summary(v.packet),
                         output=summary(out), exit=0) for v,out in vectors]
            expected.append(dict(id=case["id"], recipe_sha256=manifest(case,vectors)["recipe_sha256"],
                                 rows=rows))
        self.assertEqual(sum(len(c["rows"]) for c in expected), 103)
        for run in [*runs,*current,*latest,*calls,*axioms,*session,*layouts,*rotation]:
            self.assertIs(run["scored"], False)
            self.assertEqual(run["status"], "NOT_RUN")
            self.assertEqual(run["purpose"], "public-development")
            self.assertEqual(run["host"], "x86_64")
            self.assertIs(run["emulated"], run["target"] == "aarch64")
            self.assertEqual(run["args"], ["build","evaluation/micro/kernels.kn","--io","--no-solver",
                                           "--target",run["target"]])
            for name in ("candidate.py", "kernels.kn"):
                path = ROOT/"history/rotation" if name == "candidate.py" else ROOT/"history/pool"
                self.assertEqual(run["hashes"][name], digest((path/name).read_bytes()))
            for name in ("kern-cross", "kernels", *(["qemu-aarch64-static"] if run["emulated"] else [])):
                self.assertRegex(run["hashes"][name], r"^[0-9a-f]{64}$")
            self.assertEqual(run["cases"], expected)

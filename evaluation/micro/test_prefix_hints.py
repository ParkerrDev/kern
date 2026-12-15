"""Check the published prefetch evidence against the pinned cases and programs."""
import json
import unittest

from evaluation.micro import copy_tiles, hint_summary, hint_trace as hints, word_reads


class PrefixHints(unittest.TestCase):
    def test_two_clocks(self):
        studies = copy_tiles.load(hints.ROOT)
        page = (hints.ROOT.parent.parent/"prefix_hints.md").read_text()
        self.assertEqual(sum(len(r["measurements"]) for r in studies.values()),432*4)
        for name,report in studies.items():
            self.assertEqual(len(report["marker_shares"]),2)
            for row in report["marker_shares"]:
                prepared = {k.rsplit("/",1)[0] for k in report["measurements"] if k.startswith("prepared/")}
                peers = {"Kern","Prior","Rust","Clang","GCC"}
                self.assertEqual(set(row),{case+"/"+peer for case in prepared for peer in peers},name)
                self.assertTrue(all(0<v<=1 for v in row.values()))
        for table in (*copy_tiles.tables(studies,hints.ROOT,hints.ROOT),*hint_summary.tables(studies)):
            self.assertIn(table,page)

    def test_trace_coverage(self):
        data = json.loads((hints.ROOT/"traces.json").read_bytes())
        programs = json.loads((hints.ROOT/"windows.json").read_bytes())["inputs"]["programs"]
        self.assertEqual(data["images"],{n:programs["prepared/"+n]["image"] for n in hints.CODE})
        self.assertEqual(len(data["rows"]),120)
        seen = set()
        for vector,reply in hints.inputs():
            self.assertNotIn(vector.label,seen)
            seen.add(vector.label)
            rows = data["rows"][vector.label]
            self.assertEqual(set(rows),set(hints.CODE))
            for name in hints.CODE:
                stats,visits = hints.inspect(name,vector,reply)
                self.assertEqual(rows[name],stats)
                lead = 16 if name=="Prior" else 24
                self.assertEqual(stats["future"],len(reply)-33-lead)
                self.assertEqual(visits[-3*lead:],[0,1,len(hints.CODE[name])-1]*lead)
                self.assertEqual(stats["instructions"],stats["future"]*(2 if name=="Prior" else 4))
        self.assertEqual(seen,set(data["rows"]))

    def test_invalid_address_or_missing_registers(self):
        vector,reply = next(hints.inputs())
        rows = []
        for i,(p,step,last,_) in enumerate(word_reads.expected(vector,reply),32):
            left = 4096+16+p
            rows.append(dict(R15=4096,RBX=p,R12=i,RDI=left,RSI=left+(1<<20),R13=step,
                             R14=last,R11=24*step,R10=last-24*step))
        hints.inspect("Kern",vector,reply,rows)
        with self.assertRaises(ValueError):
            hints.inspect("Kern",vector,reply,rows[:-1])
        for key in rows[0]:
            bad = rows.copy()
            bad[-1] = dict(rows[-1])
            bad[-1][key] += 1
            with self.assertRaises(ValueError):
                hints.inspect("Kern",vector,reply,bad)

    def test_instruction_log(self):
        pc = hints.GUARD
        log = ""
        for opcode in hints.CODE["Kern"]:
            log += f"0x{pc:x}: \nOBJD-T: {opcode}\nTrace 0: 0x00 [0/{pc:x}/00/00]\n"
            pc += len(opcode)//2
        self.assertEqual(hints.executed("Kern",hints.GUARD,log),list(range(len(hints.CODE["Kern"]))))
        for bad in (log.replace("7716","7715"),log+"Trace 0: ",log.replace("OBJD-T:","")):
            with self.assertRaises(ValueError):
                hints.executed("Kern",hints.GUARD,bad)

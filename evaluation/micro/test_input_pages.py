"""Pin controls and the reply format for the input layout experiment."""
import json
from unittest import TestCase

from evaluation.micro import ROOT, digest, generate, input_pages as plan, oracle


class InputPages(TestCase):
    def test_packet_shapes(self):
        cases = plan.operations()
        self.assertEqual(len(cases),40)
        for op in generate.OPS:
            for size in (256,4096,65536,262144,1048576):
                case,reply = cases["prepared",f"{op}-{size}"]
                self.assertEqual(case.operation,op)
                second = size if op in ("byte_copy","byte_compare") else 0
                header = oracle.HEADER.unpack_from(case.packet)
                self.assertEqual(header,(oracle.MAGIC,0,size,size,second,generate.NEEDLE))
                self.assertEqual(len(case.packet),48+size+second)
                if op=="byte_compare":
                    x,y = case.packet[48:48+size],case.packet[48+size:]
                    self.assertEqual(x[:-1],y[:-1])
                    self.assertNotEqual(x[-1],y[-1])
                    self.assertEqual(reply,bytes([0,2 if x>y else 0]))
                else:
                    self.assertEqual(reply,oracle.answer(op,case.packet))
                self.assertEqual(reply[:1],oracle.OK)

    def test_all_previous_decisions(self):
        source = ROOT/"history/lookahead"
        controls = {}
        for name in ("early","stride","sweep","near","far"):
            report = json.loads((source/(name+".json")).read_bytes())
            for k,v in report["verdicts"].items():
                _,label,peer = k.split("/")
                if (peer=="Prior" and v!="open") or (peer!="Prior" and v=="slower"):
                    controls[label] = report["inputs"]["cases"][label]
        got = {label:[digest(case.packet),digest(reply)]
               for (_,label),(case,reply) in plan.records().items()}
        self.assertEqual(len(got),16)
        self.assertEqual(got,controls)
        self.assertEqual(plan.IMAGES["Prior"],report["inputs"]["programs"]["prepared/Kern"]["image"])
        self.assertEqual(digest(plan.PATCH.read_bytes()),
                         "37f25edf941fb1f9871289434b07f82e098b5b45b05e25490dc6fa844b257fed")

"""Challenge the arithmetic promise, unchanged client and full trace."""
import base64
from copy import deepcopy
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import unittest

from evaluation.builds import check_consumer, ROOT, PROFILES, sha, contract_edit as c


class ContractChange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(c.REPORT.read_bytes())

    def test_replay(self):
        self.assertEqual(c.verify(self.record),dict(status="NOT_RUN",scored=False,changes=4,builds=8,
                         http_checks=720,helper_queries=64,caller_queries=40,consumer_queries=64))
        for row in self.record["runs"]:
            before,after = row["prime"],row["attempt"]
            self.assertEqual(before["build"]["artifact"],after["build"]["artifact"])
            changes = {k for k,v in before["files"].items() if v!=after["files"][k]}
            self.assertEqual(changes,{c.SOURCE,c.CLIENT,c.BODY,*c.proof_edit.OUTPUTS})

    def test_before_writeback(self):
        archive = c.HERE/"history"
        raw = (archive/"lanes-contract-change.json").read_bytes()
        self.assertEqual(sha(raw),"70000620bb3ca0da2d06a89fe4ff768cbef3d4c24376174515afd131e273702a")
        old = json.loads(raw)
        for key,file in (("plans","plans.json"),("reference","development.json"),("prior","lfetch.kn"),
                         ("harness","contract_edit.py"),("consumer","consumer.py")):
            self.assertEqual(old[key],sha((archive/("lanes-"+file)).read_bytes()))
        with self.assertRaisesRegex(ValueError,"configuration"):
            c.verify(old)
        for a,b in zip(old["runs"],self.record["runs"],strict=True):
            for stage in ("prime","attempt"):
                x,y = a[stage],b[stage]
                changed = {key for key in x["files"] if x["files"][key]!=y["files"][key]}
                self.assertEqual(changed,{"kern",c.SOURCE})
                self.assertEqual(x["files"].keys(),y["files"].keys())
                for key in ("artifact","oracle","link_inputs"):
                    self.assertEqual(x["build"][key],y["build"][key])
                for left,right in zip(x["checks"],y["checks"],strict=True):
                    for key in ("stdout","stderr"):
                        self.assertEqual(left[key],right[key])

    def test_stale_or_incomplete(self):
        for change in ("old_contract","old_manifest","old_solver","old_client","old_consumer","consumer_result","earlier","profile",
                       "missing","duplicate","changed_output","no_oracle","tool","pin","scored"):
            record = deepcopy(self.record)
            row = record["runs"][0]
            prime = row["prime"]
            attempt = row["attempt"]
            if change=="old_contract":
                row["edited"] = prime["files"]
            elif change=="old_manifest":
                attempt["checks"][0]["stdout"] = prime["checks"][0]["stdout"]
            elif change=="old_solver":
                attempt["checks"][1]["stdout"] = prime["checks"][1]["stdout"]
            elif change=="old_client":
                attempt["files"][c.CLIENT] = prime["files"][c.CLIENT]
            elif change=="old_consumer":
                attempt["files"][c.BODY] = prime["files"][c.BODY]
            elif change=="consumer_result":
                attempt["checks"][-1]["stdout"] = attempt["checks"][-2]["stdout"]
            elif change=="earlier":
                attempt["build"]["start_ns"] = prime["build"]["end_ns"]
            elif change=="profile":
                row["profile"] = "optimized"
            elif change=="missing":
                record["runs"].pop()
            elif change=="duplicate":
                record["runs"][-1] = row
            elif change=="changed_output":
                data = b"unsat\n"*5
                attempt["checks"][-2]["stdout"] = dict(bytes=len(data),sha256=sha(data),
                                                      base64=base64.b64encode(data).decode())
            elif change=="no_oracle":
                attempt["build"]["commands"].pop()
            elif change=="tool":
                record["tools"]["ld"]["sha256"] = "0"*64
            elif change=="pin":
                row["plan"] = "0"*64
            elif change=="scored":
                record["scored"] = True
            del record["digest"]
            record["digest"] = c.digest(record)
            with self.subTest(change=change),self.assertRaises(ValueError):
                c.verify(record)

    @unittest.skipUnless((ROOT/".venv/bin/z3").is_file(),"local solver")
    def test_counterexamples(self):
        for edit,expected in ((False,"original"),(True,"strengthened")):
            source,_,_,client = c.inputs(edit)
            self.assertEqual(check_consumer.check(source),expected)
            with self.assertRaisesRegex(ValueError,"wrong transfer contract"):
                c.consumer.obligations(source,not edit,client)
            with self.assertRaisesRegex(ValueError,"unsupported consume body"):
                check_consumer.check(source.replace(b"remaining=residual;",b"\x00"))
            for old,new,reason in (
                    (b"residual<0",b"residual<=0","wrong refusal"),
                    (b"net(7,wire,n,cursor)",b"net(7,wire,n,n)","incorrect sink"),
                    (b"remaining=residual;",b"","budget conservation"),
                    (b"cursor=cursor+n;",b"cursor=cursor-1;","cursor or requested")):
                body = source.replace(old,new)
                self.assertNotEqual(body,source)
                with self.assertRaisesRegex(ValueError,reason) as caught:
                    check_consumer.check(body)
                self.assertIn("Counterexample ((remaining ",str(caught.exception))
                self.assertIn("(residual ",str(caught.exception))

    @unittest.skipUnless((ROOT/".venv/bin/z3").is_file(),"local solver")
    def test_consumer_source(self):
        solver = ROOT/".venv/bin/z3"
        self.assertEqual(sha(solver.read_bytes()),c.proof_edit.SOLVER_SHA)
        for stronger in (False,True):
            source,_,_,client = c.inputs(stronger)
            before,body,after = c.consumer.section(source)

            def check(change):
                edited = before+c.consumer.BEGIN+change+c.consumer.END+after
                script = c.consumer.obligations(edited,stronger,client)
                out = subprocess.run([solver,"-in","-smt2"],input=script,capture_output=True,
                                     check=True,timeout=15)
                self.assertFalse(out.stderr)
                return out.stdout

            self.assertEqual(check(body),c.consumer.EXPECTED)
            # Prove a different, equivalent implementation as a positive control.
            self.assertEqual(check(body.replace(b"remaining=residual;",b"remaining=remaining-n;")),
                             c.consumer.EXPECTED)
            for old,new,index in (
                (b"residual<0",b"residual<=0",0),
                (b"if residual<0 { return 63 without residual; }",b"",0),
                (b"save!=0",b"save==0",1),
                (b"wire,n,cursor",b"wire,received,cursor",1),
                (b"wire,n,cursor",b"wire,n,n",1),
                (b"remaining=residual;",b"",2),
                (b"remaining=residual;",b"remaining=residual+1;",2),
                (b"remaining=residual;",b"remaining=remaining+1;\nremaining=residual;",2),
                (b"cursor=cursor+n;",b"cursor=cursor+1;",3),
                (b"if needed>0",b"if needed<0",3),
                (b"needed=needed-n;",b"needed=needed-1;",3)):
                with self.subTest(stronger=stronger,old=old,new=new):
                    self.assertEqual(body.count(old),1)
                    self.assertEqual(check(body.replace(old,new)).splitlines()[index],b"sat")
            for altered in (body+b"unknown();",body.replace(b"wire,n",b"request,n"),
                            body.replace(b"return errno() without residual;",b"return 0 without residual;")):
                with self.assertRaises(ValueError):
                    check(altered)
            with self.assertRaises(ValueError):
                c.consumer.obligations(source.replace(b"n=received-cursor",b"n=received"),stronger,client)

    @unittest.skipUnless((ROOT/"kern").is_file() and (ROOT/".venv/bin/z3").is_file(),"local toolchain")
    @unittest.skipUnless(platform.system()=="Linux" and platform.machine()=="x86_64","native Linux x86-64")
    def test_caller_must_adopt_residual(self):
        # The compiler catches the deletion. Strip the annotation as a separate negative control.
        # Require the independent HTTP oracle to notice the second chunk.
        project,_ = c.cases()
        valid = c.inputs(True)[0]
        update = b"remaining=residual;"
        self.assertEqual(valid.count(update),1)
        faulty = valid.replace(update,b"")
        for profile in PROFILES:
            with self.subTest(profile=profile),tempfile.TemporaryDirectory() as folder:
                tree = Path(folder)
                c.runner.seed_tree(tree,c.read("kern"),c.read(".venv/bin/z3"),project,{})
                def run(argv,check=True):
                    return subprocess.run(argv,cwd=tree,env=c.trace.environment(tree),capture_output=True,
                                          check=check,timeout=30)

                commands = c.detail(profile)["commands"]
                for _,argv in commands["prebuild"]:
                    run(argv)
                source = tree/c.SOURCE
                source.chmod(0o600)
                source.write_bytes(faulty)
                for _,argv in commands["phases"][:2]:
                    rejected = run(argv,check=False)
                    self.assertEqual(rejected.returncode,1)
                    self.assertIn(b"E67 missing write of residual into remaining",rejected.stderr)
                unprotected = faulty.replace(b"residual into remaining=",b"residual=").replace(
                    b" without residual;",b";")
                for data,expected in ((valid,[]),(unprotected,["chunk-cap"])):
                    source.write_bytes(data)
                    for _,argv in commands["phases"][:-1]:
                        run(argv)
                    name,argv = commands["phases"][-1]
                    self.assertEqual(name,"oracle")
                    reply = run(argv,check=False)
                    self.assertEqual(reply.returncode,int(bool(expected)),reply.stderr)
                    report = json.loads(reply.stdout)
                    self.assertEqual(report["checks"],c.runner.CHECKS[c.NAME])
                    self.assertEqual(report["binary_sha256"],sha((tree/"build/lfetch").read_bytes()))
                    self.assertEqual(report["failed"],expected,reply.stderr)
                    if expected:
                        self.assertIn(b"chunk-cap: exit 0, expected 63",reply.stderr)

    @unittest.skipUnless((ROOT/"kern").is_file() and (ROOT/".venv/bin/z3").is_file(),"local toolchain")
    def test_zero_length_counterexample(self):
        # A transfer of zero bytes preserves the budget. Dropping the exception
        # must keep the last validated file and reject the stronger promise.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"budget.kn"
            module = Path(folder)/"budget.ktm"
            valid = c.inputs(True)[0]
            for flags in PROFILES.values():
                argv = [ROOT/"kern","build",path,"--io","--net",*flags,"-o",module]
                path.write_bytes(valid)
                subprocess.run(argv,check=True,capture_output=True,timeout=15)
                original = module.read_bytes()
                path.write_bytes(valid.replace(c.PROMISE,b" && out<left"))
                failed = subprocess.run(argv,capture_output=True,timeout=15)
                self.assertEqual(failed.returncode,1)
                self.assertIn(b"E33 result violates ens",failed.stderr)
                self.assertEqual(module.read_bytes(),original)

    @unittest.skipUnless((ROOT/".venv/bin/z3").is_file(),"local solver")
    def test_weaker_supplier_is_insufficient(self):
        client = c.inputs(True)[3]
        # Remove conservation of bytes. The success assertion must now fail.
        weakened = client.replace(b"(= (+ residual n) remaining)",b"true",1)
        solver = ROOT/".venv/bin/z3"
        self.assertEqual(sha(solver.read_bytes()),c.proof_edit.SOLVER_SHA)
        got = subprocess.run([solver,"-in","-smt2"],input=weakened,capture_output=True,
                             check=True,timeout=15)
        self.assertEqual(got.stdout,b"sat\nunsat\nsat\nsat\nsat\n")

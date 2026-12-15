"""Check the partial-window oracle and continuity of the three original comparisons."""
import json
from pathlib import Path
import unittest

from evaluation.micro import argument_replay, digest, group_records, offset_records, pair_edges, pair_replay, range_records, suffix_trace, switch_records, two_fields
from evaluation.micro.oracle import HEADER


class Pairs(unittest.TestCase):
    def test_positions(self):
        for width in pair_edges.WIDTHS:
            for kind in pair_edges.KINDS:
                item,reply = pair_edges.packet(width,kind)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                step = 16*(needle+1)
                self.assertTrue(0<=start<16 and width<=step<width+16)
                self.assertEqual((width,a),(n,b))
                left,right = item.packet[HEADER.size:HEADER.size+a],item.packet[HEADER.size+a:]
                self.assertEqual(len(right),b)
                # An independent byte loop checks the earliest mismatch,
                # including cases where later differences have the opposite sign.
                want = bytearray([0])
                seen = set()
                for pos in range(start,a-n+1,step):
                    order = 1
                    for i in range(n):
                        x,y = left[pos+i],right[pos+i]
                        if x!=y:
                            order = 2 if x>y else 0
                            seen.add(i)
                            break
                    want.append(order)
                self.assertEqual(bytes(want),reply)
                if kind=="mixed":
                    self.assertEqual(seen,set(range(n)))
                    self.assertEqual(set(reply[1:]),{0,1,2})
                else:
                    self.assertEqual(seen,{"equal":set(),"first":{0},"last":{n-1}}[kind])

    def test_measurements(self):
        for profile in pair_replay.PROFILES:
            with self.subTest(profile=profile):
                self.check_profile(pair_replay.HISTORY/profile)

    def test_strided(self):
        self.check_profile(pair_replay.STRIDED,pair_replay.HISTORY/"early")

    def test_identical_field_controls(self):
        for root in (pair_replay.STRIDED,pair_replay.GROUPS,pair_replay.PHASE,
                     pair_replay.RANGES,pair_replay.SWITCHES,pair_replay.SPREAD,
                     pair_replay.LOCALITY,pair_replay.SHORT_MASKS,pair_replay.SUFFIX_RETRY,
                     pair_replay.SELECTED_WORD,pair_replay.PREFIX_HINTS):
            fields = json.loads((root/"fields.json").read_bytes())
            programs = fields["inputs"]["programs"]
            for mode in ("prepared","process"):
                self.assertEqual(programs[mode+"/Prior"],programs[mode+"/Kern"])

    def test_groups(self):
        self.check_profile(pair_replay.GROUPS,pair_replay.STRIDED)
        self.check_profile(pair_replay.PHASE,pair_replay.STRIDED)
        for name in (*argument_replay.STUDIES,"edges","groups"):
            first,second = [json.loads((root/(name+".json")).read_bytes())["inputs"]
                            for root in (pair_replay.GROUPS,pair_replay.PHASE)]
            self.assertEqual(set(first["tools"]),set(second["tools"]))
            for tool,info in first["tools"].items():
                if tool=="kern-cross":
                    self.assertNotEqual(info["sha256"],second["tools"][tool]["sha256"])
                else:
                    self.assertEqual(info,second["tools"][tool])
            for key in ("cases","prior","libc","study","modules"):
                self.assertEqual(first[key],second[key])
            for key,row in first["programs"].items():
                self.assertEqual(row["source"],second["programs"][key]["source"])
                if not key.endswith("/Kern"):
                    self.assertEqual(row,second["programs"][key])
        for width in group_records.WIDTHS:
            for kind in group_records.KINDS:
                item,reply = group_records.packet(width,kind)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                self.assertEqual((n,a),(width,b))
                step = (needle+1)*16
                self.assertTrue(n<step<=n+16)
                raw = item.packet[HEADER.size:]
                self.assertEqual(len(raw),a+b)
                # Check every record and the first difference independently.
                actual = bytearray([0])
                for pos in range(start,a-n+1,step):
                    for i in range(pos,pos+n):
                        if raw[i]!=raw[a+i]:
                            actual.append(2 if raw[i]>raw[a+i] else 0)
                            break
                    else:
                        actual.append(1)
                self.assertEqual(actual,reply)
                if kind=="changing":
                    self.assertEqual(set(actual[1+len(actual)//2:]),{1})
                elif kind=="dense":
                    self.assertNotIn(1,actual)

    def test_ranges(self):
        self.check_profile(pair_replay.RANGES,pair_replay.PHASE)
        for width in range_records.WIDTHS:
            for kind in range_records.KINDS:
                item,reply = range_records.packet(width,kind)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                stride = 16*(needle+1)
                self.assertEqual((n,a),(width,b))
                self.assertTrue(n<stride and 0<start<128)
                data = item.packet[HEADER.size:]
                left,right = data[:a],data[a:]
                self.assertEqual(len(right),b)
                self.assertEqual(left[:start],right[:start])
                count,remain = divmod(a-start,stride)
                self.assertEqual(remain,0)
                self.assertEqual(len(reply),count+1)
                self.assertEqual(reply[0],0)
                for j in range(count):
                    pos = start+j*stride
                    self.assertEqual(left[pos+n:pos+stride],right[pos+n:pos+stride])
                    lane = next((i for i in range(n) if left[pos+i]!=right[pos+i]),None)
                    if kind=="equal":
                        self.assertIsNone(lane)
                        self.assertEqual(reply[j+1],1)
                        continue
                    self.assertIsNotNone(lane)
                    if kind=="head" or (kind=="escape" and j<count//4) or (kind=="moving" and j>=count//4):
                        self.assertLess(lane,64)
                    if kind=="late" or (kind=="escape" and j>=count//4):
                        self.assertGreaterEqual(lane,n-128)
                    self.assertEqual(reply[j+1],2 if left[pos+lane]>right[pos+lane] else 0)

    def test_switches(self):
        self.check_profile(pair_replay.SWITCHES,pair_replay.RANGES)

    def test_spread(self):
        self.check_profile(pair_replay.SPREAD,pair_replay.SWITCHES)

    def test_locality(self):
        self.check_profile(pair_replay.LOCALITY,pair_replay.SPREAD)

    def test_short_masks(self):
        self.check_profile(pair_replay.SHORT_MASKS,pair_replay.LOCALITY)

    def test_suffix_retry(self):
        self.check_successor(pair_replay.SUFFIX_RETRY,pair_replay.SHORT_MASKS)

    def test_selected_word(self):
        root = pair_replay.SELECTED_WORD
        self.check_successor(root,pair_replay.SUFFIX_RETRY)
        for name,rerun in (("switches","repeat"),("groups","regroup")):
            first = json.loads((root/(name+".json")).read_bytes())
            repeated = json.loads((root/(rerun+".json")).read_bytes())
            self.assertEqual(first["inputs"],repeated["inputs"])
            self.assertTrue(any(r["changes"] for r in first["observations"]))
            for a,b in zip(first["observations"],repeated["observations"],strict=True):
                self.assertEqual(a["seed"],b["seed"])
                self.assertNotEqual(a["samples"],b["samples"])
        expected = (root.parent.parent/"line_sweep.md").read_text()
        sweep = json.loads((root/"sweep.json").read_bytes())
        for data in sweep["inputs"]["programs"].values():
            self.assertIn(data["image"],expected)

    def test_copy_tiles(self):
        self.check_successor(pair_replay.COPY_TILES,pair_replay.SELECTED_WORD)

    def test_prefix_hints(self):
        self.check_successor(pair_replay.PREFIX_HINTS,pair_replay.COPY_TILES)
        protocol = (pair_replay.ROOT/"stride_lines.md").read_text()
        report = json.loads((pair_replay.PREFIX_HINTS/"stride.json").read_bytes())
        for program in report["inputs"]["programs"].values():
            self.assertIn(program["image"],protocol)

    def check_successor(self,current,previous):
        self.check_profile(current,previous)
        # Require the same measurement code and a single new build
        # for every use of the prepared record comparison.
        builds = set()
        candidates = set()
        shared = pair_replay.extra_studies(previous).keys() & pair_replay.extra_studies(current).keys()
        for name in (*argument_replay.STUDIES,*sorted(shared)):
            old,new = (json.loads((root/(name+".json")).read_bytes())["inputs"]
                       for root in (previous,current))
            self.assertEqual(new["modules"],old["modules"])
            self.assertEqual(new["study"],old["study"])
            builds.add(new["prior"])
            if name!="fields":
                candidate = new["programs"]["prepared/Kern"]["image"]
                self.assertNotEqual(candidate,new["programs"]["prepared/Prior"]["image"])
                candidates.add(candidate)
        self.assertEqual(len(builds),1)
        self.assertEqual(len(candidates),1)

    def test_word_tables(self):
        from evaluation.micro import word_summary

        text = (word_summary.ROOT.parent.parent/"selected_word.md").read_text()
        for table in (word_summary.comparison,word_summary.sweep,word_summary.exceptions):
            self.assertIn(table(),text)

    def test_word_summary_directions(self):
        from evaluation.micro import word_summary

        peers = dict(Prior="slower",GCC="faster",Clang="faster",Rust="faster")
        self.assertEqual(word_summary.joint(peers),"faster")
        self.assertEqual(word_summary.joint(dict(peers,Rust="open")),"open")
        self.assertEqual(word_summary.joint(dict(peers,Clang="slower",Rust="open")),"slower")
        row = dict(ratio=0.8,order=[0.7,0.9],low=0.6,high=0.95)
        measurements = {"prepared/input/"+peer:[row,row] for peer in peers}
        verdicts = dict.fromkeys(measurements,"faster")
        report = dict(verdicts=verdicts,measurements=measurements)
        self.assertEqual(word_summary.records(report)["input"]["GCC"],"faster")
        measurements["prepared/input/GCC"][1] = dict(row,order=[0.8,1.01])
        with self.assertRaisesRegex(ValueError,"verdict"):
            word_summary.records(report)
        del measurements["prepared/input/GCC"]
        with self.assertRaisesRegex(ValueError,"missing peer"):
            word_summary.records(report)

    def test_word_reads(self):
        from evaluation.micro import word_reads

        logs = json.loads((pair_replay.SELECTED_WORD/"loads.json").read_bytes())
        seen = set()
        for v,reply in word_reads.inputs():
            expected = {}
            for name in word_reads.SITES:
                row = word_reads.inspect(name,v,reply)
                row["instructions"] = word_reads.instructions(name,row["records"])
                expected[name] = row
            self.assertEqual(logs[v.label],expected)
            seen.add(v.label)
        self.assertEqual(len(seen),88)
        self.assertEqual(seen,set(logs))

    def test_word_trace_rejections(self):
        from evaluation.micro import word_reads

        v,reply = offset_records.packet(211,"packed",29)
        pos,step,last,first = next(word_reads.expected(v,reply))
        base = 4096
        addr = base+16+pos
        row = dict(R15=base,RBX=pos,R12=32,R13=step,R14=last,RDI=addr,
                   RSI=addr+(1<<20),RCX=first//8*8,R11=16*step,R10=last-16*step)
        for key in row:
            changed = {**row,key:row[key]+1}
            with self.assertRaisesRegex(ValueError,"wrong"):
                word_reads.inspect("Kern",v,reply,[changed])
        log = ("0x287b:  \nOBJD-T: 488b040f\n\nRAX=00 "+
               " ".join(f"{k}={x:x}" for k,x in row.items())+" RIP=287b\n")
        pc,opcode = word_reads.SITES["Kern"]
        self.assertEqual(list(word_reads.addresses(log,pc,opcode)),[dict(row,RIP=pc)])
        for bad in (log.replace("040f","040e"),log.replace("RIP=287b","RIP=287c"),
                    log.replace("R11=","R10="),log.replace("RAX=","")):
            with self.assertRaises(ValueError):
                list(word_reads.addresses(bad,pc,opcode))

    def test_suffix_counts(self):
        traces = json.loads((suffix_trace.HISTORY/"trace.json").read_bytes())
        expected = set()
        for study in (switch_records,offset_records):
            for (_,key),(_,reply) in study.programs().items():
                expected.add(key)
                self.assertEqual(set(traces[key]),set(suffix_trace.SITES))
                for program,counts in traces[key].items():
                    self.assertEqual(set(counts),set(suffix_trace.SITES[program]))
                    self.assertTrue(all(type(n) is int and n>=0 for n in counts.values()))
                    suffix_trace.check(counts,len(reply)-1)
        self.assertEqual(set(traces),expected)
        # Within each matched family, changing only the offset must
        # leave the two loops' decisions unchanged.
        for w in offset_records.WIDTHS:
            for kind in offset_records.KINDS:
                for start in offset_records.STARTS:
                    self.assertEqual(traces[f"{w}-{kind}-{start}"],traces[f"{w}-{kind}-0"])

    def test_translation_visits(self):
        # Two executions of a three-byte block. An instruction inside
        # that block counts twice. Its exclusive end never counts.
        image = bytes(24)+(32).to_bytes(8,"little")+bytes.fromhex("31c0c3")
        block = "0x1020:  \nOBJD-T: 31c0\nOBJD-T: c3\n"
        visit = "Trace 0: 0x440 [0000/1020/40/20] \n"
        sites = {"ret":34,"end":35}
        log = block+2*visit
        self.assertEqual(suffix_trace.counts(image,log,sites),{"ret":2,"end":0})
        for bad in (log.replace("31c0","31c1"),log+visit.replace("/1020/","/1021/"),
                    log.replace("Trace 0:","Trace ?:"),block):
            with self.assertRaises(ValueError):
                suffix_trace.counts(image,bad,sites)

    def test_record_offsets(self):
        for width in offset_records.WIDTHS:
            for kind in offset_records.KINDS:
                expected = None
                for start in offset_records.STARTS:
                    item,reply = offset_records.packet(width,kind,start)
                    _,offset,n,a,b,needle = HEADER.unpack_from(item.packet)
                    self.assertEqual((start,width,a),(offset,n,b))
                    stride = (needle+1)*16
                    self.assertEqual(stride%64,0)
                    self.assertGreater(stride,width)
                    self.assertEqual(a,start+(len(reply)-1)*stride)
                    self.assertLessEqual(a,1048576)
                    data = item.packet[HEADER.size:]
                    left,right = data[:a],data[a:]
                    self.assertEqual(left[:start],right[:start])
                    self.assertEqual(len(right),a)
                    rows = (left[start:],right[start:],reply)
                    if expected is None:
                        expected = rows
                        self.check_offset_answers(kind,width,stride,*rows)
                    else:
                        self.assertEqual(tuple(map(digest,rows)),tuple(map(digest,expected)))

    def check_offset_answers(self,kind,n,stride,left,right,reply):
        self.assertEqual(reply[0],0)
        for i,order in enumerate(reply[1:]):
            pos = i*stride
            self.assertEqual(left[pos+n:pos+stride],right[pos+n:pos+stride])
            first = next((j for j in range(n) if left[pos+j]!=right[pos+j]),None)
            event = i>=48 and kind in ("near","spaced")
            gap = 8 if kind=="near" else 9
            miss = event and (i-48)%gap==0
            equal = (miss and (i-48)%(2*gap)==gap) or (kind=="quiet" and i>=96 and i%4!=0)
            if equal:
                self.assertIsNone(first)
                self.assertEqual(order,1)
            else:
                self.assertIsNotNone(first)
                self.assertTrue(first>=64 if miss else first<(24 if kind=="packed" else 64))
                self.assertEqual(order,2 if left[pos+first]>right[pos+first] else 0)

    def test_switch_positions(self):
        for width in switch_records.WIDTHS:
            for kind in switch_records.KINDS:
                item,reply = switch_records.packet(width,kind)
                _,start,n,a,b,needle = HEADER.unpack_from(item.packet)
                stride = 16*(needle+1)
                self.assertEqual((n,a),(width,b))
                self.assertTrue(0<start<128 and width<stride)
                data = item.packet[HEADER.size:]
                left,right = data[:a],data[a:]
                self.assertEqual(len(right),a)
                self.assertEqual(left[:start],right[:start])
                self.assertEqual(a,start+(len(reply)-1)*stride)
                self.assertEqual(reply[0],0)
                for i,order in enumerate(reply[1:]):
                    pos = start+i*stride
                    self.assertEqual(left[pos+n:pos+stride],right[pos+n:pos+stride])
                    lane = next((j for j in range(n) if left[pos+j]!=right[pos+j]),None)
                    if kind=="equal" and i%23==22:
                        self.assertIsNone(lane)
                        self.assertEqual(order,1)
                        continue
                    self.assertIsNotNone(lane)
                    self.assertEqual(order,2 if left[pos+lane]>right[pos+lane] else 0)
                    if kind=="runs":
                        self.assertTrue(lane<64 if (i//57)%2==0 else lane>=n-64)
                    elif kind=="alternating":
                        self.assertTrue(lane<128 if (i//16)%2==0 else lane>=n-128)
                    elif kind=="outlier":
                        self.assertTrue(lane>=n-128 if i%33==32 else lane<64)
                    elif kind=="equal":
                        self.assertLess(lane,64)
                    elif kind=="leading" and i%4:
                        self.assertEqual(lane,0)
                    elif kind=="boundary":
                        self.assertEqual(lane,63+i%2)
                    elif kind=="pair":
                        self.assertEqual(lane,16*(i%2))

    def test_hosts(self):
        for root in (pair_replay.STRIDED,pair_replay.GROUPS,pair_replay.PHASE,
                     pair_replay.RANGES,pair_replay.SWITCHES,pair_replay.SPREAD,
                     pair_replay.LOCALITY,pair_replay.SHORT_MASKS,pair_replay.SUFFIX_RETRY,
                     pair_replay.SELECTED_WORD,pair_replay.COPY_TILES,pair_replay.PREFIX_HINTS):
            self.check_hosts(root)

    def check_hosts(self,root):
        hosts = json.loads((root/"hosts.json").read_bytes())
        extra = pair_replay.extra_studies(root)
        self.assertEqual(set(hosts),set(argument_replay.STUDIES)|set(extra))
        for study,rows in hosts.items():
            results = json.loads((root/(study+".json")).read_bytes())
            for row,note in zip(rows,results["observations"],strict=True):
                self.assertEqual(row["samples"],note["samples"])
                self.assertEqual(row["risks"],note["risks"])
                self.assertNotIn(note["cpu"],row["observer_cpus"])
                self.assertGreater(row["readings"],1)
                self.assertIn("cpu/busy_pct",row["metrics"])

    def check_profile(self,folder,previous=argument_replay.HISTORY):
        receipt = json.loads((folder/"receipts.json").read_bytes())
        self.assertEqual(receipt["sha256"],argument_replay.hashes(folder))
        extra = pair_replay.extra_studies(folder)
        for name,study in extra.items():
            self.assertEqual(receipt[name],pair_replay.files(folder,name))
            pair_replay.bind(folder,name,study)
        for name,study in (argument_replay.STUDIES|extra).items():
            report = json.loads((folder/(name+".json")).read_bytes())
            meta = report["inputs"]
            cases = study.programs()
            self.assertEqual(len(cases),dict(stride=32,sweep=64,repeat=64,regroup=32,offsets=64,switches=64,ranges=48,groups=32,edges=32,records=16,fields=32,windows=48)[name])
            self.assertEqual(meta["study"],digest(Path(study.__file__).read_bytes()))
            self.assertEqual(meta["cases"],{k:[digest(v.packet),digest(a)] for (_,k),(v,a) in cases.items()})
            self.assertEqual(tuple(o["seed"] for o in report["observations"]),study.SEEDS)
            keys = {f"{m}/{k}/{p}" for m,k in cases for p in two_fields.NAMES[1:]}
            self.assertEqual(keys,set(report["measurements"]))
            self.assertEqual(keys,set(report["verdicts"]))
            for key,rows in report["measurements"].items():
                self.assertEqual(len(rows),2)
                self.assertEqual(two_fields.verdict(rows),report["verdicts"][key])
            if name not in argument_replay.STUDIES and (
                previous==argument_replay.HISTORY or name not in pair_replay.extra_studies(previous)
            ):
                continue
            old = json.loads((previous/(name+".json")).read_bytes())["inputs"]
            if folder in (pair_replay.RANGES,pair_replay.SWITCHES,pair_replay.SPREAD,
                          pair_replay.LOCALITY,pair_replay.SHORT_MASKS,pair_replay.SUFFIX_RETRY,
                          pair_replay.SELECTED_WORD,pair_replay.COPY_TILES,pair_replay.PREFIX_HINTS):
                self.assertEqual(meta["libc"],old["libc"])
                for tool in ("gcc","clang","rustc","cargo"):
                    self.assertEqual(meta["tools"][tool],old["tools"][tool])
            same_base = folder in (pair_replay.SPREAD,pair_replay.SHORT_MASKS)
            if same_base:
                for key in ("prior","study","modules"):
                    self.assertEqual(meta[key],old[key])
                if name!="fields":
                    self.assertNotEqual(meta["programs"]["prepared/Kern"]["image"],
                                        old["programs"]["prepared/Kern"]["image"])
            self.assertEqual(meta["cases"],old["cases"])
            self.assertEqual(set(old["programs"]),set(meta["programs"]))
            for key,row in meta["programs"].items():
                self.assertEqual(old["programs"][key]["source"],row["source"])
                if not key.endswith("/Kern"):
                    # Each revised experiment keeps the release control from the rejected run.
                    ref = key if same_base else key.replace("/Prior","/Kern")
                    self.assertEqual(old["programs"][ref],row)

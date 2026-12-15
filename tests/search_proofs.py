"""Unscored public checks for the lgrep refinement and its two native encodings."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import tempfile

from listing_proofs import ROOT, CONTRACT, digest, need, run
from locate import crc

PINS = {
    "proofs/UnicodeSearch.lean": "85eb31760930442645f11cd4d14cd1994c62edde8b812de2e8bdf4079a9cfc6c",
    "proofs/Zstandard.lean": "4adc30d409fe187b833a6685177755190f602d191f2fe30bc397e3c09c26a956",
    "native/task/codecs-x86_64.s": "a252ef32e86c03fe29ef47a71904d940691d629e47b18c76b9f8c3d35646d565",
    "native/task/codecs-aarch64.s": "1edb87f2fa57883323c2ff4cd855b67c5cd871798086aabff8017aaf2e6f6dc6",
    "proofs/ChoiceSearch.lean": "ca28a5ced826ef38b3bf283b9376259ed1508e01b0fe61cc2ffe3f0b1672affb",
    "proofs/RecursiveSearch.lean": "e011c59d3378e245e96f3d0d0402f4b42a13dd747d3d7a9fcebaff496bf9f22b",
    "proofs/OrderedSearch.lean": "f0eddafad9eebdfb2a5ce4839923c314f99471b4eb27e213500137378c39d21c",
    "proofs/Traversal.lean": "77b7d32794d54915fdf9defa18400bd33863d5cb0612d143d051c79ce0e5c743",
    "proofs/Lookaround.lean": "236afc4f30caa38c9901c8dce043b7af1517959439c72e449b95cf12ce7add76",
    "proofs/RepeatedSearch.lean": "040e421b3ffa6cd335ae3ac3e864168af9f0a64f1db2dfb8abced2faf09506cf",
    "proofs/RegexSearch.lean": "c27bed06fd785e3f2199fce2e9fa609ad8d3c692d268acde588e13e2c34cca78",
    "native/task/workers-x86_64.s": "1ebf6388f528a9bec2aae6b69f0ddeb1a9bd2d5d5c5a81ef60eef07ebd00965c",
    "native/task/workers-aarch64.s": "ca9303cdfdbdbd53b041a795355550ef290a2f1e07a302b59d8a01ac5390e815",
    "native/task/pool-x86_64.s": "3f742a69300361e6061a0c5c468fc89ef9dda49bd0acf101533f6b7ee3e7606c",
    "native/task/pool-aarch64.s": "8af54c640e94959109f376babd8357ebcd6140f55a40c010b6282236aa2a9e36",
    "src/task_workers.s": "e6a9f7260126d98ace0e70fb4f79db5f48060b90223ddfb372421db8e89248ce",
    "proofs/BlockSearch.lean": "67c23e87713c8a5d2ad2f5d6cda6a1fb1a3245ec3c853e8963d1299716a2cf7a",
    "proofs/SearchBridge.lean": "5839656c45f80c0edd811603f6802963677255e350296018efbd13d35be297a4",
    "proofs/Search.lean": "88cec3e3f4bb2bf80f9f6a6530ede4558f3fe114590d93a3334e773659c55137",
    "utilities/lgrep.kn": "8a143450c41e96f732d4af1e1c5ddeb25e0022aaf92c3792f18153aef552e74a",
    "native/task/io-x86_64.s": "8e5ed104d4b82b5c64160de558bbc5b78cefa0178d585c9482b2b3e01ae5fa39",
    "native/task/io-aarch64.s": "8da9be29937e633fd372d4f24e14f3449e48fcb7d010f5fa6e7b68049a651d03",
}
ARTIFACTS = {
    "x86_64": ("ab015e834be151ecbed361f575aa5fda5fca6e707e9458f33d89bbfb51325307",
               "05a7037a0dace48d2cc4001d16bc87b5dc3bc37f36961462defb8ca5dcdf5f75"),
    "aarch64": ("a9ab8b1e880b75bc0241f6417d43328528efca704ba7095c15085353e62ba8a1",
               "c580b4d5763625b854dffeaf13452f0dab614d59bd73739f38f6353dcfdc255d"),
}
MIRROR = {
    "x86_64": ("f6694d8548f973dca7a8e0e88930920a264e88c209b67128c97c6864738385ff",
               "4643aceeaa6df3a66ecff84957a9a8b430513255c41fac7d386b34d249577bf1"),
    "aarch64": ("0dc262000e637e320c651b7acc24616395a30b6c34e4f53719d566eee856c102",
               "9bc83bce690562e43464344558e90c5b56d2f03c2a5b8cf9a7114d15b70e4ad9"),
}
LEAF = {
    "x86_64": ("d138d4e8d47ff53886cd07823f1b0f678214334baf2a9a9d8b440acd01127ab5",
               "1e70038ee5d8afb48f7887b1b7f8ba39853809bc9091140a973d5063700699ea"),
    "aarch64": ("0183a09fb289b4789db5c9370598046c3f740cf3e968352273274e2827798c99",
               "ec7bb29fb74d583fab3835b4c6fcca9242c3613668811efca089eb87c536b9e0"),
}
HEAD = {
    "x86_64": ("a210bc2abe065c335921305fc2d3084cfcbee47d1f3faaad7b859b1bdd683bfc",
               "e69b9cf6f1375a36446f169d2b97c55cb699958fe1ffd7d8f1c8675a884b0670"),
    "aarch64": ("b0d721ed49c5b73e5a70f6b517500a6966685255e7b6f343dc6b6523606aafeb",
               "84885846bd8a3aa51ff53bbc0cb379bf3678a0f9dc2f659a0766b588af6f62c8"),
}
OPTIMIZED = {
    "x86_64": ("21e8664101bba631f73b7fa7f2c4ebf9f13752818d4650c08dcf8cf341c91071",
               "f58670f1e2a2f71c004e36dd16a46bb80061fe6c9e4df534f1aa53166eabe0d0"),
    "aarch64": ("e041b46de8e61693e1e4ec911bf0ae8b56d9a5ea8115619316f497c19629a969",
               "9dd72411961bf7b094441b95635f42a3fc834782ca9d2ff1072cfea319002275"),
}
LAWS = {
    "LAW-007": "3da7839a6d4333a026df0fa1fa934a2ded42bf235805bd768067e9921b18074a",
    "LAW-008": "9575497838018c6e39b53b2bfa1c795cdaec695bd11f0e177a5c09603c7d5bb3",
    "LAW-009": "9ba655e5f59590756ab4135b1aa93c07343a9e66ab455a28cbb19fe4667095ac",
    "LAW-010": "967d9477fd54bbe992bf100c6f44a1f53b5158feb6e1f47514f0dbb19db2edbe",
}
# Half-open UTF-8 byte intervals. This mapping is a reviewed source
# interpretation. A KMAP row names a machine interval, not a proof.
SPANS = {
    "uTriple": (61448,62081,"UnicodeSearch.triple_hit"),
    "uExpand": (60653,61213,"UnicodeSearch.extend_iff, UnicodeSearch.extend_bound"),
    "uCandidate": (63435,63907,"UnicodeSearch.next_lead"),
    "uBlock": (65412,66055,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_hit, UnicodeSearch.debit"),
    "uFind": (64294,64627,"UnicodeSearch.folded_iff"),
    "uPrepare": (59210,59858,"UnicodeSearch.unpack, prepare_ok"),
    "overlap": (44015,44906,"RepeatedSearch.overlap_ok, RepeatedSearch.retry_ok"),
    "normalize": (66056,66953,"code, valid"),
    "prepare": (67169,67526,"prepare_ok"),
    "contains": (67527,68317,"contains_ok, skip_run"),
    "selected": (68318,68819,"selected"),
    "show_prefix": (68820,68937,"nameBytes"),
    "flush": (68938,69046,"flush_ok"),
    "append_prefix": (69047,69243,"nameBytes"),
    "append_number": (69310,69601,"decimal"),
    "emit_count": (69602,69973,"frameBytes"),
    "emit": (69974,70600,"batch_ok, frameBytes"),
    "matched": (70601,71117,"pass_ok"),
    "finish_record": (71118,71220,"pass_ok"),
    "earliest": (73289,73976,"refresh_ok, earliest_row"),
    "search_block": (74191,75592,"selected_lines, delimiters, last_boundary"),
    "consume": (75593,76672,"consume_span"),
    "plain": (76673,76909,"decode_ok, complete"),
    "zHuffman": (85204,86014,"Zstandard.lane_layout, Zstandard.prefix_read"),
    "zSequences": (87015,87917,"Zstandard.state_address, Zstandard.forward_copy, Zstandard.word_source, Zstandard.short_match, Zstandard.short_literal"),
    "zStripes": (88816,89177,"Zstandard.stripe_bounds"),
    "zBlock": (91612,92675,"Zstandard.compact"),
    "input": (101160,102060,"oneFile_ok"),
    "search": (102844,103116,"files_ok"),
    "part": (103117,103301,"OrderedSearch.local_ok"),
    "main": (103302,104633,"refinement, OrderedSearch.refinement"),
}

BLOCK_INSPECT = b"""      input(operands[first]);
      number(2,ordinal);
      byte(2,58);
      number(2,hits);
      var cursor=0;
      while cursor<total {
        byte(2,58);
        number(2,upcoming[cursor]);
        cursor=cursor+1;
      }"""

INSPECT = b"""      input(operands[first]);
      var slot=0;
      while slot<total {
        let upto=ready[slot];
        number(2,upto);
        var j=0;
        while j<upto {
          byte(2,58);
          number(2,fallback[starts[slot]+j]);
          j=j+1;
        }
        byte(2,10);
        slot=slot+1;
      }"""


def laws(path):
    if path is None:
        path = ROOT/".research/contracts/language_goal_v0_1/formal_laws.md"
        if not path.exists():
            return dict(available=False, sections=LAWS)
    raw = path.read_bytes()
    need(digest(raw) == CONTRACT, "formal laws changed")
    starts = [raw.index(b"### "+key.encode()+b" ") for key in LAWS]+[raw.index(b"## Directory listing")]
    for first, last, label in zip(starts[:-1], starts[1:], LAWS, strict=True):
        need(digest(raw[first:last]) == LAWS[label], "changed law "+label)
    return dict(available=True, contract=CONTRACT, sections=LAWS, boundaries=starts)


def mapping(source, binary, raw, probe):
    rows = list(struct.iter_unpack("<QQ", raw[48:-8]))
    header = struct.unpack("<8s5Q", raw[:48])
    need(header == (b"KMAP0001",len(source),crc(source),len(binary),crc(binary[:-4]),len(rows)), "KMAP header")
    need(struct.unpack("<Q",raw[-8:])[0] == crc(raw[:-8]), "KMAP trailer")
    need(binary[-8:-4] == b"KRN1" and int.from_bytes(binary[-4:],"little")==crc(binary[:-4]), "ELF trailer")
    need(rows[-1][1] == 0 and rows[-1][0] < len(binary)-8, "missing runtime boundary")
    need(all(0 < a < b and 1 <= line <= source.count(b"\n")
             for (a,line),(b,_) in zip(rows,rows[1:])), "bad KMAP row")
    line_start = {line:pos for pos,line in rows}
    spans = {}
    procedures = {m[1].decode():m.span() for m in re.finditer(rb"^  proc (\w+)\(.*?^  \}\n",source,re.M|re.S)}
    for name, (lo,hi,proof) in SPANS.items():
        if probe and name in ("search","part","main"):
            continue
        need(procedures[name] == (lo,hi), "changed procedure "+name)
        first = 1+source.count(b"\n",0,lo)
        last = source.count(b"\n",0,hi)
        start = line_start[first]
        end = next(pos for pos,line in rows if pos > start and (not line or line>last))
        trace = [(pos,line) for pos,line in rows if start<=pos<end]
        need(all(first<=line<=last for _,line in trace), "mixed source in "+name)
        spans[name] = dict(source=[lo,hi], source_sha256=digest(source[lo:hi]), proof=proof,
                           lines=[first,last], offsets=[start,end], sha256=digest(binary[start:end]), rows=trace)
    return spans


def build(work, compiler, arch, name, source, probe=False):
    (work/(name+".kn")).write_bytes(source)
    cmd = [compiler,"build",name+".kn","--io","--workers","--target",arch,"--map","-o",name]
    run(work, cmd)
    raw = (work/(name+".kmap")).read_bytes()
    binary = (work/name).read_bytes()
    need(binary[:6]==b"\x7fELF\x02\x01" and int.from_bytes(binary[18:20],"little") ==
         (62 if arch=="x86_64" else 183), "target mismatch")
    return dict(command=cmd, source=digest(source), executable=digest(binary), kmap=digest(raw),
                spans=mapping(source,binary,raw,probe))


def prepare(work, compiler, arch):
    source = (ROOT/"utilities/lgrep.kn").read_bytes()
    need(digest(source)==PINS["utilities/lgrep.kn"], "lgrep input changed")
    subject = build(work, compiler, arch, "lgrep", source)
    head = build(work, str(ROOT/"build/kern-head"), arch, "head", source)
    need((head["executable"],head["kmap"])==HEAD[arch], ("unreviewed head build",arch))
    leaf = build(work, str(ROOT/"build/kern-leaf"), arch, "leaf", source)
    need((leaf["executable"],leaf["kmap"])==LEAF[arch], ("unreviewed leaf build",arch))
    prior = build(work, str(ROOT/"build/kern-mirror"), arch, "mirror", source)
    need((prior["executable"],prior["kmap"])==MIRROR[arch], ("unreviewed mirror",arch))
    reference = build(work, str(ROOT/"build/kern-frame"), arch, "frame", source)
    need((reference["executable"],reference["kmap"])==ARTIFACTS[arch], ("unreviewed frame",arch))
    need((subject["executable"],subject["kmap"])==OPTIMIZED[arch], ("unreviewed executable",arch))
    for name in SPANS:
        a, b = subject["spans"][name], reference["spans"][name]
        need(all(a[k] == b[k] for k in ("source", "source_sha256", "proof", "lines")), name)
        need([line for _,line in a["rows"]] == [line for _,line in b["rows"]], name+" source map")
    run(work, [compiler,"build","lgrep.kn","--io","--workers","--target",arch,"-o","plain"])
    need((work/"plain").read_bytes()==(work/"lgrep").read_bytes(), "mapping affected executable")
    call = b"      input(operands[first]);"
    need(source.count(call)==1, "ambiguous inspection point")
    images = dict(subject=subject, frame=reference, mirror=prior, leaf=leaf, head=head)
    for key, name, insert in (("probe","inspect",INSPECT), ("blocks","cursors",BLOCK_INSPECT)):
        probe = build(work, compiler, arch, name, source.replace(call,insert), True)
        for proc, span in probe["spans"].items():
            need(span==subject["spans"][proc], ("instrumentation changed mapped code",proc))
            lo, hi = span["offsets"]
            need((work/"lgrep").read_bytes()[lo:hi] == (work/name).read_bytes()[lo:hi], proc)
        images[key] = probe
    return images


def records(raw):
    rows = raw.split(b"\n")
    if not rows[-1]:
        rows.pop()
    return rows


def oracle(ps, flags, files):
    """Independent fixed substring search and byte-exact rendering."""
    fold = bytes.lower if "i" in flags else lambda x:x
    patterns = [fold(p) for p in ps]
    output, found = bytearray(), False
    for name, data in files:
        selected = [(i,line) for i,line in enumerate(records(data),1)
                    if any(p in fold(line) for p in patterns) != ("v" in flags)]
        found |= bool(selected)
        label = name+b":" if "H" in flags else b""
        if "q" in flags:
            continue
        if "l" in flags:
            if selected:
                output.extend(name+b"\n")
        elif "c" in flags:
            output.extend(label+str(len(selected)).encode()+b"\n")
        else:
            for i, line in selected:
                number = str(i).encode()+b":" if "n" in flags else b""
                output.extend(label+number+line+b"\n")
    return int(not found), bytes(output)


# All file inputs below are synthetic. Each repeated name is a new occurrence.
VECTORS = [
    ("vector", [b"aba"], "H", [(b"v", b"x"*17+b"aaaba\nshort\naba")]),
    ("carry", [b"b"], "h", [(b"r", b"bb\n\nb"),(b"s",b"a\nb")]),
    ("grow", [b"ababc"], "Hn", [(b"f",b"abzzx"),(b"g",b"abababc\nababc"),(b"f",b"abzzx")]),
    ("links", [b"aax",b"abaaca"], "hn", [(b"a",b"aaax"),(b"b",b"abaabaaca\nabxbbb")]),
    ("binary", [b"\0A",b"\xff",b"\xff"], "inH", [(b"\xfe",b"\na\0a\n\xff\n\xff")]),
    ("fold", [b"Aa",b"z"], "ivHn", [(b"d",b"aa\nA\nz\n\xff\0")]),
    ("zero", [], "cHn", [(b"f",b""),(b"g",b"aa\n\n")]),
    ("empty", [b""], "Hcn", [(b"b",b"\n\nb\n"),(b"b",b"\n\nb\n")]),
    ("duplicate", [b"x",b"xx",b"x"], "Hnlc", [(b"x",b"xx\nxx"),(b"x",b"xx\nxx"),(b"y",b"")]),
    ("quiet", [b"a"], "qclnH", [(b"a",b"b\na"),(b"b",b"a")]),
    ("absence", [b"AB"], "qlcnH", [(b"a",b"A\nB"),(b"b",b"ab")]),
    ("inverted", [], "ivhn", [(b"d",b"\n"*9+b"\0\xbf")]),
    ("all", [b""], "vhn", [(b"i",b"x\nx")]),
    ("endpoint", [b"\xc3\x84z"], "ihn", [(b"i",b"\xc3\xa4Z\n\xc3\x84Z")]),
]


def model(query, flags, files):
    def bits(chars):
        return ", ".join(str(ch in flags).lower() for ch in chars)
    # Use synthetic partitions here. The Lean decoder handles all finite
    # partitions, including empty chunks. Reads in the OS are independent.
    operands = []
    for name, raw in files:
        k = len(raw)//2
        parts = [list(raw[:k]), [], list(raw[k:])]
        operands.append(f"⟨{list(name)}, {parts}⟩")
    q = f"⟨{list(map(list, query))}, {bits('iv')}⟩"
    return f"⟨{bits('qlcnH')}⟩", q, "["+", ".join(operands)+"]"


def observe(work, arch, runner):
    runs, equations = [], []
    for label, ps, flags, files in VECTORS:
        case = work/label
        case.mkdir()
        (case/"patterns").write_bytes(b"".join(p+b"\n" for p in ps))
        for name, raw in files:
            (case/os.fsdecode(name)).write_bytes(raw)
        args = ["-F"+flags, "-fpatterns", *[os.fsdecode(name) for name, _ in files]]
        status, expected = oracle(ps, flags, files)
        result = run(case, [*runner, work/"lgrep", *args], code=status)
        need((result.stdout, result.stderr) == (expected, b""), (label, arch, result))
        f, q, ops = model(ps, flags, files)
        name = arch+"_"+label
        equations.append(f"theorem {name} : wire (SearchBridge.run {f} {q} {ops}) = "
                         f"({result.returncode}, {list(result.stdout)}) := by decide")
        entry = dict(case=label, status=result.returncode, stdout=result.stdout.hex())
        # The snapshot model consumes each entire operand. Early-stop modes
        # have output bindings, with no assumption about unvisited records.
        if "l" not in flags and "q" not in flags:
            probe = run(case, [*runner, work/"inspect", *args], code=status)
            need(probe.stdout == result.stdout, ("probe changed output", label))
            trace = [list(map(int, line.split(b":"))) for line in probe.stderr.splitlines()]
            need(len(trace) == len(files)*len(ps), ("incomplete trace", label))
            for row in trace:
                need(len(row) == row[0]+1 and all(0 <= x < k for k,x in enumerate(row[1:],1)),
                     ("bad failure link", label, row))
            entry["trace"] = trace
            equations.append(f"theorem {name}_links : traces {q} {ops} = {trace} := by decide")
        runs.append(entry)
    return runs, equations


BLOCKS = [
    ("overlap", [b"ab",b"ba",b"ab"], "Hn", [b"ababa",b"Z"*256,b"ba",b"",b"xaba"]),
    ("octets", [b"\xff\0",b"xy",b"\0z"], "h", [b"\xff\0",b"xy",b"Z"*256,b"\0zz",b"xy"]),
    ("miss", [b"ab",b"cd"], "Hc", [b"Z"*256,b"a",b"b",b"c",b"d"]),
]


def observe_blocks(work, arch, runner):
    runs, equations = [], []
    for label, ps, flags, rows in BLOCKS:
        case = work/label
        case.mkdir()
        data = b"".join(row+b"\n" for row in rows)
        need(256 <= len(data) <= 65536 and 2 <= len(ps) <= 16, "single full block required")
        (case/"a").write_bytes(data)
        (case/"patterns").write_bytes(b"".join(p+b"\n" for p in ps))
        args = ["-F"+flags, "-fpatterns", "a"]
        files = [(b"a", data)]
        status, expected = oracle(ps, flags, files)
        result = run(case, [*runner, work/"lgrep", *args], code=status)
        probe = run(case, [*runner, work/"cursors", *args], code=status)
        need((result.stdout, probe.stdout, result.stderr)==(expected,expected,b""), (label,arch))
        ordinal, hits, *saved = map(int, probe.stderr.split(b":"))
        # Reconstruct the last merge origin independently from whole-row
        # membership. A final matching row ends the loop without another scan.
        start = count = origin = 0
        for row in rows:
            data_end = start+len(row)+1
            if any(p in row for p in ps):
                count += 1
                if data_end < len(data):
                    origin = data_end
            start = data_end
        offsets = [data.find(p, origin) for p in ps]
        need((ordinal,hits,saved)==(len(rows),count,[v if v>=0 else len(data) for v in offsets]),
             ("stale block cursor",label,arch,probe.stderr))
        flags_term, _, _ = model(ps, flags, files)
        name = arch+"_"+label
        setup = (f"let ps : List Bytes := {list(map(list,ps))}; "
                 f"let rows : List Bytes := {list(map(list,rows))}; "
                 "let raw := BlockSearch.encode rows; "
                 "let ls := BlockSearch.walk ps rows 1 (BlockSearch.earliest ps raw); ")
        equations.append(f"theorem {name} : ({setup}"
                         f"wire ⟨if ls.isEmpty then 1 else 0, frames {flags_term} ⟨1,⟨[97],[raw]⟩⟩ ls⟩) = "
                         f"({result.returncode}, {list(result.stdout)}) := by decide")
        equations.append(f"theorem {name}_cache : ({setup}(rows.length, ls.length, "
                         f"ps.map (fun p => {origin} + BlockSearch.first p (raw.drop {origin})))) = "
                         f"({ordinal}, {hits}, {saved}) := by decide")
        runs.append(dict(case=label, status=status, stdout=expected.hex(), ordinal=ordinal,
                         hits=hits, origin=origin, saved=saved))
    return runs, equations


def observe_ordered(work, arch, runner):
    case = work/"ordered"
    case.mkdir()
    paths = [(b"a",b"n\nA\n"),(b"b",b"x\x00x"),(b"c",b""),(b"a",b"n\nA\n")]
    for name, raw in paths:
        (case/os.fsdecode(name)).write_bytes(raw)
    runs, equations = [], []
    for index,(flags,ps,width) in enumerate([
            ("iHn",[b"a",b"x"],3), ("Hc",[b"n"],2), ("Hlc",[b"A"],4),
            ("hv",[b"x"],3), ("Hn",[b"none"],2), ("Hc",[b""],4)]):
        (case/"patterns").write_bytes(b"".join(p+b"\n" for p in ps))
        args = ["-F"+flags, "-fpatterns", *[os.fsdecode(n) for n,_ in paths]]
        status, expected = oracle(ps, flags, paths)
        observed = run(case, [*runner,work/"lgrep",f"-j{width}",*args],code=status)
        serial = run(case, [*runner,work/"lgrep","-j1",*args],code=status)
        need((observed.stdout,serial.stdout,observed.stderr,serial.stderr)==(expected,expected,b"",b""),
             ("ordered outputs",arch,index))
        f,q,ops = model(ps,flags,paths)
        equations.append(f"theorem {arch}_ordered_{index} : OrderedSearch.grouped {f} {q} {ops} 65536 {width} = "
                         f"({observed.returncode}, {list(observed.stdout)}) := by decide")
        runs.append(dict(flags=flags, width=width, status=status, stdout=expected.hex()))
    return runs, equations


def replay(work, lean, checker, module, expected):
    source = (work/(module+".lean")).read_text()
    names = re.findall(r"^theorem (\w+)", source, re.M)
    need(len(names) == expected, (module, expected, len(names)))
    p = run(work, [lean, "-j1", "-t0", "-DwarningAsError=true", "-o", module+".olean", module+".lean"])
    (work/(module+".log")).write_bytes(p.stdout+p.stderr)
    replayed = run(work, [checker, "-v", module])
    log = replayed.stdout+replayed.stderr
    need(("replaying "+module).encode() in log, module)
    (work/(module+".replay")).write_bytes(log)
    prefix = "" if module == "Observed" else module+"."
    checks = [f"#print axioms {prefix}{name}" for name in names]
    audit = f"import {module}\n"+"\n".join(checks)
    output = run(work, [lean, "-j1", "-t0", "--stdin"], stdin=audit.encode()).stdout.decode()
    (work/(module+".axioms")).write_text(output)
    info = {}
    for name in names:
        full = prefix+name
        pattern = r"^'"+re.escape(full)+r"' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])$"
        found = re.findall(pattern, output, re.M)
        need(len(found)==1, full)
        used = found[0].split(", ") if found[0] else []
        allowed = {"propext", "Quot.sound"} if module in ("SearchBridge","BlockSearch","Traversal","OrderedSearch","RegexSearch","RepeatedSearch","Lookaround","RecursiveSearch","ChoiceSearch","UnicodeSearch","Zstandard") else set()
        need(set(used) <= allowed, (full, used))
        info[full] = used
    return info


def kernel(work, lean, checker, equations):
    for name in ("Search", "SearchBridge", "BlockSearch", "Traversal", "OrderedSearch", "RegexSearch","RepeatedSearch","Lookaround","RecursiveSearch","ChoiceSearch","UnicodeSearch","Zstandard"):
        shutil.copyfile(ROOT/"proofs"/(name+".lean"), work/(name+".lean"))
    intro = ["import OrderedSearch", "import SearchBridge", "import BlockSearch", "open Search SearchBridge", "set_option maxRecDepth 4096",
             "set_option maxHeartbeats 3000000"]
    (work/"Observed.lean").write_text("\n".join(intro+equations)+"\n")
    counts = {"Search":53, "SearchBridge":47, "BlockSearch":15, "Traversal":90, "RegexSearch":4, "RepeatedSearch":6, "Lookaround":5, "RecursiveSearch":6, "ChoiceSearch":5, "UnicodeSearch":9, "Zstandard":9, "OrderedSearch":7, "Observed":74}
    results = {name: replay(work, lean, checker, name, count) for name, count in counts.items()}
    # Deliberately wrong answers for payload, presence, a prefix link
    # and order. Require the kernel computation to refute every one.
    wrong = [
        "(OrderedSearch.join (true,[1]) (false,[2])).2 = [2,1]",
        "(OrderedSearch.join (false,[]) (true,[])).1 = false",
        "frameBytes (.row none none [97,10]) = [97]",
        "Search.scan [97,98] [97] = true",
        "traces ⟨[[97,97,120]],false,false⟩ [⟨[97],[[97,97,97,120]]⟩] = [[2,0,0]]",
        "batch 2 [] [[97,98],[99]] = [99,97,98]",
        "BlockSearch.first [97,98] [97,10,98] = 0",
        "BlockSearch.refresh [97] [97] [98,97] = 0",
        "(BlockSearch.walk [[97],[97]] [[97]] 1 0).length = 2",
    ]
    bad = ["example : "+claim+" := by decide" for claim in wrong]
    (work/"Rejected.lean").write_text("\n".join(intro+bad)+"\n")
    result = run(work, [lean, "-j1", "-t0", "Rejected.lean"], code=1)
    log = result.stdout + result.stderr
    (work/"Rejected.log").write_bytes(log)
    lines = re.findall(rb"Rejected.lean:(\d+):\d+: error", log)
    need(list(map(int,lines)) == list(range(len(intro)+1, len(intro)+1+len(wrong))), log)
    need(log.count(b"proved that the proposition") == len(wrong), log)
    return dict(checked=results, rejected=len(wrong))


def execute(work, contract):
    need(platform.system()=="Linux" and platform.machine()=="x86_64", "requires Linux x86-64")
    spec = laws(contract)
    for path, expected in PINS.items():
        need(digest((ROOT/path).read_bytes())==expected, ("review input", path))
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    emulator = Path(shutil.which("qemu-aarch64-static")).resolve()
    dependencies = [lean, checker, emulator, ROOT/"build/kern-head", ROOT/"build/kern-leaf", ROOT/"build/kern-mirror", ROOT/"build/kern-frame", ROOT/"kern", ROOT/"kern-cross", Path(__file__).resolve(),
                    ROOT/"tests/listing_proofs.py", ROOT/"tests/locate.py", ROOT/"Makefile", ROOT/"src/crc.inc",
                    ROOT/"native/aarch64/templates.s", ROOT/"native/aarch64/ops.inc",
                    *sorted((ROOT/"src").glob("*.s")), *sorted((ROOT/"native/task").glob("*.s")),
                    *(ROOT/path for path in PINS)]
    hashes = {str(p): digest(p.read_bytes()) for p in dependencies}
    observations, equations = {}, []
    for arch, compiler, runner in [("x86_64", ROOT/"kern", []), ("aarch64", ROOT/"kern-cross", [emulator])]:
        target = work/arch
        target.mkdir()
        images = prepare(target, str(compiler), arch)
        runs, bindings = observe(target, arch, runner)
        block_runs, block_eqs = observe_blocks(target, arch, runner)
        ordered, ordered_eqs = observe_ordered(target, arch, runner)
        equations.extend(ordered_eqs)
        observations[arch] = dict(images=images, ordered=ordered, emulated=bool(runner), runs=runs, blocks=block_runs)
        equations.extend(block_eqs)
        equations.extend(bindings)
    proofs = kernel(work, lean, checker, equations)
    need(hashes == {str(p):digest(p.read_bytes()) for p in dependencies}, "inputs changed")
    files = {str(p.relative_to(work)):digest(p.read_bytes()) for p in work.rglob("*") if p.is_file()}
    report = dict(scored=False, laws={k:"NOT_RUN" for k in LAWS}, contract=spec, dependencies=hashes,
                  lean=run(work,[lean,"--version"]).stdout.decode(), proofs=proofs, files=files,
                  observations=observations)
    (work/"evidence.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print("Search and ordered slices replayed, 74 observed equalities and 9 negative controls checked.")
    print("LAW-007 through LAW-010 remain NOT_RUN. No acceptance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, help="require the exact public formal laws")
    parser.add_argument("--out", type=Path, help="retain the checks in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(mode=0o700)
        execute(args.out.resolve(), args.contract)
    else:
        with tempfile.TemporaryDirectory() as temp:
            execute(Path(temp).resolve(), args.contract)


if __name__ == "__main__":
    main()

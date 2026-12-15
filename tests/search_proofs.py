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
    "proofs/UnicodeSearch.lean": "eacdb71599fd8cfd3f50c58f801a74b4699444d49a46d2ee84d8499d4b8ce3e0",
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
    "proofs/SearchBridge.lean": "5665055c85450f9dab159119c0750026977f4d6e6370c65970e117bf5519b52d",
    "proofs/Search.lean": "88cec3e3f4bb2bf80f9f6a6530ede4558f3fe114590d93a3334e773659c55137",
    "utilities/lgrep.kn": "e8dd3fef797aa9f52a347edaeaa99bd506351b18aab6e6d02a315cf45ad2e960",
    "native/task/io-x86_64.s": "8e5ed104d4b82b5c64160de558bbc5b78cefa0178d585c9482b2b3e01ae5fa39",
    "native/task/io-aarch64.s": "8da9be29937e633fd372d4f24e14f3449e48fcb7d010f5fa6e7b68049a651d03",
}
ARTIFACTS = {
    "x86_64": ("27d2caa49df32063eed409081a2bf1bf451d2b7692a6dd6f501386615ae75055",
               "17bf5fddfc7409f099070a84ee3f1849922391d29ceac9e22a411ad6b7d41cfd"),
    "aarch64": ("39ff3c6150c8a7085fda133fc3a46a0222f9043735c9d14122e7f2ce3d5e64b9",
               "4201267aa505299474f3827814def5af9ec587e5e76421e00e13397c1203a7c1"),
}
MIRROR = {
    "x86_64": ("663efe5fd72d45f138589925e544b0a8f68fec16f10b66da0f7b3c930deb891a",
               "b1625b389679b3d7a93347913333ad19ba4419b7146ae057b1932a265b5181dd"),
    "aarch64": ("9baec3f5a1cf1a4f4370bb3780c6fceba6ee4416a290f48745cd361bf92f4fc6",
               "7bb5536afe109658e379df4e5684b6ae9546522ab9d059f43ed6a5543005dd37"),
}
LEAF = {
    "x86_64": ("7f23590015b705ba55b74f534dd53cffde3522d673cb9f9f6654d1a922472b7a",
               "6d432e5c17831008aafaa1dad81db7f02b9ba62ebff79cf615b15c39a4e65e8a"),
    "aarch64": ("91ab51017aaf1189372cdc670c15e5d44f1a74f5f44b04a0ee763500c868c368",
               "42196f80100e854750f212e98db92b9ae4856c8e564a5b51c2c9c103ec394003"),
}
HEAD = {
    "x86_64": ("a30cd4dbb83dc0cbbdfb0dbd6c6cca33d9e7cd63df8ebf1bbd515b36b5bfb6b4",
               "6c7c5af989205844309baafb51dd01bb8bc4fc3589abecd2d864140f3aa4782f"),
    "aarch64": ("f647c27fde5a68e2985b239484f9701dd35e9bd325209f6b63ef3ec8b429fc3b",
               "5e682f338113d702fb8425da70626cfd44e9377434b6ff1a508f67375870cbf3"),
}
OPTIMIZED = {
    "x86_64": ("303ac59ee77560037e4a6d0b93700009933e1f238674a0daafc5d44445fa560d",
               "93f16bc210626ee9dcc9ca7cd0e9b6bd5ba0b049cd67c7ee01d2161b77977b0f"),
    "aarch64": ("a065630ce32297a90f5f9580f629eed2970f1358468c943ff85da176140785fe",
               "cd095e4cfbd827dfae93da9e72ca631d4230ae84397e9af52b6f9537b5e48490"),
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
    "uExpand": (75224,75442,"UnicodeSearch.head_capacity"),
    "uPrefix": (74515,75223,"UnicodeSearch.retained_mask, UnicodeSearch.prefix_same"),
    "uVariants": (74053,74380,"UnicodeSearch.retained_mask"),
    "uSelect": (75443,75876,"UnicodeSearch.seed_bounds"),
    "uTwin": (71825,72356,"UnicodeSearch.pair_slots"),
    "uExtended": (75944,76481,"UnicodeSearch.guard_offset"),
    "uEncodeTwin": (72357,72763,"UnicodeSearch.pair_members, UnicodeSearch.pair_slots, UnicodeSearch.seed_bounds"),
    "uInverse": (92399,93051,"UnicodeSearch.inverse_gap, delimiters, last_boundary"),
    "uSpread": (72896,73921,"UnicodeSearch.triple_hit, UnicodeSearch.seed_bounds"),
    "uEnqueue": (81557,82236,"UnicodeSearch.packed_slot, UnicodeSearch.heap_root, UnicodeSearch.queue_cursor"),
    "uBatch": (77761,78891,"UnicodeSearch.head_offset, UnicodeSearch.chain_fields, UnicodeSearch.triple_key, UnicodeSearch.skip_two, UnicodeSearch.last_load, UnicodeSearch.index_debit, UnicodeSearch.checked_parts"),
    "uIndex": (76682,77557,"UnicodeSearch.triple_key, UnicodeSearch.index_range, UnicodeSearch.head_capacity, UnicodeSearch.head_roundtrip, UnicodeSearch.bucket_members"),
    "uMasked": (63027,63420,"UnicodeSearch.checked_pair, UnicodeSearch.checked_parts"),
    "uWindow": (64501,65208,"UnicodeSearch.pair_hit, UnicodeSearch.triple_bound"),
    "uQueue": (82237,83702,"UnicodeSearch.packed_slot, UnicodeSearch.heap_root, UnicodeSearch.queue_cursor, UnicodeSearch.cursor_min"),
    "uDuo": (63619,63975,"UnicodeSearch.pair_hit, UnicodeSearch.checked_pair"),
    "uEarliest": (83911,84283,"UnicodeSearch.cursor_fold, UnicodeSearch.cursor_reuse"),
    "uStart": (69224,69554,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_at"),
    "uPlans": (78958,80511,"UnicodeSearch.seed_bounds, UnicodeSearch.guard_offset"),
    "uExact": (70237,71488,"UnicodeSearch.anchor_iff, UnicodeSearch.guard_offset, UnicodeSearch.checked_parts, UnicodeSearch.checked_pair"),
    "uChoose": (65716,68017,"UnicodeSearch.shared_lead"),
    "uPlan": (62058,62787,"UnicodeSearch.pair_hit, UnicodeSearch.guard_offset"),
    "uTriple": (65209,65715,"UnicodeSearch.triple_hit"),
    "uCandidate": (68018,69223,"UnicodeSearch.triple_bound, UnicodeSearch.triple_at, UnicodeSearch.next_lead, UnicodeSearch.guard_offset"),
    "uBlock": (80512,81350,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_hit, UnicodeSearch.debit"),
    "uFind": (69695,70028,"UnicodeSearch.folded_iff"),
    "uPrepare": (60561,61198,"UnicodeSearch.unpack, prepare_ok"),
    "overlap": (45132,46023,"RepeatedSearch.overlap_ok, RepeatedSearch.retry_ok"),
    "normalize": (84284,85170,"code, valid"),
    "prepare": (85386,85743,"prepare_ok"),
    "contains": (85744,86534,"contains_ok, skip_run"),
    "selected": (86535,87036,"selected"),
    "show_prefix": (87037,87154,"nameBytes"),
    "flush": (87155,87263,"flush_ok"),
    "append_prefix": (87264,87460,"nameBytes"),
    "append_number": (87527,87818,"decimal"),
    "emit_count": (87819,88190,"frameBytes"),
    "emit": (88191,88817,"batch_ok, frameBytes"),
    "matched": (88818,89334,"pass_ok, visible_frames"),
    "finish_record": (89335,89457,"pass_ok, visible_frames"),
    "earliest": (91526,92216,"refresh_ok, earliest_row"),
    "search_block": (93264,94441,"selected_lines, delimiters, last_boundary, track_add, visible_frames"),
    "consume": (94442,95521,"consume_span"),
    "plain": (95522,95758,"decode_ok, complete"),
    "zHuffman": (104053,104863,"Zstandard.lane_layout, Zstandard.prefix_read"),
    "zSequences": (105864,106766,"Zstandard.state_address, Zstandard.forward_copy, Zstandard.word_source, Zstandard.short_match, Zstandard.short_literal"),
    "zStripes": (107665,108026,"Zstandard.stripe_bounds"),
    "zBlock": (110461,111524,"Zstandard.compact"),
    "input": (120009,120909,"oneFile_ok"),
    "search": (121693,121965,"files_ok"),
    "part": (121966,122150,"OrderedSearch.local_ok"),
    "main": (122151,123607,"refinement, OrderedSearch.refinement"),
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
    ("hidden", [b"xy",b"z"], "Hcn", [b"Z"*256,b"xy",b"z",b"",b"xyz"]),
    ("visible", [b"xy",b"z"], "Hn", [b"Z"*256,b"xy",b"z",b"",b"xyz"]),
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
        number = len(rows) if "n" in flags and "c" not in flags else 0
        need((ordinal,hits,saved)==(number,count,[v if v>=0 else len(data) for v in offsets]),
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
        equations.append(f"theorem {name}_cache : ({setup}(track {flags_term} rows.length, ls.length, "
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
    counts = {"Search":53, "SearchBridge":49, "BlockSearch":15, "Traversal":90, "RegexSearch":4, "RepeatedSearch":6, "Lookaround":5, "RecursiveSearch":6, "ChoiceSearch":5, "UnicodeSearch":39, "Zstandard":9, "OrderedSearch":7, "Observed":82}
    results = {name: replay(work, lean, checker, name, count) for name, count in counts.items()}
    # Deliberately wrong answers for payload, presence, a prefix link
    # and order. Require the kernel computation to refute every one.
    wrong = [
        "(OrderedSearch.join (true,[1]) (false,[2])).2 = [2,1]",
        "(OrderedSearch.join (false,[]) (true,[])).1 = false",
        "frameBytes (.row none none [97,10]) = [97]",
        "track ⟨false, false, true, true, false⟩ 8 = 8",
        "track ⟨false, false, false, true, false⟩ 8 = 0",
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
    print("Search and ordered slices replayed, 82 observed equalities and 11 negative controls checked.")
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

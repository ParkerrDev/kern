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
    "proofs/UnicodeSearch.lean": "a35fee2c9c05f3858196ddf66b5168b0eea274d6e63794291312b528497717e5",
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
    "utilities/lgrep.kn": "5530be520f3313055a8ee07260213663d9069fa6a76576ce47887a58f7a0be29",
    "native/task/io-x86_64.s": "8e5ed104d4b82b5c64160de558bbc5b78cefa0178d585c9482b2b3e01ae5fa39",
    "native/task/io-aarch64.s": "8da9be29937e633fd372d4f24e14f3449e48fcb7d010f5fa6e7b68049a651d03",
}
ARTIFACTS = {
    "x86_64": ("74591df012bdf75fb146c15ee18c1cbb59db58e00c5fb8d1336dbaf126f43714",
               "827f701fa67905d8cc518aaf652faaf3e0767fd92142fd4e74df5283e6aad630"),
    "aarch64": ("17463868e0ee973beab34e4aed003f72a92e00885bc9bc3f8e01a1a029b2d00f",
               "7b3c1b8342ae3c6f5c6f40d9e6b7a235a9055d09cd8ed05e674969f410a2845e"),
}
MIRROR = {
    "x86_64": ("5bf61536f3258a9955bc8d700d42928484507e58a0341ff2bcff1e675709a374",
               "6aabcbef50bfab19eefd5624fd086ed5038d9d3d0d258cd0e6a0cb2629e46589"),
    "aarch64": ("21d5609dbc7caf412eec6f662174de63e74c495d5357a820d293fe04a9c2057b",
               "042af20a20361a152ba11c836d337b69cb5fd315b1ba0957cff3119317405d1e"),
}
LEAF = {
    "x86_64": ("0485e2d2e0f69c6cf63ced0b05ac3781f4d053c1460355db63fc4a5e4696af95",
               "eefeb4f65be0fdde530cfad9ab236cb536d9452ecbe097b4cb5c0620ade4fe3d"),
    "aarch64": ("e3dc1fc368e755ced3bb46ac40addecb3025899c4234881a2462e19a735c239b",
               "988288badfdcf68446c63e0717e8d7d8ad9bdf209ff1284abc185143191f7838"),
}
HEAD = {
    "x86_64": ("57cb5a770c52f31ba62f36b2aff8bc56d7becb6e31d5b0c3e2d9f0773a257d6e",
               "1b2d4f5994f4b6b0086a5912c04a2edf38a116f182873588055335dfe2e3e90c"),
    "aarch64": ("ad4ae831a32c350feecb0e3ada8860270f53ca6c775030a6bffee9d270511067",
               "b788fad612c36119de81a5f8eb37d319e0e28b2d288317879300046ea5e722f2"),
}
OPTIMIZED = {
    "x86_64": ("1c38ba54c4808d9361a6584397c59ce56cc627d970eb682df8905af9fe2cece9",
               "ab621418284cd10b93b3155d78df0f849fe8e1eb3ed5e620c1940b784b628d02"),
    "aarch64": ("3883403e76792d23ab1b370fc274e10b7f9969d52a89b505a0c8c109de282600",
               "e9ca936b81e057011f66de06bd7187b4fe727a55b8c7f2a146ecceca77b4d313"),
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
    "uSelect": (73464,73737,"UnicodeSearch.seed_bounds"),
    "uTwin": (71367,71898,"UnicodeSearch.pair_slots"),
    "uExtended": (73805,74342,"UnicodeSearch.guard_offset"),
    "uEncodeTwin": (71899,72305,"UnicodeSearch.pair_members, UnicodeSearch.pair_slots, UnicodeSearch.seed_bounds"),
    "uInverse": (89685,90337,"UnicodeSearch.inverse_gap, delimiters, last_boundary"),
    "uSpread": (72438,73463,"UnicodeSearch.triple_hit, UnicodeSearch.seed_bounds"),
    "uEnqueue": (78843,79522,"UnicodeSearch.packed_slot, UnicodeSearch.heap_root, UnicodeSearch.queue_cursor"),
    "uBatch": (75359,76433,"UnicodeSearch.triple_key, UnicodeSearch.skip_two, UnicodeSearch.last_load, UnicodeSearch.index_debit, UnicodeSearch.checked_parts"),
    "uIndex": (74543,75155,"UnicodeSearch.triple_key, UnicodeSearch.index_range, UnicodeSearch.bucket_members"),
    "uMasked": (62569,62962,"UnicodeSearch.checked_pair, UnicodeSearch.checked_parts"),
    "uWindow": (64043,64750,"UnicodeSearch.pair_hit, UnicodeSearch.triple_bound"),
    "uQueue": (79523,80988,"UnicodeSearch.packed_slot, UnicodeSearch.heap_root, UnicodeSearch.queue_cursor, UnicodeSearch.cursor_min"),
    "uDuo": (63161,63517,"UnicodeSearch.pair_hit, UnicodeSearch.checked_pair"),
    "uEarliest": (81197,81569,"UnicodeSearch.cursor_fold, UnicodeSearch.cursor_reuse"),
    "uStart": (68766,69096,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_at"),
    "uPlans": (76500,77976,"UnicodeSearch.seed_bounds, UnicodeSearch.guard_offset"),
    "uExact": (69779,71030,"UnicodeSearch.anchor_iff, UnicodeSearch.guard_offset, UnicodeSearch.checked_parts, UnicodeSearch.checked_pair"),
    "uChoose": (65258,67559,"UnicodeSearch.shared_lead"),
    "uPlan": (61600,62329,"UnicodeSearch.pair_hit, UnicodeSearch.guard_offset"),
    "uTriple": (64751,65257,"UnicodeSearch.triple_hit"),
    "uCandidate": (67560,68765,"UnicodeSearch.triple_bound, UnicodeSearch.triple_at, UnicodeSearch.next_lead, UnicodeSearch.guard_offset"),
    "uBlock": (77977,78636,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_hit, UnicodeSearch.debit"),
    "uFind": (69237,69570,"UnicodeSearch.folded_iff"),
    "uPrepare": (60103,60740,"UnicodeSearch.unpack, prepare_ok"),
    "overlap": (44949,45840,"RepeatedSearch.overlap_ok, RepeatedSearch.retry_ok"),
    "normalize": (81570,82456,"code, valid"),
    "prepare": (82672,83029,"prepare_ok"),
    "contains": (83030,83820,"contains_ok, skip_run"),
    "selected": (83821,84322,"selected"),
    "show_prefix": (84323,84440,"nameBytes"),
    "flush": (84441,84549,"flush_ok"),
    "append_prefix": (84550,84746,"nameBytes"),
    "append_number": (84813,85104,"decimal"),
    "emit_count": (85105,85476,"frameBytes"),
    "emit": (85477,86103,"batch_ok, frameBytes"),
    "matched": (86104,86620,"pass_ok, visible_frames"),
    "finish_record": (86621,86743,"pass_ok, visible_frames"),
    "earliest": (88812,89502,"refresh_ok, earliest_row"),
    "search_block": (90550,91727,"selected_lines, delimiters, last_boundary, track_add, visible_frames"),
    "consume": (91728,92807,"consume_span"),
    "plain": (92808,93044,"decode_ok, complete"),
    "zHuffman": (101339,102149,"Zstandard.lane_layout, Zstandard.prefix_read"),
    "zSequences": (103150,104052,"Zstandard.state_address, Zstandard.forward_copy, Zstandard.word_source, Zstandard.short_match, Zstandard.short_literal"),
    "zStripes": (104951,105312,"Zstandard.stripe_bounds"),
    "zBlock": (107747,108810,"Zstandard.compact"),
    "input": (117295,118195,"oneFile_ok"),
    "search": (118979,119251,"files_ok"),
    "part": (119252,119436,"OrderedSearch.local_ok"),
    "main": (119437,120893,"refinement, OrderedSearch.refinement"),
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
    counts = {"Search":53, "SearchBridge":49, "BlockSearch":15, "Traversal":90, "RegexSearch":4, "RepeatedSearch":6, "Lookaround":5, "RecursiveSearch":6, "ChoiceSearch":5, "UnicodeSearch":32, "Zstandard":9, "OrderedSearch":7, "Observed":82}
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

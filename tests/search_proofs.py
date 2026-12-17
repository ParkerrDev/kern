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
import zlib

from listing_proofs import ROOT, CONTRACT, digest, need, run
from locate import crc

PINS = {
    "proofs/Gzip.lean": "d9318f42d3447326b01b3acbc449824f62cf0921d80d62baec175740626c8dc0",
    "proofs/UnicodeSearch.lean": "dd083bb23223556fecf3739c3bbd223ce1705af318394c4581f77a47bc06c1db",
    "proofs/Zstandard.lean": "4adc30d409fe187b833a6685177755190f602d191f2fe30bc397e3c09c26a956",
    "native/task/codecs-x86_64.s": "57d9db6efee195e5cf75ec8fcd3b8ac46988cbd9be76892e373dbfd07066f123",
    "native/task/codecs-aarch64.s": "d44baaf22d42030e385e8b8ca4f26605e4269c755146f2bbb836346ab98215f1",
    "proofs/ChoiceSearch.lean": "ca28a5ced826ef38b3bf283b9376259ed1508e01b0fe61cc2ffe3f0b1672affb",
    "proofs/RecursiveSearch.lean": "e011c59d3378e245e96f3d0d0402f4b42a13dd747d3d7a9fcebaff496bf9f22b",
    "proofs/OrderedSearch.lean": "f0eddafad9eebdfb2a5ce4839923c314f99471b4eb27e213500137378c39d21c",
    "proofs/Traversal.lean": "77b7d32794d54915fdf9defa18400bd33863d5cb0612d143d051c79ce0e5c743",
    "proofs/Lookaround.lean": "276f7a345953bc0b4a417564654d1f90c554fa8a58dbbca0315c745d3497622d",
    "proofs/RepeatedSearch.lean": "ec90c54e00a18a42c3e78e513f61d0a1fb1958e2665ca8b2c15a2fc38aa39372",
    "proofs/RegexSearch.lean": "ac8555546f8e0ab90a3b4f66b65aa4e05db48e1c97f38d638b862921e5e152f1",
    "native/task/workers-x86_64.s": "63ec2480285e735ace3635838a50a8586d6940a27eb68d5be69cf8d7d6e04087",
    "native/task/workers-aarch64.s": "d33fa51ec59eaf4da4832d1cdda8da5c056096842ee6628f82e984e6ea885034",
    "native/task/pool-x86_64.s": "3f742a69300361e6061a0c5c468fc89ef9dda49bd0acf101533f6b7ee3e7606c",
    "native/task/pool-aarch64.s": "8af54c640e94959109f376babd8357ebcd6140f55a40c010b6282236aa2a9e36",
    "src/task_workers.s": "6ace05ecb1c762603f4b1db1e2305993c4b92eb25518237d9ab8ea70a7951847",
    "proofs/BlockSearch.lean": "67c23e87713c8a5d2ad2f5d6cda6a1fb1a3245ec3c853e8963d1299716a2cf7a",
    "proofs/SearchBridge.lean": "5665055c85450f9dab159119c0750026977f4d6e6370c65970e117bf5519b52d",
    "proofs/Search.lean": "88cec3e3f4bb2bf80f9f6a6530ede4558f3fe114590d93a3334e773659c55137",
    "utilities/lgrep.kn": "cef6370f712946ea0afdc7c1bc3fe80b0036571a0df7bbaf8f1cb7165cc92093",
    "native/task/io-x86_64.s": "8e5ed104d4b82b5c64160de558bbc5b78cefa0178d585c9482b2b3e01ae5fa39",
    "native/task/io-aarch64.s": "8da9be29937e633fd372d4f24e14f3449e48fcb7d010f5fa6e7b68049a651d03",
}
ARTIFACTS = {
    "x86_64": ("b4a2a9944d542d74cc978dfea90e07d4dac649b531fa373cdc210683509085a2",
               "a611ab19c3020b45a7e54f84e2d6eb743d9d3fc77802894189e6fb9af462da95"),
    "aarch64": ("e22b9722e9c54bf1239f41344adecaac1a5d08d2c817d887af3008974d1931b7",
               "89e3ebe2ffc4ac6e52945296dd7b3ec0d5d83a09e417f3b2e799bcd117cc3654"),
}
MIRROR = {
    "x86_64": ("01b61f29bb307818e7cd52e266ba96402241ac65d4f0bccf45c21591aa0bdc38",
               "e8edabdabb4d46295b8a4400d91bdc3b86c8001f86dfe14644b6f04507b87595"),
    "aarch64": ("ec57d49052ab9dc704b9f7beaeaaaf36c6d1df317e9256b6bf1f77ca8aa1a992",
               "126a4083b6ef7c81717c98d8a87dae5e7497dbd65016001203030bcf18385147"),
}
LEAF = {
    "x86_64": ("20c3059c6cd88e90578f548bcdbdf00ab162f2d9a075f837ee86890804673a97",
               "f78213d74d91259a7e79fd05c81bcb478f3fd4861b068c2ec2c800cbc2eb8dd1"),
    "aarch64": ("d5da9bffa01515de05ed5c3cc891400d4664b2461d7cdf9be85a686e94bbc18d",
               "e97f07806301fd8b41b3b1d6fbdd58eec4d4cf66420e9403cabe8c30349be70c"),
}
HEAD = {
    "x86_64": ("c4a23a339c86b331d0158064046986023d11adc4b5ebdd0e994be212707a21be",
               "1ab8d31faadce57440bf89a5797e47bc93684661b9f75f7e1007fc1921b75d80"),
    "aarch64": ("678bc0ca59552204b254d57887b817d7b319d69cdf722391a2ad479f026ee4ad",
               "9eddfdac4688705f63b2d82302607d1eb2263036f0f8fcb4c53c4856983a8c33"),
}
OPTIMIZED = {
    "x86_64": ("d3f2a8abdfda028290a9754d26d8442f3befb22166e4af2247cf658796545778",
               "0526ceaed574b0f0200e3c6925e37a0529ea3a0fa0c510ff9b06e41853bec539"),
    "aarch64": ("584b01b86f1cb975f7c1657a24a4a0d2d379a50a6a4017417f4bad855e5d265e",
               "e6a974024fbaaa674e7d14e8ab837747038a50141adcbcc69242f9fdba813823"),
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
    "uEncode": (85599,85948,"UnicodeSearch.head_capacity"),
    "uWritePair": (80808,81539,"UnicodeSearch.tail_product, UnicodeSearch.shifted_prefix"),
    "uGuardWide": (75270,75738,"UnicodeSearch.stable_span, UnicodeSearch.guard_tail"),
    "uPrepend": (80463,80667,"UnicodeSearch.shifted_prefix"),
    "uAcross": (79581,80462,"UnicodeSearch.product_budget, UnicodeSearch.tail_product"),
    "uExpand": (79161,79379,"UnicodeSearch.head_capacity"),
    "uPrefix": (78452,79160,"UnicodeSearch.retained_mask, UnicodeSearch.prefix_same"),
    "uVariants": (77990,78317,"UnicodeSearch.retained_mask"),
    "uSelect": (81540,82116,"UnicodeSearch.seed_bounds"),
    "uTwin": (75739,76270,"UnicodeSearch.pair_slots"),
    "uExtended": (82184,82721,"UnicodeSearch.guard_offset"),
    "uEncodeTwin": (76271,76700,"UnicodeSearch.pair_members, UnicodeSearch.pair_slots, UnicodeSearch.seed_bounds"),
    "uInverse": (99936,100588,"UnicodeSearch.inverse_gap, delimiters, last_boundary"),
    "uSpread": (76833,77858,"UnicodeSearch.triple_hit, UnicodeSearch.seed_bounds"),
    "uEnqueue": (88328,89007,"UnicodeSearch.packed_slot, UnicodeSearch.heap_root, UnicodeSearch.queue_cursor"),
    "uBatch": (84252,85598,"UnicodeSearch.probe_origin, UnicodeSearch.solo_skip, UnicodeSearch.head_offset, UnicodeSearch.chain_fields, UnicodeSearch.triple_key, UnicodeSearch.skip_two, UnicodeSearch.last_load, UnicodeSearch.index_debit, UnicodeSearch.checked_parts"),
    "uIndex": (82922,84048,"UnicodeSearch.triple_key, UnicodeSearch.index_range, UnicodeSearch.solo_mark, UnicodeSearch.head_capacity, UnicodeSearch.head_roundtrip, UnicodeSearch.bucket_members"),
    "uMasked": (65549,65942,"UnicodeSearch.checked_pair, UnicodeSearch.checked_parts"),
    "uWindow": (67023,67730,"UnicodeSearch.pair_hit, UnicodeSearch.triple_bound"),
    "uQueue": (89008,90473,"UnicodeSearch.packed_slot, UnicodeSearch.heap_root, UnicodeSearch.queue_cursor, UnicodeSearch.cursor_min"),
    "uDuo": (66141,66497,"UnicodeSearch.pair_hit, UnicodeSearch.checked_pair"),
    "uEarliest": (90682,91054,"UnicodeSearch.cursor_fold, UnicodeSearch.cursor_reuse"),
    "uStart": (71746,72076,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_at"),
    "uPlans": (86015,87262,"UnicodeSearch.seed_bounds, UnicodeSearch.guard_offset"),
    "uExact": (72759,74010,"UnicodeSearch.anchor_iff, UnicodeSearch.guard_offset, UnicodeSearch.checked_parts, UnicodeSearch.checked_pair"),
    "uChoose": (68238,70539,"UnicodeSearch.shared_lead"),
    "uPlan": (64580,65309,"UnicodeSearch.pair_hit, UnicodeSearch.guard_offset"),
    "uTriple": (67731,68237,"UnicodeSearch.triple_hit"),
    "uCandidate": (70540,71745,"UnicodeSearch.triple_bound, UnicodeSearch.triple_at, UnicodeSearch.next_lead, UnicodeSearch.guard_offset"),
    "uBlock": (87263,88121,"UnicodeSearch.anchor_iff, UnicodeSearch.triple_hit, UnicodeSearch.debit"),
    "uFind": (72217,72550,"UnicodeSearch.folded_iff"),
    "uPrepare": (62946,63720,"UnicodeSearch.unpack, prepare_ok"),
    "groupKind": (29611,30073,"Lookaround.start_behind, Lookaround.end_ahead"),
    "compileRepeat": (39003,39948,"RegexSearch.whole_pair"),
    "compileRegex": (59063,60452,"RegexSearch.boundaries, RegexSearch.whole_choice"),
    "wholeLiteral": (92545,93224,"RegexSearch.same_iff"),
    "pairAt": (47691,49522,"RepeatedSearch.inner_bounds, RepeatedSearch.separator_ok"),
    "passesTests": (45701,46197,"RepeatedSearch.inner_bounds"),
    "overlap": (46799,47690,"RepeatedSearch.overlap_ok, RepeatedSearch.retry_ok"),
    "normalize": (91055,91971,"code, valid"),
    "prepare": (92187,92544,"prepare_ok"),
    "contains": (93225,94071,"contains_ok, skip_run"),
    "selected": (94072,94573,"selected"),
    "show_prefix": (94574,94691,"nameBytes"),
    "flush": (94692,94800,"flush_ok"),
    "append_prefix": (94801,94997,"nameBytes"),
    "append_number": (95064,95355,"decimal"),
    "emit_count": (95356,95727,"frameBytes"),
    "emit": (95728,96354,"batch_ok, frameBytes"),
    "matched": (96355,96871,"pass_ok, visible_frames"),
    "finish_record": (96872,96994,"pass_ok, visible_frames"),
    "earliest": (99063,99753,"refresh_ok, earliest_row"),
    "search_block": (100801,101978,"selected_lines, delimiters, last_boundary, track_add, visible_frames"),
    "consume": (101979,103058,"consume_span"),
    "plain": (103059,103295,"decode_ok, complete"),
    "gEntry": (122877,123492,"Gzip.fields"),
    "gCodes": (127426,130401,"Gzip.lookahead, Gzip.word, Gzip.burst, Gzip.extend, Gzip.double_period, Gzip.repeat_chunk"),
    "gTree": (123681,125160,"Gzip.prefix_slot"),
    "gFlush": (122121,122274,"Gzip.retain"),
    "gCommit": (121981,122120,"Gzip.size_step"),
    "gMember": (130402,131285,"Gzip.stored_ok"),
    "zHuffman": (111590,112400,"Zstandard.lane_layout, Zstandard.prefix_read"),
    "zSequences": (113401,114303,"Zstandard.state_address, Zstandard.forward_copy, Zstandard.word_source, Zstandard.short_match, Zstandard.short_literal"),
    "zStripes": (115202,115563,"Zstandard.stripe_bounds"),
    "zBlock": (117998,119061,"Zstandard.compact"),
    "input": (138927,139827,"oneFile_ok"),
    "search": (140611,140883,"files_ok"),
    "part": (140884,141068,"OrderedSearch.local_ok"),
    "main": (141069,142715,"refinement, OrderedSearch.refinement"),
}

ENTRY_INSPECT = b"""      zInit();
      var row=0;
      while row<59 {
        var slot=0;
        var code=row+257;
        if row>=29 { slot=16; code=row-29; }
        var width=1;
        while width<=15 {
          number(2,gEntry(slot,code,width));
          byte(2,10);
          width+=1;
        }
        row+=1;
      }
      input(operands[first]);"""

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
    for key, name, insert in (("probe","inspect",INSPECT), ("blocks","cursors",BLOCK_INSPECT),
                              ("entries","entries",ENTRY_INSPECT)):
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


def observe_entries(work, arch, runner):
    # Generate the code ranges by accumulation, independently of the
    # shifts in gEntry. Code 285 has its own maximum-length encoding.
    result = run(work, [*runner, work/"entries", "-j1", "-F", "missing"], stdin=b"", code=1)
    values = list(map(int, result.stderr.splitlines()))
    need(not result.stdout and len(values) == 59*15, "unexpected gzip table probe")
    rows, equations = [], []
    lengths = [0]*8 + [i for i in range(1, 6) for _ in range(4)] + [0]
    distances = [0]*4 + [i for i in range(1, 14) for _ in range(2)]
    for first, base, extras in [(257, 3, lengths), (0, 1, distances)]:
        for symbol, extra in enumerate(extras, first):
            if symbol == 285:
                base = 258
            offset = 15*len(rows)
            seen = values[offset:offset+15]
            mask = (1 << extra)-1
            rows.append(dict(symbol=symbol, base=base, mask=mask, extra=extra, entries=seen))
            equations.append(f"theorem {arch}_entry_{symbol} : (List.range 15).map "
                             f"(fun i => Gzip.pack {base} {mask} {extra} (i+1)) = {seen} := by decide")
            base += mask + 1
    return rows, equations


def observe_gzip(work, arch, runner):
    runs, equations = [], []
    for index, (payload, complement) in enumerate([(b"", 65535), (b"ab\n", 65532), (b"ab\n", 65533)]):
        n = len(payload)
        header = bytes.fromhex("1f8b0800000000000000")
        packet = header + struct.pack("<BHH", 1, n, complement) + payload + struct.pack("<II", zlib.crc32(payload), n)
        valid = n + complement == 65535
        args = ["--decode-gzip"]
        result = run(work, [*runner,work/"lgrep",*args], stdin=packet, code=0 if valid else 2)
        need(result.stdout == (payload if valid else b"") and bool(result.stderr) != valid, ("gzip",arch,index))
        equations.append(f"theorem {arch}_gzip_{index} : Gzip.stored {n} {complement} {list(payload)} = "
                         f"({result.returncode}, {list(result.stdout)}) := by decide")
        runs.append(dict(args=args, stdin=packet.hex(), status=result.returncode, stdout=result.stdout.hex()))
    return runs, equations


def observe_whole(work, arch, runner):
    # Literal alternatives give independent finite languages for both modes.
    runs, equations = [], []
    for index, (args, patterns, rows) in enumerate([
            (["-Fx", ""], [b""], [b"", b"a", b"", b"ab"]),
            (["-Fx", "ab"], [b"ab"], [b"a", b"aba", b"zab"]),
            (["-Ex", "a|bc"], [b"a", b"bc"], [b"aa", b"a", b"abc", b"bc"]),
            (["-Px", "a(?=b)b"], [b"ab"], [b"a", b"abb", b"ab"]),
            (["-Px", "a(?=b)"], [], [b"a", b"ab"]),
            # Accepted words within these finite row sets. A correct
            # backreference alone does not establish the two inner tests.
            (["-Px", r"([ab]+)(?<=a):(?=b)\1"], [b"ba:ba"],
             [b"a:a", b"b:b", b"ba:ba", b"ba:bb", b"ab:ab"]),
            (["-Px", r"(\d+)\Ba\B\1"], [b"12a12", b"3a3"],
             [b"12a12", b"12a21", b"3a3"]),
            (["-Px", r"(\d+)\ba\b\1"], [], [b"12a12", b"3a3"])]):
        expected = b"".join(row+b"\n" for row in rows if row in patterns)
        raw = b"\n".join(rows)
        result = run(work, [*runner,work/"lgrep",*args], stdin=raw, code=int(not expected))
        need((result.stdout, result.stderr) == (expected, b""), ("whole",arch,index))
        equations.append(f"theorem {arch}_whole_{index} : RegexSearch.wholeReport "
                         f"{list(map(list,patterns))} {list(map(list,rows))} = "
                         f"({result.returncode}, {list(result.stdout)}) := by decide")
        runs.append(dict(args=args, stdin=raw.hex(), status=result.returncode, stdout=result.stdout.hex()))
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
        allowed = {"propext", "Quot.sound"} if module in ("SearchBridge","BlockSearch","Traversal","OrderedSearch","RegexSearch","RepeatedSearch","Lookaround","RecursiveSearch","ChoiceSearch","UnicodeSearch","Zstandard","Gzip") else set()
        need(set(used) <= allowed, (full, used))
        info[full] = used
    return info


def kernel(work, lean, checker, equations):
    for name in ("Search", "SearchBridge", "BlockSearch", "Traversal", "OrderedSearch", "RegexSearch","RepeatedSearch","Lookaround","RecursiveSearch","ChoiceSearch","UnicodeSearch","Zstandard","Gzip"):
        shutil.copyfile(ROOT/"proofs"/(name+".lean"), work/(name+".lean"))
    intro = ["import Gzip", "import RegexSearch", "import OrderedSearch", "import SearchBridge", "import BlockSearch", "open Search SearchBridge", "set_option maxRecDepth 4096",
             "set_option maxHeartbeats 3000000"]
    (work/"Observed.lean").write_text("\n".join(intro+equations)+"\n")
    counts = {"Search":53, "SearchBridge":49, "BlockSearch":15, "Traversal":90, "RegexSearch":8, "RepeatedSearch":8, "Lookaround":7, "RecursiveSearch":6, "ChoiceSearch":5, "UnicodeSearch":47, "Zstandard":9, "OrderedSearch":7, "Gzip":11, "Observed":222}
    results = {name: replay(work, lean, checker, name, count) for name, count in counts.items()}
    # Deliberately wrong answers for payload, presence, a prefix link
    # and order. Require the kernel computation to refute every one.
    wrong = [
        "Gzip.pack 3 0 0 7 = 8192",
        "Gzip.pack 24577 8191 13 15 / 16 % 32 = 27",
        "Gzip.stored 1 65534 [65] = (0, [66])",
        "Gzip.stored 1 65535 [65] = (0, [65])",
        "RegexSearch.wholeReport [[98,97,58,98,97]] [[97,58,97]] = (0,[97,58,97,10])",
        "RegexSearch.wholeReport [] [[51,97,51]] = (0,[51,97,51,10])",
        "RegexSearch.same [97] [97,98] = true",
        "RegexSearch.same [97,98] [97] = true",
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
        whole, whole_eqs = observe_whole(target, arch, runner)
        gzip, gzip_eqs = observe_gzip(target, arch, runner)
        entries, entry_eqs = observe_entries(target, arch, runner)
        equations.extend(entry_eqs)
        equations.extend(gzip_eqs)
        equations.extend(whole_eqs)
        equations.extend(ordered_eqs)
        observations[arch] = dict(images=images, ordered=ordered, whole=whole, gzip=gzip, entries=entries, emulated=bool(runner), runs=runs, blocks=block_runs)
        equations.extend(block_eqs)
        equations.extend(bindings)
    proofs = kernel(work, lean, checker, equations)
    need(hashes == {str(p):digest(p.read_bytes()) for p in dependencies}, "inputs changed")
    files = {str(p.relative_to(work)):digest(p.read_bytes()) for p in work.rglob("*") if p.is_file()}
    report = dict(scored=False, laws={k:"NOT_RUN" for k in LAWS}, contract=spec, dependencies=hashes,
                  lean=run(work,[lean,"--version"]).stdout.decode(), proofs=proofs, files=files,
                  observations=observations)
    (work/"evidence.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print("Search and ordered slices replayed, 222 observed equalities and 19 negative controls checked.")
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

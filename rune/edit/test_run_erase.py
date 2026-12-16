"""Compare word stops with pinned Rune captures and replay atomic run deletions."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit.test_erase import Erase, compile_driver, driver
from rune.edit.test_multi import normalize, reference
from rune.harness import ROOT, TARGETS
from rune.word.cases import COMPLEX, PLAIN, PLATFORMS, groups
from rune.word.test_word import VOCAB, header, output, request

PREAMBLE = """
include "rune/word/data.kn"
include "rune/word/layout.kn"
"""
VOCABULARY = """
  buf size_word[4];
  include "rune/word/buffers.kn"
"""
INIT = """
  proc main() {
    # An invalid dictionary must not leave the preceding index usable.
    wd_lexicon[0]=65;
    if wd_try_index(2)!=0 || wd_words[0].offset!=1 { return 10; }
    if wd_try_index(1)!=-4 || wd_words[0].offset!=0 { return 11; }
    wd_lexicon[2]=65;
    if wd_try_index(4)!=-5 || wd_words[0].offset!=0 { return 12; }
    wd_lexicon[0]=255;
    if wd_try_index(2)!=-2 || wd_words[0].offset!=0 { return 13; }
    if wd_try_index(-1)!=-1 || wd_try_index(len(wd_lexicon)+1)!=-1 { return 14; }
    if read(0,size_word,0,1)!=1 { return 1; }
    let platform=size_word[0];
    var at=0;
    while at<4 {
      let got=read(0,size_word,at,4-at);
      if got==0 { return 1; }
      at+=got;
    }
    let vocab_size=load32(size_word,0);
    if vocab_size>len(wd_lexicon) { return 2; }
    at=0;
    while at<vocab_size {
      let got=read(0,wd_lexicon,at,vocab_size-at);
      if got==0 { return 3; }
      at+=got;
    }
    if wd_try_index(vocab_size)<0 { return 4; }
"""
PROBE = PREAMBLE + "task {" + VOCABULARY + """
  buf row[12];
  include "rune/word/task.kn"
""" + INIT + """
    var mac=0;
    if platform==1 { mac=1; }
    while 1==1 {
      var read_n=0;
      while read_n<12 {
        let got=read(0,row,read_n,12-read_n);
        if got==0 { return read_n; }
        read_n+=got;
      }
      let size=load32(row,0);
      let pos=load32(row,4);
      let version=load32(row,8);
      if size>len(wd_text) || pos>size || (version!=17 && version!=18) { return 5; }
      read_n=0;
      while read_n<size {
        let got=read(0,wd_text,read_n,size-read_n);
        if got==0 { return 6; }
        read_n+=got;
      }
      if utf8(wd_text,0,size)!=size { return 7; }
      if pos<size && bit(wd_text[pos],192)==128 { return 8; }
      let n=wd_unpack(size,version);
      let runs=wd_scan(n,version);
      if runs<0 { return 9; }
      let cursor=wd_advance(0,runs,pos,0);
      let next=wd_advance(cursor,runs,pos,mac);
      store32(row,0,wd_previous(cursor,runs,pos));
      store32(row,4,wd_following(next,runs,size,mac));
      write(1,row,0,8);
    }
    return 0;
  }
}
"""


def combined():
    src = driver()
    dispatch = "status=history_erase(n,count,op-10,single,readonly,secure);"
    history = '  include "rune/edit/history.kn"'
    include = VOCABULARY + history + """
  include "rune/word/task.kn"
  include "rune/edit/word.kn"
  include "rune/edit/line.kn"
"""
    assert src.count(history) == src.count(dispatch) == src.count("  proc main() {") == 1
    src = src.replace(history, include).replace("  proc main() {", INIT)
    return PREAMBLE + src.replace(dispatch, """if op>=14 { status=history_line(n,count,op-14,readonly,secure); }
      else { if op>=12 {
        if platform==0 { status=history_word(n,count,op-12,single,readonly,secure); }
        else { status=history_word_on(n,count,op-12,single,readonly,secure,platform); }
      }
      else { """+dispatch+" } }")


def captures(exe, lexicon, corpus, platform):
    # The scalar word adapter must reproduce entire upstream responses
    # (including selection and chord fields) before we use its two stops.
    stops = {}
    samples = []
    for version in (17, 18):
        for group, (rows, digest) in enumerate(groups(version, bool(lexicon), corpus, platform)):
            prefix = header(lexicon if group else b"")
            raw = prefix + b"".join(request(text, a, p, version, full) for text, a, p, full in rows)
            reply = output([exe, platform], raw)
            assert sha256(reply).hexdigest() == digest, (platform, version, group)
            probe, expected = bytearray(prefix), bytearray()
            at = 0
            for text, _, pos, full in rows:
                before, after = unpack_from("<ii", reply, at)
                assert 0 <= before <= pos <= after <= len(text)
                stops[text, pos, version] = before, after
                probe += pack("<III", len(text), pos, version)+text
                expected += reply[at:at+8]
                at += 16+96*full
            assert at == len(reply)
            samples.append((probe, expected))
    return stops, samples


class RunErase(Erase):
    def edit(self, op, payload, single):
        if op < 12:
            return super().edit(op, payload, single)
        raw = self.text.encode()
        ranges = []
        for a, b, primary in normalize(self.text, self.carets):
            lo, hi = len(self.text[:a].encode()), len(self.text[:b].encode())
            if lo == hi:
                if op == 12 and lo:
                    lo = self.stops[raw, lo, single][0]
                if op == 13 and hi < len(raw):
                    hi = self.stops[raw, hi, single][1]
                if op == 14:
                    lo = raw.rfind(b"\n", 0, lo)+1
                if op == 15 and hi < len(raw):
                    stop = raw.find(b"\n", hi)
                    hi = len(raw) if stop < 0 else max(hi+1, stop)
            ranges.insert(0 if primary else len(ranges), (lo, hi))
        if all(a == b for a, b in ranges):
            return len(raw), payload
        result, primary, positions = reference(self.text, "", ranges, False)
        # Rune's DeleteRun always pushes, then leaves an open deleting run.
        prior, self.run = self.run, 0
        status = self.record(result, primary, positions, 2)
        if status < 0:
            self.run = prior
        return status, payload


def examples(stops, texts, operations):
    e = RunErase(192)
    e.stops = stops
    rng = Random(728)
    for text in texts:
        boundaries = [len(text[:i].encode()) for i in range(len(text)+1)]
        pairs = list(combinations(boundaries, 2))
        if len(pairs) > 80:
            pairs = rng.sample(pairs, 80)
        selections = [[(p, p)] for p in boundaries]
        selections += [[(b, b), (a, a)] for a, b in pairs]
        for _ in range(7):
            selections.append([(rng.choice(boundaries), rng.choice(boundaries))
                               for _ in range(rng.randint(2, 10))])
        for op in operations:
            for version in ((17, 18) if op < 14 else (0,)):
                for pairs in selections:
                    e.send(4, document=text, selection=pairs)
                    e.send(op, b"unchanged", single=version)
                    e.send(5)
                    e.send(6)
    return e


def transactions(stops):
    e = RunErase(192)
    e.stops = stops
    send = e.send
    send(4, document="one two\nred blue", selection=[(11, 11), (3, 3)])
    send(14)
    assert e.text == " two\n blue" and e.carets == [(5, 5), (0, 0)]
    send(15)
    assert e.text == "\n" and len(e.undo) == 2
    send(11, single=18)
    assert e.text == "" and len(e.undo) == 2
    send(3, b"X")
    assert e.text == "X" and len(e.undo) == 2
    send(5)
    assert e.text == " two\n blue"
    send(5)
    assert e.text == "one two\nred blue"
    send(6)
    send(6)
    send(4, document="abc\ndef\n", selection=[(3, 3), (7, 7)])
    send(15)
    assert e.text == "abcdef"
    send(5)
    send(14, selection=[(4, 4), (0, 0)])
    assert len(e.redo) == 1
    send(6)
    send(4, document="foo.bar:baz_1/x@y", selection=[(7, 7), (2, 2)])
    send(12, single=17)
    send(10, single=17)
    assert len(e.undo) == 1
    send(5)
    send(13, single=18)
    assert send(6) < 0
    send(5)
    send(12, selection=[(7, 2), (1, 1)], single=17)
    send(5)
    send(4, document="漢字", selection=[(0, 0)])
    send(13, b"keep", single=18, reject=True)
    send(13, selection=[(6, 0)], single=18)
    assert e.text == ""
    send(5)
    send(4, document="é\n🙂", selection=[(0, 0)])
    for op in (12, 13, 14, 15):
        send(op, single=17, readonly=1, reject=True)
        send(op, single=17, secure=1, reject=True)
        send(op, single=17, selection=[(1, 1)], reject=True)
        send(op, single=17, selection=[(2, 2)], count=0, reject=True)
    send(12, single=19, reject=True)
    send(13, single=-1, reject=True)
    send(16, reject=True)
    send(4, document="a"*220, selection=[(220, 0)])
    for op in (12, 13, 14, 15):
        assert send(op, b"keep", single=17) == -1
    # Word segmentation and history failure must not close an existing run.
    send(4, document="漢字", selection=[(0, 0)])
    send(3, b"x")
    send(13, single=18, reject=True)
    send(3, b"y")
    assert len(e.undo) == 1
    send(5)
    assert e.text == "漢字"
    return e


def invalid_platform():
    e = RunErase(192)
    e.send(4, document="one two", selection=[(0, 0)])
    e.send(3, b"X")
    e.send(5)
    e.send(13, b"keep", single=18, reject=True)
    e.send(12, b"keep", selection=[(7, 0)], single=17, reject=True)
    e.send(6)
    assert e.text == "Xone two"
    return e


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--wasm", action="store_true")
    cli.add_argument("--lexicon", type=Path)
    cli.add_argument("--corpus", type=Path)
    args = cli.parse_args()
    lexicon = args.lexicon.read_bytes() if args.lexicon else b""
    if args.lexicon:
        assert sha256(lexicon).hexdigest() == VOCAB
    if args.corpus and not lexicon:
        cli.error("--corpus requires --lexicon")
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        exe = tmp/"scalar"
        run([ROOT/"kern-cross", "build", ROOT/"rune/word/word.kn", "--include", ROOT/"rune",
             "--io", "-o", exe], check=True, timeout=60)
        samples, histories = [], []
        for code, platform in enumerate(PLATFORMS):
            stops, probes = captures(exe, lexicon, args.corpus, platform)
            tag = bytes([code])
            samples.extend((tag+raw, expected) for raw, expected in probes)
            histories.append((tag+header(), examples(stops, PLAIN, (12, 13))))
            if lexicon:
                histories.append((tag+header(lexicon), examples(stops, COMPLEX, (12, 13))))
            if code == 0:
                lines = (*PLAIN, *COMPLEX, "\n\n", "x\n\n🙂\n")
                histories.append((tag+header(), examples(stops, lines, (14, 15))))
                histories.append((tag+header(), transactions(stops)))
        for invalid in (3, 255):
            histories.append((bytes([invalid])+header(), invalid_platform()))
        probe = tmp/"probe.kn"
        probe.write_text(PROBE)
        src = tmp/"editor.kn"
        src.write_text(combined().replace("CAPACITY", "192"))
        section = Path(__file__).with_name("README.md").read_text().split("## Delete words and hard lines", 1)[1]
        example = tmp/"example.kn"
        example.write_text(section.split("```metal\n", 1)[1].split("```", 1)[0])
        mac = tmp/"option.kn"
        mac.write_text(example.read_text().replace("edit/word.kn", "edit/word_on.kn")
                       .replace("history_word(n,2,1,18,0,0)", "history_word_on(n,2,1,18,0,0,1)"))
        targets = [(a, p, f) for a, p in TARGETS for f in ([], ["--opt"])]
        if args.wasm:
            targets.append(("wasm32", (), ["--stream"]))
        for arch, prefix, flags in targets:
            cmd = compile_driver(example, arch, prefix, flags, 9)
            assert output(cmd, b"one 123\ntwo 456") == b"#123\n#456"
            cmd = compile_driver(mac, arch, prefix, flags, 11)
            assert output(cmd, b"one 123\ntwo 456") == b"# 123\n# 456"
            cmd = compile_driver(probe, arch, prefix, flags, max(len(r) for _, r in samples))
            for raw, expected in samples:
                assert output(cmd, raw) == expected, (arch, flags)
            cmd = compile_driver(src, arch, prefix, flags, max(len(e.requests) for _, e in histories))
            for start, e in histories:
                out = run(cmd, cwd=ROOT, input=start+e.requests,
                          stdout=PIPE, check=True, timeout=90).stdout
                e.verify(out, arch, flags)
            print(arch, *flags, sum(len(r)//8 for _, r in samples), "word positions,",
                  sum(len(e.cases) for _, e in histories), "editor operations", flush=True)


if __name__ == "__main__":
    main()

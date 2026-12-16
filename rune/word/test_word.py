"""Replay native UTF-8 word stops, selections and edits for both Rune versions."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs
from rune.word.cases import PLATFORMS, groups, verify_rust

HERE = Path(__file__).resolve().parent
VOCAB = "84ef9fb340c9a245b32243c87ebdd4da6060efc5e3a400ff5caf21386688d8eb"


def request(data, anchor=0, focus=0, version=18, full=0):
    return pack("<5i",len(data),anchor,focus,version,full)+data


def header(words=b""):
    return pack("<i",len(words))+words


def output(cmd, raw):
    result = run(cmd, input=raw, capture_output=True, timeout=90)
    assert not result.returncode and not result.stderr, (result.returncode,result.stderr)
    return result.stdout


def replay(cmd, words, folder, platform):
    count = chords = 0
    for version in (17,18):
        for index, (rows, digest) in enumerate(groups(version, bool(words), folder, platform)):
            raw = header(words if index else b"")
            raw += b"".join(request(data,a,b,version,m) for data,a,b,m in rows)
            actual = output([*cmd, platform],raw)
            assert sha256(actual).hexdigest() == digest, (platform,version,len(rows),sha256(actual).hexdigest())
            count += len(rows)
            chords += 8*sum(row[3] for row in rows)
    return count, chords


def boundaries(cmd):
    text = "漢字".encode()
    # The same bytes can have different movement and Select Word boundaries.
    for vocab, stop in [(text+b"\0",6),("字\0漢\0".encode(),3)]:
        assert output(cmd,header(vocab)+request(text)) == pack("<4i",0,stop,0,3)
    cases = [
        (b"",0,(0,0,0,0)),
        (b"foo.bar",2,(0,3,0,7)),
        (b"1.2",1,(0,3,0,3)),
        (b"x  y",1,(0,3,0,1)),
        (b"x  y",2,(0,3,1,3)),
        (b"a"*65536,65536,(0,65536,0,65536)),
        (b"\n"*65536,65536,(0,65536,65535,65536)),
    ]
    for text,at,expected in cases:
        assert unpack("<4i",output(cmd,header()+request(text,at,at))) == expected
    # Reversing a selection collapses to its ordered ends. Shift keeps the anchor.
    data = output(cmd,header()+request(b"one two",6,2,18,1))
    assert unpack("<28i",data) == (0,4,0,3, 2,2,0, 6,6,0, 2,2,4, 2,2,4,
                                    6,0,0, 6,4,0, 2,2,4, 2,2,4)

    mac = [*cmd, "mac"]
    data = output(mac,header()+request(b"one two",2,2,18,1))
    assert unpack("<28i",data) == (0,3,0,3, 0,0,0, 3,3,0, 0,0,2, 2,2,1,
                                    2,0,0, 2,3,0, 0,0,2, 2,2,1)
    for text,at,stop in [(b"x  y",1,4), (b"a \r\n b",1,6), (b" \n ... test",0,6),
                         (b"\n"*65536,0,65536)]:
        assert unpack("<4i",output(mac,header()+request(text,at,at)))[1] == stop


def negatives(cmd):
    bad = [b"", pack("<i",-1),pack("<i",8388609),pack("<i",2)+b"x"]
    bad += [header(t) for t in (b"\0",b"x",b"x\0x\0",b"b\0a\0",b"\xff\0",b"x"*257+b"\0")]
    bad += [header()+t for t in (
        b"x", request(b"aa")[:-1], request(b"\xff"), request(b"\xf0\x80\x80\x80"),
        request(b"\xed\xa0\x80"), request(b"\xc2"), request(b"a",0,2),
        request(b"a",-1), request("é".encode(),1), request("é".encode(),0,1),
        request(b"a",version=19),request(b"a",full=-1),request(b"",full=2),
        request(b"x"*65537), request("日本".encode()), pack("<5i",-1,0,0,17,0))]
    for i,raw in enumerate(bad):
        result = run(cmd,input=raw,capture_output=True,timeout=10)
        assert result.returncode == 2 and not result.stdout and result.stderr, (i,result)
    invalid = [("unknown",), ("",), ("mac","windows")]
    for args in invalid:
        result = run([*cmd,*args],input=header()+request(b"a"),capture_output=True,timeout=10)
        assert result.returncode == 2 and not result.stdout and result.stderr, (args,result)
    return len(bad)+len(invalid)


def example(tmp,arch,runner):
    code = (HERE/"README.md").read_text().split("```metal\n",1)[1].split("```",1)[0]
    linux = code.replace("word/motion_on.kn","word/motion.kn").replace("wd_seek_on(n,0,18,1)","wd_seek(n,0,18)")
    src = Path(tmp)/"example.kn"
    exe = Path(tmp)/"example"
    for source,expected in [(code,b"one"), (linux,b"one ")]:
        src.write_text(source)
        run([ROOT/"kern-cross","build",src,"--target",arch,"--include",ROOT/"rune",
             "--io","-o",exe],check=True,timeout=30)
        assert output([*runner,exe],b"one two") == expected


def mutations(tmp,arch):
    code = (HERE/"rules.kn").read_text()+(HERE/"main.kn").read_text()
    for old,new in (("left == 3","left == 2"),("a == 6","a == 7"),("before == 0","before == 1")):
        assert code.count(old) == 1
        source = Path(tmp)/"mutant.kn"
        source.write_text(code.replace(old,new))
        result = run([ROOT/"kern-cross","--json","build",source,"--target",arch,
                      "--strict","--laws",HERE/"rules.laws.kn","-o",Path(tmp)/"mutant"],
                     capture_output=True,timeout=30)
        assert result.returncode and b"E34" in result.stdout+result.stderr, (old,result)


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--lexicon",type=Path)
    parser.add_argument("--corpus",type=Path)
    parser.add_argument("--rust17",type=Path)
    parser.add_argument("--rust18",type=Path)
    args = parser.parse_args()
    words = args.lexicon.read_bytes() if args.lexicon else b""
    if args.lexicon:
        assert sha256(words).hexdigest() == VOCAB
    if args.corpus and not words:
        parser.error("--corpus requires --lexicon")
    for version,exe in ((17,args.rust17),(18,args.rust18)):
        if exe:
            verify_rust(exe,version,args.corpus)
            print("fresh Rune word capture matches",version,flush=True)
    for program in programs(HERE/"rules.kn"):
        program.check("word", [((0,7,7,1,0),0),((1,2,15,0,0),2),((2,65294,3,3,0),0)])
    run([ROOT/"kern-cross","check",HERE/"data.kn"],check=True,timeout=30)
    with TemporaryDirectory() as tmp:
        for arch,runner in TARGETS:
            example(tmp,arch,runner)
            mutations(tmp,arch)
            exe = Path(tmp)/arch
            run([ROOT/"kern-cross","build",HERE/"word.kn","--target",arch,
                 "--include",ROOT/"rune","--io","-o",exe],check=True,timeout=60)
            cmd = [*runner,exe]
            results = [replay(cmd,words,args.corpus,p) for p in PLATFORMS]
            count,chords = map(sum,zip(*results))
            boundaries(cmd)
            print(arch,count,"word positions,",chords,"chords, 15 controls,",
                  negatives(cmd),"rejections",flush=True)


if __name__ == "__main__":
    main()

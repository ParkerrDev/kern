"""Compare bounded replacements with character-indexed edits and full undo snapshots."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
from re import DOTALL, findall
from struct import pack
from subprocess import PIPE, run
from tempfile import TemporaryDirectory

from rune.edit.test_history import DRIVER, Editor, check_example
from rune.edit.test_multi import LOADER, normalize
from rune.grapheme.cases import official
from rune.harness import ROOT, TARGETS

MAX = (1 << 63) - 1


def driver(capacity):
    original = "status=history_edit(op,n,m,count,single,readonly,secure);"
    dispatch = """
        var action=op;
        if op==14 || op==15 { action=op-10; }
        status=history_budget(action,n,m,count,single,readonly,secure,
          bitcast_i64(load64(request,832)),bitcast_i64(load64(request,840)),
          bitcast_i64(load64(request,848)),bitcast_i64(load64(request,856)));
    """
    include = '  include "rune/edit/history.kn"'
    assert DRIVER.count(original) == DRIVER.count(include) == 1
    src = DRIVER.replace(original, dispatch).replace("CAPACITY", str(capacity))
    src = src.replace("request[832]", "request[864]").replace("edit_stops[19]", "edit_stops[35]")
    src = src.replace(include, '  buf gb_text[240];\n'+include+"""
  include "rune/grapheme/boundary.kn"
  include "rune/edit/budget.kn"
""")
    return 'include "rune/grapheme/properties.kn"\n'+src


def measure(text, unit):
    return len(text.encode("utf-16-le"))//2 if unit else len(text)


class Bounded(Editor):
    def send(self, op, payload=b"", *, limit=MAX, unit=1, user=0, version=17, clusters=None, **opts):
        self.limit, self.unit, self.user = limit, unit, user
        self.clusters = clusters
        status = super().send(op, payload, **opts)
        self.requests += pack("<4q", limit, unit, user, version)
        return status

    def edit(self, op, payload, single):
        if op in (1, 2):
            return super().edit(op, payload, single)
        text = self.text
        spans = normalize(text, self.carets)
        clean = payload.decode()
        if op in (0, 3):
            if single:
                clean = clean.translate(dict.fromkeys(map(ord, "\r\n\u2028\u2029")))
            else:
                clean = clean.replace("\r\n", "\n")
        parts = clean.split("\n")
        if op != 0 or len(parts) != len(spans):
            parts = [clean]*len(spans)
        unit = self.unit
        bypass = self.user and op == 14
        maximum = MAX if bypass else self.limit
        remaining = text
        for a, b, _ in reversed(spans):
            remaining = remaining[:a] + remaining[b:]
        room = max(0, maximum - measure(remaining, unit))
        fitted = []
        for part in parts:
            # The Unicode fixtures supply certified cluster boundaries.
            # Other callers use independently specified clusters or plain scalars.
            clusters = self.clusters if self.clusters is not None else findall(r"\r\n|.", part, DOTALL)
            assert "".join(clusters) == part
            chosen = ""
            for cluster in clusters:
                if measure(chosen+cluster, unit) > room:
                    break
                chosen += cluster
            room -= measure(chosen, unit)
            fitted.append(chosen)
        deleting = any(a != b and not part for (a, b, _), part in zip(spans, parts, strict=True))
        if not bypass and not any(fitted) and not deleting and (any(parts) or len(spans) == 1):
            return len(text.encode()), payload
        # An unspent selection still belongs to the document. Track its
        # two endpoints as distances from the end of the completed text.
        preserve = set()
        for i, (a, b, _) in enumerate(spans):
            cost = measure(text[a:b], unit)
            if parts[i] and not fitted[i] and (not any(fitted) or cost <= room):
                preserve.add(i)
                room -= cost
        ends = []
        for i in reversed(range(len(spans))):
            a, b, primary = spans[i]
            suffix = len(text[b:].encode())
            anchor = len(text[a:].encode()) if i in preserve else suffix
            ends.append((primary, anchor, suffix))
            if i not in preserve:
                text = text[:a] + fitted[i] + text[b:]
        length = len(text.encode())
        if length > 256:
            return -1, payload
        pairs = [(length-a, length-b) for _, a, b in sorted(ends, reverse=True)]
        after = []
        for a, b, primary in normalize(text, pairs):
            pair = len(text[:a].encode()), len(text[:b].encode())
            if primary:
                after.insert(0, pair)
            else:
                after.append(pair)
        return self.record_state((text, after), int(op == 3)), payload


def scenarios(capacity):
    e = Bounded(capacity)
    send = e.send
    # Pinned Rune budget_tests.rs, including both ways to spend pooled room.
    send(4, document="ab", selection=[(0, 0), (2, 2)])
    send(3, "🦀".encode(), limit=5)
    assert (e.text, e.carets) == ("🦀ab", [(4, 4), (6, 6)])
    send(5)
    send(6)
    send(3, b"x", limit=5)
    send(15, b"z", limit=5)
    assert e.text == "🦀xab" and len(e.undo) == 2
    send(4, document="ab", selection=[(0, 0), (2, 2)])
    send(0, b"12\n34", limit=5)
    assert (e.text, e.carets) == ("12ab3", [(2, 2), (5, 5)])
    pairs = [(2, 1), (5, 4)]
    send(4, document="abcdef", selection=pairs)
    send(3, b"x", limit=4)
    assert e.carets == pairs and not e.undo
    send(2, limit=0)
    assert e.text == "acdf"
    send(5)
    for clip, expected, carets in [("x\n🦀", "xbcde", [(1, 1), (2, 3)]),
                                   ("123", "12bde", [(2, 2), (3, 3)]),
                                   ("\nxyz", "bcd", [(0, 0), (1, 2)])]:
        mixed = clip.startswith("\n")
        send(4, document="abcd" if mixed else "abcde", selection=[(0, 1), (2, 3)])
        send(0, clip.encode(), limit=2 if mixed else 5)
        assert (e.text, e.carets) == (expected, carets)
        send(5)
        send(6)
    # A later primary selection survives, then joins the next typing step.
    send(4, document="abxy", selection=[(4, 3), (0, 2)])
    send(3, "🦀".encode(), limit=4)
    assert (e.text, e.carets) == ("🦀xy", [(5, 6), (4, 4)])
    send(3, b"q", limit=4)
    assert len(e.undo) == 1
    send(5)
    assert (e.text, e.carets) == ("abxy", [(4, 3), (0, 2)])
    send(3, b"x", limit=0)
    send(6)
    send(4, document="a", selection=[(1, 1)])
    send(3, b"b", limit=3)
    send(3, "🇮🇳".encode(), limit=3, clusters=["🇮🇳"])
    send(3, b"c", limit=3)
    assert e.text == "abc" and len(e.undo) == 1
    send(14, b"z", limit=3)
    send(14, b"z", limit=3, user=1)
    assert e.text == "abcz"
    send(15, b"t", limit=3, user=1)
    send(5)
    send(6)
    # Only paste and typing clean line endings. The two raw insertion
    # APIs keep a CRLF cluster together, even in a single-line field.
    for op in (0, 3, 14, 15):
        send(4, document="", selection=[(0, 0)])
        send(op, b"a\r\nb", single=1, limit=2, user=1)
        assert e.text == {14: "a\r\nb", 15: "a"}.get(op, "ab")
    # Widely spaced edits exceed the small history buffer. A failed
    # record must retain the previous redo step and the live selections.
    send(4, document="a"*150, selection=[(0, 1), (125, 126), (149, 150)])
    send(0, b"t", selection=[(1, 1)])
    send(5)
    result = send(0, "x\nz\n🦀".encode(), limit=150,
                  selection=[(0, 1), (125, 126), (149, 150)])
    if capacity == 160:
        assert result == -1 and len(e.redo) == 1
    else:
        assert result == 150 and e.carets[-1] == (149, 150)
        send(5)
    send(6)
    send(4, document="unchanged", selection=[(2, 1)])
    for bad in (dict(secure=1), dict(readonly=1), dict(limit=-1), dict(version=16),
                dict(unit=2), dict(user=-1), dict(single=2), dict(m=257), dict(count=17)):
        send(0, b"ignored", reject=True, **bad)
    send(3, b"\xff", reject=True)
    send(0, b"x"*241, reject=True)
    send(0, b"a"*239)
    send(5)
    send(6)
    send(4, document="hi", selection=[(0, 0), (2, 2)])
    send(0, b"a"*140)
    send(0, b"a"*140, limit=6)
    send(5)
    send(6)
    # Repeated compaction across both header formats.
    for i in range(150):
        send(0, ("XY\n🦀" if i%2 else "xy\n🦀").encode(), limit=6,
             selection=[(0, 2), (3, 4)])
    while e.undo:
        send(5)
    while e.redo:
        send(6)
    rng = Random(2428)
    for _ in range(45):
        send(4, document="a🦀xé\n日本", selection=[(0, 0)])
        for _ in range(45):
            op = rng.choice((0, 0, 1, 2, 3, 3, 5, 6, 7, 14, 15))
            selection = None
            if op in (0, 1, 2, 3, 14, 15) and rng.randrange(2):
                offsets = [len(e.text[:i].encode()) for i in range(len(e.text)+1)]
                selection = [(rng.choice(offsets), rng.choice(offsets)) for _ in range(rng.randint(1, 6))]
            clip = rng.choice(("", "🦀", "😎x", "a\r\nb", "x\n", "x\n🦀", "\n🦀", "z", "\0", "é\u2028京"))
            send(op, clip.encode(), limit=rng.randrange(16), unit=rng.randrange(2), user=rng.randrange(2),
                 single=rng.randrange(2), selection=selection)
        while e.undo:
            send(5)
        while e.redo:
            send(6)
    return e


def unicode_cases(version):
    e = Bounded(8192)
    for text, stops in official(version):
        data = text.encode()
        clusters = [data[a:b].decode() for a, b in zip(stops, stops[1:])]
        for unit in (0, 1):
            for limit in range(measure(text, unit)+1):
                e.send(4, document="", selection=[(0, 0)])
                e.send(15, data, limit=limit, unit=unit, version=version, clusters=clusters)
    for cluster in ("e\u0301", "🇺🇸", "👩🏽\u200d💻", "👩\u200d👩\u200d👦", "क्\u200dषि"):
        for unit in (0, 1):
            for limit in range(2*measure(cluster, unit)+5):
                e.send(4, document="a|b", selection=[(3, 2), (0, 1)])
                e.send(0, (cluster+"x").encode(), limit=limit, unit=unit, version=version,
                       clusters=[cluster, "x"])
                e.send(5)
                e.send(6)
    return e


def check_integration(example, arch, prefix, flags):
    # The editor can use one scanner for bounded input and deletion.
    # Force a short stop buffer first. No mutation or history is allowed.
    src = example.with_name("combined.kn")
    text = example.read_text().replace('include "rune/grapheme/boundary.kn"',
                                       'include "rune/grapheme/task.kn"\n  include "rune/edit/erase.kn"')
    action = "    if history_budget("
    setup, _ = text.split(action, 1)
    src.write_text(setup.replace("edit_stops[7]", "edit_stops[6]") + """
    if history_budget(0,n,m,2,0,0,0,5,1,1,17)!=-1 { return 2; }
    if history_depth!=0 || edit_ranges[1]!=1 || edit_ranges[3]!=3 { return 3; }
    if history_erase(n,2,0,17,0,0)!=3 { return 4; }
    if history_move(0,3,0,0)!=n { return 5; }
    write(1,edit_text,0,history_size);
    return 0;
  }
}
""")
    check_example(src, arch, prefix, flags, b"abcde")
    src.write_text(text.replace("    write(1,edit_text,0,history_size);", """
    if history_erase(5,2,0,17,0,0)!=3 { return 5; }
    write(1,edit_text,0,history_size);
    if history_move(0,3,0,0)!=5 || edit_ranges[3]!=3 { return 6; }
    write(1,edit_text,0,history_size);"""))
    check_example(src, arch, prefix, flags, b"bdexbcde")

    # Pinned Rune budget_tests.rs, 16,384-unit prompt (ordinary text).
    declarations = example.read_text().split("  proc main()", 1)[0]
    declarations = declarations.replace("[64]", "[16388]").replace("[1024]", "[16640]")
    clip = "".join(f"    edit_clip[{i}]={b};\n" for i, b in enumerate("か🦀🦀".encode()))
    src.write_text(declarations + """
  proc main() {
    if history_open(0,1,0)!=0 { return 1; }
    var i=0;
    while i<16380 { edit_clip[i]=97; i+=1; }
    if history_budget(0,0,16380,1,0,0,0,16384,1,1,17)!=16380 { return 2; }
""" + clip + """
    if history_budget(0,16380,11,1,0,0,0,16384,1,1,17)!=16387 { return 3; }
    copybytes(edit_clip,0,edit_text,16383,4);
    if history_budget(3,16387,4,1,0,0,0,16384,1,1,17)!=16387 { return 4; }
    edit_clip[0]=33;
    if history_budget(3,16387,1,1,0,0,0,16384,1,1,17)!=16388 { return 5; }
    if history_depth!=3 || history_move(0,16388,0,0)!=16387 { return 6; }
    if history_move(1,16387,0,0)!=16388 { return 7; }
    write(1,edit_text,16380,8);
    return 0;
  }
}
""")
    check_example(src, arch, prefix, flags, "か🦀!".encode())


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", action="store_true")
    args = parser.parse_args()
    targets = [(arch, prefix, flags) for arch, prefix in TARGETS for flags in ([], ["--opt"])]
    if args.wasm:
        targets.append(("wasm32", (), ["--stream"]))
    with TemporaryDirectory() as tmp:
        example = Path(tmp)/"example.kn"
        section = Path(__file__).with_name("README.md").read_text().split("## Input length limits", 1)[1]
        example.write_text(section.split("```metal\n", 1)[1].split("```", 1)[0])
        for arch, prefix, flags in targets:
            check_example(example, arch, prefix, flags, b"xbcde")
            check_integration(example, arch, prefix, flags)
        src = Path(tmp)/"driver.kn"
        for capacity in (160, 8192):
            src.write_text(driver(capacity))
            sets = [scenarios(capacity)]
            if capacity == 8192:
                sets.extend(unicode_cases(version) for version in (17, 18))
            for arch, prefix, flags in targets:
                image = src.with_suffix("."+arch)
                run([ROOT/"kern-cross", "build", src, "--target", arch, "--io", *flags,
                     "--include", ROOT, "-o", image], check=True, timeout=30)
                for e in sets:
                    cmd = [*prefix, image]
                    if arch == "wasm32":
                        cmd = ["node", "--input-type=module", "-e", LOADER, image, str(len(e.requests))]
                    out = run(cmd, cwd=ROOT, input=e.requests, stdout=PIPE, timeout=45, check=True).stdout
                    e.verify(out, arch, flags)
                print(arch, *flags, capacity, "bytes", [len(e.cases) for e in sets], "budget checks")


if __name__ == "__main__":
    main()

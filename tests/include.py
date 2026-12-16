"""Native source inclusion, proof and session regression cases."""
import json
from pathlib import Path
import subprocess
import tempfile
from session import request, session

ROOT = Path(__file__).resolve().parents[1]


def check(tool, work):
    lib = work / "lib"
    lib.mkdir()
    (lib / "math").mkdir()
    nested = lib / "math" / "twice.kn"
    nested.write_text('include "id.kn"\nfn twice(x)=same(same(x))')
    helper = lib / "id.kn"
    helper.write_text("fn same(x)=x # final comment")
    (work / "id.kn").write_text("fn same(x)=x-x")
    program = work / "run.kn"
    program.write_text('# include "missing.kn"\ninclude "math/twice.kn"\nfn main(x)=twice(x)\n')
    law = work / "rule.kn"
    law.write_text("law identity(x)=main(x)==x\n")
    options = ("--include", "lib")
    proof = (*options, "--laws", "rule.kn")

    def run(*args, error=None):
        result = subprocess.run([tool, "--json", *args], cwd=work, capture_output=True, timeout=10)
        assert result.returncode == (1 if error else 0), (args, result)
        if error:
            assert json.loads(result.stderr)["code"] == error, result

    run("check", "run.kn", error="E25")
    run("check", "run.kn", *options, *options, error="E00")
    run("build", "run.kn", *proof, "-o", "ok")
    assert subprocess.check_output([work / "ok", "-17"]) == b"-17\n"
    run("build", "run.kn", *proof, "-o", "lib/id.kn", error="E07")
    with session(tool, work) as proc:
        args = ("check", "run.kn", *proof)
        assert request(proc, *args) == "miss"
        assert request(proc, *args) == "hit"
        helper.write_text("fn same(x)=x # changed")
        assert request(proc, *args) == "miss"
        helper.write_text("fn same(x)=x+1")
        request(proc, *args, error="E30")
    helper.write_text("fn same(x)=x-x")
    run("build", "run.kn", *proof, "-o", "ok", error="E34")
    assert subprocess.check_output([work / "ok", "2"]) == b"2\n"
    helper.write_text('include "math/twice.kn"\n')
    run("check", "run.kn", *options, error="E02")
    helper.write_bytes(b"fn same(x)=x\0")
    run("check", "run.kn", *options, error="E25")
    helper.unlink()
    run("check", "run.kn", *options, error="E06")
    helper.symlink_to(work / "id.kn")
    run("check", "run.kn", *options, error="E06")
    helper.unlink()
    helper.hardlink_to(program)
    run("check", "run.kn", *options, error="E02")
    helper.unlink()
    helper.write_text("fn same(x)=x")
    nested.write_text("fn twice(x)=same(x)\n")
    run("check", "run.kn", *options, error="E17")
    nested.write_text('include "id.kn"\nfn twice(x)=same(x)\n')
    law.write_text('include "id.kn"\n')
    run("check", "run.kn", *proof, error="E25")
    for i in range(32):
        (lib / f"{i}.kn").write_text(f'include "{i+1}.kn"\n')
    program.write_text('include "0.kn"\n')
    run("check", "run.kn", *options, error="E01")
    program.write_text('include "id.kn"\n' * 1024)
    run("check", "run.kn", *options, error="E01")
    for name in ("../id.kn", "/id.kn", "", "math//twice.kn", "./id.kn", "x"):
        program.write_text(f'include "{name}"\n')
        run("check", "run.kn", *options, error="E02")
    program.write_text('include "id.kn" extra\n')
    run("check", "run.kn", *options, error="E02")
    program.write_text('include "id.kn"\ninclude "id.kn"\nfn main(x)=same(x)')
    run("check", "run.kn", *options, error="E15")
    program.write_text('include "id.kn"\ntask {\n  include "globals.kn"\n  include "print.kn"\n'
                       '  proc main() { return show(same(42)); }\n}\n')
    (lib / "globals.kn").write_text("var saved;")
    (lib / "print.kn").write_text("proc show(x) { saved=x; number(1,saved); return 0; }")
    run("build", "run.kn", *options, "--io", "-o", "task")
    assert subprocess.check_output([work / "task"]) == b"42"


def locations(tool, work):
    """Diagnostics name the file and line where the text was written."""
    lib = work / "lib"
    (lib / "deep").mkdir(parents=True)
    files = {
        "lib/one.kn": "# one\nfn one(x)=x\n",
        "lib/deep/two.kn": '# two\ninclude "one.kn"\nfn two(x)=one(x)\n\nfn bad(x)=y+1\n',
        "lib/tail.kn": "fn tail(x)=x",
        "lib/sum.kn": "# sum\n\nfn add1(x)=x+1\n",
        "lib/odd.kn": 'fn odd(x)=x\n  include "one.kn" # note\n',
        "lib/loop.kn": '\n\ninclude "loop.kn"\n',
        "lib/gone.kn": 'fn gone(x)=x\ninclude "nothere.kn"\n',
        "lib/body.kn": "proc show(x) {\n  number(1,x);\n  return missing_name;\n}\n",
    }
    for name, text in files.items():
        (work / name).write_text(text)

    def located(*args, root="lib"):
        result = subprocess.run([tool, "--json", *args, "--include", root], cwd=work,
                                capture_output=True, timeout=10)
        row = json.loads(result.stderr.splitlines()[0])
        return result.returncode, row["code"], row["path"], row["line"]

    def program(text):
        (work / "p.kn").write_text(text)

    program('include "deep/two.kn"\nfn main(x)=two(x)\n')
    assert located("check", "p.kn") == (1, "E17", "lib/deep/two.kn", 5)
    program('include "tail.kn"\ninclude "one.kn"\n\n\nfn main(x)=z\n')
    assert located("check", "p.kn") == (1, "E17", "p.kn", 5)
    assert located("check", "p.kn", root="lib/") == (1, "E17", "p.kn", 5)
    program('# first\ninclude "sum.kn"\nfn main(x)=add1(x)\n')
    assert located("check", "p.kn", "--no-solver") == (1, "E47", "lib/sum.kn", 3)
    if (ROOT / ".venv" / "bin" / "z3").exists():
        assert located("check", "p.kn") == (1, "E30", "lib/sum.kn", 3)
    program('include "tail.kn"\ninclude "odd.kn"\nfn main(x)=tail(x)\n')
    assert located("check", "p.kn") == (1, "E02", "lib/odd.kn", 2)
    program('include "tail.kn"\ninclude "loop.kn"\n')
    assert located("check", "p.kn") == (1, "E02", "lib/loop.kn", 3)
    program('\ninclude "gone.kn"\n')
    assert located("check", "p.kn") == (1, "E06", "lib/gone.kn", 2)
    assert located("check", "p.kn", root="nowhere") == (1, "E06", "p.kn", 1)
    program('task {\n  var seen;\n  include "body.kn"\n  proc main() { seen=1; return show(seen); }\n}\n')
    assert located("check", "p.kn", "--io") == (1, "E17", "lib/body.kn", 3)
    program('include "one.kn"\nfn main(x)=one(x)\n')
    (work / "law.kn").write_text("\nlaw same(x)=main(x)==q\n")
    assert located("check", "p.kn", "--laws", "law.kn") == (1, "E17", "law.kn", 2)
    program('include "deep/two.kn"\nfn main(x)=two(x)\n')
    text = subprocess.run([tool, "check", "p.kn", "--include", "lib"], cwd=work,
                          capture_output=True, timeout=10)
    assert text.stderr == b"lib/deep/two.kn:5: E17 unknown name or forward call\n", text


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(ROOT / "kern", Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        locations(ROOT / "kern", Path(tmp))
    print("source inclusion: lookup, cycles, task procedures, proof, session and location checks passed")

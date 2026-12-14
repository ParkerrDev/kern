"""Check lfetch's byte-budget transition without building or running the client."""
import argparse
from pathlib import Path
import subprocess
import sys

from . import ROOT, consumer, contract_edit, proof_edit, sha
from .verify import require

ISSUES = ("wrong refusal condition", "incorrect sink guard or byte range",
          "budget conservation, strict decrease or signed bounds violated",
          "cursor or requested byte count does not advance correctly")
WITNESSES = ("exact debit", "partial debit", "unbounded receive", "refusal")


def solve(script):
    solver = ROOT/".venv/bin/z3"
    require(sha(solver.read_bytes())==proof_edit.SOLVER_SHA,"different solver")
    out = subprocess.run([solver,"-smt2","-in"],input=script,capture_output=True,timeout=15,check=True)
    require(not out.stderr,"unexpected solver diagnostic")
    return out.stdout


def check(source):
    edited = consumer.context(source)
    script = consumer.obligations(source,edited,contract_edit.client_input(edited))
    result = solve(script).splitlines()
    expected = consumer.EXPECTED.splitlines()
    require(len(result)==len(expected),"incomplete solver transcript")
    for i,(actual,wanted) in enumerate(zip(result,expected,strict=True)):
        if actual==wanted:
            continue
        require(actual in (b"sat",b"unsat"),"solver returned no decision")
        if i>=len(ISSUES):
            raise ValueError("unreachable consumer path for "+WITNESSES[i-len(ISSUES)])
        # Keep all declarations and replay the offending assertion in its
        # original scope. The extra query never enters the timed build.
        token = b"(check-sat)"
        prefix = token.join(script.split(token)[:i+1])
        request = prefix+token+b"\n(get-value (remaining cursor received needed save n residual))\n"
        answer = solve(request).splitlines()
        require(answer[:i+1]==result[:i+1] and len(answer)>i+1,"counterexample replay failed")
        values = " ".join(b" ".join(answer[i+1:]).decode("ascii").split())
        raise ValueError(ISSUES[i]+"\nCounterexample "+values)
    return "strengthened" if edited else "original"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path,nargs="?",default=ROOT/contract_edit.SOURCE)
    path = parser.parse_args().file
    try:
        contract = check(path.read_bytes())
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        print(f"{path} at consume\n{error}",file=sys.stderr)
        return 1
    print(f"One consume step under the {contract} charge contract passed four checks and four reachability queries.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())

"""Compare matched bad edits and repairs, then replay the two pure tie breakers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from cases import ARITHMETIC, CASES, HYGIENE, TIES

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "bench/rust"
KERN = ROOT / "kern"
REPORT = Path(__file__).with_name("results.md")
SHADOW = ("-Dclippy::shadow_reuse", "-Dclippy::shadow_same", "-Dclippy::shadow_unrelated")


def run(directory, *command, statuses=(0,)):
    result = subprocess.run(command, cwd=directory, text=True, capture_output=True, timeout=60)
    if result.returncode not in statuses:
        raise RuntimeError(f"{command} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(directory):
    # Reuse the repository Power of Ten settings, without downloading dependencies.
    settings = (POLICY / "Cargo.toml").read_text().split("[lints.rust]", 1)[1]
    (directory / "Cargo.toml").write_text(
        '[package]\nname = "fixture"\nversion = "0.0.0"\nedition = "2024"\npublish = false\n'
        '\n[lints.rust]' + settings)
    shutil.copyfile(POLICY / "clippy.toml", directory / "clippy.toml")
    (directory / "src").mkdir()


def kern(directory, case, fixed, rule):
    src, contract = directory / "input.kn", directory / "rule.kn"
    src.write_text(f"fn main({case.args}) = {case.kern[fixed]}\n")
    args = []
    if rule:
        contract.write_text(rule + "\n")
        args = ["--spec" if rule.startswith("spec") else "--laws", contract]
    output = directory / "program"
    output.unlink(missing_ok=True)
    result = run(ROOT, KERN, "--json", "build", src, *args, "-o", output, statuses=(0, 1))
    require(output.is_file() == (result.returncode == 0), "unexpected Kern artifact")
    if result.returncode == 0:
        return "pass"
    diagnostic = json.loads(result.stderr)
    require(diagnostic["level"] == "error" and diagnostic["code"] == case.diagnostic, diagnostic)
    if case in ARITHMETIC or rule:
        require(diagnostic["model"], diagnostic)
    return diagnostic["code"]


def rust_source(case, fixed):
    parameters = ", ".join(f"{arg}: i64" for arg in case.args.split(", "))
    return f"#[must_use]\npub fn candidate({parameters}) -> i64 {{ {case.rust[fixed]} }}\n"


def rustc(directory, deny):
    flags = ["-Dwarnings"] if deny else []
    result = run(directory, "rustc", "--edition=2024", "--crate-type=lib", "--error-format=json",
                 "-Funsafe-code", *flags, "src/lib.rs", statuses=(0, 1))
    messages = [json.loads(line) for line in result.stderr.splitlines()]
    codes = [m["code"]["code"] for m in messages if m.get("code")]
    require(not codes or codes == ["unused_variables"], messages)
    require(result.returncode == int(deny and bool(codes)), messages)
    return "blocked" if result.returncode else "warn" if codes else "pass"


def clippy(directory, flags=()):
    result = run(directory, "cargo", "clippy", "--offline", "--all-targets", "--all-features",
                 "--message-format=json", "--", "-Dwarnings", *flags, statuses=(0, 101))
    errors = set()
    for line in result.stdout.splitlines():
        row = json.loads(line)
        if row["reason"] == "compiler-message" and row["message"]["level"] == "error":
            errors.add(row["message"]["code"]["code"])
    allowed = {"clippy::arithmetic_side_effects", "unused_variables", "clippy::shadow_reuse"}
    require(errors <= allowed and bool(errors) == bool(result.returncode), (errors, result.stderr))
    return ", ".join(sorted(errors)).replace("clippy::", "") or "pass"


def harness(case, fixed, uniqueness):
    lines = [rust_source(case, fixed), "#[kani::proof]", "fn verify() {"]
    for name in case.args.split(", "):
        lines.append(f"    let {name}: i64 = kani::any();")
    lines.append(f"    let answer = candidate({case.args});")
    predicate = case.assertion[fixed]
    if case in ARITHMETIC:
        lines[-1] = lines[-1].replace("let answer", "let _answer")
    elif case.rule[fixed].startswith("spec"):
        lines += [f"    let allowed = |out: i64| {predicate};", "    assert!(allowed(answer));"]
        if uniqueness:
            lines += ["    let other: i64 = kani::any();",
                      "    assert!(!allowed(other) || other == answer);"]
    else:
        lines.append(f"    assert!({predicate});")
    return "\n".join([*lines, "}", ""])


def kani(directory, case, fixed, uniqueness=True):
    (directory / "proof.rs").write_text(harness(case, fixed, uniqueness))
    result = run(directory, "kani", "proof.rs", "--output-format", "terse", statuses=(0, 1))
    text = result.stdout + result.stderr
    if result.returncode == 0:
        require("Complete - 1 successfully verified harnesses, 0 failures, 1 total." in text, text)
        return "pass"
    reasons = {
        "Increment": "attempt to add with overflow", "Divide": "attempt to divide by zero",
        "Negate": "attempt to negate with overflow",
        "Arrival order": "assertion failed: answer == candidate",
        "Two legal winners": "assertion failed: !allowed(other)",
    }
    reason = reasons.get(case.name, "assertion failed: allowed(answer)")
    require("Failed Checks: " + reason in text and "VERIFICATION:- FAILED" in text, text)
    return "blocked"


def replay_ties(directory, case, fixed):
    # Replay before adding the law. Both versions are valid pure arithmetic.
    expected = (7, 7) if fixed else (7, 12)
    for (a, b), winner in zip(((7, 12), (12, 7)), expected, strict=True):
        output = run(directory, "./program", str(a), "5", str(b), "5")
        require(output.stdout.strip() == str(winner), output)
    probe = rust_source(case, fixed) + f"""
fn main() -> std::process::ExitCode {{
    if (candidate(7,5,12,5), candidate(12,5,7,5)) == {expected} {{
        std::process::ExitCode::SUCCESS
    }} else {{
        std::process::ExitCode::FAILURE
    }}
}}
"""
    (directory / "replay.rs").write_text(probe)
    run(directory, "rustc", "--edition=2024", "-Funsafe-code", "-Dwarnings", "replay.rs")
    run(directory, "./replay")


def measure(directory, case, fixed):
    rule = case.rule[fixed]
    plain = kern(directory, case, fixed, "")
    if case == TIES[0]:
        replay_ties(directory, case, fixed)
    checked = kern(directory, case, fixed, rule) if rule else plain
    (directory / "src/lib.rs").write_text(rust_source(case, fixed))
    ordinary = rustc(directory, False)
    strict = rustc(directory, True)
    lint = clippy(directory)
    shadow = clippy(directory, SHADOW) if case in HYGIENE + ARITHMETIC else "n/a"
    proof = "n/a" if case in HYGIENE else kani(directory, case, fixed)
    membership = kani(directory, case, fixed, False) if case == TIES[1] else "n/a"
    row = [plain, checked, ordinary, strict, lint, shadow, proof, membership]
    if fixed:
        require(set(row) <= {"pass", "n/a"}, (case.name, row))
    else:
        require(plain == ("pass" if rule else case.diagnostic), (case.name, row))
        require(checked == case.diagnostic, (case.name, row))
        require(ordinary == ("warn" if case.rust_warning else "pass"), (case.name, row))
        require(strict == ("blocked" if case.rust_warning else "pass"), (case.name, row))
        require(proof == ("n/a" if case in HYGIENE else "blocked"), (case.name, row))
        require(membership in ("n/a", "pass"), (case.name, row))
    return row


def report():
    rows = ["# Recorded checks", "", "Linux x86-64. Reproduce with [the runner](run.py).", "",
            f"- Kern executable SHA-256 `{sha256(KERN.read_bytes()).hexdigest()}`"]
    for command in [(".venv/bin/z3", "-version"), ("rustc", "-V"), ("cargo", "clippy", "-V"), ("kani", "--version")]:
        rows.extend(f"- {line}" for line in run(ROOT, *command).stdout.splitlines())
    rows.extend(["", "## Results", "",
                 "Kern + rule repeats the ordinary result where there is no external rule. "
                 "Rust columns are separate runs. Warnings alone allow a build. "
                 "Clippy uses the repository policy. Shadow adds all three shadowing lints. "
                 "Kani checks arithmetic or the full written property. Membership omits the uniqueness assertion.",
                 "", "| Edit | Kern | Kern + rule | rustc | Deny warnings | Clippy | Shadow | Kani | Membership |",
                 "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"])
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        prepare(directory)
        for fixed in (False, True):
            for case in CASES:
                label = case.name + (" (fixed)" if fixed else "")
                rows.append("| " + " | ".join([label, *measure(directory, case, fixed)]) + " |")
    rows.extend(["", "## Equal priority replay", "",
                 "Both plain programs in each language ran with priority 5 for each job.",
                 "", "| Arrival order | First arrival wins | Lower ID wins |",
                 "| --- | --- | --- |", "| 7 then 12 | 7 | 7 |", "| 12 then 7 | 12 | 7 |"])
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare outcomes, ignoring tool versions")
    args = parser.parse_args()
    output = report()
    if args.check:
        require(output.split("## Results")[1] == REPORT.read_text().split("## Results")[1], output)
        print(f"Reproduced {len(CASES)} edits and {len(CASES)} repairs.")
    else:
        print(output, end="")

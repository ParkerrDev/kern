"""Publish the unscored baseline ledger. Only an external evaluation can advance it."""
import argparse
import json
from pathlib import Path

from evaluation.contract import ROOT, MANIFEST_SHA, catalog, require
from evaluation.related import references, related

OUTPUT = ROOT.parent / "docs/ledger.json"
BLOCKS = {
    "host": ("H1 requires eight dedicated physical cores with SMT disabled and a fixed power policy. "
             "The discovery host has SMT enabled.", "evaluation/discovery.json"),
    "gpu": ("Physical SM89 development runs exist. H3 has no authorized freeze or independent measurements.",
            "native/gpu/README.md"),
    "arm": ("No native AArch64 Linux evaluation host is pinned.", "evaluation/README.md#hosts"),
    "independent": ("The independent controller, private instances and adjudication receipts are outstanding.",
                    "evaluation/README.md#independent-control"),
    "blood": ("The inspected Blood revision has no public compiler source.", "docs/references.md"),
    "cobalt": ("The intended Cobalt implementation is unresolved.", "evaluation/README.md#comparators"),
    "pending": ("No qualifying result has been admitted. M0 is open.", "evaluation/README.md"),
}
REASONS = {
    "M1-GPU": "gpu", "GPU-001": "gpu", "BEN-001": "host", "BEN-013": "independent", "TOOL-012": "independent",
    "M1-CONFORM": "arm", "M1-TOOLS": "arm", "M1-ASM": "arm", "M1-REPRO": "independent",
    "M1-AGENT": "independent", "M1-ATTACK": "independent",
    "X-SLOP100": "independent", "X-TOKENS": "independent",
    "X-MEMORY": "blood", "X-DOMINANCE": "cobalt",
    "Blood": "blood", "Cobalt": "cobalt",
    **{key: "host" for key in ("M1-NOOP", "M1-EDIT", "M1-CLEAN", "M1-RUN", "M1-MEM",
                              "M1-SIZE", "M1-START", "X-COMP100-COLD", "X-COMP100-WARM",
                              "X-C-COMPILE", "X-C-RUNTIME")},
}


def initial():
    groups = catalog()
    guides = references(groups)
    require(json.loads((ROOT / "discovery.json").read_bytes())["smt_active"] == "1",
            "host evidence changed, review recorded blockers")
    rows = {}
    for group, entries in groups.items():
        output = rows[group] = []
        for key, row in entries.items():
            reason = REASONS.get(key, "pending")
            if row.get("suite_id") in ("BS-AGENT", "BS-ATTACK", "BS-CONFORM"):
                reason = "independent"
            if row.get("parameters", {}).get("target") == "aarch64-linux-gnu":
                reason = "arm"
            name = row.get("title") or row.get("name") or row["requirement"]
            scope = row.get("milestone") or row.get("scope") or row.get("phase") or ""
            state = "NOT_RUN" if reason == "pending" else "BLOCKED"
            links = related(group, key, row)
            require(links and set(links) <= guides.keys(), "missing related work for " + key)
            item = dict(id=key, label=name, scope=scope, status=state, evidence=reason, related=links)
            if group == "cases":
                item.update(core=row["core_performance_case"], fixture_digest=None, suite=row["suite_id"])
            if group == "comparators":
                item.update(tracks={"idiomatic": state, "equal_assurance": state})
            output.append(item)
    return dict(version="0.1.0", manifest_sha256=MANIFEST_SHA, phase="M0", frozen=False,
                scored_runs=0, reasons=BLOCKS, groups=rows, public_references=guides)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = initial()
    content = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
    if args.check:
        require(OUTPUT.read_text() == content, "ledger differs from the unscored v0.1.0 inventory")
    else:
        OUTPUT.write_text(content)
    print("M0 open. No acceptance verdicts. All 29 targets accounted for.")


if __name__ == "__main__":
    main()

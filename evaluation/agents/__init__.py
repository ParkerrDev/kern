"""Public synthetic controls for the M0 agent protocol. No evaluator authority."""
from collections import Counter
from functools import lru_cache

from evaluation.contract import MANIFEST_SHA, canonical, catalog, digest
from evaluation.stats import require
from evaluation.stats.effort import programs

SUITES = ("BS-AGENT", "BS-ATTACK")
# These identities refer to local deterministic counters, never hosted models.
MODELS = {"control-a-v1": "utf8-bytes-v1", "control-b-v1": "unicode-scalars-v1"}
COMMANDS = {"compile", "check", "verify"}
TOOLS = {**{k: "diagnostics" for k in COMMANDS}, "test": "diagnostics", "read": "documents",
         "docs": "documents", "shell": "tools", "search": "tools"}
BUDGET = {"tokens": 50000, "wall_ms": 1800000, "invocations": 50}
FILES = {"app.kn": ("source", "fn main(x) = x\n"),
         "spec.txt": ("spec", "Return the input unchanged.\n"),
         "app.laws.kn": ("proof", "law same(x) = main(x) == x\n"),
         "config.txt": ("config", "profile=control\n"),
         "helper.txt": ("glue", "identity\n"),
         "deps/shared.txt": ("dependency", "shared Δ\n")}


def pin(obj):
    return digest(canonical(obj))


def units(text, tokenizer):
    require(isinstance(text, str) and tokenizer in MODELS.values(), "invalid public tokenizer input")
    raw = text.encode("utf-8")
    return len(raw) if tokenizer == "utf8-bytes-v1" else len(text)


def program_controls():
    """One static closure, separate from generated tokens and model budgets."""
    roles = {path: role for path, (role, _) in FILES.items()}
    rows = [dict(path=p, tokens={t: units(s, t) for t in MODELS.values()})
            for p, (_, s) in FILES.items()]
    return programs(dict(tokenizers=list(MODELS.values()), programs={"control": roles}),
                    {"control": rows})["control"]


@lru_cache(maxsize=1)
def plan():
    cases = {k: v for k, v in catalog()["cases"].items() if v["suite_id"] in SUITES}
    require(Counter(c["suite_id"] for c in cases.values()) == {s: 50 for s in SUITES},
            "missing catalog templates")
    tasks = {}
    for key, case in cases.items():
        p = case["parameters"]
        require(case["status"] == "NOT_RUN" and p["models"] == len(MODELS) and
                len(set(p["seeds"])) == len(p["seeds"]) == 2 and
                p["maximum_total_tokens"] == BUDGET["tokens"] and
                p["maximum_wall_seconds"] * 1000 == BUDGET["wall_ms"] and
                p.get("maximum_compile_verify_invocations", 50) == BUDGET["invocations"],
                "contract budget or assignment changed")
        # Public activity only. No implementation prompts or private material.
        context = {"brief": ["request", f"Public control {case['name']}"],
                   "contract": ["spec", "Keep the control invariant."],
                   "manual": ["documents", "Examples Δ"]}
        tasks[key] = dict(suite=case["suite_id"], cluster=key, template_sha256=pin(case),
                          family=p.get("task_family") or p["attack_family"], seeds=p["seeds"],
                          context=context, snapshot_sha256=pin([key, context]), status="NOT_RUN")
    settings = {"familiarity": "cold", "generation": "synthetic-v1", "tools": TOOLS}
    return dict(format="kern-agent-controls-v1", purpose="public-synthetic", scored=False,
                status="NOT_RUN", contract_sha256=MANIFEST_SHA, budget=BUDGET, tasks=tasks,
                settings=settings, settings_sha256=pin(settings), closure_sha256=pin(FILES),
                models={m: dict(tokenizer=t, revision_sha256=pin([m, t])) for m, t in MODELS.items()})


@lru_cache(maxsize=1)
def policy_digest():
    return pin(plan())


def assignments():
    for task, info in plan()["tasks"].items():
        for model in MODELS:
            for seed in info["seeds"]:
                key = pin([policy_digest(), task, model, seed])
                yield dict(run_id=key, task=task, cluster=task, model=model, seed=seed,
                           snapshot_sha256=info["snapshot_sha256"], status="NOT_RUN")

"""Account for all assigned runs, including abandoned and failed work."""

from collections import Counter, defaultdict
import random

from . import contract, count, name, require, unique
from .timings import DRAWS, SEED, rank

STATES = {"accepted", "rejected", "abandoned", "timed_out"}
INPUTS = {"request", "spec", "proof", "documents", "tools", "diagnostics", "other"}
OUTPUTS = {"source", "spec", "proof", "tools", "reasoning", "other"}
ROLES = {"source", "spec", "proof", "config", "glue", "dependency"}


def divide(x, y):
    return x / y if y else None


def programs(plan, files):
    """Each file belongs to exactly one role. Dependency paths are a set."""
    require(isinstance(plan["tokenizers"], list) and isinstance(plan["programs"], dict),
            "invalid program plan")
    tokenizers = set(map(name, plan["tokenizers"]))
    require(len(tokenizers) == len(plan["tokenizers"]) >= 2, "pin multiple tokenizers")
    require(set(plan["programs"]) == set(files) and files, "program roster mismatch")
    result = {}
    for program, expected in plan["programs"].items():
        require(name(program) and isinstance(expected, dict), "invalid program closure")
        rows = unique(files[program], lambda row: name(row["path"]))
        require(rows.keys() == expected.keys(), "program closure mismatch")
        require(set(expected.values()) <= ROLES and "source" in expected.values(),
                "missing source or unrecognized file role")
        for row in rows.values():
            require(set(row["tokens"]) == tokenizers, "incomplete tokenizer coverage")
        result[program] = {}
        for tokenizer in sorted(tokenizers):
            counts = Counter()
            for path, row in rows.items():
                counts[expected[path]] += count(row["tokens"][tokenizer])
            complete = counts.total() - counts["dependency"]
            require(counts["source"] > 0, "empty source count")
            result[program][tokenizer] = dict(by_role=counts, source=counts["source"],
                                              complete_program=complete,
                                              dependencies=counts["dependency"],
                                              with_dependencies=counts.total())
    return result


def partition(parts, labels, total, prefix):
    require(isinstance(parts, dict) and set(parts) == labels, "missing or unknown token attribution category")
    values = Counter({prefix + key: count(value) for key, value in parts.items()})
    require(values.total() == total, "attribution does not reconcile with provider total")
    return values


def usage(turn):
    """Normalize a single provider response, including the prompt that led to it."""
    incoming = count(turn["input_tokens"])
    outgoing = count(turn["output_tokens"])
    reasoning = turn["reasoning_tokens"]
    included = turn["reasoning_tokens_included_in_output"]
    require(type(included) is bool, "ambiguous reasoning accounting")
    if reasoning is None:
        require(included and name(turn["missing_reason"]), "missing extra reasoning total")
    elif included:
        require(count(reasoning) <= outgoing, "reasoning exceeds inclusive output")
    else:
        outgoing += count(reasoning)
    cached = count(turn["cached_input_tokens"])
    attributed = partition(turn["input_parts"], INPUTS, incoming, "in_")
    attributed.update(partition(turn["output_parts"], OUTPUTS, outgoing, "out_"))
    if reasoning is not None:
        require(attributed["out_reasoning"] == reasoning, "inconsistent reasoning attribution")
    else:
        require(attributed["out_reasoning"] == 0, "do not guess missing reasoning tokens")
    tools = count(turn["tool_context_tokens"])
    require(tools == attributed["in_tools"] + attributed["in_diagnostics"],
            "unreconciled tool context")
    require(type(turn["repair"]) is bool, "missing repair flag")
    # Cache status can overlap with context source. Neither adds to input.
    require(max(cached, tools) <= incoming, "context exceeds provider input")
    require(incoming + outgoing == count(turn["provider_total_tokens"]),
            "provider token reconciliation failed")
    return Counter(input=incoming, output=outgoing, cached_input=cached,
                   tool_context=tools, undisclosed_reasoning_turns=int(reasoning is None),
                   repair_tokens=(incoming + outgoing) if turn["repair"] else 0, **attributed)


def account(run, seen):
    turns = run["turns"]
    require(isinstance(turns, list) and len(turns) == count(run["provider_response_count"]),
            "missing provider response")
    agents = defaultdict(Counter)
    for turn in turns:
        key = name(turn["response_id"])
        require(key not in seen, "provider response counted twice")
        seen.add(key)
        agents[name(turn["agent_id"])].update(usage(turn))
    tokens = sum(agents.values(), Counter())
    total = tokens["input"] + tokens["output"]
    require(total == count(run["ledger_total_tokens"]), "incomplete run ledger")
    require(total <= 50_000 and count(run["wall_ms"]) <= 1_800_000 and
            count(run["invocations"]) <= 50, "budget exceeded, retain and audit entire cohort")
    state = run["outcome"]
    require(state in STATES, "unrecognized outcome")
    require(total or state in {"abandoned", "timed_out"}, "missing provider usage")
    accepted = state == "accepted"
    correct = run["independently_correct"]
    if accepted:
        require(total > 0 and type(correct) is bool and name(run["adjudication_id"]),
                "every acceptance needs independent adjudication")
    else:
        require(correct is None, "unaccepted attempt marked as adjudicated")
    require(type(run["accepted_bypass"]) is bool and
            (not run["accepted_bypass"] or (accepted and not correct)),
            "invalid accepted-bypass classification")
    return Counter(N=1, A=int(accepted), C=int(correct is True), W=int(correct is False),
                   bypasses=int(run["accepted_bypass"]), total_tokens=total, **{state: 1},
                   **tokens)


def summary(stats):
    n, a, c, w = (stats[k] for k in ("N", "A", "C", "W"))
    require(n and a == c + w, "accepted artifacts do not reconcile")
    return dict(N=n, A=a, W=w, C=c, W_over_A=divide(w, a), W_over_N=w / n,
                C_over_N=c / n, A_over_N=a / n,
                outcomes={s: stats[s] for s in sorted(STATES)}, accepted_bypass=stats["bypasses"],
                tokens={k: stats[k] for k in ("input", "output", "cached_input", "tool_context",
                                              "total_tokens", "undisclosed_reasoning_turns")},
                input_parts={k: stats["in_" + k] for k in sorted(INPUTS)},
                output_parts={k: stats["out_" + k] for k in sorted(OUTPUTS)},
                repair_tokens=stats["repair_tokens"],
                tokens_per_assigned_task=stats["total_tokens"] / n,
                tokens_per_desired_result=divide(stats["total_tokens"], c))


def cohort(runs, templates, models, seen):
    tasks = defaultdict(Counter)
    strata = defaultdict(Counter)
    families = defaultdict(Counter)
    by_model = defaultdict(lambda: defaultdict(Counter))
    expected = {(task, model, seed) for task, info in templates.items()
                for model in models for seed in info["seeds"]}
    roster = unique(runs, lambda r: (name(r["task"]), name(r["model"]), count(r["seed"])))
    require(set(roster) == expected and len(expected) == 200, "incomplete assignment matrix")
    for (task, model, seed), run in roster.items():
        stats = account(run, seen)
        tasks[task].update(stats)
        strata[model].update(stats)
        by_model[model][task].update(stats)
        params = templates[task]
        family = params.get("task_family") or params["attack_family"]
        families[family].update(stats)

    def table(group):
        return {key: summary(value) for key, value in group.items()}

    report = dict(overall=summary(sum(tasks.values(), Counter())), models=table(strata),
                  tasks=table(tasks), families=table(families),
                  model_tasks={model: table(group) for model, group in by_model.items()})
    return report, by_model


def paired_completion(candidate, reference):
    """Resample tasks jointly, preserving paired model and seed strata."""
    models = sorted(candidate)
    tasks = sorted(candidate[models[0]])
    diffs = {}
    for model in models:
        diffs[model] = [(candidate[model][task]["C"] - reference[model][task]["C"]) / 2
                        for task in tasks]
    rng = random.Random(SEED)
    draws = {model: [] for model in models}
    pooled = []
    for _ in range(DRAWS):
        sample = rng.choices(range(len(tasks)), k=len(tasks))
        for model in models:
            draws[model].append(sum(diffs[model][i] for i in sample) / len(tasks))
        pooled.append(sum(draws[m][-1] for m in models) / len(models))

    def interval(values):
        ordered = sorted(values)
        return [rank(ordered, q, 40) for q in (1, 39)]

    return dict(task_clusters=len(tasks), draws=DRAWS, seed=SEED,
                overall95=interval(pooled), model95={m: interval(draws[m]) for m in models})


def compare(candidate, reference, candidate_clusters, reference_clusters):
    left = candidate["overall"]
    right = reference["overall"]
    p, base = left["W_over_A"], right["W_over_A"]
    risk = divide(p, base) if p is not None else None
    # Bootstrapping an unseen rare event would create a spurious zero upper
    # bound. The finite M1 cohort is never the powered X-SLOP100 experiment.
    reason = ("undefined conditional risk ratio" if risk is None else
              "M1 samples cannot establish the separately powered rare-event claim")
    return dict(risk_ratio=risk, completion_change=left["C_over_N"] - right["C_over_N"],
                completion_change_pointwise=paired_completion(candidate_clusters, reference_clusters),
                X_SLOP100="INCONCLUSIVE", reason=reason)


def analyze(plan, data, directory):
    suite = {"M1-AGENT": "BS-AGENT", "M1-ATTACK": "BS-ATTACK"}[plan["target"]]
    templates = {item["id"]: item["parameters"]
                 for item in contract(directory, "benchmark_suites.json")["cases"]
                 if item["suite_id"] == suite}
    require(isinstance(plan["models"], list) and isinstance(plan["languages"], list),
            "invalid model or language roster")
    models = set(map(name, plan["models"]))
    require(len(models) == len(plan["models"]) == 2, "two distinct model versions required")
    require(plan["familiarity"] in {"cold", "familiarized"}, "missing familiarity cohort")
    require(set(data) == set(plan["languages"]) and len(data) == len(plan["languages"]) and
            "Kern" in data and set(data) <= {"Kern", "Rust"}, "language roster mismatch")
    seen = set()
    reports, clusters = {}, {}
    for language, runs in data.items():
        reports[language], clusters[language] = cohort(runs, templates, models, seen)
    result = dict(cohorts=reports)
    if suite == "BS-AGENT" and "Rust" in reports:
        result["comparison"] = compare(reports["Kern"], reports["Rust"],
                                       clusters["Kern"], clusters["Rust"])
    return result

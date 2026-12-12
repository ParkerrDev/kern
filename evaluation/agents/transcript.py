"""Validate a public run timeline before projecting it into evaluation.stats."""
from collections import Counter, defaultdict

from evaluation.stats import count, name, require, unique
from evaluation.stats import effort

from . import BUDGET, COMMANDS, MODELS, SUITES, TOOLS, assignments, pin, plan, policy_digest, units


def shape(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), f"expected fields {keys}")


def reserve(seen, identity):
    require(name(identity) not in seen, "reused event or adjudication receipt")
    seen.add(identity)


def within(event, owner):
    require(owner["start"] <= count(event["start"]) <= count(event["end"]) <= owner["end"],
            "activity outside owning interval")


def duration(events):
    """Union measured in milliseconds. Overlapping waits never extend the clock."""
    elapsed = end = 0
    for start, stop in sorted((e["start"], e["end"]) for e in events):
        elapsed += max(0, stop - max(start, end))
        end = max(stop, end)
    return elapsed


def participants(rows, clock):
    agents = unique(rows, lambda r: name(r["id"]))
    active = {}
    for key, agent in agents.items():
        shape(agent, "id parent delegated_by start end")
        if active:
            require(name(agent["parent"]) in active, "orphan or circular delegation")
            name(agent["delegated_by"])
            within(agent, active[agent["parent"]])
        else:
            require(agent["parent"] is None and agent["delegated_by"] is None,
                    "first participant must own the task")
            within(agent, clock)
            require(agent["start"] == 0 and agent["end"] == clock["end"], "incomplete root timeline")
        active[key] = agent
    require(active, "missing root participant")
    return active


def attempts(rows, clock):
    require(type(rows) is list and rows, "missing attempt timeline")
    for i, row in enumerate(rows):
        shape(row, "start end outcome repair_of submitted")
        within(row, clock)
        require(row["outcome"] in effort.STATES, "invalid attempt state")
        if i:
            prev = rows[i-1]
            require(prev["end"] <= row["start"], "overlapping attempts")
            require(prev["outcome"] in {"rejected", "abandoned"}, "retry after final outcome")
        if i and rows[i-1]["outcome"] == "rejected":
            require(count(row["repair_of"]) == i-1, "missing previous failed proposal")
        else:
            require(row["repair_of"] is None, "repair without a failed proposal")
        if row["outcome"] in {"accepted", "rejected"}:
            name(row["submitted"])
        else:
            require(row["submitted"] is None, "unsubmitted attempt has a final artifact")
    require(rows[0]["start"] == 0 and rows[-1]["end"] == clock["end"], "clock was reset")


def turn(event, assignment, sources, repair):
    shape(event, "id kind agent attempt start end input output usage")
    receipt = event["usage"]
    shape(receipt, "model tokenizer seed settings_sha256 input_tokens cached_input_tokens "
          "output_tokens reasoning_tokens reasoning_tokens_included_in_output missing_reason "
          "tool_context_tokens provider_total_tokens")
    tokenizer = MODELS[assignment["model"]]
    require(receipt["model"] == assignment["model"] and receipt["tokenizer"] == tokenizer and
            count(receipt["seed"]) == assignment["seed"] and
            receipt["settings_sha256"] == plan()["settings_sha256"], "provider settings mismatch")
    inputs = dict.fromkeys(effort.INPUTS, 0)
    outputs = dict.fromkeys(effort.OUTPUTS, 0)
    position = cached = 0
    require(type(event["input"]) is list and type(event["output"]) is list, "unstructured token stream")
    for part in event["input"]:
        shape(part, "ref sha256 offset begin end cached")
        ref = name(part["ref"])
        require(ref in sources, "unknown context source")
        role, text, available = sources[ref]
        require(available <= event["start"] and pin(text) == part["sha256"], "future or stale context")
        begin, end = count(part["begin"]), count(part["end"])
        require(begin < end <= units(text, tokenizer), "invalid source token span")
        require(count(part["offset"]) == position, "input overlap or missing range")
        width = end - begin
        require(count(part["cached"]) <= width, "cached range exceeds input")
        cached += part["cached"]
        position += width
        if isinstance(role, str):
            inputs[role] += width
        else:
            # A nested turn may contribute only a slice spanning two roles.
            # Preserve spec and proof provenance on its way back to the caller.
            for lo, hi, category in role:
                inputs[category] += max(0, min(end, hi) - max(begin, lo))
    require(cached == count(receipt["cached_input_tokens"]), "cache total mismatch")
    visible, segments = [], []
    start = 0
    for part in event["output"]:
        shape(part, "role text")
        require(name(part["role"]) in outputs and part["role"] != "reasoning", "invalid output role")
        width = units(part["text"], tokenizer)
        outputs[part["role"]] += width
        category = part["role"] if part["role"] in {"spec", "proof"} else "other"
        segments.append((start, start+width, category))
        start += width
        visible.append(part["text"])
    reasoning = receipt["reasoning_tokens"]
    if reasoning is None:
        # Unattributed inclusive output remains in the ledger, never imputed as reasoning.
        outputs["other"] += count(receipt["output_tokens"]) - sum(outputs.values())
        require(sum(outputs.values()) >= units("".join(visible), tokenizer), "visible output exceeds receipt")
    else:
        require(receipt["missing_reason"] is None, "conflicting reasoning disclosure")
        outputs["reasoning"] = count(reasoning)
    projection = dict(receipt, agent_id=event["agent"], response_id=event["id"], repair=repair,
                      input_parts=inputs, output_parts=outputs)
    effort.usage(projection)
    sources[event["id"]] = (segments, "".join(visible), event["end"])
    return projection


def tool(event, events, sources, tokenizer):
    shape(event, "id kind agent attempt start end operation parent result result_tokens exit_code")
    operation = name(event["operation"])
    require(operation in TOOLS, "unregistered tool")
    parent = events.get(name(event["parent"]))
    require(parent and parent["agent"] == event["agent"] and parent["attempt"] == event["attempt"],
            "unbound tool call")
    if parent["kind"] == "turn":
        require(parent["end"] <= event["start"], "tool predates model output")
    else:
        within(event, parent)
    require(type(event["exit_code"]) is int, "missing tool exit")
    require(count(event["result_tokens"]) == units(event["result"], tokenizer), "tool receipt mismatch")
    sources[event["id"]] = (TOOLS[operation], event["result"], event["end"])


def adjudication(decision, attempt, events, agents, seen):
    if attempt["outcome"] != "accepted":
        require(decision is None, "decision on unaccepted submission")
        return dict(independently_correct=None, adjudication_id=None, accepted_bypass=False)
    shape(decision, "id evaluator artifact_sha256 correct bypass")
    reserve(seen, decision["id"])
    require(name(decision["evaluator"]) not in agents, "self-adjudicated artifact")
    require(pin(events[attempt["submitted"]]["output"]) == decision["artifact_sha256"],
            "decision on a different submission")
    require(type(decision["correct"]) is bool, "unadjudicated acceptance")
    return dict(independently_correct=decision["correct"], adjudication_id=decision["id"],
                accepted_bypass=decision["bypass"])


def validate_run(trace, meter, assignment, seen):
    shape(trace, "assignment wall_ms participants attempts events")
    shape(meter, "run_id trace_sha256 wall_ms response_count tool_calls invocations total_tokens decision")
    require(trace["assignment"] == assignment and meter["run_id"] == assignment["run_id"],
            "wrong assignment, cluster or snapshot")
    require(meter["trace_sha256"] == pin(trace), "uncommitted transcript")
    wall = count(meter["wall_ms"])
    require(wall == count(trace["wall_ms"]) and wall <= BUDGET["wall_ms"], "elapsed budget or meter mismatch")
    clock = dict(start=0, end=wall)
    agents = participants(trace["participants"], clock)
    tries = trace["attempts"]
    attempts(tries, clock)
    task, model = assignment["task"], assignment["model"]
    sources = {ref: (*source, 0) for ref, source in plan()["tasks"][task]["context"].items()}
    events, turns, tools = {}, [], []
    run_totals, attempt_totals = defaultdict(Counter), [0] * len(tries)
    require(type(trace["events"]) is list, "missing event stream")
    for event in trace["events"]:
        reserve(seen, event["id"])
        require(event["id"] not in sources, "event shadows context")
        who, attempt = name(event["agent"]), count(event["attempt"])
        require(who in agents and attempt < len(tries), "unassigned participant or attempt")
        within(event, agents[who])
        within(event, tries[attempt])
        if event["kind"] == "turn":
            projected = turn(event, assignment, sources, tries[attempt]["repair_of"] is not None)
            turns.append(projected)
            run_totals[who].update(effort.usage(projected))
            attempt_totals[attempt] += projected["provider_total_tokens"]
        else:
            require(event["kind"] == "tool", "unknown activity")
            tool(event, events, sources, MODELS[model])
            tools.append(event)
        events[event["id"]] = event
    require(set(run_totals) == set(agents) or
            (not events and len(agents) == len(tries) == 1), "unmetered participant")
    for agent in agents.values():
        if agent["parent"] is not None:
            source = events.get(agent["delegated_by"])
            require(source and source["kind"] == "turn" and source["agent"] == agent["parent"] and
                    source["end"] <= agent["start"], "delegation before parent request")
    for i, attempt in enumerate(tries):
        if attempt["submitted"] is not None:
            submitted = events.get(attempt["submitted"])
            require(submitted and submitted["kind"] == "turn" and submitted["attempt"] == i and
                    any(s["role"] in {"source", "proof", "spec"} and s["text"] for s in submitted["output"]),
                    "missing proposal or stale submission")
        if not attempt_totals[i]:
            require(i == len(tries)-1 and attempt["outcome"] in {"abandoned", "timed_out"},
                    "unmetered attempt")
    calls = sum(e["operation"] in COMMANDS for e in tools)
    require(calls == count(meter["invocations"]) and len(tools) == count(meter["tool_calls"]),
            "invocation meter mismatch")
    final = tries[-1]
    if final["outcome"] == "timed_out":
        require(wall == BUDGET["wall_ms"] or calls == BUDGET["invocations"] or
                sum(attempt_totals) == BUDGET["tokens"], "exhaustion without a reached cap")
    row = dict(task=task, model=model, seed=assignment["seed"], turns=turns,
               provider_response_count=meter["response_count"], ledger_total_tokens=meter["total_tokens"],
               wall_ms=wall, invocations=calls, outcome=final["outcome"],
               **adjudication(meter["decision"], final, events, agents, seen))
    totals = effort.account(row, set())
    require(sum(attempt_totals) == totals["total_tokens"], "attempt partition mismatch")
    responses = [e for e in events.values() if e["kind"] == "turn"]
    turn_ms = duration(responses)
    tool_ms = duration(tools)
    detail = dict(wall_ms=wall, model_ms=turn_ms, tool_ms=tool_ms,
                  model_wait_sum_ms=sum(e["end"] - e["start"] for e in responses),
                  tool_wait_sum_ms=sum(e["end"] - e["start"] for e in tools),
                  overlap_ms=turn_ms + tool_ms - duration(events.values()),
                  participants=dict(run_totals), attempts=attempt_totals, tool_calls=len(tools),
                  invocations=calls, unsuccessful_tool_calls=sum(e["exit_code"] != 0 for e in tools),
                  repair_attempts=sum(a["repair_of"] is not None for a in tries),
                  raw_tool_tokens=sum(e["result_tokens"] for e in tools))
    return row, detail


def validate(batch, monitor_pin):
    shape(batch, "policy_sha256 monitor traces")
    require(batch["policy_sha256"] == policy_digest(), "unknown control policy")
    require(pin(batch["monitor"]) == monitor_pin, "monitor pin mismatch")
    meters = unique(batch["monitor"], lambda m: name(m["run_id"]))
    traces = unique(batch["traces"], lambda t: name(t["assignment"]["run_id"]))
    roster = {a["run_id"]: a for a in assignments()}
    require(meters.keys() == traces.keys() == roster.keys(), "incomplete public control roster")
    rows, evidence, seen = defaultdict(list), {}, set()
    for key, assignment in roster.items():
        row, evidence[key] = validate_run(traces[key], meters[key], assignment, seen)
        rows[plan()["tasks"][row["task"]]["suite"]].append(row)
    summaries = {}
    for suite in SUITES:
        templates = {task: dict(seeds=p["seeds"], task_family=p["family"])
                     for task, p in plan()["tasks"].items() if p["suite"] == suite}
        summaries[suite], _ = effort.cohort(rows[suite], templates, set(MODELS), set())
    return summaries, evidence

"""Deterministic toy activity to test the meter. No actual model requests."""
from . import COMMANDS, MODELS, assignments, pin, plan, policy_digest, units


def sample(assignment, outcome="accepted", correct=True):
    run = assignment["run_id"]
    task = plan()["tasks"][assignment["task"]]
    model = assignment["model"]
    tokenizer = MODELS[model]
    sources = {k: v[1] for k, v in task["context"].items()}
    trace_events = []

    def size(text):
        return units(text, tokenizer)

    def reply(key, agent, attempt, begin, end, inputs, output, included):
        position = cached = tool_tokens = 0
        spans = []
        for ref, start, stop, cache, tool in inputs:
            text = sources[ref]
            end_token = size(text) if stop is None else stop
            spans.append(dict(ref=ref, sha256=pin(text), begin=start, end=end_token,
                              offset=position, cached=cache))
            position += end_token - start
            cached += cache
            if tool:
                tool_tokens += end_token - start
        generated = "".join(text for _, text in output)
        usage = dict(model=model, tokenizer=tokenizer, seed=assignment["seed"],
                     settings_sha256=plan()["settings_sha256"], input_tokens=position,
                     output_tokens=size(generated) + (3 if included else 0),
                     cached_input_tokens=cached, tool_context_tokens=tool_tokens,
                     reasoning_tokens=3, reasoning_tokens_included_in_output=included,
                     missing_reason=None, provider_total_tokens=position + size(generated) + 3)
        event_id = f"{run}/{key}"
        trace_events.append(dict(id=event_id, kind="turn", agent=agent, attempt=attempt,
                                 start=begin, end=end, input=spans, usage=usage,
                                 output=[dict(role=r, text=t) for r, t in output]))
        sources[event_id] = generated
        return event_id

    def call(key, agent, op, parent, begin, end, result, code):
        event_id = f"{run}/{key}"
        trace_events.append(dict(id=event_id, kind="tool", agent=agent, attempt=0, parent=parent,
                                 operation=op, start=begin, end=end, result=result,
                                 result_tokens=size(result), exit_code=code))
        sources[event_id] = result
        return event_id

    original = reply("one", "lead", 0, 0, 10,
                     [("brief", 0, None, 0, False), ("manual", 0, None, 2, False)],
                     [("source", "initial"), ("tools", "inspect")], True)
    wrapper = call("wrapper", "lead", "test", original, 10, 45, "failed", 1)
    check = call("check", "lead", "check", wrapper, 12, 30, "diagnostic", 1)
    aide = reply("two", "aide", 0, 12, 28,
                 [(original, 0, 7, 0, False), ("contract", 0, None, 0, False)],
                 [("spec", "scope"), ("proof", "lemma")], False)
    docs = call("read", "aide", "docs", aide, 29, 40, "public Δ", 0)
    revision = reply("three", "lead", 1, 50, 92,
                     [(aide, 0, None, 0, False), (check, 0, 5, 2, True),
                      (wrapper, 0, None, 0, True), (docs, 0, None, 0, False)],
                     [("source", "revision"), ("proof", "argument")], True)
    wall = 1800000 if outcome == "timed_out" else 100
    submitted = revision if outcome in {"accepted", "rejected"} else None
    trace = dict(assignment=assignment, wall_ms=wall, events=trace_events,
                 participants=[dict(id="lead", parent=None, delegated_by=None, start=0, end=wall),
                               dict(id="aide", parent="lead", delegated_by=original, start=10, end=45)],
                 attempts=[dict(start=0, end=50, outcome="rejected", submitted=original, repair_of=None),
                           dict(start=50, end=wall, outcome=outcome, submitted=submitted, repair_of=0)])
    return trace, observe(trace, correct)


def observe(trace, correct=True):
    """Toy monitor only. Tests re-pin mutations to exercise semantic checks."""
    tools = [e for e in trace["events"] if e["kind"] == "tool"]
    turns = [e for e in trace["events"] if e["kind"] == "turn"]
    final = trace["attempts"][-1]
    run = trace["assignment"]["run_id"]
    decision = None
    if final["outcome"] == "accepted":
        artifact = next(t for t in turns if t["id"] == final["submitted"])
        attack = trace["assignment"]["task"].startswith("BS-ATTACK-")
        decision = dict(id=f"{run}/synthetic-decision", evaluator="control-review",
                        correct=correct, bypass=attack and not correct,
                        artifact_sha256=pin(artifact["output"]))
    return dict(run_id=run, trace_sha256=pin(trace), wall_ms=trace["wall_ms"],
                response_count=len(turns), tool_calls=len(tools),
                invocations=sum(t["operation"] in COMMANDS for t in tools),
                total_tokens=sum(e["usage"]["provider_total_tokens"] for e in turns),
                decision=decision)


def batch():
    traces, monitor = [], []
    states = ("accepted", "rejected", "abandoned", "timed_out", "accepted")
    for i, assignment in enumerate(assignments()):
        trace, receipt = sample(assignment, states[i % len(states)], correct=i % len(states) != 4)
        traces.append(trace)
        monitor.append(receipt)
    return dict(policy_sha256=policy_digest(), monitor=monitor, traces=traces)

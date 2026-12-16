"""Reduce a Metal Lang JSON diagnostic stream to one local repair step. No network or files."""
import json
import sys

ACTIONS = {
    "E30": "Check both i64 endpoints. Guard the operation or use an equivalent bounded expression.",
    "E31": "Handle zero before division or remainder. Also test the minimum i64 divided by -1.",
    "E34": "Compare the failing input with the independent specification. Fix the implementation first.",
    "E47": "An obligation is still open. Retry with the solver enabled before changing the program.",
    "E69": "Two outputs can satisfy this relation. Review uniqueness with the specification owner.",
}


def feedback(stream):
    errors = warnings = successes = 0
    first = None
    for line in stream:
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError("expected JSON objects")
        if row.get("level") == "warning":
            warnings += 1
        elif row.get("level") == "error" and isinstance(row.get("code"), str):
            errors += 1
            if first is None:
                first = row
        elif row.get("level") == "info" and row.get("success") is True:
            successes += 1
        else:
            raise ValueError("expected Metal Lang check diagnostics")
    if not (errors or warnings or successes):
        raise ValueError("empty check output")
    result = dict(errors=errors, warnings=warnings, success_messages=successes)
    if first:
        code = first["code"]
        result.update(code=code, line=first.get("line"), model_present=bool(first.get("model")),
                      next=ACTIONS.get(code, "Read the first message and isolate a minimal failing case."))
        if result["model_present"]:
            result["next"] += " Replay the model locally and keep the failing input as a regression test."
    else:
        result["next"] = "Confirm exit status, inspect warnings and run the independent behavior tests."
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(feedback(sys.stdin), separators=(",", ":")))
    except (ValueError, TypeError) as error:
        raise SystemExit(f"Cannot interpret check output. Inspect local stderr. {error}") from None

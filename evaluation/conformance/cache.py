"""Public multi-request proof controls. No acceptance or compiler-supplied oracle."""
from dataclasses import dataclass
import json
import struct

from . import Witness, literal, number
from evaluation.contract import digest, require


@dataclass(frozen=True)
class Session(Witness):
    prior: str = ""
    expect: str = ""


def cases(seed):
    for index, salt in enumerate(literal(seed, "proof-changes", 24)):
        cap = 2 + index*1000 + abs(salt) % 990
        entry = f"fn main(x) = min(x,{cap})\n"
        goal = f"law upper(x) = main(x) <= {cap}\n"
        prior = entry + goal
        code, flags = "E34", ()
        kind = index // 3
        if kind == 0:
            rule, bad = "implementation", entry.replace(str(cap), str(cap+1)) + goal
        elif kind == 1:
            rule, bad = "law", entry + goal.replace("<=", "<")
        elif kind == 2:
            rule, code = "impossibility", "E35"
            prior = entry + f"never above(x) = main(x) > {cap}\n"
            bad = prior.replace(" > ", " >= ")
        elif kind == 3:
            rule = "transitive-definition"
            prior = (entry + f"def threshold()={cap}\n" + "def valid(x:int):bool=x<=threshold()\n"
                     "law bounded(x)=valid(main(x))\n")
            bad = prior.replace(f"threshold()={cap}", f"threshold()={cap-1}")
        elif kind == 4:
            rule, code = "postcondition", "E33"
            prior = entry.replace(" = ", f" ens out <= {cap} = ")
            bad = prior.replace("<=", "<")
        elif kind == 5:
            rule, code = "empty-domain", "E37"
            prior = entry + goal.replace(" = ", f" req x >= {cap} = ")
            bad = prior.replace(f"x >= {cap}", f"x >= {cap} && x < {cap}")
        elif kind == 6:
            rule, code = "solver-policy", "E47"
            flags, bad = ("--no-solver",), prior
        else:
            rule, code = "local-proof", "E36"
            prior = f"fn main(x) = {{ prove min(x,{cap}) <= {cap}; min(x,{cap}) }}\n"
            bad = prior.replace("<=", "<")
        # Identical bytes at a different pathname can hit. We deliberately
        # invalidate harmless comment edits and additional valid claims.
        extra = ("", "# reviewed\n", "law refl(x:int) = x+0 == x\n")[index % 3]
        runs = tuple(number(min(n, cap), n) for n in (-1, cap, cap+1))
        yield (rule, Session(prior+extra, runs=runs, prior=prior, expect="miss" if extra else "hit"),
               Session(bad, flags, diagnostic=code, prior=prior, expect="rejected"))


def frame(*args):
    body = b"".join(arg.encode("utf-8") + b"\0" for arg in args)
    return struct.pack("<I", len(body)) + body


def requests(recipe, arch):
    options = ("--target", arch)
    return (frame("check", "prior.kn", *options) +
            frame("check", "prior.kn", *options) +
            frame("build", "case.kn", *options, *recipe["flags"], "-o", "program"))


def expected_rows(recipe):
    # One refutation for the claim, plus a range check for a mathematical
    # call to main and a consistency query for an explicit precondition.
    n = {"postcondition": 1, "local-proof": 1, "empty-domain": 3}.get(recipe["rule"], 2)
    rejected = recipe["expect"] == "rejected"
    last = 0 if rejected else n + int("law refl(" in recipe["source"])
    return [dict(status=0, proof="miss", queries=n), dict(status=0, proof="hit", queries=n),
            dict(status=int(rejected), proof=recipe["expect"], queries=last)]


def decode(recipe, env, step):
    """Check the complete protocol before interpreting the build result."""
    require(step["command"] == [env["compiler"], "session"] and step["status"] == 0
            and step["stdin_hex"] == requests(recipe, env["target"]).hex()
            and step["prior_sha256"] == digest(recipe["prior"].encode())
            and step["source_sha256"] == digest(recipe["source"].encode()), "wrong session inputs")
    raw = bytes.fromhex(step["stdout_hex"])
    rows = [json.loads(line) for line in raw.splitlines()]
    expected = expected_rows(recipe)
    require(raw == b"".join(json.dumps(r, separators=(",", ":")).encode()+b"\n" for r in expected),
            "wrong or noncanonical session output")
    result = rows[-1]["status"], b"", bytes.fromhex(step["stderr_hex"])
    return result, rows


FAMILIES = {"cache_invalidation": cases}

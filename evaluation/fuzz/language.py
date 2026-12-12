"""Grammar, arithmetic and integrity oracles. Never execute generated inputs."""
import hashlib
import json
import random
import subprocess


MAX = 2**63 - 1
MIN = -2**63
FRONTEND = "compiler_frontend"
PROOF = "proof_checker"
DECODER = "cache_artifact_decoder"


def frontend(rng, index):
    # Mutate a typed expression while retaining its independent acceptance prediction.
    name = f"v{rng.getrandbits(32)}"
    v = rng.choice([0, MAX, MIN + 1, rng.randint(-100000, 100000)])
    expr = name
    for _ in range(rng.randint(1, 10)):
        expr = rng.choice([f"({expr})", f"if {name}<{v} {{ {expr} }} else {{ {name} }}",
                           f"{{ let a{_}={expr}; a{_} }}"])
    head = f"fn main({name})="
    body = head + expr
    count = rng.randint(1, 24)
    space = rng.choice(["\t", "\n", "  ", "  # gap\n", " // trivia\n"])
    cases = [
        ("group", body, None),
        ("comments", body.replace(" ", space), None),
        ("conditional", head + f"if {name}==0 {{ {expr} }} else {{ {v} }}", None),
        ("balanced", head + "(" * count + expr + ")" * count, None),
        ("unbalanced", head + "(" * count + expr + ")" * (count - 1), "E02"),
        ("undeclared", head + name + "z", "E17"),
        ("unused", head + f"{{ let ignored={v}; {expr} }}", "E16"),
        ("shadow", head + f"{{ let {name}={v}; {expr} }}", "E15"),
        ("return-type", body + " == 0", "E12"),
        ("literal-limit", head + str(MAX + rng.randint(1, 100000)), "E13"),
        ("duplicate", body + "\n" + body, "E15"),
        ("truncated-branch", head + f"if {name}==0 {{ {expr} }}", "E02"),
        ("trailing-token", body + "\n" + rng.choice(["\0", "@", "?", "!", "todo"]), "E25"),
        ("bool-operand", head + "!" + name, "E11"),
    ]
    return cases[index % len(cases)]


def proof(rng, index):
    a, b = rng.randint(1, 10000), rng.randint(1, 10000)
    k = rng.choice([MIN + a, -b, 0, b, MAX - a])
    # A failed inequality at the endpoint supplies a concrete mathematical counterexample.
    near = rng.choice([-1, 0, 1])
    valid = index % 2 == 0
    groups = [
        ("translate", f"law shift(x:int)=x+{a}>=x+{a + near}", None if near <= 0 else "E34"),
        ("nonnegative", f"law bound(n:nat)=n+{b}>={b + near}", None if near <= 0 else "E34"),
        ("unreachable", f"never zero(x:int)=x+{a}<x+{a + near}", None if near <= 0 else "E35"),
        ("point-exclusion", f"never hit(x:int)=x=={k} && x!={k if valid else k+1}",
         None if valid else "E35"),
        ("overflow", f"fn main(x)=if x<={MAX-a+near} {{ x+{a} }} else {{ x }}",
         None if near <= 0 else "E30"),
        ("postcondition", f"fn main(x) ens out==x+{0 if valid else a} = x",
         None if valid else "E33"),
        ("call", f"fn use(x) req x>={k} = x\nfn main(y)=if y>={k+near} {{ use(y) }} else {{ y }}",
         None if near >= 0 else "E32"),
        ("local", f"fn main(x)={{ prove x+{a}>=x+{a+near}; x }}",
         None if near <= 0 else "E36"),
        ("square", f"def f(x:int)=x-{a}\nlaw square(x:int)=f(x)*f(x)>={0 if valid else 1}",
         None if valid else "E34"),
        ("subtraction", f"fn main(x)=if x>={MIN+a+near} {{ x-{a} }} else {{ x }}",
         None if near >= 0 else "E30"),
    ]
    return groups[(index // 2) % len(groups)]


def case(target, seed, index):
    rng = random.Random(f"kv1/{seed}/{target}/{index}")
    if target == DECODER:
        kind = ("healthy", "flip", "short", "trailer", "insert", "length", "truncate", "crc")[index % 8]
        return dict(category=kind, tool=rng.choice(["lgrep", "lls", "lfind"]),
                    random=rng.getrandbits(64), byte=rng.randrange(256), target=target)
    category, source, code = {PROOF: proof, FRONTEND: frontend}[target](rng, index)
    return dict(category=category, source=source + "\n", code=code, target=target)


def artifact(recipe, binaries):
    data = bytearray(binaries[recipe["tool"]].read_bytes())
    if not (184 <= len(data) <= 1048576 and data[:4] == b"\x7fELF" and data[-8:-4] == b"KRN1"):
        raise ValueError("expected sealed utility image")
    n = recipe["random"]
    bit = 1 << (recipe["byte"] % 8)
    match recipe["category"]:
        case "healthy":
            pass
        case "flip":
            data[n % len(data)] ^= bit
        case "short":
            del data[n % 184:]
        case "trailer":
            data[-8 + n % 4] ^= bit
        case "insert":
            data.insert(n % len(data), recipe["byte"])
        case "length":
            data[96 + n % 16] ^= bit
        case "truncate":
            del data[n % len(data):]
        case "crc":
            data[-4 + n % 4] ^= bit
        case _:
            raise ValueError("unknown mutation")
    return data


def run(recipe, binaries, work):
    if recipe["target"] == DECODER:
        data = artifact(recipe, binaries)
        code = None if recipe["category"] == "healthy" else "E48"
        action, filename = "audit", "input.bin"
    else:
        data = recipe["source"].encode()
        code = recipe["code"]
        action, filename = "check", "input.kn"
    if len(data) > 1048576:
        raise ValueError("outside the input budget")
    (work / filename).write_bytes(data)
    result = subprocess.run([binaries["kern"], "--json", action, filename], cwd=work,
                            env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, capture_output=True, timeout=8)
    try:
        msg = json.loads(result.stderr)
    except (ValueError, UnicodeError):
        msg = None
    expected = {"exit": int(bool(code)), "code": code, "action": action, "stdout": ""}
    ok = isinstance(msg, dict) and not result.stdout and result.returncode == expected["exit"]
    if code:
        ok = ok and msg.get("level") == "error" and msg.get("code") == code and msg.get("path") == filename
    else:
        ok = ok and msg == {"level": "info", "action": action,
                            "success" if action == "check" else "crc32c": True}
    return dict(matched=bool(ok), category=recipe["category"], input_bytes=len(data),
                expected=expected, input_sha256=hashlib.sha256(data).hexdigest(),
                observed={"exit": result.returncode, "stdout": result.stdout.hex(),
                          "stderr": result.stderr.hex()}, signal=max(0, -result.returncode))

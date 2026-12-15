"""Reproduce the initial single-order Node check without host observations."""
import json

from bench import measure
import rolling_runs as b

NAMES = ("Prior",*b.probes.PROBES,"Zig","C")
ROWS = 1048579


def pilot(word):
    folder = b.HERE/word
    files = {}
    for name in NAMES:
        path = folder/(name+".wasm")
        files[name] = dict(wasm=b.r.encoded(path.read_bytes()),base=131072 if name in b.PEERS else 0,
                           exports=b.symbols(name,{}))
    payload = dict(files=files,arity=dict.fromkeys(b.KEYS,b.WIDTHS[word]),rows=ROWS,passes=1,
                   reverse=False,orders=b.r.orders(NAMES,False))
    result = measure("node",payload,"rolling.js")
    (folder/"pilot.json").write_text(json.dumps(result))


if __name__=="__main__":
    for word in b.WIDTHS:
        pilot(word)

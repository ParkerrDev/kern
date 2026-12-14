"""Extract the Arabic block and Unicode mirror targets. See NOTICE."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys

from rune.linebreak.generate import pages


def generate(exe, version):
    data = run([exe, "--data"], check=True, capture_output=True, timeout=30).stdout
    digests = {17: "053446adc46e08fdac1c147cc898c00f960c7bfd2a49269646de51a028a2f4a4",
               18: "83ef5e601ac47b491e32be23353ab970a267aab872b6f617778a0fbc1146fd67"}
    if sha256(data).hexdigest() != digests[version]:
        raise ValueError("unreviewed joining or mirroring properties")
    mirrors, joining = {}, {}
    for line in data.splitlines():
        kind, key, target = line.split()
        (mirrors if kind == b"m" else joining)[int(key)] = int(target)
    assert joining[8204] == 0 and joining[8205] == 3
    assert all(not target or mirrors[target] == cp for cp, target in mirrors.items())
    # Keep only common targets. A font may lack any of these scalars.
    if version == 18:
        mirrors[8733] = 0
        for c in (11874, 11875, 118493, 118494, 118495, 121603, 121604, 121605,
                  121606, 121607, 121608, 121609, 121616, 121623, 121624, 121627):
            del mirrors[c]
    assert len(mirrors) == 554
    return "\n".join(["# Unicode properties from generate.py. See NOTICE.",
                      *pages("rt_join", [joining[i] for i in range(1536, 1792)]),
                      *pages("rt_mirror", [c*2097152+m for c, m in sorted(mirrors.items())]), ""])


if __name__ == "__main__":
    probe, version, dest = sys.argv[1:]
    Path(dest).write_text(generate(probe, int(version)))

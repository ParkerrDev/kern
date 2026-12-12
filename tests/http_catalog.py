"""Run the public HTTP recipes with short-lived local PKI. No scores."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def isolated_link(output, tail, ordinal, delay):
    # The host network is never reconfigured. Only the new namespace
    # has the link named here, and it disappears when this job exits.
    name = f"BS-HTTP-{ordinal:04d}"
    if not all(shutil.which(tool) for tool in ("unshare", "ip", "tc")):
        reason = "requires unshare, ip and tc"
    else:
        command = ["unshare", "--user", "--map-current-user", "--net", "--keep-caps",
                   "sh", "-ec", """
            test "$(readlink /proc/self/ns/net)" != "$1"
            ip link set lo up
            if [ "$2" != 0 ]; then
                tc qdisc add dev lo root netem delay "$2"ms seed 5003
            fi
            shift 2
            exec "$@"
        """, "local-link", os.readlink("/proc/self/ns/net"), str(delay), *tail, "--case", name]
        result = subprocess.run(command, capture_output=True, timeout=120)
        if result.stdout:
            output.write(result.stdout)
            return result.returncode
        if result.returncode != 0:
            print(result.stderr.decode(errors="replace"), file=sys.stderr)
        reason = "isolated setup unavailable or runner failed before a receipt"
    output.write((json.dumps(dict(id=name, status="BLOCKED", reason=reason)) + "\n").encode())
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="kern-loopback-") as tmp:
        key, cert = Path(tmp) / "key", Path(tmp) / "cert"
        base = ["openssl", "req", "-x509", "-sha256", "-subj", "/CN=localhost",
                "-addext", "subjectAltName=IP:127.0.0.1"]
        subprocess.run([*base, "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
                        "-noenc", "-days", "2", "-keyout", key, "-out", cert], check=True)
        subprocess.run([*base, "-key", key, "-not_before", "20190101000000Z",
                        "-not_after", "20200101000000Z", "-out", cert.with_suffix(".expired.pem")],
                       check=True)
        command = [sys.executable, "evaluation/fixtures/cli.py", "evaluation/catalog/benchmark_suites.json",
                   "--binary", args.binary, "--cert", cert, "--key", key]
        links = {41: 0, 48: 5, 49: 50}
        ordinary = [arg for i in range(1, 50) if i not in links for arg in ("--case", f"BS-HTTP-{i:04d}")]
        with args.output.open("xb") as output:
            status = subprocess.run(command + ordinary, stdout=output, timeout=600).returncode
            for ordinal, delay in links.items():
                status |= isolated_link(output, command, ordinal, delay)
    rows = list(map(json.loads, args.output.read_bytes().splitlines()))
    if len(rows) != 49 or len({r["id"] for r in rows}) != 49:
        raise RuntimeError("incomplete HTTP catalog execution")
    print(Counter(r.get("status", "matched" if r.get("matched") else "mismatch") for r in rows))
    for row in rows:
        if not row.get("matched"):
            print(row["id"], row.get("reason", (row.get("exit"), row.get("expected_exit"))))
    return int(bool(status or not all(r.get("matched") is True for r in rows)))


if __name__ == "__main__":
    raise SystemExit(main())

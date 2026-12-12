"""Public leaf trust, IP identity, downgrade and bad CA checks. Localhost only."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="kern-identity-") as temp:
        cert, key = Path(temp) / "cert", Path(temp) / "key"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                        "ec_paramgen_curve:prime256v1", "-sha256", "-noenc", "-days", "2",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", key, "-out", cert], check=True, capture_output=True)
        catalog = Path("evaluation/catalog/benchmark_suites.json")
        chosen = {"custom_ca", "wrong_hostname", "bad_certificate", "https_to_http_downgrade"}
        cases = [case for case in json.loads(catalog.read_bytes())["cases"]
                 if case["suite_id"] == "BS-HTTP" and case["parameters"].get("scenario") in chosen]
        if {case["parameters"]["scenario"] for case in cases} != chosen:
            raise RuntimeError("missing identity cases")
        cmd = [sys.executable, "evaluation/fixtures/cli.py", catalog, "--binary", args.binary,
               "--cert", cert, "--key", key]
        for case in cases:
            cmd.extend(["--case", case["id"]])
        subprocess.run(cmd, check=True, timeout=60)


if __name__ == "__main__":
    main()

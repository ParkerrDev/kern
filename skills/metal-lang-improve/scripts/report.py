"""Preview a curated Metal Lang report, or submit it once through GitHub CLI."""

import argparse
import json
import re
import subprocess
import sys

REPO = "repos/ParkerrDev/metal-lang"
SHA = r"[0-9a-f]{40}"


def github(endpoint, *, pages=False, payload=None):
    cmd = ["gh", "api", "--hostname", "github.com", endpoint]
    if pages:
        cmd.extend(["--paginate", "--slurp"])
    if payload is not None:
        cmd.extend(["--method", "POST", "--input", "-"])
    try:
        result = subprocess.run(
            cmd, input=json.dumps(payload) if payload is not None else "",
            capture_output=True, text=True, check=True, timeout=60,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        if payload is not None:
            sys.exit("Submission unconfirmed. Check GitHub for the report before retrying.")
        sys.exit("GitHub lookup failed. Check gh access. No report sent.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--title", required=True)
    parser.add_argument("--key", required=True, help="stable slug for this finding")
    parser.add_argument("--revision", required=True, help="full public Metal Lang master SHA tested")
    parser.add_argument("--head", help="OWNER:BRANCH of a pushed Metal Lang fix")
    parser.add_argument("--tested", help="full tested commit SHA for --head")
    parser.add_argument("--publish", action="store_true", help="submit an authorized public report")
    args = parser.parse_args()

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,79}", args.key):
        parser.error("use a short lowercase finding key")
    if not re.fullmatch(SHA, args.revision):
        parser.error("expected a full public Metal Lang commit SHA")
    if not args.title.strip() or len(args.title) > 150 or not args.title.isprintable():
        parser.error("use a one-line title of at most 150 characters")
    body = sys.stdin.read().strip()
    if not body or len(body) > 16000:
        parser.error("supply a concise, public-safe Markdown report on stdin")
    marker = f"<!-- metallang-finding:{args.key} -->"
    payload = {
        "title": args.title.strip(),
        "body": f"{body}\n\nMetalLang revision `{args.revision}`\n\n{marker}",
    }
    endpoint = f"{REPO}/issues"
    if args.head is not None or args.tested is not None:
        match = re.fullmatch(r"([a-zA-Z0-9-]+):([a-zA-Z0-9_/-]+)", args.head or "")
        if not match or not re.fullmatch(SHA, args.tested or ""):
            parser.error("a draft PR requires --head OWNER:BRANCH and --tested SHA")
        owner, branch = match.groups()
        if branch.lower() in ("master", "main") or args.tested == args.revision:
            parser.error("use a separate topic branch containing the tested fix")
        endpoint = f"{REPO}/pulls"
        head = branch if owner.lower() == "parkerrdev" else args.head
        payload.update(base="master", head=head, draft=True)

    if not args.publish:
        print(json.dumps({"endpoint": endpoint, "payload": payload}, indent=2))
        return

    if github(f"{REPO}/commits/master")["sha"] != args.revision:
        sys.exit("Metal Lang master moved. Recheck the finding against its new revision.")
    if args.head and github(f"repos/{owner}/metal-lang/branches/{branch}")["commit"]["sha"] != args.tested:
        sys.exit("The remote branch differs from the tested commit. No report sent.")

    # This endpoint includes pull requests and closed reports.
    for page in github(f"{REPO}/issues?state=all&per_page=100", pages=True):
        for item in page:
            same_title = item["title"].casefold() == payload["title"].casefold()
            body = item.get("body") or ""
            if not same_title and marker not in body and f"<!-- kern-finding:{args.key} -->" not in body:
                continue
            if args.head and "pull_request" not in item and item["state"] == "open":
                payload["body"] += f"\n\nRelated to #{item['number']}"
                continue
            print("Existing report:", item["html_url"])
            return
    response = github(endpoint, payload=payload)
    if not response.get("html_url"):
        sys.exit("Submission unconfirmed. Check GitHub before retrying.")
    print(response["html_url"])


if __name__ == "__main__":
    main()

"""Build the project status and research summaries from their public evidence."""

import csv
import json
import re
from collections import Counter
from datetime import datetime
from html import escape

from .catalog import SITE
from .pages import comparison, conditions, control_table, read_script, replace_between

SOURCE = "https://github.com/ParkerrDev/metal-lang/blob/master/"


def section(page, name, text):
    return replace_between(page, f"<!-- {name}:begin -->", f"<!-- {name}:end -->", text)


def date_label(stamp):
    when = datetime.fromisoformat(stamp)
    return f'<time datetime="{when.date()}">{when:%d %b %Y}</time>'


def inventory():
    ledger = json.loads((SITE / "ledger.json").read_bytes())
    goals = json.loads((SITE / "goals.json").read_bytes())
    targets = ledger["groups"]["targets"]
    scope = Counter(t["id"].split("-")[0] for t in targets)
    scored = ledger["scored_runs"]
    state = "frozen" if ledger["frozen"] else "open"
    return (
        f'<div class="eyebrow"><i></i>Contract {escape(ledger["version"])} <b>/</b> {escape(ledger["phase"])} {state}</div>'
        "<h1>Project <span>status.</span></h1>"
        "<p>Local benchmarks track development. Independent scoring requires the contract’s hardware and verification checks. "
        '<a href="#inventory">Browse requirements</a> or <a href="#goals">see project goals</a>.</p>'
        f'<div class="totals"><span><strong>{scored}</strong>Scored runs</span>'
        f"<span><strong>{scope['M1']}</strong>Milestone targets</span>"
        f"<span><strong>{scope['X']}</strong>Research targets</span>"
        f"<span><strong>{sum(g['status'] == 'OPEN' for g in goals)}</strong>Open goals</span></div>"
    )


def matched(data, latest):
    count = len(data["overall"])
    tasks = len(data["tasks"])
    rank = data["ranks"]["Metal"]
    startup = data["startup"]
    flags = conditions(data)
    probe = f" · {2 * count * startup['blocks']:,} startup probes" if startup else ""
    prior = next(
        (
            (name, run)
            for name, run in list(data["history"].items())[1:]
            if run["edition"] == latest["edition"]
        ),
        None,
    )
    previous = ""
    if prior:
        filename, run = prior
        estimate = run["metal_vs_c"]
        lo, hi = estimate["interval"]
        previous = (
            f'<p>For context, the <a href="matched-runs/{filename}">previous run of this edition</a> '
            f"({date_label(run['finished'])} UTC, {run['revision'][:8]}) gave a Metal/C ratio of "
            f"{estimate['ratio']:.3f}× with an interval of {lo:.3f}× to {hi:.3f}×. "
            "We show the latest complete run. Different builds and machine load make the change between runs hard to attribute.</p>"
        )
    score = data["index"]["overall"]["Metal"]
    result = (
        f"Metal ranks {rank} of {count} with {score[0]:.2f} points."
        if score
        else "Metal has no complete score."
    )
    return (
        f"<p>{date_label(latest["finished"])} UTC · Metal {latest['revision'][:8]} · {escape(data['model'])} · Linux</p>"
        f"<p>{tasks} programs in {len(data['families'])} families measure time, peak memory and source tokens. Each category counts for one third. "
        f"C sets the reference at 50 points. {result}</p>"
        f"<p>{comparison(data)}</p>{previous}"
        f'<p class="caption">{data["measured"]:,} timed launches{probe}. Two sessions on one shared machine.'
        + (f" Recorded {escape(flags)}." if flags else "")
        + '</p><p><a href="leaderboard.html">Overall leaderboard</a> · <a href="leaderboard.html#pareto">Pareto frontier</a> · '
        '<a href="leaderboard.html#compare">Head to head</a> · <a href="leaderboard.html#run">Run locally</a></p>'
    )


def assembly(field):
    info = field["control"]
    work = info["large"]
    return (
        f"<p>For {field['large']['pairs']:,} pairs, the scalar loop visits {work['cells']:,} cells. "
        f"The bit-vector loop makes {work['blocks']:,} block updates. Each block takes several instructions.</p>"
        '<div class="control-grid">'
        + "".join(control_table(field, size) for size in ("large", "small"))
        + "</div>"
        f'<p class="caption">{date_label(info["date"])} · Metal {field["revision"][:8]} · Linux x86-64 · Lower is better</p>'
        f'<p>The <a href="./#distance">{len(field["cases"])}-program field</a> uses {field["rounds"]} runs per list. '
        "Its timings are separate from these controls. Small gaps can change order between runs.</p>"
    )


def word_counts():
    # Every row is a claim class. Keep prose in sync when new classes are added.
    rows = re.findall(
        r"^\| [^|]+ \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \|$",
        (SITE / "word-checks.md")
        .read_text()
        .split("## Independent checks")[1]
        .split("\n\n| Claims |")[1]
        .split("\n\n")[0],
        re.MULTILINE,
    )
    valid, false, replays = map(
        sum, zip(*([int(v.replace(",", "")) for v in row] for row in rows), strict=True)
    )
    if replays != 2 * false:
        raise ValueError("Check counterexample coverage before publishing")
    return valid + false, replays


def synthesis():
    def table(name):
        with (SITE / f"synthesis-{name}.csv").open() as stream:
            return [{k: int(v) for k, v in r.items()} for r in csv.DictReader(stream)]

    panel, replay, seeds = map(table, ["panel", "replay", "seeds"])
    if (
        len({r["signature"] for r in panel}) != len(panel)
        or len(panel) != 256
        or len(seeds) != len({r["seed"] for r in seeds})
        or len(seeds) != 16
        or any(r["learned_edits"] != r["random_edits"] for r in seeds)
        or len(replay) != 4
        or len({(r["fixed"], r["learned"]) for r in replay}) != 1
    ):
        raise ValueError("Incomplete synthesis comparisons")
    base, optimized = (sum(r[k] for r in panel) for k in ("shannon", "ops"))
    wins = sum(r["learned_dev"] < r["random_dev"] for r in seeds)
    ties = sum(r["learned_dev"] == r["random_dev"] for r in seeds)
    return (
        f"<p>Across {len(panel)} reserved Boolean functions, symbolic search used {optimized:,} gates against {base:,} for a fixed decomposition, "
        f"a {(1 - optimized / base):.1%} reduction. The audit checked all 65,536 four-input truth tables and ran 2,304 examples across native x86-64, emulated Arm64 and WebAssembly.</p>"
        f"<p>Learning which operation to try first saved {(1 - replay[0]['learned'] / replay[0]['fixed']):.2%} of search comparisons on the reserved set. "
        f"In a separate test of mutation selection, learned selection beat random selection on {wins} seeds, tied on {ties} and lost on {len(seeds) - wins - ties}.</p>"
        '<p><a href="synthesis-panel.csv">Gate counts</a> · <a href="synthesis-replay.csv">Search replay</a> · <a href="synthesis-seeds.csv">Seed comparisons</a></p>'
    )


def render(page, data, status=False):
    latest = next(iter(data["history"].values()))
    field = read_script("race-data.js")["field"]
    site = read_script("data.js")
    tools = site["bloodUtilities"]
    wins = sum(
        r["SlopLang"]["wall"] < r["Blood"]["wall"] for r in tools["scores"].values()
    )
    clear = sum(r["wall"][1] < 1 for r in tools["detail"].values())
    utilities = (
        f"Metal had a lower median elapsed time on {wins} of {len(tools['scores'])} commands. "
        f"Adjusted 95% intervals favored Metal on {clear}."
    )
    recent = json.loads((SITE / "recent.json").read_bytes())
    flags = conditions({"host": site["bloodHost"]})
    reports = recent["rune"]["events_x86_64"]
    totals = recent["rolling_sums"]
    claims, replays = word_counts()
    when = date_label(latest["finished"])
    if status:
        page = section(page, "inventory", inventory())
        return section(
            page,
            "updates",
            (
                f'<h2 id="updates-title" class="label">Local results · {when} UTC</h2>'
                f'<p><a href="leaderboard.html">Language Index</a> · {len(data["overall"])} implementations, {len(data["tasks"])} matched programs and {data["measured"]:,} timed launches. '
                f"Build {latest['revision'][:8]}. {comparison(data)}</p>"
                f'<p><a href="research.html#compiler">Compiler checks</a> · {claims:,} word claims per target and {replays:,} counterexamples replayed across both targets.</p>'
                f'<p><a href="research.html#utilities">Metal vs Blood</a> · {utilities} <a href="research.html">All research</a></p>'
            ),
        )
    page = section(page, "matched-study", matched(data, latest))
    page = section(page, "assembly", assembly(field))
    page = section(
        page,
        "utilities",
        (
            f'<p>{utilities}</p><p class="caption">{date_label(site["bloodHost"]["finished"])} · Linux x86-64 · Build {site["bloodRevision"]} · Two logical CPUs · 60 timed rounds · 72 comparisons</p>'
            f'<p class="caption">Host observations include {escape(flags)}.</p>'
            '<p><a href="./#sprint">Explore commands</a> · <a href="blood-recheck.csv">Medians and intervals</a> · '
            f'<a href="{SOURCE}bench/cli-recheck.json">Raw samples</a> · <a href="blood-typed.csv">Previous build</a></p>'
        ),
    )
    page = section(
        page,
        "proofs",
        (
            f'<p>The <a href="{SOURCE}docs/word-checks.md#independent-checks">word checker</a> now handles integer conditionals. '
            f"The test suite compares {claims:,} claims per target with an independent bit-vector model and replays {replays:,} counterexamples across both targets. "
            "This checks the modeled operations. It does not verify the entire compiler.</p>"
        ),
    )
    page = section(page, "synthesis", synthesis())
    return section(
        page,
        "rune",
        (
            f"<p>Rune visibility and tooltip checks matched {reports['reports']:,} reports and {reports['tooltip_frames']:,} frames on x86-64. "
            f"Emulated Arm64 covered every eighth scene. Both targets checked {recent['rune']['contrast_per_target']['multi']:,} combinations of text and backgrounds. Full desktop parity remains open.</p>"
            f"<p>Against Zig on {sum(totals.values())} WebAssembly rolling sums, Metal led in {totals['lead']}, tied in {totals['tie']} and trailed in {totals['loss']}. "
            f"The other {totals['uncertain']} results were inconclusive.</p>"
        ),
    )

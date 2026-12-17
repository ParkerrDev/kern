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
    if "T" in stamp:
        return f'<time datetime="{when.isoformat()}">{when:%d %b %Y, %H:%M}</time>'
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
        "<p>These results come from local tests. Independent scoring requires the hardware and checks in the contract. "
        '<a href="#inventory">Browse requirements</a> or <a href="#goals">see project goals</a>.</p>'
        f'<div class="totals"><span><strong>{scored}</strong>Independently scored runs</span>'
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
        f"<strong>Metal ranked {rank} of {count}</strong> with {score[0]:.2f} points."
        if score
        else "Metal has no complete score."
    )
    return (
        f"<p>{result} Time, peak memory and source tokens count equally. C scores 50.</p>"
        f"<p>Each implementation runs the same {tasks} programs in {len(data['families'])} families. "
        "The input order and algorithms match. Elapsed time includes launch, parsing and output.</p>"
        f"<p>{comparison(data)}</p>"
        f'<p class="caption">{date_label(latest["finished"])} UTC · Metal {latest["revision"][:8]} · '
        f'{escape(data["model"])} · Linux · Two sessions on one shared machine.</p>'
        '<p><a href="leaderboard.html">Overall leaderboard</a> · <a href="leaderboard.html#pareto">Pareto frontier</a> · '
        '<a href="leaderboard.html#compare">Head to head</a> · <a href="leaderboard.html#run">Run locally</a></p>'
        '<details><summary>Run conditions and previous results</summary>'
        f'<p>{data["measured"]:,} timed launches{probe}.'
        + (f" Recorded {escape(flags)}." if flags else "")
        + "</p>" + previous + "</details>"
    )


def assembly(field):
    info = field["control"]
    work = info["large"]
    times = work["ms"]
    return (
        f'<p>On {field["large"]["pairs"]:,} word pairs, changing the algorithm in Metal cut the median time '
        f'from <strong>{times["row"]:.2f} ms</strong> to <strong>{times["kern"]:.2f} ms</strong>. '
        f'The handwritten assembly loop with its C driver took <strong>{times["asm"]:.2f} ms</strong> '
        'using the scalar algorithm. Both Metal programs used the same compiler and flags.</p>'
        f"<p>The scalar loop updates {work['cells']:,} cells one by one. The Myers algorithm packs up to 64 columns "
        f"into a word and picks the cheaper direction for each pair. It makes {work['blocks']:,} block updates. "
        "Each block takes several instructions.</p>"
        '<div class="control-grid">'
        + "".join(control_table(field, size) for size in ("large", "small"))
        + "</div>"
        f'<p class="caption">{date_label(info["date"])} UTC · Metal {field["revision"][:8]} · Linux x86-64 · Lower is better</p>'
        f'<p>Read across a row to compare the same method. There is no bit-vector assembly entry. '
        f'The <a href="./#distance">{len(field["cases"])}-program race</a> uses {field["rounds"]} runs per list '
        'and allows different algorithms. Small gaps can change order between runs.</p>'
    )


def program_costs(data, latest, site):
    task = data["tasks"]["edit"]
    names = ("Metal", "C", "Go", "ZeroLang", "Blood (bawk)", "Python")
    rows = "".join(
        f'<tr><th scope="row">{escape(name)}</th><td>{task[name][0]:.3f}</td>'
        f'<td>{task[name][1]:.3f}</td><td>{task[name][3]:,.0f}</td></tr>'
        for name in names
    )
    clamp = site["clampStudy"]
    size = site["metrics"]["Kern"]["bytes"]
    return (
        f'<p>With the same edit-distance algorithm on {data["batch"]} inputs, '
        f'<strong>C took {task["C"][0]:.3f} ms and Metal took {task["Metal"][0]:.3f} ms</strong>. '
        'The word race above uses different inputs and allows different algorithms.</p>'
        f'<p>Metal used {task["Metal"][3]:.0f} source tokens, C used {task["C"][3]:.0f} '
        f'and Go used {task["Go"][3]:.0f}.</p>'
        '<details><summary>Compare edit-distance costs</summary>'
        f'<table class="costs"><caption>{data["batch"]} inputs per launch · Metal {latest["revision"][:8]}</caption>'
        '<thead><tr><th scope="col">Program</th><th scope="col">Wall ms</th><th scope="col">CPU ms</th>'
        f'<th scope="col">Tokens</th></tr></thead><tbody>{rows}</tbody></table>'
        f'<p class="caption">Function tokens use {escape(data["encodings"][0])} and exclude the driver. '
        'Blood runs the AWK version through bawk. These are single-program estimates. '
        '<a href="leaderboard.html?kernel=edit#matched">See every implementation</a></p></details>'
        '<details><summary>How small is the clamp program?</summary>'
        f'<p>Metal compiled a program that limits an integer to the range 0 through 100 into {size:,} bytes, '
        'including input and output. The process and build timings cover that one program.</p>'
        f'<p class="caption">{date_label(clamp["finished"])} UTC · Metal {clamp["revision"][:8]} · '
        f'{escape(conditions({"host":clamp}))} · <a href="{SOURCE}bench/clamp-recheck.json">Raw measurements</a> · '
        f'<a href="{SOURCE}docs/measurements.md#clamp-replay">Repeat the experiment</a></p></details>'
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
    policy, = table("policy")
    attempts = table("comparisons")
    if (
        len({r["signature"] for r in panel}) != len(panel)
        or len(panel) != 256
        or len(seeds) != len({r["seed"] for r in seeds})
        or len(seeds) != 16
        or any(r["learned_edits"] != r["random_edits"] for r in seeds)
        or [r["signature"] for r in attempts] != [r["signature"] for r in panel]
        or len(replay) != 4
        or sum(r["control"] for r in attempts) != replay[0]["fixed"]
        or sum(r["evolved"] for r in attempts) != replay[0]["learned"]
        or not 0 < policy["promoted"] <= policy["accepted"] <= policy["edits"]
        or not 0 < policy["after"] <= policy["before"]
        or not 0 < policy["optimized_tests"] <= policy["original_tests"]
        or policy["inputs"] != 65536
        or len({(r["fixed"], r["learned"]) for r in replay}) != 1
    ):
        raise ValueError("Incomplete synthesis comparisons")
    base, optimized = (sum(r[k] for r in panel) for k in ("shannon", "ops"))
    wins = sum(r["learned_dev"] < r["random_dev"] for r in seeds)
    ties = sum(r["learned_dev"] == r["random_dev"] for r in seeds)
    return (
        f"<p>Across {len(panel)} reserved Boolean functions, symbolic search used {optimized:,} gates against {base:,} for a fixed decomposition, "
        f"a {(1 - optimized / base):.1%} reduction. The audit checked all 65,536 four-input truth tables and ran 2,304 examples across native x86-64, emulated Arm64 and WebAssembly.</p>"
        '<details><summary>What did the optimizer learn?</summary>'
        f'<p>In {policy["ms"] / 60000:.0f} minutes, the optimizer tried {policy["edits"]:,} changes. '
        f'{policy["accepted"]} improved the training result and {policy["promoted"]} improved validation. '
        f'The final policy shrank from {policy["before"]} rules to {policy["after"]} while preserving every decision '
        f'on all {policy["inputs"]:,} inputs. It used {1-policy["optimized_tests"]/policy["original_tests"]:.1%} fewer threshold checks.</p>'
        f"<p>Learning which operation to try first saved {(1 - replay[0]['learned'] / replay[0]['fixed']):.2%} of search comparisons on the reserved set. "
        f"In a separate test of mutation selection, learned selection beat random selection on {wins} seeds, tied on {ties} and lost on {len(seeds) - wins - ties}.</p>"
        '<p><a href="synthesis-panel.csv">Gate counts</a> · <a href="synthesis-replay.csv">Search replay</a> · <a href="synthesis-seeds.csv">Seed comparisons</a> · <a href="synthesis-policy.csv">Policy</a> · <a href="synthesis-comparisons.csv">Per-function comparisons</a></p></details>'
    )


def utility_intervals(tools):
    rows = tools["detail"]
    count = len(rows)
    cpu, rss = (sum(r[key][1] < 1 for r in rows.values()) for key in ("cpu", "rss"))
    text = (
        f"<p>We adjusted for all {3 * count} comparisons together. "
        f"The intervals favored Metal on {cpu} of {count} CPU measurements "
        f"and {rss} of {count} peak memory measurements.</p>"
    )
    lo, hi = rows["unrestricted"]["wall"]
    if lo <= 1 <= hi:
        text += (
            f"<p>Listing all paths with <code>-u</code> was inconclusive for elapsed time. "
            f"The interval for Metal’s time divided by Blood’s ran from {lo:.3f}× to {hi:.3f}×. "
            "It includes 1, where both take the same time.</p>"
        )
    return text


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
                f'Metal ranked {data["ranks"]["Metal"]} of {len(data["overall"])} on build {latest["revision"][:8]}.</p>'
                f'<p><a href="research.html#compiler">Compiler checks</a> · {claims:,} word claims per target and {replays:,} counterexamples replayed across both targets.</p>'
                f'<p><a href="research.html#utilities">Metal vs Blood</a> · {utilities}</p>'
                f'<p><a href="research.html#rune">Rune</a> · {reports["reports"]:,} visibility reports matched on x86-64. '
                'Emulated Arm64 checked every eighth scene.</p>'
                '<p><a href="research.html">All research</a> · <a href="leaderboard.html#run">Run benchmarks locally</a></p>'
            ),
        )
    page = section(page, "matched-study", matched(data, latest))
    page = section(page, "assembly", assembly(field))
    page = section(page, "program-costs", program_costs(data, latest, site))
    page = section(
        page,
        "utilities",
        (
            f'<p>{utilities}</p><p class="caption">{date_label(site["bloodHost"]["finished"])} UTC · Linux x86-64 · Build {site["bloodRevision"]} · Two logical CPUs · 60 timed rounds · 72 comparisons</p>'
            '<details><summary>CPU, memory and uncertainty</summary>'
            f'{utility_intervals(tools)}'
            f'<p class="caption">Host observations include {escape(flags)}.</p>'
            '<p><a href="./#sprint">Explore commands</a> · <a href="blood-recheck.csv">Medians and intervals</a> · '
            f'<a href="{SOURCE}bench/cli-recheck.json">Raw samples</a> · <a href="blood-typed.csv">Earlier study</a></p></details>'
        ),
    )
    page = section(
        page,
        "proofs",
        (
            f'<p>The <a href="{SOURCE}docs/word-checks.md#independent-checks">word checker</a> handles disjunctions, Boolean comparisons and integer and Boolean conditionals. '
            f"The test suite compares {claims:,} claims per target with an independent bit-vector model and replays {replays:,} counterexamples across both targets. "
            f'A separate <a href="{SOURCE}docs/word-checks.md#repeated-differences">truth table test</a> checked 1,800 nested formulas per target. '
            "Metal proved 243, returned 1,498 counterexamples and sent 59 with impossible premises to the solver. "
            f'In a second sample, <a href="{SOURCE}docs/word-checks.md#ruling-out-a-difference">ruling out impossible differences</a> brought the last valid law within budget. '
            "Metal proved 243, returned 1,510 counterexamples and forwarded 47 impossible cases. A longer byte comparison still exceeds the budget. "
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

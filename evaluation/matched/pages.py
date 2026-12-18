"""Generate benchmark headlines from the same data as the interactive views."""

import json
from datetime import datetime
from html import escape
from urllib.parse import quote

from .catalog import SITE


def replace_between(page, start, end, content):
    left, rest = page.split(start)
    _, right = rest.split(end)
    return left + start + content + end + right


def read_script(file):
    return json.JSONDecoder().raw_decode((SITE / file).read_text().split(" = ", 1)[1])[
        0
    ]


def records(page, data):
    site = read_script("data.js")
    scores = site["bloodUtilities"]["scores"].values()
    wins = sum(row["SlopLang"]["wall"] < row["Blood"]["wall"] for row in scores)
    rank = data["ranks"]["Metal"]
    numbers = [
        (
            rank or "n/a",
            f"/ {len(data['overall'])}",
            f"Overall rank on {len(data['tasks'])} matched programs",
        ),
        (site["metrics"]["Kern"]["bytes"], "bytes", "Linux x86-64 clamp program"),
        (wins, f"/ {len(scores)}", "CLI tasks with lower median time"),
    ]
    before, middle = page.split('<div class="records">')
    region, after = middle.split("</div>", 1)
    rows = region.split("<strong>")
    for i, (score, unit, label) in enumerate(numbers, 1):
        rows[i] = (
            f"{score} <small>{unit}</small></strong>\n          <em>{label}</em>"
            + rows[i].split("</em>")[1]
        )
    return before + '<div class="records">' + "<strong>".join(rows) + "</div>" + after


def control_table(field, size):
    control = field["control"]
    sample = control[size]
    times = sample["ms"]
    pairs = field[size]["pairs"]
    rows = []
    for method, metal, other, name in (
        ("Scalar rows", "row", "asm", "ASM"),
        ("64-bit blocks", "kern", "c", "C"),
    ):
        rows.append(
            f'<tr><th scope="row">{method}</th><td>{times[metal]:.2f}</td>'
            f"<td><span>{name}</span> {times[other]:.2f}</td></tr>"
        )
    return (
        f'<div class="control-table"><table><caption>{pairs:,} pairs · {control["rounds"]} runs · Median ms</caption>'
        '<thead><tr><th scope="col">Method</th><th scope="col">Metal</th><th scope="col">Peer</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
        "</div>"
    )


def comparison(data):
    test = data["tests"]["Metal"]
    low, high = test["interval"]
    outcome = {
        "lower": "Metal took less time than C",
        "higher": "Metal took more time than C",
        "uncertain": "Elapsed time against C was inconclusive",
    }[test["direction"]]
    return (
        f"<strong>{outcome}.</strong> The median Metal/C ratio was {test['ratio']:.3f}×. "
        f"The simultaneous 95% interval ran from {low:.3f}× to {high:.3f}×. "
        "A ratio below 1 favors Metal."
    )


def conditions(data):
    labels = {
        "cpu_pressure_over_5pct": "CPU pressure",
        "io_pressure_over_5pct": "I/O pressure",
        "memory_pressure_over_5pct": "memory pressure",
        "observer_over_10pct_of_one_core": "monitoring overhead above 10% of one core",
        "cpu_throttle_counter_increased": "CPU throttling",
        "gpu_throttle_observed": "GPU throttling",
    }
    return ", ".join(
        labels.get(key, key.replace("_", " ")) for key in data["host"]["risks"]
    )


def batch_note(data, *, local=False):
    study = data.get("volume")
    if not study:
        return ""
    c = study["costs"]["C"]
    metal = study["costs"]["Metal"]
    sizes = study["sizes"]
    leaders = ["Metal" if m < other else "C" for m, other in zip(metal, c, strict=True)]
    if any(m == other for m, other in zip(metal, c, strict=True)) or len(set(leaders)) == 1:
        return ""
    link = "#volume" if local else "leaderboard.html#volume"
    return (
        f'<a href="{link}">Separate {len(study["panel"])}-program check</a> · '
        f'{leaders[0]} had the lower median time per input at {sizes[0]:,} inputs per launch. '
        f'{leaders[1]} did at {sizes[1]:,}.'
    )


def standings(data):
    rows = []
    for name, rank in data["ranks"].items():
        ms = data["overall"][name][0]
        values = data["index"]["overall"][name]
        points = f"{values[0]:.2f}" if values else "n/a"
        target = quote(name, safe="")
        label = escape(name)
        rows.append(
            f'<tr><td>{rank or "n/a"}</td><th scope="row"><a data-entry="{label}" href="leaderboard.html?focus={target}#matched">{label}</a></th>'
            f"<td><strong>{points}</strong></td><td>{ms:.3f} ms</td></tr>"
        )
    return (
        '<div id="matched-overall"><table id="home-scores" aria-label="Overall leaderboard">'
        '<thead><tr><th scope="col">#</th><th scope="col">Implementation</th>'
        '<th scope="col">Index</th><th scope="col">Elapsed</th></tr></thead>'
        "<tbody>" + "".join(rows) + "</tbody></table>"
        f'<button id="more-scores" type="button" aria-expanded="false" aria-controls="home-scores">Show all {len(rows)} scores</button></div>'
    )


def skipped(entries):
    """Name every agentlanguages.dev catalogue entry left out, with its reason."""
    if not entries:
        return ""
    rows = "".join(
        f'<li><a href="{escape(e["url"])}">{escape(e["name"])}</a> · {escape(e["reason"])}</li>'
        for e in entries
    )
    return (
        f'<details id="not-measured"><summary>{len(entries)} agentlanguages.dev entries not measured</summary>'
        f'<ul class="small">{rows}</ul></details>'
    )


def headline(path, page, data):
    count = len(data["overall"])
    tasks = len(data["tasks"])
    families = len(data["families"])
    latest = next(iter(data["history"].values()))
    date = datetime.fromisoformat(latest["finished"]).isoformat(timespec="minutes")
    if path.name == "leaderboard.html":
        label = datetime.fromisoformat(date).strftime("%b %d, %Y %H:%M")
        heading = (
            '<h1 id="matched-title">Overall leaderboard</h1>'
            f"<p>{tasks} programs. {count} implementations. <span>Edition {latest['edition']} · "
            f'<time datetime="{date}">{label}</time> UTC · Metal {latest["revision"][:8]}</span></p>'
        )
        if note := batch_note(data, local=True):
            heading += f'<p>{note}</p>'
        heading += skipped(data.get("excluded", []))
        heading += ('<p>The index now has its own site, with every program and its code: '
                    '<a href="https://language-index.parkerrhunt.workers.dev/">Language Index</a>.</p>')
        return replace_between(
            page, "<!-- matched:begin -->", "<!-- matched:end -->", heading
        )
    flags = conditions(data)
    info = f" Observed {escape(flags)}." if flags else ""
    when = datetime.fromisoformat(date).strftime("%d %b %Y %H:%M")
    note = batch_note(data)
    summary = (
        '<div class="index-intro"><div class="label">Language Index</div>'
        f'<h2 id="matched-title">{tasks} programs. <span>{count} implementations.</span></h2>'
        "<p>Each implementation runs the same algorithms on the same inputs. "
        'Time, peak memory and source tokens count equally. C sets the baseline at 50 points.</p>'
        '<div class="bench-links"><a href="https://language-index.parkerrhunt.workers.dev/">Language Index site</a>'
        '<a href="leaderboard.html#matched">Overall leaderboard</a>'
        '<a href="leaderboard.html#pareto">Pareto frontier</a><a href="leaderboard.html#compare">Head to head</a>'
        '<a href="leaderboard.html#run">Run locally</a></div>'
        f'<p class="small caption"><time datetime="{date}">{when}</time> UTC · Metal {latest["revision"][:8]} · One Linux machine</p>'
        + (f'<p class="small caption">{note}</p>' if note else "")
        + '</div>' + standings(data) +
        '<details class="study-scope"><summary>Study notes and downloads</summary>'
        f'<p class="caption">{comparison(data)}</p>'
        f'<p class="caption">{families} equally weighted families · {data["batch"]} inputs per process · {data["measured"]:,} timed launches · Two sessions. '
        f'Independent acceptance pending.{info} '
        "Blood’s bawk and GNU Awk run the same AWK source. ZeroLang uses the 0.3.4 compiler. "
        'Startup is a separate measurement. <a href="research.html#matched-study">Read the study</a></p>'
        '<div class="bench-links resources"><a href="matched-overall.csv" download>Overall results</a><a href="matched.csv" download>Program data</a><a href="index-archive.html#directory">Find a language</a></div></details>'
    )
    return replace_between(
        records(page, data), "<!-- matched:begin -->", "<!-- matched:end -->", summary
    )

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


def control_table(field, size, *, switch=False):
    control = field["control"]
    sample = control[size]
    times = sample["ms"]
    pairs = field[size]["pairs"]
    attrs = f' data-control="{size}"' if switch else ""
    if switch and size == "small":
        attrs += " hidden"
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
        f'<div class="control-table"{attrs}><table><caption>{pairs:,} pairs · {control["rounds"]} runs · Median ms</caption>'
        '<thead><tr><th scope="col">Method</th><th scope="col">Metal</th><th scope="col">Peer</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
        f"<p>Metal took {times['row'] / times['kern']:.1f}× as long with scalar rows. "
        "This control runs separately from the full field.</p></div>"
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


def standings(data):
    rows = []
    for name, rank in data["ranks"].items():
        ms = data["overall"][name][0]
        values = data["index"]["overall"][name]
        points = f"{values[0]:.2f}" if values else "n/a"
        target = quote(name, safe="")
        label = "ZeroLang 0.3.4" if name == "ZeroLang" else name
        rows.append(
            f'<tr><td>{rank or "n/a"}</td><th scope="row"><a href="leaderboard.html?focus={target}#matched">{escape(label)}</a></th>'
            f"<td><strong>{points}</strong></td><td>{ms:.3f} ms</td></tr>"
        )
    return (
        '<details id="matched-overall"><summary>Show all scores and elapsed times</summary>'
        '<p class="caption">Higher scores are better. C scores 50. Select an entry to see its time, memory and source scores.</p>'
        "<table><thead><tr><th>#</th><th>Implementation</th><th>Index</th><th>Elapsed</th></tr></thead>"
        "<tbody>" + "".join(rows) + "</tbody></table></details>"
    )


def headline(path, page, data):
    count = len(data["overall"])
    tasks = len(data["tasks"])
    families = len(data["families"])
    latest = next(iter(data["history"].values()))
    date = datetime.fromisoformat(latest["finished"]).date().isoformat()
    if path.name == "leaderboard.html":
        label = datetime.fromisoformat(date).strftime("%b %d, %Y")
        heading = (
            '<h1 id="matched-title">Overall leaderboard</h1>'
            f"<p>{tasks} programs. {count} implementations. <span>Edition {latest['edition']} · "
            f'<time datetime="{date}">{label}</time> UTC · Metal {latest["revision"][:8]}</span></p>'
        )
        return replace_between(
            page, "<!-- matched:begin -->", "<!-- matched:end -->", heading
        )
    summary = (
        f'<h2 id="matched-title">{tasks} programs. {count} implementations.</h2>'
        f"<p>{families} families, one algorithm per program. Each process handles the same {data['batch']} inputs.</p>"
    )
    points = data["index"]["overall"]["Metal"]
    if points:
        summary += (
            f"<p>Metal ranks <strong>{data['ranks']['Metal']} of {count}</strong> with <strong>{points[0]:.2f} points</strong>. "
            "Time, peak memory and source tokens count equally. C scores 50.</p>"
        )
    flags = conditions(data)
    info = f" Observed {escape(flags)}." if flags else ""
    load = " · Host warnings" if flags else ""
    summary += (
        f'<p class="caption">{comparison(data)}</p>'
        f'<p class="small caption">{data["measured"]:,} timed launches · Two sessions · One Linux CPU · {date} UTC{load}</p>'
        '<div class="bench-links"><a href="leaderboard.html#matched">Overall leaderboard</a><a href="leaderboard.html#pareto">Pareto frontier</a><a href="leaderboard.html#compare">Head to head</a><a href="leaderboard.html#run">Run locally</a></div>'
        f'<details class="study-scope"><summary>Study notes and downloads</summary><p class="caption">Local study. Independent acceptance pending.{info} '
        "Blood’s bawk and GNU Awk run the same AWK source. ZeroLang uses the 0.3.4 compiler. "
        'Startup is a separate measurement. <a href="research.html#matched-study">Read the study</a></p>'
        '<div class="bench-links resources"><a href="matched-overall.csv" download>Overall results</a><a href="matched.csv" download>Program data</a><a href="index-archive.html#directory">Find a language</a></div></details>'
    )
    summary += standings(data)
    field = read_script("race-data.js")["field"]
    page = replace_between(
        records(page, data),
        "<!-- control:begin -->",
        "<!-- control:end -->",
        "".join(control_table(field, s, switch=True) for s in ("large", "small")),
    )
    return replace_between(
        page, "<!-- matched:begin -->", "<!-- matched:end -->", summary
    )

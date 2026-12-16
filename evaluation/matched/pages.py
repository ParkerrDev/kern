"""Generate benchmark headlines from the same data as the interactive views."""

from datetime import datetime
import json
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


def records(page):
    race = read_script("race-data.js")["field"]
    times = [c["large"]["ms"] for c in race["cases"].values()]
    metal = race["cases"]["kern"]["large"]["ms"]
    rank = 1 + sum(t < metal for t in times)
    position = "Fastest" if rank == 1 and times.count(metal) == 1 else f"Rank {rank}"
    word_count = race["large"]["pairs"]
    data = read_script("data.js")
    scores = data["bloodUtilities"]["scores"].values()
    wins = sum(row["SlopLang"]["wall"] < row["Blood"]["wall"] for row in scores)
    numbers = [
        (
            f"{metal:.2f}",
            "ms",
            f"{position} of {len(times)} on {word_count:,} word pairs",
        ),
        (data["metrics"]["Kern"]["bytes"], "bytes", "Linux x86-64 clamp program"),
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
        '<details id="matched-overall"><summary>Overall leaderboard</summary>'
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
            f'<time datetime="{date}">{label}</time></span></p>'
        )
        return replace_between(
            page, "<!-- matched:begin -->", "<!-- matched:end -->", heading
        )
    tag = "h2"
    title = f"{tasks} programs. {count} implementations."
    note = f"{families} families, one algorithm per program. Each fresh process handles {data['batch']} inputs."
    summary = f'<{tag} id="matched-title">{title}</{tag}><p>{note}</p>'
    points = data["index"]["overall"]["Metal"]
    if points:
        summary += (
            f"<p>Metal ranks {data['ranks']['Metal']} of {count} with {points[0]:.2f} points on the "
            f'<a href="leaderboard.html#matched">Language Index v{data["index"]["version"]}</a>. '
            "Time, peak memory and source tokens count equally.</p>"
        )
    proof = f"{data['measured']:,} timed launches · Two sessions · One Linux CPU · {date} UTC"
    page = records(page)
    test = data["tests"]["Metal"]
    low, high = test["interval"]
    outcome = {
        "lower": "Metal took less time than C",
        "higher": "Metal took more time than C",
        "uncertain": "The elapsed time comparison with C was inconclusive",
    }[test["direction"]]
    summary += f"<p>{outcome} across the selected families. The median Metal-to-C time ratio was {test['ratio']:.3f}×, with a simultaneous 95% interval of {low:.3f}× to {high:.3f}×.</p>"
    conditions = {
        "cpu_pressure_over_5pct": "CPU pressure",
        "io_pressure_over_5pct": "I/O pressure",
        "cpu_throttle_counter_increased": "CPU throttling",
        "gpu_throttle_observed": "GPU throttling",
    }
    flags = ", ".join(
        conditions.get(key, key.replace("_", " ")) for key in data["host"]["risks"]
    )
    note = f" Observed {flags}." if flags else ""
    summary += f'<p class="small caption">{proof}. Local study. Independent acceptance pending.{note}</p>'
    summary += '<p class="small caption">Blood’s bawk and GNU Awk run the same AWK source. ZeroLang uses the 0.3.4 compiler.</p>'
    summary += standings(data)
    return replace_between(
        page, "<!-- matched:begin -->", "<!-- matched:end -->", summary
    )

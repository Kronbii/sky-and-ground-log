"""Write the reports of one day from the data in this repo: python3 report.py 2026-12-25

Each log gets reports/<day>/<log>.md and .svg. Prints them as JSON, for the job that opens a pull request for each.
"""
import datetime as dt, json, statistics, sys
from pathlib import Path

from chart import chart
from common import read


def minute(r):
    return int(r["time_utc"][11:13]) * 60 + int(r["time_utc"][14:16])


def numbers(rows, name):
    return [(minute(r), float(r[name])) for r in rows if r[name] != ""]


def table(head, rows):
    return "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in (head, ["---"] * len(head), *rows))


def hour(m):
    return f"{m // 60:02}:{m % 60:02}"


def space(rows):
    speed, bz, kp, xray = (numbers(rows, n) for n in ("wind_km_s", "bz_min_nt", "kp_max", "xray_max_w_m2"))
    if not speed or not kp or not xray:
        return None
    top, flare = max(kp, key=lambda p: p[1]), max(xray, key=lambda p: p[1])
    name = next(r["xray_class"] for r in rows if minute(r) == flare[0])
    storm = "a geomagnetic storm" if top[1] >= 5 else "unsettled" if top[1] >= 4 else "quiet"
    summary = f"The magnetic field was {storm} (Kp up to {top[1]:g}), and the strongest X-rays were {name}."
    facts = [("Kp, highest", f"{top[1]:g}", hour(top[0])), ("X-rays, strongest", name, hour(flare[0]))]
    for label, points, pick in (("Solar wind, fastest hour (km/s)", speed, max), ("Solar wind, slowest hour (km/s)", speed, min), ("Magnetic field Bz, lowest (nT)", bz, min)):
        if points:
            best = pick(points, key=lambda p: p[1])
            facts.append((label, f"{best[1]:g}", hour(best[0])))
    return summary, table(("", "Value", "Hour starting (UTC)"), facts), chart("Solar wind speed", "km/s, mean of each hour", {"Solar wind": speed}, gap=90)


def quakes(rows):
    rows = [r for r in rows if r["kind"] in ("ke", "se")]  # known and suspected earthquakes, not blasts
    if not rows:
        return None
    top = sorted(rows, key=lambda r: -float(r["magnitude"]))[:8]
    summary = f"{len(rows)} earthquakes were located. The largest was M{top[0]['magnitude']} in {top[0]['region']} at {top[0]['time_utc'][11:16]} UTC."
    lines = [(r["time_utc"][11:16], r["magnitude"], r["region"], r["depth_km"], f"[{r['lat']}, {r['lon']}](https://www.openstreetmap.org/?mlat={r['lat']}&mlon={r['lon']}#map=7/{r['lat']}/{r['lon']})")
             for r in top]
    return summary, table(("Time (UTC)", "Magnitude", "Region", "Depth (km)", "Place"), lines), chart("Earthquakes in the eastern Mediterranean", "magnitude", {"Earthquakes": numbers(rows, "magnitude")}, kind="dots")


def flights(rows):
    seen = numbers(rows, "aircraft")
    if not seen:
        return None
    top = max(seen, key=lambda p: p[1])
    checked, poor = (sum(int(r[n]) for r in rows) for n in ("position_checked", "poor_position"))
    summary = f"Between {min(v for _, v in seen):g} and {top[1]:g} aircraft were heard at a time, most at {hour(top[0])} UTC."
    facts = [("Counts taken", len(seen)), ("Aircraft at a time, mean", f"{statistics.mean(v for _, v in seen):.1f}"),
             ("Over Lebanon, most at a time", max(int(r["over_lebanon"]) for r in rows)), ("Low near Beirut airport, most at a time", max(int(r["low_near_beirut"]) for r in rows)),
             ("Unsure of their own position (often GPS jamming)", f"{poor} of {checked}" + (f" ({100 * poor / checked:.0f}%)" if checked else ""))]
    hours = {}
    for m, v in seen:
        hours[m // 60 * 60] = max(v, hours.get(m // 60 * 60, 0))
    return summary, table(("", "Value"), facts), chart("Aircraft within 90 nautical miles of central Lebanon", "aircraft heard, by hour", {"Aircraft": list(hours.items())}, kind="columns")


LOGS = {"space": ("Space weather", space), "quakes": ("Earthquakes", quakes), "flights": ("Air traffic", flights)}


def main(day, data=Path("data"), out=Path("reports")):
    date = dt.date.fromisoformat(day)
    done = []
    for log, (name, make) in LOGS.items():
        made = make(read(data / log, day))
        if not made:
            continue
        summary, facts, svg = made
        title = f"{name}, {date.day} {date:%B %Y}"
        folder = out / day
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{log}.svg").write_text(svg)
        text = f"# {title}\n\n{summary}\n\n![{name} on {day}]({log}.svg)\n\n{facts}\n\nTimes are UTC. Made by `report.py` from [data/{log}](../../data/{log}).\n"
        (folder / f"{log}.md").write_text(text)
        done.append({"log": log, "title": f"{name} report for {date.day} {date:%B %Y}", "body": f"{summary}\n\n{facts}",
                     "files": [str(folder / f"{log}.{end}") for end in ("md", "svg")]})
    return done


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1])))

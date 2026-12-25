"""Find what is worth telling in the data of this repo. The job that keeps the logs turns it into issues and discussions.

python3 watch.py events     strong or near earthquakes, geomagnetic storms and solar flares, as JSON. An issue is opened for
                            each and closed when "over" is true, with "ending" as the last comment.
python3 watch.py briefing   the last 24 hours and what is expected, as JSON with a title and a text.
"""
import datetime as dt, json, math, sys
from pathlib import Path

from common import fetch, read

BEIRUT = (33.89, 35.50)
FORECAST = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json"


def when(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def since(folder, start):
    rows = [r for month in sorted({f"{start:%Y-%m}", f"{start + dt.timedelta(days=5):%Y-%m}"}) for r in read(folder, month)]
    return [r for r in rows if when(r["time_utc"]) >= start]


def km(lat, lon, to=BEIRUT):
    a, b, c, d = map(math.radians, (lat, lon, *to))
    return 6371 * math.acos(min(1, math.sin(a) * math.sin(c) + math.cos(a) * math.cos(c) * math.cos(b - d)))


def quakes(rows, now):
    for r in rows:
        size, away = float(r["magnitude"]), km(float(r["lat"]), float(r["lon"]))
        if r["kind"] not in ("ke", "se") or not (size >= 4 or (size >= 2.5 and away <= 300)):
            continue
        facts = (f"- Magnitude: {size:.1f} ({r['scale']})\n- Time: {r['time_utc'].replace('T', ' ').replace('Z', ' UTC')}\n- Depth: {r['depth_km']} km\n"
                 f"- Place: [{r['lat']}, {r['lon']}](https://www.openstreetmap.org/?mlat={r['lat']}&mlon={r['lon']}#map=7/{r['lat']}/{r['lon']}), {away:.0f} km from Beirut")
        yield {"key": f"quake-{r['id']}", "title": f"Earthquake: M{size:.1f} in {r['region']}, {away:.0f} km from Beirut",
               "body": f"{facts}\n\nFirst values, from [EMSC](https://www.seismicportal.eu/eventdetails.html?unid={r['id']}). They are often revised in the first day.",
               "over": now - when(r["time_utc"]) > dt.timedelta(days=1), "ending": f"The values one day later:\n\n{facts}"}


def by_day(rows, name, low):
    days = {}
    for r in rows:
        if r[name] and float(r[name]) >= low:
            days.setdefault(r["time_utc"][:10], []).append(r)
    return days


def sun(rows, now):
    for name, low, key, title in (("kp_max", 5, "storm", "Geomagnetic storm"), ("xray_max_w_m2", 1e-5, "flare", "Strong solar flare")):
        for day, hits in by_day(rows, name, low).items():
            top = max(hits, key=lambda r: float(r[name]))
            level = f"Kp {float(top['kp_max']):g}" if key == "storm" else top["xray_class"]
            lines = "\n".join(f"- {r['time_utc'][11:16]} UTC: " + (f"Kp {float(r['kp_max']):g}, solar wind {r['wind_km_s'] or '?'} km/s" if key == "storm" else r["xray_class"]) for r in hits)
            yield {"key": f"{key}-{day}", "title": f"{title} on {day}, {level}", "body": f"Hours above the limit ({'Kp 5' if key == 'storm' else 'class M1'}) so far:\n\n{lines}",
                   "over": now > when(f"{day}T00:00Z") + dt.timedelta(hours=26), "ending": f"The day is over. Highest: {level}.\n\n{lines}"}


def events(now, data=Path("data")):
    start = now - dt.timedelta(days=3)
    return [*quakes(since(data / "quakes", start), now), *sun(since(data / "space", start), now)]


def briefing(now, data=Path("data"), forecast=None):
    start, parts = now - dt.timedelta(days=1), []
    found = sorted((r for r in since(data / "quakes", start) if r["kind"] in ("ke", "se")), key=lambda r: -float(r["magnitude"]))
    if found:
        parts.append(f"**Earthquakes.** {len(found)} in the last 24 hours in the eastern Mediterranean. The strongest:\n\n" + "\n".join(
            f"- M{float(r['magnitude']):.1f}, {r['region']}, {r['time_utc'][11:16]} UTC, {km(float(r['lat']), float(r['lon'])):.0f} km from Beirut" for r in found[:3]))
    hours = since(data / "space", start)
    kp, wind, xray = ([r for r in hours if r[n]] for n in ("kp_max", "wind_km_s", "xray_max_w_m2"))
    if kp and wind and xray:
        parts.append(f"**Space weather.** Kp up to {max(float(r['kp_max']) for r in kp):g}, solar wind now {wind[-1]['wind_km_s']} km/s, strongest X-rays "
                     f"{max(xray, key=lambda r: float(r['xray_max_w_m2']))['xray_class']}.")
    ahead = [r for r in forecast or [] if r["observed"] == "predicted" and now <= when(r["time_tag"] + "Z") <= now + dt.timedelta(days=1)]
    if ahead:
        top = max(ahead, key=lambda r: float(r["kp"]))
        parts.append(f"**Expected.** NOAA forecasts Kp up to {float(top['kp']):g} in the next 24 hours, highest from {top['time_tag'][11:16]} UTC. A storm starts at Kp 5.")
    air = since(data / "flights", start)
    if air:
        parts.append(f"**Air traffic.** {air[-1]['aircraft']} aircraft were heard around Lebanon at {air[-1]['time_utc'][11:16]} UTC; the most in the last 24 hours was {max(int(r['aircraft']) for r in air)}.")
    return {"title": f"Briefing for {now.day} {now:%B %Y}", "body": "\n\n".join(parts)}


if __name__ == "__main__":
    now = dt.datetime.now(dt.timezone.utc)
    if sys.argv[1] == "events":
        print(json.dumps(events(now)))
    else:
        try:
            forecast = fetch(FORECAST)
        except (OSError, ValueError):
            forecast = None
        print(json.dumps(briefing(now, forecast=forecast)))

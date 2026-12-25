"""Add the newest earthquakes in the eastern Mediterranean to data/quakes/, and revise the ones that were measured again.

Each run asks for the last 3 days; `python3 quakes.py 25` asks for 25. Source: EMSC (seismicportal.eu).
"""
import datetime as dt, sys
from pathlib import Path

from common import fetch, save

API = "https://www.seismicportal.eu/fdsnws/event/1/query"
BOX = "minlat=30&maxlat=40&minlon=25&maxlon=40"  # Crete to Kahramanmaras, and down to the Gulf of Aqaba
FIELDS = ["time_utc", "magnitude", "scale", "depth_km", "lat", "lon", "region", "kind", "id", "updated_utc"]


def row(event):
    p = event["properties"]
    return {"time_utc": p["time"][:19] + "Z", "magnitude": p["mag"], "scale": p["magtype"], "depth_km": p["depth"], "lat": p["lat"],
            "lon": p["lon"], "region": p["flynn_region"].title(), "kind": p["evtype"], "id": p["unid"], "updated_utc": p["lastupdate"][:19] + "Z"}


def main(root=Path("data/quakes"), days=3):
    start = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    got = fetch(f"{API}?format=json&{BOX}&start={start:%Y-%m-%d}&limit=5000")
    rows = [row(e) for e in got["features"] if e["properties"]["mag"] is not None]
    new, revised = save(root, rows, FIELDS, key="id", updated="updated_utc")
    parts = []
    if new:
        top = max(new, key=lambda r: float(r["magnitude"]))
        parts.append(f"{len(new)} new earthquake{'s' if len(new) > 1 else ''}, largest M{top['magnitude']} in {top['region']}")
    if revised:
        parts.append(f"{len(revised)} revised")
    if parts:
        print("; ".join(parts))


if __name__ == "__main__":
    main(days=int(sys.argv[1]) if len(sys.argv) > 1 else 3)

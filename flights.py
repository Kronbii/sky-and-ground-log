"""Add a count of the aircraft over and around Lebanon right now to data/flights/.

Only counts are kept, no callsigns or registrations. They cover what volunteer receivers can hear, so they are a lower
limit. The feed has no history: an hour without a run stays empty. Source: adsb.lol (ODbL).
"""
import datetime as dt, math
from pathlib import Path

from common import fetch, save

API = "https://api.adsb.lol/v2/point/33.9/35.8/90"  # 90 nautical miles around the middle of Lebanon
AIRPORT = (33.821, 35.488)
LEBANON = [(33.09, 35.10), (33.10, 35.50), (33.28, 35.62), (33.45, 35.82), (33.82, 36.08), (33.90, 36.33), (34.20, 36.60), (34.50, 36.40),
           (34.69, 36.30), (34.64, 35.97), (34.40, 35.80), (34.25, 35.65), (33.90, 35.46), (33.55, 35.36), (33.27, 35.19)]  # rough outline
FIELDS = ["time_utc", "aircraft", "over_lebanon", "low_near_beirut", "position_checked", "poor_position"]


def inside(lat, lon, shape=LEBANON):
    hit = False
    for (a, b), (c, d) in zip(shape, shape[1:] + shape[:1]):
        if (a > lat) != (c > lat) and lon < (d - b) * (lat - a) / (c - a) + b:
            hit = not hit
    return hit


def miles(lat, lon, to=AIRPORT):
    return 60 * math.hypot(lat - to[0], (lon - to[1]) * math.cos(math.radians(lat)))


def count(aircraft, now):
    flying = [a for a in aircraft if a.get("lat") is not None and a.get("alt_baro") not in (None, "ground") and a.get("seen_pos", 0) < 60]
    checked = [a for a in flying if a.get("type", "").startswith("adsb") and a.get("nac_p") is not None]
    return {"time_utc": f"{now:%Y-%m-%dT%H:%MZ}", "aircraft": len(flying), "over_lebanon": sum(inside(a["lat"], a["lon"]) for a in flying),
            "low_near_beirut": sum(a["alt_baro"] <= 10000 and miles(a["lat"], a["lon"]) <= 30 for a in flying),
            # NACp below 8: the aircraft itself does not trust its position to 93 m, a common sign of GPS jamming.
            "position_checked": len(checked), "poor_position": sum(a["nac_p"] < 8 for a in checked)}


def main(root=Path("data/flights")):
    now = dt.datetime.now(dt.timezone.utc)
    new, _ = save(root, [count(fetch(API)["ac"], now)], FIELDS)
    if new:
        r = new[0]
        print(f"{r['aircraft']} aircraft around Lebanon at {r['time_utc'][11:16]} UTC, {r['over_lebanon']} of them over it")


if __name__ == "__main__":
    main()

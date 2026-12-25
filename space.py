"""Add the space weather of each full hour to data/space/.

The feeds have one value per minute and only go back 6 hours, so a run adds the last 5 hours that are missing.
Source: NOAA Space Weather Prediction Center.
"""
import datetime as dt, statistics
from pathlib import Path

from common import fetch, save

API = "https://services.swpc.noaa.gov/json"
FIELDS = ["time_utc", "kp_max", "wind_km_s", "density_cm3", "field_nt", "bz_min_nt", "xray_max_w_m2", "xray_class"]


def flare_class(flux):
    """The usual letter and number, e.g. 2.4e-5 W/m2 is M2.4."""
    for letter, base in (("X", 1e-4), ("M", 1e-5), ("C", 1e-6), ("B", 1e-7)):
        if flux >= base:
            return f"{letter}{flux / base:.1f}"
    return f"A{flux / 1e-8:.1f}"


def by_hour(rows, name):
    hours = {}
    for r in rows:
        if r.get(name) is not None:
            hours.setdefault(r["time_tag"][:13], []).append(float(r[name]))
    return hours


def hourly(wind, mag, xray, kp, now):
    """One row per hour that is over. An hour with a feed missing waits until it is 4 hours old, in case it still comes."""
    wind, mag = ([r for r in rows if r["active"]] for rows in (wind, mag))
    feeds = {"speed": by_hour(wind, "proton_speed"), "density": by_hour(wind, "proton_density"), "bt": by_hour(mag, "bt"),
             "bz": by_hour(mag, "bz_gsm"), "xray": by_hour([r for r in xray if r["energy"] == "0.1-0.8nm"], "flux"),
             "kp": by_hour(kp, "estimated_kp")}
    out = []
    for ago in range(5, 0, -1):
        hour = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=ago)
        age = now - hour - dt.timedelta(hours=1)
        v = {k: f.get(f"{hour:%Y-%m-%dT%H}", []) for k, f in feeds.items()}
        full = all(len(x) >= 30 for x in v.values())
        if age < dt.timedelta(minutes=10) or not (full or (age >= dt.timedelta(hours=3) and any(v.values()))):
            continue
        peak = max(v["xray"], default=None)
        out.append({"time_utc": f"{hour:%Y-%m-%dT%H:%MZ}", "kp_max": max(v["kp"], default=None),
                    "wind_km_s": round(statistics.mean(v["speed"])) if v["speed"] else None,
                    "density_cm3": round(statistics.mean(v["density"]), 1) if v["density"] else None,
                    "field_nt": round(statistics.mean(v["bt"]), 1) if v["bt"] else None, "bz_min_nt": min(v["bz"], default=None),
                    "xray_max_w_m2": f"{peak:.2e}" if peak else None, "xray_class": flare_class(peak) if peak else None})
    return out


def main(root=Path("data/space")):
    now = dt.datetime.now(dt.timezone.utc)
    feeds = [fetch(f"{API}/{p}.json") for p in ("rtsw/rtsw_wind_1m", "rtsw/rtsw_mag_1m", "goes/primary/xrays-6-hour", "planetary_k_index_1m")]
    new, _ = save(root, hourly(*feeds, now), FIELDS)
    if new:
        r = new[-1]
        facts = [f"solar wind {r['wind_km_s']} km/s" if r["wind_km_s"] else "", f"Kp {r['kp_max']}" if r["kp_max"] else "",
                 f"X-rays {r['xray_class']}" if r["xray_class"] else ""]
        print(f"Space weather up to {r['time_utc'][11:13]}h UTC: {', '.join(x for x in facts if x)}")


if __name__ == "__main__":
    main()

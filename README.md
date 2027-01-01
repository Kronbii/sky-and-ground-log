# Sky and ground log

Space weather, earthquakes in the eastern Mediterranean and air traffic over Lebanon, saved every hour by GitHub Actions.
The public feeds are made for the latest values, and some only go back a few hours; this repo keeps them.

| Folder | What | One row per |
|---|---|---|
| `data/space/` | Kp index, solar wind speed and density, magnetic field, X-rays and flare class | hour |
| `data/quakes/` | time, magnitude, depth and place of every earthquake EMSC located in 30-40° N, 25-40° E | earthquake |
| `data/flights/` | number of aircraft around and over Lebanon, and how many did not trust their own position | count, about once an hour |

There is one CSV per month. Times are UTC.

- **`reports/`** has a page with a chart for each log and finished day. Each comes in as a pull request.
- **Issues** are opened for earthquakes of M4 or more (M2.5 within 300 km of Beirut), geomagnetic storms from Kp 5 and solar
  flares from class M1, and closed when they are over.
- **Discussions** has a short briefing every morning.

All of it is written by the scripts here and in [my profile repo](https://github.com/Kronbii/Kronbii/tree/main/autopilot),
without anybody checking it.

## Good to know

- **Earthquakes get revised.** The magnitude and the place often change in the first hours. The log asks for the last 3 days
  each time and updates its rows; `updated_utc` says when EMSC last changed one. `kind` is `ke` for a known earthquake, other
  codes are for suspected ones and blasts.
- **The aircraft counts are a lower limit.** They only have the aircraft that volunteer receivers hear, and there are few of
  those near Lebanon. The outline of Lebanon in the script is rough. Only counts are saved, no callsigns or registrations.
- **`poor_position`** counts the aircraft that report a position accuracy worse than 93 m (NACp below 8), out of the
  `position_checked` ones. GPS jamming is a common reason.
- **Gaps.** Space weather can be caught up for 5 hours and earthquakes for 3 days. Aircraft counts cannot: an hour without a
  run stays empty.

To run a log yourself: `python3 space.py`, `quakes.py` or `flights.py` (no packages needed).

## Sources

- Space weather: [NOAA Space Weather Prediction Center](https://www.swpc.noaa.gov).
- Earthquakes: [EMSC](https://www.seismicportal.eu), the European-Mediterranean Seismological Centre.
- Aircraft: [adsb.lol](https://adsb.lol), under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/); so are the
  counts in `data/flights/`. The code is under the MIT licence.

Built by Rami Kronbi, engineer in Beirut — [ramikronbi.com](https://ramikronbi.com)

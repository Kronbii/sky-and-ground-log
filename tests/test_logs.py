import datetime as dt, sys, tempfile, unittest, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import chart, common, flights, quakes, report, space, watch

NOW = dt.datetime(2026, 12, 25, 12, 15, tzinfo=dt.timezone.utc)


def minutes(hour, n=60, **values):
    return [{"time_tag": f"2026-12-25T{hour:02}:{m:02}:00", "active": True, "energy": "0.1-0.8nm", **values} for m in range(n)]


def quake(**more):
    return {"time_utc": "2026-12-25T10:00:00Z", "magnitude": "3.1", "scale": "ml", "depth_km": "10", "lat": "34.0", "lon": "35.0", "region": "Lebanon", "kind": "ke", "id": "a",
            "updated_utc": "2026-12-25T10:05:00Z", **more}


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class Save(Folder):
    def test_second_run_adds_nothing(self):
        for expected in (1, 0):
            self.assertEqual(len(common.save(self.dir, [quake()], quakes.FIELDS, key="id", updated="updated_utc")[0]), expected)

    def test_revision_replaces_the_row(self):
        def save(**more):
            return [len(x) for x in common.save(self.dir, [quake(**more)], quakes.FIELDS, key="id", updated="updated_utc")]
        save()
        self.assertEqual(save(magnitude="3.4", updated_utc="2026-12-25T11:00:00Z"), [0, 1])
        self.assertEqual(save(magnitude="3.0"), [0, 0])  # an older version of it
        self.assertEqual(save(magnitude="3.4", updated_utc="2026-12-25T12:00:00Z"), [0, 0])  # nothing but the update time is new
        self.assertEqual([r["magnitude"] for r in common.read(self.dir, "2026-12-25")], ["3.4"])


class Space(unittest.TestCase):
    def feeds(self, hour, kp=60):
        return minutes(hour, proton_speed=500, proton_density=2.0), minutes(hour, bt=5.0, bz_gsm=-3.0), minutes(hour, flux=2.4e-5), minutes(hour, kp, estimated_kp=4.33)

    def test_full_hour(self):
        (row,) = space.hourly(*self.feeds(11), NOW)
        self.assertEqual([row[k] for k in ("time_utc", "kp_max", "wind_km_s", "bz_min_nt", "xray_class")], ["2026-12-25T11:00Z", 4.33, 500, -3.0, "M2.4"])

    def test_hour_with_a_missing_feed_waits(self):
        self.assertEqual(space.hourly(*self.feeds(11, kp=0), NOW), [])
        (row,) = space.hourly(*self.feeds(8, kp=0), NOW)
        self.assertEqual((row["time_utc"], row["kp_max"]), ("2026-12-25T08:00Z", None))

    def test_inactive_satellite_is_left_out(self):
        wind, *rest = self.feeds(11)
        wind += [{**r, "active": False, "proton_speed": 900} for r in wind]
        self.assertEqual(space.hourly(wind, *rest, NOW)[0]["wind_km_s"], 500)


class Flights(unittest.TestCase):
    def test_places(self):
        self.assertTrue(flights.inside(33.85, 35.86) and flights.inside(34.43, 35.85))  # Zahle, Tripoli
        self.assertFalse(flights.inside(33.51, 36.29) or flights.inside(34.88, 33.63) or flights.inside(33.9, 35.2))  # Damascus, Larnaca, the sea

    def test_counts(self):
        plane = {"lat": 33.85, "lon": 35.86, "alt_baro": 9000, "type": "adsb_icao", "nac_p": 9, "seen_pos": 1}
        got = flights.count([plane, {**plane, "nac_p": 0, "alt_baro": 30000}, {**plane, "type": "mlat"}, {**plane, "alt_baro": "ground"}, {"alt_baro": 100}], NOW)
        self.assertEqual([got[k] for k in flights.FIELDS[1:]], [3, 3, 2, 2, 1])


class Watch(Folder):
    def test_near_or_strong_earthquakes(self):
        rows = [quake(), quake(id="b", lat="39.0", lon="26.0"), quake(id="c", lat="39.0", lon="26.0", magnitude="4.2"), quake(id="d", kind="kx"), quake(id="e", magnitude="2.1")]
        self.assertEqual([e["key"] for e in watch.quakes(rows, NOW)], ["quake-a", "quake-c"])
        self.assertTrue(all(e["over"] for e in watch.quakes(rows, NOW + dt.timedelta(days=1))))

    def test_storm_and_flare(self):
        row = dict.fromkeys(space.FIELDS, "") | {"time_utc": "2026-12-25T11:00Z", "kp_max": "5.67", "xray_max_w_m2": "2.4e-05", "xray_class": "M2.4"}
        self.assertEqual([e["title"] for e in watch.sun([row], NOW)], ["Geomagnetic storm on 2026-12-25, Kp 5.67", "Strong solar flare on 2026-12-25, M2.4"])
        self.assertEqual(list(watch.sun([row | {"kp_max": "4", "xray_max_w_m2": "9e-06"}], NOW)), [])

    def test_briefing_without_the_forecast(self):
        common.save(self.dir / "quakes", [quake()], quakes.FIELDS, key="id")
        self.assertIn("M3.1, Lebanon, 10:00 UTC", watch.briefing(NOW, self.dir)["body"])


class Reports(Folder):
    def test_every_report_has_its_chart(self):
        for page in (ROOT / "reports").glob("*/*.md"):
            with self.subTest(page=str(page.relative_to(ROOT))):
                self.assertIn(f"]({page.stem}.svg)", page.read_text())
                self.assertTrue(ET.parse(page.with_suffix(".svg")).getroot().tag.endswith("svg"))

    def test_report_from_data(self):
        common.save(self.dir / "data/quakes", [quake()], quakes.FIELDS, key="id")
        made = report.main("2026-12-25", self.dir / "data", self.dir / "reports")
        self.assertEqual([r["title"] for r in made], ["Earthquakes report for 25 December 2026"])
        self.assertEqual(report.main("2026-12-24", self.dir / "data", self.dir / "reports"), [])

    def test_ticks_cover_the_values(self):
        for low, high in ((0, 5), (-17.2, 18.1), (3, 3), (585, 608)):
            t = chart.ticks(low, high)
            self.assertTrue(t[0] <= low and t[-1] >= high and 2 <= len(t) <= 8, (low, high, t))


if __name__ == "__main__":
    unittest.main()

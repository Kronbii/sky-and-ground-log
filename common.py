"""Shared by the logs: read a feed, and keep its rows in one CSV file per month. Python standard library only."""
import csv, gzip, json, time, urllib.request


def fetch(url, tries=3):
    for left in reversed(range(tries)):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sky-and-ground-log", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
            return json.loads(gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)
        except (OSError, EOFError, ValueError):  # ValueError: NOAA sometimes replaces a file while it is being read
            if not left:
                raise
            time.sleep(10)


def read(folder, period=""):
    """The rows whose time starts with `period`, e.g. 2026-12-25."""
    return [r for path in sorted(folder.glob(f"{period[:7]}*.csv")) for r in csv.DictReader(path.read_text().splitlines())
            if r["time_utc"].startswith(period)]


def save(folder, rows, fields, key="time_utc", updated=None):
    """Add the rows that are not in the files yet; returns (new rows, revised rows).

    A row that is already there stays as it is, unless its `updated` column is newer now.
    """
    new, revised, months = [], [], {}
    for row in rows:
        months.setdefault(row["time_utc"][:7], []).append({k: "" if row.get(k) is None else str(row[k]) for k in fields})
    for month, items in months.items():
        have = {r[key]: r for r in read(folder, month)}
        fresh = [r for r in items if r[key] not in have]
        newer = [r for r in items if r[key] in have and updated and r[updated] > have[r[key]][updated]]
        # An update time alone is no news.
        newer = [r for r in newer if any(r[k] != have[r[key]][k] for k in fields if k != updated)]
        if fresh or newer:
            have.update({r[key]: r for r in fresh + newer})
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / f"{month}.csv").open("w", newline="") as f:
                w = csv.DictWriter(f, fields, lineterminator="\n")
                w.writeheader()
                w.writerows(sorted(have.values(), key=lambda r: (r["time_utc"], r[key])))
            new, revised = new + fresh, revised + newer
    return new, revised

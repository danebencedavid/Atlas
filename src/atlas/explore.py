"""Build the live explorer from existing evidence, independently of archive retention."""
from __future__ import annotations

import calendar
import json
from datetime import date, datetime, timedelta, timezone
from importlib.resources import files

import pandas as pd

from atlas.dates import local_period_to_utc_bounds
from atlas.hungaromet import _parse_station_csv, _rolling_cache_path, _zip_text
from atlas.serialization import json_ready


def daily_observations(frame, zone="Europe/Budapest", minutes=10, minimum=0.95):
    """Count exact local-day slots. No duplicate or off-grid observation fills a gap."""
    if frame.empty:
        return {}
    frame = frame.copy()
    t = pd.to_datetime(frame["time"], utc=True, errors="coerce")
    valid = t.notna() & ~t.duplicated(keep=False) & t.eq(t.dt.floor(f"{minutes}min"))
    frame = frame.loc[valid].set_index(t[valid]).sort_index()
    result = {}
    for day, group in frame.groupby(frame.index.tz_convert(zone).date):
        start, stop = local_period_to_utc_bounds(day, day, zone)
        expected = int((stop - start).total_seconds() / (60 * minutes))
        row = dict(n=len(group), expected=expected)
        for key, column, operation in (
            ("min", "temperature_c", "min"), ("max", "temperature_c", "max"),
            ("mean", "temperature_c", "mean"), ("rain", "precipitation_mm", "sum"),
            ("gust", "wind_gust_ms", "max"),
        ):
            series = pd.to_numeric(group.get(column, pd.Series(dtype=float)), errors="coerce")
            series = series[series.abs() < float("inf")]
            if key in ("rain", "gust"):
                series = series[series >= 0]
            row[key] = None
            if len(series) >= minimum * expected:
                row[key] = round(float(series.agg(operation)), 2)
                if key == "min":
                    row["lowAt"] = series.idxmin().tz_convert(zone).strftime("%H:%M %Z")
        result[day.isoformat()] = row
    return result


def collect_days(config, end, station, *, demo=False, persist=False):
    """Prefer saved editions. Keep earlier years even after the rolling export resets."""
    zone = config.location.timezone
    if demo:
        return daily_observations(station.frame, zone, minutes=60)
    minimum = config.operations.minimum_station_coverage
    reports = config.outputs.reports_dir
    store = reports / "observations"
    days = {}
    for path in sorted(store.glob("????.json")):
        days.update(json.loads(path.read_text(encoding="utf-8")))
    today = datetime.now(timezone.utc).date()
    cache = _rolling_cache_path(config, f"station_{config.hungaromet.station_id}_recent", today)
    if cache.exists():
        annual = _parse_station_csv(_zip_text(cache.read_bytes()))
        for key, row in daily_observations(annual, zone, minimum=minimum).items():
            if row["n"] >= minimum * row["expected"]:
                days[key] = row
    days.update(daily_observations(station.frame, zone, minimum=minimum))
    for path in sorted((reports / "daily").glob("????-??-??/data/daily_station_observations.csv")):
        key = path.parents[1].name
        if key > end.isoformat() or path.stat().st_size < 5:
            continue
        row = daily_observations(pd.read_csv(path), zone, minimum=minimum).get(key)
        if row and row["n"] >= minimum * row["expected"]:
            days[key] = row
    days = {k: days[k] for k in sorted(days) if k <= end.isoformat()}
    if persist:
        store.mkdir(parents=True, exist_ok=True)
        for year in sorted({k[:4] for k in days}):
            subset = {k: row for k, row in days.items() if k.startswith(year)}
            (store / f"{year}.json").write_text(json.dumps(subset, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return days


def climate_history(climate):
    """Keep actual calendar dates, including Feb 29 only where it exists."""
    history = {}
    clean = climate.drop_duplicates("date", keep=False).sort_values("date")
    for day, temp, rain in clean[["date", "temperature_2m_mean", "precipitation_sum"]].itertuples(index=False):
        history.setdefault(day.strftime("%m-%d"), []).append(
            [day.year, round(temp, 2) if pd.notna(temp) else None,
             round(rain, 2) if pd.notna(rain) and rain >= 0 else None]
        )
    return json_ready(history)


def longest_run(rows, key, predicate):
    best = current = 0
    last = first = None
    for stamp, row in sorted(rows.items()):
        day = date.fromisoformat(stamp)
        if last is None or day - last != timedelta(days=1):
            current = 0
        value = row.get(key)
        current = current + 1 if value is not None and predicate(value) else 0
        if current > best:
            best, first = current, day - timedelta(days=current - 1)
        last = day
    return {"days": best, "start": first.isoformat() if first else None}


def year_summary(days, year, end):
    rows = {k: v for k, v in days.items() if k.startswith(str(year))}
    months = []
    for m in range(1, 13):
        values = [r for k, r in rows.items() if int(k[5:7]) == m]
        temps = [r["mean"] for r in values if r["mean"] is not None]
        rain = [r["rain"] for r in values if r["rain"] is not None]
        lows = [r["min"] for r in values if r["min"] is not None]
        months.append(dict(name=calendar.month_abbr[m], days=calendar.monthrange(year, m)[1],
                           tempN=len(temps), rainN=len(rain), lowN=len(lows),
                           mean=round(sum(temps) / len(temps), 1) if temps else None,
                           rain=round(sum(rain), 1) if rain else None,
                           frost=sum(v < 0 for v in lows) if lows else None))
    extremes = {}
    for key in ("min", "max", "gust", "rain"):
        sample = [(row[key], k) for k, row in rows.items() if row[key] is not None]
        extremes[key] = (min if key == "min" else max)(sample, default=None)
    through = min(end, date(year, 12, 31))
    return dict(year=year, through=through.isoformat(), months=months, extremes=extremes,
                expected=(through - date(year, 1, 1)).days + 1,
                count=sum(m["tempN"] for m in months),
                frost=longest_run(rows, "min", lambda v: v < 0),
                dry=longest_run(rows, "rain", lambda v: v < 1))


def publish_explore(config, end, station, climate, *, demo=False, persist=False):
    from atlas.site import _page_document
    from atlas.yearbook import write_yearbook

    site = config.outputs.site_dir
    days = collect_days(config, end, station, demo=demo, persist=persist)
    books = {}
    for year in sorted({int(k[:4]) for k in days} | {end.year}):
        book = year_summary(days, year, end)
        books[str(year)] = book
        write_yearbook(site / f"yearbook-{year}.pdf", days, book, demo)
    payload = dict(days=days, end=end, history=climate_history(climate), books=books,
                   minimum=round(config.operations.minimum_station_coverage * 100),
                   reports=[k for k in days if (config.outputs.reports_dir / "daily" / k / "index.html").exists()],
                   baseline=[config.climatology.standard_start_year, config.climatology.standard_end_year])
    assets = files("atlas") / "assets"
    css = (assets / "explore.css").read_text(encoding="utf-8")
    js = (assets / "explore.js").read_text(encoding="utf-8")
    raw = json.dumps(json_ready(payload), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    content = f"""<style>{css}</style><div class="explorer" id="explorer"></div>
<noscript>Interactive views require JavaScript. <a href="yearbook-{end.year}.pdf">Read the {end.year} yearbook</a>.</noscript>
<script id="explore-data" type="application/json">{raw}</script><script>{js}</script>"""
    document = _page_document(
        config, "explore.html", "Weather Calendar", "Explore Debrecen weather records and historical comparisons.",
        content, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "explore", "Demonstration edition with synthetic data." if demo else None,
    )
    (site / "explore.html").write_text(document, encoding="utf-8")

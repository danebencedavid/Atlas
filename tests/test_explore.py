import json
from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from atlas.config import AtlasConfig, OutputConfig
from atlas.dates import local_period_to_utc_bounds
from atlas.explore import climate_history, collect_days, daily_observations, longest_run, publish_explore, year_summary
from atlas.hungaromet import StationObservations
from atlas.site import _on_this_day, _page_document, _restyle_archived_document


def test_daily_history_excludes_february_28_proxies_and_current_year():
    climate = SimpleNamespace(full_record_table=pd.DataFrame({
        "baseline_year": [2016, 2019, 2020, 2024],
        "temperature_mean_c": [1., -7., 4., 12.],
    }))
    summary = _on_this_day("2024-02-29", climate)
    assert "2 earlier years" in summary
    assert "1.0°C in 2016" in summary and "4.0°C in 2020" in summary
    assert "2019" not in summary and "2024" not in summary


def station(day):
    lo, hi = local_period_to_utc_bounds(day, day, "Europe/Budapest")
    frame = pd.DataFrame(dict(time=pd.date_range(lo, hi, freq="10min", inclusive="left"),
                              temperature_c=0., precipitation_mm=0., wind_gust_ms=4.))
    return StationObservations(frame, 64711, "Debrecen Airport", [])


@pytest.mark.parametrize("day, count", [(date(2026, 3, 29), 138), (date(2026, 10, 25), 150)])
def test_calendar_uses_real_local_days(day, count):
    obs = station(day)
    row = daily_observations(obs.frame)[str(day)]
    assert row["n"] == row["expected"] == count
    assert row["min"] == 0


def test_missing_measurements_and_duplicates_do_not_create_streaks():
    frame = station(date(2026, 12, 12)).frame
    frame.loc[0, "temperature_c"] = -6
    frame.loc[1:12, "precipitation_mm"] = np.nan
    frame.loc[1, "time"] += pd.Timedelta(seconds=1)
    frame = pd.concat([frame, frame.iloc[:1]])
    row = daily_observations(frame)["2026-12-12"]
    assert row["min"] == 0 and row["rain"] is None and row["n"] == 142
    days = {"2026-12-01": {"min": -1}, "2026-12-03": {"min": -2},
            "2026-12-04": {"min": None}, "2026-12-05": {"min": -1},
            "2026-12-06": {"min": -1}, "2026-12-07": {"min": 0}}
    assert longest_run(days, "min", lambda v: v < 0) == {"days": 2, "start": "2026-12-05"}


def test_calendar_preserves_prior_year_and_respects_frozen_edition(tmp_path):
    cfg = AtlasConfig(outputs=OutputConfig(tmp_path/"data", tmp_path/"reports", tmp_path/"site"))
    first = date(2025, 12, 31)
    row = station(first)
    path = tmp_path/"reports"/"daily"/str(first)/"data"
    path.mkdir(parents=True)
    row.frame.assign(temperature_c=-2.).to_csv(path/"daily_station_observations.csv", index=False)
    days = collect_days(cfg, first, row, persist=True)
    assert days[str(first)]["min"] == -2
    second = date(2026, 1, 1)
    next_days = collect_days(cfg, second, station(second))
    assert set(next_days) == {str(first), str(second)}
    assert year_summary(next_days, 2025, second)["count"] == 1
    assert year_summary(next_days, 2026, second)["months"][0]["frost"] == 0


def test_explore_build_keeps_leap_days_and_writes_pdf(tmp_path):
    cfg = AtlasConfig(outputs=OutputConfig(tmp_path/"data", tmp_path/"reports", tmp_path))
    climate = pd.DataFrame(dict(date=[date(2020, 2, 29), date(2019, 2, 28)],
                                temperature_2m_mean=[1., 0.], precipitation_sum=[np.nan, 0.]))
    assert climate_history(climate)["02-29"] == [[2020, 1., None]]
    day = date(2026, 12, 12)
    publish_explore(cfg, day, station(day), climate)
    assert (tmp_path/"yearbook-2026.pdf").read_bytes().startswith(b"%PDF-")
    text = (tmp_path/"explore.html").read_text(encoding="utf-8")
    assert 'id="weather-launch"' in text
    assert '<dialog id="weather-tools" aria-labelledby="weather-title">' in text
    assert 'data-explore-view' not in text.split('<header class="site-header"')[1].split('</header>')[0]
    assert not (tmp_path/"replay.html").exists()
    assert "replay.html" not in text
    for view in ("calendar", "frost", "history", "season", "yearbook", "streaks"):
        assert f'href="#{view}" data-explore-view="{view}"' in text
    assert 'class="primary-nav"' not in text
    assert 'class="page-intro"' in text
    assert '<thead><tr>' in text
    payload = json.loads(text.split('id="explore-data" type="application/json">')[1].split('</script>')[0])
    assert payload["books"]["2026"]["extremes"]["gust"] == [4., str(day)]
    assert "history" in payload


@pytest.mark.parametrize("family, prefix", [
    ("home", ""), ("public", ""), ("analysis", "../"), ("archive", "../"),
    ("summary", ""), ("records", ""),
])
def test_weather_tools_in_topbar_only(family, prefix):
    document = _page_document(AtlasConfig(), "index.html", "Test", "", "", "", family)
    sidebar = document.split('<header class="site-header"')[1].split('</header>')[0]
    assert "explore.html" not in sidebar
    assert document.count('id="weather-launch"') == 1
    assert document.count('<dialog id="weather-tools"') == 1
    assert document.count(f'href="{prefix}explore.html#') == 6


@pytest.mark.parametrize("family, archive_href", [
    ("public", "../../index.html"), ("analysis", "../../../index.html"),
])
def test_saved_editions_link_to_live_weather_tools(tmp_path, family, archive_href):
    page = tmp_path / "index.html"
    page.touch()
    root = archive_href.removesuffix("index.html") + "../"
    for original in (
        "<html><head></head><body><main>Saved</main></body></html>",
        _page_document(AtlasConfig(), "index.html", "Test", "", "Saved", "", family),
    ):
        document = original
        for _ in range(2):
            document = _restyle_archived_document(document, page, family, archive_href)
            assert document.count('<dialog id="weather-tools"') == 1
            assert document.count('<style data-weather-tools>') == 1
            assert document.count(f'href="{root}explore.html#') == 6
            assert 'href="explore.html#' not in document
            assert "Saved" in document

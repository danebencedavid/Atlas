from datetime import date, datetime, timezone

import pytest

from atlas import publication
from atlas.site import _publication_strip


TARGET = date(2026, 12, 12)
NOW = datetime(2026, 12, 13, 10, 41, tzinfo=timezone.utc)


@pytest.fixture
def pages():
    daily = _publication_strip("public", str(TARGET), "2026-12-13 10:30 UTC", True)
    return {
        "report.html": daily,
        "analysis/index.html": _publication_strip(
            "analysis", "2026-12-10 to 2026-12-12", "2026-12-13 10:30 UTC", True
        ),
        "archive/daily/2026-12-12/index.html": daily,
        "index.html": "Latest edition<strong>2026-12-12 &rarr;</strong>"
                      "Current window<strong>2026-12-10 to 2026-12-12 &rarr;</strong>",
    }


def test_current_site_skips_build_but_any_stale_page_triggers_recovery(pages):
    assert not publication.needs_build(NOW, pages.__getitem__)
    for path in pages:
        stale = {**pages, path: pages[path].replace("2026-12-12", "2026-12-11")}
        assert publication.needs_build(NOW, stale.__getitem__)
    pages["report.html"] = _publication_strip("public", str(TARGET), "now", False)
    assert publication.needs_build(NOW, pages.__getitem__)


@pytest.mark.parametrize("hour", [0, 1, 23])
def test_outside_publication_window_does_not_fetch_or_publish(hour):
    assert not publication.needs_build(NOW.replace(hour=hour), lambda _: pytest.fail("fetched"))


@pytest.mark.parametrize("hour", [2, 5, 9])
def test_early_recovery_checks_for_stale_editions(hour, pages):
    assert publication.needs_build(NOW.replace(hour=hour), lambda _: "")
    assert not publication.needs_build(NOW.replace(hour=hour), pages.__getitem__)


def test_local_calendar_rollover_in_winter_and_summer():
    assert publication.target_day(NOW.replace(hour=22)) == TARGET
    assert publication.target_day(NOW.replace(hour=23)) == date(2026, 12, 13)
    assert publication.target_day(NOW.replace(month=7, hour=22)) == date(2026, 7, 13)


def test_verify_retries_propagation_and_fails_if_still_stale(monkeypatch, pages):
    monkeypatch.setattr(publication.time, "sleep", lambda _: None)
    responses = iter([OSError("temporarily unavailable"), "", *pages.values()])

    def read(_):
        response = next(responses)
        if isinstance(response, OSError):
            raise response
        return response

    monkeypatch.setattr(publication, "read_live", read)
    publication.verify_live(TARGET, attempts=3)
    monkeypatch.setattr(publication, "read_live", lambda _: "")
    with pytest.raises(RuntimeError, match="Could not verify"):
        publication.verify_live(TARGET, attempts=2)

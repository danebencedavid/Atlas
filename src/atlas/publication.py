"""Lightweight Pages checks for Actions. Only the standard library is needed."""

from __future__ import annotations

import argparse
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


SITE = "https://danebencedavid.github.io/Atlas"
BUDAPEST = ZoneInfo("Europe/Budapest")


def target_day(now: datetime) -> date:
    return now.astimezone(BUDAPEST).date() - timedelta(days=1)


def read_live(path: str) -> str:
    # Pages can cache the old edition for ten minutes after a deployment.
    request = Request(f"{SITE}/{path}?atlas_check={time.time_ns()}", headers={"Cache-Control": "no-cache"})
    try:
        with urlopen(request, timeout=15) as response:
            return response.read().decode("utf-8")
    except HTTPError as exc:
        if exc.code == 404:
            return ""
        raise


def stale_page(target: date, read: Callable[[str], str]) -> str | None:
    """Check the visible reporting periods, never the build time or run status."""
    window = f"{target - timedelta(days=2)} to {target}"
    for path, period in (
        ("report.html", str(target)),
        ("analysis/index.html", window),
        (f"archive/daily/{target}/index.html", str(target)),
    ):
        page = read(path)
        if (
            f"<span>Observed period</span><strong>{period}</strong>" not in page
            or 'data-state="complete"' not in page
        ):
            return f"{path} does not show a complete edition for {period}"
    home = read("index.html")
    if f"Latest edition<strong>{target} " not in home or f"Current window<strong>{window} " not in home:
        return f"index.html does not list the editions ending {target}"
    return None


def needs_build(now: datetime, read: Callable[[str], str]) -> bool:
    # Both cron events can arrive many hours late, even after local midnight.
    # Allow early recovery once yesterday is closed and the station's now
    # feed covers the night. The build still validates every required input.
    target = target_day(now)
    utc = now.astimezone(timezone.utc)
    if utc.hour < 2 or now.astimezone(BUDAPEST).date() != utc.date():
        print(f"Waiting for the publication window for {target}.")
        return False
    reason = stale_page(target, read)
    print(reason or f"Atlas is already current through {target}.")
    return reason is not None


def verify_live(target: date, attempts: int = 12) -> None:
    for attempt in range(attempts):
        try:
            reason = stale_page(target, read_live)
        except OSError as exc:
            reason = str(exc)
        if not reason:
            print(f"Verified the live Atlas edition ending {target}.")
            return
        print(reason, flush=True)
        if attempt + 1 < attempts:
            time.sleep(20)
    raise RuntimeError(f"Could not verify the live {target} edition. Recovery will retry.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["plan", "verify-site", "verify-live"])
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    target = target_day(now)
    if args.command == "plan":
        build = needs_build(now, read_live)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"build={str(build).lower()}", file=output)
    elif args.command == "verify-site":
        reason = stale_page(target, lambda path: (Path("site") / path).read_text(encoding="utf-8"))
        if reason:
            raise RuntimeError(reason)
        print(f"Verified generated Atlas edition ending {target}.")
    else:
        verify_live(target)


if __name__ == "__main__":
    main()

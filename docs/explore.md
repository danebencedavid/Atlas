# Explore Debrecen

Open **Weather tools** using the grid icon at the top right of any report. Select a tool, or press Escape to return. Saved reports open the latest tools. The six direct links use `explore.html` with `#calendar`, `#frost`, `#history`, `#season`, `#yearbook` and `#streaks`.

The calendar, frost view, historical comparison, season tracker and annual tables run locally with the data embedded in the page. `atlas --demo` generates these views with synthetic data. The real build uses `atlas --refresh --require-latest`.

## Daily evidence

The calendar uses HungaroMet Debrecen Airport station 64711. Local midnight to midnight has 138, 144 or 150 ten-minute slots, depending on the clock change. A duplicated slot is excluded in full. An off-grid time cannot repair a missing interval. Temperature, precipitation and gust must each pass the configured coverage threshold, normally 95%. A passing day can still have missed extremes or unrecorded rainfall. A displayed low is the lowest available reading and the stated time is its first occurrence. Rain is the sum of available ten-minute amounts.

The rolling annual export already downloaded for the daily build fills dates before the first saved edition. Reports with adequate archived station coverage take precedence over later captures. Strict production builds store compact yearly aggregates in `reports/observations/YYYY.json`. This preserves earlier years after provider rollover without adding a provider request or changing an edition bundle. The calendar links to a report only when the corresponding edition exists. Older reports can lead to the verified monthly download.

A frost day has a measured low below 0°C. A hot day reaches 30°C. A wet day has at least 1 mm of rain and a dry day has less. Streaks require consecutive local dates with valid values and can cross calendar years. Calendar streaks run through the selected day. Annual longest runs are clipped to that year. The earliest start wins a tie.

## Historical and seasonal comparisons

On this day uses the same month and day in earlier cached ERA5 years, including February 29 only in leap years. The historical mean is a mean of daily means. The high and low are the extreme daily means within the sample. The climate normal requires 80% of the configured reference years, so February 29 generally has no reported normal.

The season starts on December 1, March 1, June 1 or September 1. Temperature departure and precipitation totals use separate sets of dates with both an airport measurement and a reference value. The comparison counts earlier ERA5 seasons with a lower mean over the same paired dates. A missing date excludes the corresponding historical season from this count. A point measurement and a reanalysis grid cell have different spatial coverage. These are descriptive comparisons, not official records.

## Yearbook

Each build writes a one-page PDF per represented year and updates the year selector. The source remains the daily station series. The current book is provisional through the latest report. Monthly denominators count usable measurements and include the full calendar month for context. Gray cells mark unavailable and future dates. ReportLab packages the printable edition without a browser or external rendering service. Live Explore pages and PDFs stay outside the frozen three-day archives.

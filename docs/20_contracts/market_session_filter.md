- status: active
- canonical_for: market_session_filter
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-01
- owner: market_data

# Market Session Filter

## Purpose

This file defines the explicit contract for the session-aware filter used by
`app/market_data/tick_staging.py` when staged tick files are built with
`market_hours_only = true`.

It exists so downstream consumers do not need to reverse-engineer session rules
from implementation details.

This is a narrow contract for the current staging lane. It is not a full
exchange-calendar specification.

## Applies To

- staged tick-to-daily-bar adaptation from Massive-style gzip CSV flat files
- `stream_ticks_to_daily_bars(...)` with `market_hours_only = true`
- lane-scoped staged outputs and their manifests

## Does Not Apply To

- canonical bar persistence semantics outside staging
- broker execution calendars
- feature, label, training, prediction, or simulation session logic
- any future full exchange-calendar engine

## Current Scope

When `market_hours_only = true`, the staging lane:

- converts `participant_timestamp` from UTC nanoseconds to `America/New_York`
- assigns each retained trade to the New York market date
- retains only rows that fall on recognized trading days
- retains only rows whose local market time falls within the configured regular
  session window for that trading day
- uses a regular market open of `09:30:00`
- uses a regular market close of `16:00:00`
- uses an early close of `13:00:00` for supported early-close dates
- records the applied filter policy in the staged `manifest.json`

## Trading-Day Rules Covered

The current implementation covers:

- weekdays only
- the following holiday families, including simple observed-date handling:
  - New Year's Day
  - Martin Luther King Jr. Day
  - Presidents Day
  - Good Friday
  - Memorial Day
  - Juneteenth
  - Independence Day
  - Labor Day
  - Thanksgiving
  - Christmas
- the following early-close families:
  - July 3 when it is a weekday and not already a holiday
  - the day after Thanksgiving
  - Christmas Eve when it is a weekday and not already a holiday

## Explicit Non-Goals

This contract intentionally does not promise:

- a complete historical NYSE calendar
- special one-off exchange closures
- unscheduled closures due to national events or emergencies
- venue-specific calendars beyond the current minimal NYSE-oriented rule set
- intraday halt modeling
- auction semantics
- premarket or after-hours session support
- early-close families beyond the explicitly covered set

## Downstream Assumptions Allowed

Downstream consumers may assume:

- rows staged with `market_hours_only = true` were filtered against the current
  minimal NYSE-oriented session policy
- retained rows were bucketed by `America/New_York` market date
- rows outside supported session windows were excluded before bar aggregation
- holiday and early-close handling is deterministic for the covered rule set
- the staged manifest declares whether the session filter was applied

Downstream consumers must not assume:

- the staged output represents a complete exchange-calendar truth source
- every historical edge case or special closure is modeled
- the current filter is sufficient for broker execution policy
- premarket and after-hours observations were retained

## Manifest Requirements

When the filter is active, staged manifests must record:

- `filters.market_hours_only = true`
- `filters.session_filter = "nyse_session_v1"`
- `filters.calendar = "XNYS_v1"`
- `filters.regular_market_open_time = "09:30:00"`
- `filters.regular_market_close_time = "16:00:00"`
- `filters.early_market_close_time = "13:00:00"`

When the filter is inactive, staged manifests must record:

- `filters.market_hours_only = false`
- `filters.session_filter = "none"`
- `filters.calendar = null`

## Operational Guidance

- use this filter to build research-oriented regular-session daily bars from raw
  tick flat files
- do not describe this contract as a full exchange calendar
- if broader calendar correctness becomes necessary, add a new versioned session
  filter contract rather than silently broadening `nyse_session_v1`

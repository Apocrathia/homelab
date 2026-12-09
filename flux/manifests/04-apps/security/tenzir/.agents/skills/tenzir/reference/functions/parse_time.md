---
title: "parse_time"
canonical: https://tenzir.com/docs/reference/functions/parse_time
source: https://tenzir.com/docs/reference/functions/parse_time.md
section: "Docs"
---

# parse_time

> Parses a time from a string that follows a specific format.

Parses a time from a string that follows a specific format.

```tql
parse_time(input: string, format: string, [reference=time, timezone=string]) -> time
```

## Description

The `parse_time` function matches the given `input` string against the `format` to construct a timestamp.

### `input: string`

The input string from which the timestamp should be extracted.

### `format: string`

The string that specifies the format of `input`, for example `"%m-%d-%Y"`. The allowed format specifiers are the same as for `strptime(3)`:

| Specifier | Description                            | Example                   |
| --------- | -------------------------------------- | ------------------------- |
| `%%`      | A literal `%` character                | `%`                       |
| `%a`      | Abbreviated weekday name               | `Mon`                     |
| `%A`      | Full weekday name                      | `Monday`                  |
| `%b`      | Abbreviated month name                 | `Jan`                     |
| `%B`      | Full month name                        | `January`                 |
| `%c`      | Date and time representation           | `Mon Jan 1 12:00:00 2024` |
| `%C`      | Century (year divided by 100)          | `20`                      |
| `%d`      | Day of month with zero padding         | `01`, `31`                |
| `%D`      | Equivalent to `%m/%d/%y`               | `01/31/24`                |
| `%e`      | Day of month with space padding        | `1`, `31`                 |
| `%F`      | Equivalent to `%Y-%m-%d`               | `2024-01-31`              |
| `%g`      | Last two digits of ISO week-based year | `24`                      |
| `%G`      | ISO week-based year                    | `2024`                    |
| `%h`      | Equivalent to `%b`                     | `Jan`                     |
| `%H`      | Hour in 24-hour format                 | `00`, `23`                |
| `%I`      | Hour in 12-hour format                 | `01`, `12`                |
| `%j`      | Day of year                            | `001`, `365`              |
| `%m`      | Month number                           | `01`, `12`                |
| `%M`      | Minute                                 | `00`, `59`                |
| `%n`      | Newline character                      | `\n`                      |
| `%p`      | AM/PM designation                      | `AM`, `PM`                |
| `%r`      | 12-hour clock time                     | `12:00:00 PM`             |
| `%R`      | Equivalent to `%H:%M`                  | `23:59`                   |
| `%S`      | Seconds                                | `00`, `59`                |
| `%t`      | Tab character                          | `\t`                      |
| `%T`      | Equivalent to `%H:%M:%S`               | `23:59:59`                |
| `%u`      | ISO weekday (Monday=1)                 | `1`, `7`                  |
| `%U`      | Week number (Sunday as first day)      | `00`, `52`                |
| `%V`      | ISO week number                        | `01`, `53`                |
| `%w`      | Weekday (Sunday=0)                     | `0`, `6`                  |
| `%W`      | Week number (Monday as first day)      | `00`, `52`                |
| `%x`      | Date representation                    | `01/31/24`                |
| `%X`      | Time representation                    | `23:59:59`                |
| `%y`      | Year without century                   | `24`                      |
| `%Y`      | Year with century                      | `2024`                    |
| `%z`      | UTC offset                             | `+0000`, `-0430`          |
| `%Z`      | Time zone abbreviation                 | `UTC`, `EST`              |

### `reference = time (optional)`

An optional timestamp that provides date context for formats whose year is missing. Parsed date fields win, and missing time fields don’t come from `reference`.

If the input contains a month and day but no year, `parse_time` chooses the year that places the parsed timestamp closest to the reference time.

If the input contains no date fields, `parse_time` chooses the date that places the parsed time of day closest to the reference time. Times shortly before or after midnight resolve to the adjacent day.

Other incomplete date formats, including dates built from week numbers such as `%G %V %u`, return null and emit a warning. ISO week fields next to a complete calendar date need no filling, so `parse_time` parses the date and ignores `reference`.

If `reference` is null and a date field is missing, `parse_time` returns null and emits a warning. If `format` includes a complete date, `parse_time` emits a warning that it ignored `reference`. If `format` doesn’t include a year and you don’t set `reference`, `parse_time` uses 1970 and emits a deprecation warning because this will become an error in a future release.

### `timezone = string (optional)`

The IANA time zone of the parsed wall-clock time, such as `"Europe/Zurich"`, `"America/New_York"`, or `"UTC"`. The function interprets the parsed time in this zone, taking daylight saving time into account, and returns the corresponding UTC time. Without `timezone`, the parsed time is UTC.

The argument accepts any expression, so the time zone can differ from event to event. When `reference` fills in a missing date, `parse_time` picks the date that places the result in the given time zone closest to the reference time.

Daylight saving transitions make some local times ambiguous or nonexistent:

* A local time that occurs twice when clocks fall back resolves to the earlier of the two instants. For example, `2025-10-26 02:30:00` in `Europe/Zurich` becomes `2025-10-26T00:30:00Z`.
* A local time that clocks skip when they spring forward shifts forward by the length of the gap. For example, `2025-03-30 02:30:00` in `Europe/Zurich` becomes `2025-03-30T01:30:00Z`, which is 03:30 local time.

If `format` contains `%z` or `%s`, the input determines the instant. In that case, `parse_time` ignores `timezone` and emits a warning. A `%Z` zone name is consumed but not interpreted, because abbreviations such as `EST` are ambiguous. Use `timezone` to set the zone instead. An unknown time zone name or a value that isn’t a string yields null and a warning. A null `timezone` behaves as if you didn’t set it.

## Examples

### Parse a timestamp

```tql
from {
  x: "2024-12-31+12:59:42",
}
x = x.parse_time("%Y-%m-%d+%H:%M:%S")
```

```tql
{x: 2024-12-31T12:59:42.000000}
```

### Parse a BSD syslog timestamp

BSD syslog timestamps don’t include a year. Use `reference=now()` for live ingestion, or pass a fixed timestamp when you reprocess historic data.

```tql
from {
  timestamp: "May  5 18:16:21",
}
timestamp = timestamp.parse_time("%b %e %H:%M:%S", reference=now())
```

When you pass a fixed reference, the result is deterministic:

```tql
from {
  timestamp: "Dec 31 23:59:59",
}
timestamp = timestamp.parse_time(
  "%b %e %H:%M:%S",
  reference=2026-02-01T00:00:00Z,
)
```

```tql
{timestamp: 2025-12-31T23:59:59Z}
```

BSD syslog timestamps also don’t include a time zone. If you know the sender’s time zone, pass it with `timezone` so that daylight saving time is handled for you:

```tql
from {
  bsd_time: "Jul  4 12:00:00",
}
timestamp = bsd_time.parse_time(
  "%b %e %H:%M:%S",
  reference=2026-06-01T00:00:00Z,
  timezone="Europe/Zurich",
)
```

```tql
{
  bsd_time: "Jul  4 12:00:00",
  timestamp: 2026-07-04T10:00:00Z,
}
```

### Resolve the time zone per event

The `timezone` argument is an expression, so every event can carry its own time zone. This helps when one listener receives logs from senders in different time zones, for example with the zone looked up from an asset inventory by hostname:

```tql
from {timestamp: "Nov  6 09:13:01", tz: "Europe/Zurich"},
  {timestamp: "Nov  6 09:13:01", tz: "America/Los_Angeles"},
  {timestamp: "Nov  6 09:13:01", tz: null}
time = timestamp.parse_time(
  "%b %e %H:%M:%S",
  reference=2026-12-01T00:00:00Z,
  timezone=tz,
)
```

```tql
{timestamp: "Nov  6 09:13:01", tz: "Europe/Zurich", time: 2026-11-06T08:13:01Z}
{timestamp: "Nov  6 09:13:01", tz: "America/Los_Angeles", time: 2026-11-06T17:13:01Z}
{timestamp: "Nov  6 09:13:01", tz: null, time: 2026-11-06T09:13:01Z}
```

### Parse a time without a date

Formats without date fields take their date from `reference`, choosing the day that places the time of day closest to it. Here the reference is two seconds past midnight, so the timestamp resolves to the previous day:

```tql
from {
  timestamp: "23:59:58",
}
timestamp = timestamp.parse_time(
  "%H:%M:%S",
  reference=2026-06-24T00:00:02Z,
)
```

```tql
{timestamp: 2026-06-23T23:59:58Z}
```

## See Also

* [`format_time`](format_time.md)
* [`time`](time.md)
* [Normalize event timestamps](../../guides/shape/normalize-event-timestamps.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.

---
title: "count_seconds"
canonical: https://tenzir.com/docs/reference/functions/count_seconds
source: https://tenzir.com/docs/reference/functions/count_seconds.md
section: "Docs"
---

# count_seconds

> Counts the number of seconds in a duration.

Counts the number of `seconds` in a duration.

```tql
count_seconds(x:duration) -> float
```

## Description

This function returns the number of seconds in a duration, i.e., `duration / 1s`.

### `x: duration`

The duration to count in.

## See Also

[`count_years`](count_years.md), [`count_months`](count_months.md), [`count_weeks`](count_weeks.md), [`count_days`](count_days.md), [`count_hours`](count_hours.md), [`count_minutes`](count_minutes.md), [`count_seconds`](count_seconds.md), [`count_milliseconds`](count_milliseconds.md), [`count_microseconds`](count_microseconds.md), [`count_nanoseconds`](count_nanoseconds.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.

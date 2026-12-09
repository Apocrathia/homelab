---
title: "count_weeks"
canonical: https://tenzir.com/docs/reference/functions/count_weeks
source: https://tenzir.com/docs/reference/functions/count_weeks.md
section: "Docs"
---

# count_weeks

> Counts the number of weeks in a duration.

Counts the number of `weeks` in a duration.

```tql
count_weeks(x:duration) -> float
```

## Description

This function returns the number of weeks in a duration, i.e., `duration / 1w`.

### `x: duration`

The duration to count in.

## See Also

[`count_years`](count_years.md), [`count_months`](count_months.md), [`count_weeks`](count_weeks.md), [`count_days`](count_days.md), [`count_hours`](count_hours.md), [`count_minutes`](count_minutes.md), [`count_seconds`](count_seconds.md), [`count_milliseconds`](count_milliseconds.md), [`count_microseconds`](count_microseconds.md), [`count_nanoseconds`](count_nanoseconds.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.

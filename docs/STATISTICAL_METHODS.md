# Statistical methods and limits

How Cortex Aion calculates comparisons, statistics and findings. The code is `app/intelligence/statistics.py` (formulas) and `app/intelligence/analysis.py` (periods, comparisons and findings). Everything is deterministic: the same data and selection give the same answer, and no model is involved.

## Shared rules

| Topic | Rule |
|---|---|
| Missing values | Left out. A day without records is unknown, never zero. Charts show a gap. |
| Incomplete weeks and months | If a daily source has missing days inside a week or month, that bucket is drawn faint and left out of statistics. This applies to sums and counts. |
| Currency and unit | Values with different currencies or units are never combined or compared. |
| Time | Calendar dates from the source. ISO weeks start on Monday. No time zone conversion. |
| Size | The query limits of the metric engine apply. An incomplete (truncated) result gets no statistics. |

## Periods and comparisons

- Preset periods are whole weeks (7, 28, 91 and 364 days), so both periods contain the same weekdays. They end on the last date in the data, not today.
- **Earlier period** is the same number of days immediately before.
- **Previous year** moves back 364 days for whole-week periods, which keeps weekdays aligned, and one calendar year otherwise.
- There is no comparison when the earlier period starts before the data does, when the current period ends after it, or when units differ. The reason is shown instead.
- Percentage change is `(now - before) / |before|`. If the earlier value is zero, no percentage is given.
- A metric that is itself a percentage changes by **points**: 62% to 66% is +4 points.
- If the two periods have a different number of recorded days, that is stated next to the comparison.

## Descriptive statistics

| Measure | Definition | Minimum |
|---|---|---|
| Mean, median, minimum, maximum | Usual definitions | 5 values |
| Standard deviation | Sample (`n - 1`) | 5 values |
| Quartiles, 10th and 90th percentile | Inclusive interpolation | 5 values |
| Histogram | Equal-width bins, Freedman-Diaconis rule, 5 to 20 bins | 5 values |

The summary always names what it describes: the values in the chart ("90 daily values") or individual records. Individual records are available only for local datasets. Connected sources return totals, and the distribution of records cannot be derived from totals, so it is reported as unsupported.

## Over time

- **Moving average:** the last 7 days, 4 weeks or 3 months. At least 70% of that window must have values.
- **Direction:** a straight-line fit over at least 8 values. "Rising" or "falling" needs a correlation with time of at least 0.3 and a change of at least 5% of the mean. Otherwise the answer is "no clear direction". It describes the past and is not a forecast.

## Unusual values

1. Each value is compared with the median of the previous 6 comparable values: the same weekday for days, the preceding buckets for weeks and months. At least 4 are needed.
2. The median of the recent gaps is added, so a season that rises steadily is not reported every day.
3. The typical gap is the median absolute gap over the range, scaled by 1.4826.
4. A value is unusual when its gap is more than **3.5** times the typical gap. At least 14 comparable values are needed.

Unusual means far from the metric's own recent pattern. It does not mean wrong, harmful or caused by anything in particular. If the metric has no variation at all, nothing is reported.

## Relationships

Pearson correlation over at least 10 matching pairs. Values without a counterpart are left out and counted. The wording is fixed: strong from 0.7, moderate from 0.4, weak from 0.2, otherwise no visible linear relationship. No significance or confidence is claimed. Correlation does not show cause, and two metrics that follow the same season correlate even when they are unrelated.

## Findings

| Finding | Reported when |
|---|---|
| Period change | The value differs by 10% or more from the earlier period |
| Unusual value | The rule above. Neighbouring days are grouped. At most three per analysis |
| Largest change by group | The total changed by at least 2%. Names the group with the largest change |
| Concentration | One of at least three groups holds half or more of the total |
| Missing days | A source with rows on at least 90% of days has days without any |

Groups show **where** a change is, not why. Shares of the total are given only for metrics whose groups add up (sums and counts). There are no risk scores, and nothing runs in the background: findings are calculated when a person opens or refreshes a view.

The thresholds are product choices, not industry standards. They have been checked against planted events in synthetic data, not tuned on real business data.

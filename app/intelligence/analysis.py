"""Periods, comparison, drivers, statistics and findings. Every value comes from IntelligenceService.query."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from app.compare import parse_decimal
from app.intelligence import statistics as stats
from app.intelligence.errors import InvalidAnalyticalQuery
from app.intelligence.execution import format_value, time_bucket
from app.intelligence.schemas import (
    AnalysisRequest,
    AnalysisResponse,
    AnalyticalQuery,
    AnalyticalResult,
    Comparison,
    Driver,
    Drivers,
    DrilldownRequest,
    Insight,
    Period,
    PublishedMetric,
    RelationshipRequest,
    RelationshipResponse,
    SeriesAnomaly,
    StatisticsBlock,
)
from app.intelligence.service import MAX_BUCKETS, OTHER, IntelligenceService

# Whole weeks, so a period and the one before it hold the same weekdays.
PERIOD_DAYS = {"7d": 7, "28d": 28, "91d": 91, "364d": 364}
UNIT_NAME = {"day": "daily", "week": "weekly", "month": "monthly"}
LOOKBACK_DAYS = 182
ADDITIVE = {"sum", "count"}
CHANGE_WORTH_REVIEW = 0.10
CONCENTRATION_SHARE = 0.5
# Below this share of recorded days a source is simply not daily, so an empty day is not a gap in reporting.
DAILY_SOURCE_SHARE = 0.9
QUERY_FIELDS = set(AnalyticalQuery.model_fields)
METHODS = {
    "period_change": "Reported when the value differs by at least 10% from the earlier period of the same length.",
    "unusual_observation": (
        "Compared with the median of the previous 6 values (same weekday for days), adjusted for the recent drift. "
        "Reported when the gap is more than 3.5 times the typical gap."
    ),
    "largest_driver": "The group whose value changed most between the two periods. It describes where the change is, not why.",
    "concentration": "Reported when one of at least three groups holds half or more of the total.",
    "reporting_gap": "Reported when a source that normally has rows every day has days without any.",
}


class AnalysisService:
    def __init__(self, intelligence: IntelligenceService) -> None:
        self.intelligence = intelligence

    def analyze(
        self, workspace_id: str, request: AnalysisRequest, *, for_agent: bool = False, statistics: bool = True
    ) -> AnalysisResponse:
        metric = self._metric(workspace_id, request.metric_id, request.ontology_revision_id)
        query = AnalyticalQuery.model_validate(request.model_dump(include=QUERY_FIELDS))
        period = self._period(workspace_id, metric, query, request.period, for_agent)
        result = self.intelligence.query(workspace_id, query, for_agent=for_agent)
        period.data_from = period.data_from or _day(result.provenance.data_from)
        period.data_through = period.data_through or _day(result.provenance.data_through)
        comparison, previous, earlier = self._compare(workspace_id, query, period, request.compare, result, for_agent)
        drivers = None
        if request.drivers_property_id and result.status == "ok":
            drivers = self._drivers(workspace_id, metric, query, earlier, request.drivers_property_id, for_agent)
        block = (
            self._statistics(workspace_id, metric, query, period, result, request.population, for_agent)
            if statistics
            else StatisticsBlock(status="unsupported", message="Statistics were not requested.")
        )
        return AnalysisResponse(
            result=result,
            period=period,
            comparison=comparison,
            previous=previous,
            drivers=drivers,
            statistics=block,
            insights=self._insights(query, period, result, comparison, drivers, block),
            query=query,
        )

    def relationship(self, workspace_id: str, request: RelationshipRequest) -> RelationshipResponse:
        x, y = (self.intelligence.query(workspace_id, item) for item in (request.x, request.y))
        response = RelationshipResponse(status="unavailable", x=x, y=y)
        for item in (x, y):
            if item.status != "ok":
                response.message = f"{item.metric_name or 'A metric'} has no result: {item.message or item.status.replace('_', ' ')}"
                return response
        by_time = request.x.time_granularity
        if by_time != request.y.time_granularity or bool(by_time) == bool(request.x.group_by_property_ids):
            raise InvalidAnalyticalQuery("Both metrics must use the same time unit, or both must use a category.")
        if request.x.split_by_property_id or request.y.split_by_property_id:
            raise InvalidAnalyticalQuery("A relationship compares one value per group. Remove the second grouping.")
        if x.truncated or y.truncated:
            response.message = "One result is incomplete, so a relationship cannot be calculated from it."
            return response
        left = {point.key: point for point in x.series if point.value is not None}
        right = {point.key: point for point in y.series if point.value is not None}
        if by_time:
            skipped = set(self._partial(request.x, x)) | set(self._partial(request.y, y))
            left = {key: point for key, point in left.items() if key not in skipped}
        shared = [key for key in left if key in right]
        response.unmatched = len(set(left) ^ set(right))
        response.points = [
            {"key": key, "label": left[key].label, "x": float(left[key].value), "y": float(right[key].value)}  # type: ignore[arg-type]
            for key in shared
        ]
        if len(shared) < stats.MIN_PAIRS:
            response.status = "insufficient_data"
            response.message = f"{len(shared)} matching pairs. At least {stats.MIN_PAIRS} are needed for a correlation."
            return response
        found = stats.correlation([item["x"] for item in response.points], [item["y"] for item in response.points])
        if found is None:
            response.status = "insufficient_data"
            response.message = "One of the metrics does not change in this range."
            return response
        size = abs(found)
        strength = "strong" if size >= 0.7 else "moderate" if size >= 0.4 else "weak" if size >= 0.2 else "no visible"
        response.status = "ok"
        response.correlation = round(found, 4)
        response.reading = f"{strength} linear relationship" if size < 0.2 else f"{strength} {'positive' if found > 0 else 'negative'} linear relationship"
        response.limitations = ["A correlation does not show that one metric causes the other."]
        if by_time:
            response.limitations.append("Metrics that both follow a season or a trend correlate even when they are unrelated.")
        if response.unmatched:
            response.limitations.append(f"{response.unmatched} values had no counterpart and were left out.")
        return response

    def _metric(self, workspace_id: str, metric_id: str, revision_id: str | None) -> PublishedMetric:
        found = next((item for item in self.intelligence.list_metrics(workspace_id, revision_id) if item.id == metric_id), None)
        if found is None:
            raise InvalidAnalyticalQuery("Metric is not present in the selected published revision.")
        return found

    def _period(self, workspace_id, metric: PublishedMetric, query: AnalyticalQuery, preset, for_agent: bool) -> Period:
        """Relative periods end on the last day in the source, never on today's date."""
        first = last = None
        if preset and not query.date_property_id:
            if not metric.compatible_date_properties:
                raise InvalidAnalyticalQuery("This metric has no date, so a period cannot be applied.")
            query.date_property_id = metric.compatible_date_properties[0].id
        if preset:
            first, last = self.intelligence.date_bounds(workspace_id, metric, query.date_property_id, for_agent=for_agent)
            query.date_from = query.date_to = None
            if last and preset in PERIOD_DAYS:
                query.date_to = last
                query.date_from = last - timedelta(days=PERIOD_DAYS[preset] - 1)
        start, end = query.date_from, query.date_to
        return Period(
            date_from=start, date_to=end, days=(end - start).days + 1 if start and end else None, data_from=first, data_through=last
        )

    def _compare(self, workspace_id, query, period: Period, basis: str, result: AnalyticalResult, for_agent: bool):
        """Returns the comparison, the earlier result for charts, and the query that produced it."""
        if basis == "none":
            return Comparison(), None, None
        comparison = Comparison(status="not_comparable", basis=basis)  # type: ignore[arg-type]
        if not period.date_from or not period.date_to:
            comparison.reason = "Choose a period with a start and an end to compare."
            return comparison, None, None
        if result.status != "ok":
            comparison.reason = "The current period has no result."
            return comparison, None, None
        length = timedelta(days=period.days or 1)
        if basis == "previous_period":
            start, end = period.date_from - length, period.date_to - length
        else:
            whole_weeks = (period.days or 1) % 7 == 0
            start, end = (
                (period.date_from - timedelta(days=364), period.date_to - timedelta(days=364))
                if whole_weeks
                else (_year_before(period.date_from), _year_before(period.date_to))
            )
        comparison.date_from, comparison.date_to = start, end
        if period.data_from and start < period.data_from:
            comparison.reason = f"The data begins on {_date(period.data_from)}, so the earlier period is not complete."
            return comparison, None, None
        if period.data_through and period.date_to > period.data_through:
            comparison.reason = f"The data ends on {_date(period.data_through)}, so this period is not complete."
            return comparison, None, None
        earlier = query.model_copy(update={"date_from": start, "date_to": end})
        previous = self.intelligence.query(workspace_id, earlier, for_agent=for_agent)
        if previous.status != "ok" or previous.value is None or result.value is None:
            comparison.reason = previous.message or "The earlier period has no result."
            return comparison, None, None
        if (previous.currency, previous.unit) != (result.currency, result.unit):
            comparison.reason = "The two periods use different currencies or units."
            return comparison, None, None
        now, before = parse_decimal(result.value), parse_decimal(previous.value)
        assert now is not None and before is not None  # both results are "ok" with a value
        comparison.status = "ok"
        comparison.previous_value = previous.value
        comparison.change = _shown(now - before, result)
        if before:
            comparison.change_pct = round(float((now - before) / abs(before)), 6)
        else:
            comparison.limitations.append("The earlier value is zero, so a percentage is not defined.")
        if result.recorded_days is None:
            comparison.limitations.append("The source does not report which days it covers.")
        elif result.recorded_days != previous.recorded_days:
            comparison.limitations.append(
                f"{result.recorded_days} days have records in this period and {previous.recorded_days} in the earlier one."
            )
        return comparison, previous, earlier

    def _drivers(self, workspace_id, metric: PublishedMetric, query, earlier, property_id: str, for_agent: bool) -> Drivers:
        prop = next((item for item in metric.compatible_dimensions if item.id == property_id), None)
        if prop is None:
            raise InvalidAnalyticalQuery("Drivers need a category that is published for this metric.")
        additive = metric.aggregation in ADDITIVE
        drivers = Drivers(property_id=prop.id, property_name=prop.name, additive=additive)
        change = {"group_by_property_ids": [prop.id], "time_granularity": None, "split_by_property_id": None, "sort": None, "limit": None}
        now = self.intelligence.query(workspace_id, query.model_copy(update=change), for_agent=for_agent)
        before = self.intelligence.query(workspace_id, earlier.model_copy(update=change), for_agent=for_agent) if earlier else None
        for item in (now, before):
            if item is not None and (item.status != "ok" or item.truncated):
                drivers.status = "unavailable"
                drivers.message = item.message or "There are too many groups to compare them completely."
                return drivers
        current = {point.key: parse_decimal(point.value) for point in now.series}
        previous = {point.key: parse_decimal(point.value) for point in before.series} if before else {}
        total = sum((abs(value) for value in current.values() if value is not None), Decimal(0))
        one_sign = all(value >= 0 for value in current.values() if value is not None)
        rows = []
        for key in [*current, *(key for key in previous if key not in current)]:
            value, old = current.get(key), previous.get(key)
            delta = None
            if before:
                # A missing group adds nothing to a total, but it has no average.
                if additive:
                    delta = (value or Decimal(0)) - (old or Decimal(0))
                elif value is not None and old is not None:
                    delta = value - old
            rows.append(
                (
                    abs(delta) if delta is not None else abs(value or Decimal(0)) if not before else Decimal(-1),
                    Driver(
                        key=key,
                        current=_shown(value, now),
                        previous=_shown(old, now) if before else None,
                        change=_shown(delta, now),
                        share_of_total=round(float(value / total), 6) if additive and one_sign and total and value is not None else None,
                    ),
                )
            )
        drivers.groups = [item for _size, item in sorted(rows, key=lambda row: (-row[0], row[1].key))][:12]
        return drivers

    def _statistics(self, workspace_id, metric, query, period, result, population: str, for_agent: bool) -> StatisticsBlock:
        if result.status != "ok":
            return StatisticsBlock(status="unsupported", message="There is no result to analyse.")
        if result.truncated:
            return StatisticsBlock(status="unsupported", message="The result is incomplete, so statistics would describe only a part of it.")
        if population == "records":
            return self._record_statistics(workspace_id, metric, query, result)
        asked = query
        if query.split_by_property_id:
            query = query.model_copy(update={"split_by_property_id": None})
            result = self.intelligence.query(workspace_id, query, for_agent=for_agent)
        if not result.series:
            return StatisticsBlock(status="unsupported", message="Choose a time unit or a category. One total has no distribution.")
        unit = query.time_granularity
        partial = self._partial(query, result) if unit else []
        points = [point for point in result.series if point.value is not None and point.key not in partial]
        values = [float(point.value) for point in points]  # type: ignore[arg-type]
        name = f"{len(values)} {UNIT_NAME[unit]} values" if unit else f"{len(values)} groups"
        block = StatisticsBlock(status="ok", population=name, excluded_partial=partial)
        block.summary = _rounded(stats.summary(values))
        if block.summary is None:
            block.status = "insufficient_data"
            block.message = f"{name}. At least {stats.MIN_DESCRIPTIVE} are needed."
            return block
        block.histogram = [{key: round(value, 6) for key, value in item.items()} for item in stats.histogram(values)]
        if unit:
            by_key = {point.key: float(point.value) for point in points}  # type: ignore[arg-type]
            keys = _buckets(points[0].key, points[-1].key, unit)
            line = [by_key.get(key) for key in keys]
            block.moving_window = stats.MOVING_WINDOW[unit]
            block.moving_average = [
                {"key": key, "value": round(value, 4)}
                for key, value in zip(keys, stats.moving_average(line, block.moving_window))
                if value is not None
            ]
            block.trend = _rounded(stats.trend(line))
            self._find_anomalies(workspace_id, asked, period, result, block, for_agent)
        return block

    def _find_anomalies(self, workspace_id, query, period: Period, result, block: StatisticsBlock, for_agent: bool) -> None:
        """Judges the chosen period against up to half a year of earlier data."""
        unit = query.time_granularity
        history = result
        if query.date_from:
            room = MAX_BUCKETS - (period.days or MAX_BUCKETS) if unit == "day" else LOOKBACK_DAYS
            wider = query.model_copy(update={"date_from": query.date_from - timedelta(days=max(0, min(LOOKBACK_DAYS, room)))})
            history = self.intelligence.query(workspace_id, wider, for_agent=for_agent)
            partial = set(self._partial(wider, history))
        else:
            partial = set(block.excluded_partial)
        groups: dict[str | None, dict[str, Any]] = {}
        for point in history.series:
            if point.value is not None and point.key not in partial and point.split != OTHER:
                groups.setdefault(point.split, {})[point.key] = point
        if history.status != "ok" or not groups:
            block.anomaly_note = "Earlier data could not be read, so unusual values were not checked."
            return
        shown = {point.key for point in result.series}
        for split, points in groups.items():
            keys = _buckets(min(points), max(points), unit)
            found = stats.anomalies(
                [float(points[key].value) if key in points else None for key in keys], season=7 if unit == "day" else 1
            )
            if found is None:
                continue
            block.anomalies = [
                *(block.anomalies or []),
                *(
                    SeriesAnomaly(
                        key=keys[item.index],
                        label=points[keys[item.index]].label,
                        split=split,
                        value=item.value,
                        expected=round(item.expected, 4),
                        times_typical=round(item.times_typical, 2),
                    )
                    for item in found
                    if keys[item.index] in shown
                ),
            ]
        if block.anomalies is None:
            block.anomaly_note = "There is not enough earlier data to say which values are unusual."

    def _record_statistics(self, workspace_id, metric, query, result) -> StatisticsBlock:
        if result.provenance.connection_id:
            return StatisticsBlock(status="unsupported", message="This source provides totals only, so individual records cannot be described.")
        if metric.aggregation in {"count", "count_distinct"}:
            return StatisticsBlock(status="unsupported", message="This metric counts records, so one record has no value of its own.")
        rows, _names, _metric, measure, _version, _revision = self.intelligence.qualifying_records(
            workspace_id, DrilldownRequest.model_validate(query.model_dump())
        )
        values = [float(value) for value in (parse_decimal(row.get(measure)) for row in rows) if value is not None]
        missing = len(rows) - len(values)
        name = f"{len(values)} records"
        block = StatisticsBlock(status="ok", population=name, summary=_rounded(stats.summary(values)))
        if block.summary is None:
            block.status = "insufficient_data"
            block.message = f"{name}. At least {stats.MIN_DESCRIPTIVE} are needed."
            return block
        block.histogram = [{key: round(value, 6) for key, value in item.items()} for item in stats.histogram(values)]
        if missing:
            block.message = f"{missing} records have no value and were left out."
        block.anomaly_note = "Unusual values are checked over time, not between records."
        return block

    def _partial(self, query: AnalyticalQuery, result: AnalyticalResult) -> list[str]:
        """Weeks and months cut by the range, by the data or by unreported days. Their totals cannot be compared with full ones."""
        unit = query.time_granularity
        if unit not in {"week", "month"}:
            return []
        edges = [
            max((item for item in (query.date_from, _day(result.provenance.data_from)) if item), default=None),
            min((item for item in (query.date_to, _day(result.provenance.data_through)) if item), default=None),
        ]
        cut = []
        if edges[0] and time_bucket(edges[0] - timedelta(days=1), unit)[0] == time_bucket(edges[0], unit)[0]:
            cut.append(time_bucket(edges[0], unit)[0])
        if edges[1] and time_bucket(edges[1] + timedelta(days=1), unit)[0] == time_bucket(edges[1], unit)[0]:
            cut.append(time_bucket(edges[1], unit)[0])
        if result.aggregation in ADDITIVE and (result.recorded_share or 0) >= DAILY_SOURCE_SHARE:
            for point in result.series:
                start, end = _bounds(point.key, unit)
                if point.recorded_days is not None and point.recorded_days < (end - start).days + 1:
                    cut.append(point.key)
        present = {point.key for point in result.series}
        return sorted(key for key in set(cut) if key in present)

    def _insights(self, query, period: Period, result: AnalyticalResult, comparison, drivers, block) -> list[Insight]:
        if result.status != "ok":
            return []
        found: list[Insight] = []

        def shown(text: str) -> str:
            return _with_unit(text, result)

        def add(kind: str, title: str, observed: str, basis: str, evidence: AnalyticalQuery, key: str = "", limits: list[str] | None = None):
            found.append(
                Insight(
                    id=f"{kind}:{result.metric_id}:{key}",
                    type=kind,  # type: ignore[arg-type]
                    title=title,
                    metric_id=result.metric_id,
                    metric_name=result.metric_name,
                    observed=observed,
                    basis=basis.rstrip(".") + ".",
                    method=METHODS[kind],
                    query=evidence,
                    execution_mode=result.execution_mode,
                    source=result.provenance.source_resource,
                    observed_at=result.provenance.observed_at or result.computed_at,
                    limitations=limits or [],
                )
            )

        name = result.metric_name or "This metric"
        pct = comparison.change_pct
        if comparison.status == "ok" and pct is not None and abs(pct) >= CHANGE_WORTH_REVIEW:
            word = "higher" if pct > 0 else "lower"
            # "9% higher" is ambiguous when the metric is itself a percentage.
            size = f"{_readable(comparison.change.lstrip('-'))} points" if result.unit == "%" and comparison.change else f"{abs(pct):.0%}"
            add(
                "period_change",
                f"{name} is {size} {word} than in the earlier period",
                shown(_readable(result.value)),
                f"{shown(_readable(comparison.previous_value))} from {_date(comparison.date_from)} to {_date(comparison.date_to)}",
                query,
                limits=comparison.limitations,
            )
        runs: dict[tuple[str | None, bool], list[SeriesAnomaly]] = {}
        for item in block.anomalies or []:
            runs.setdefault((item.split, item.value > item.expected), []).append(item)
        ranked = sorted(runs.items(), key=lambda entry: (-len(entry[1]), -max(item.times_typical for item in entry[1])))
        for (split, high), items in ranked[:3]:
            peak = max(items, key=lambda item: item.times_typical)
            place = "on" if query.time_granularity == "day" or len(items) > 1 else "in"
            when = _label(peak.label) if len(items) == 1 else f"{len(items)} {query.time_granularity}s between {_label(items[0].label)} and {_label(items[-1].label)}"
            evidence = _narrow(query, items[0].key, items[-1].key)
            if split is not None and query.split_by_property_id:
                evidence = _group_query(evidence, query.split_by_property_id, split)
            add(
                "unusual_observation",
                f"{split or name}: unusually {'high' if high else 'low'} {name.lower() if split else 'value'} {place} {when}",
                shown(_plain(peak.value)),
                f"{_label(peak.label) + ': about' if len(items) > 1 else 'About'} {shown(_plain(peak.expected))} was expected. "
                f"The gap is {peak.times_typical:.1f} times the typical gap.",
                evidence,
                f"{split or ''}:{peak.key}",
                ["Unusual does not mean wrong or harmful. Check what happened before acting."],
            )
        if drivers and drivers.status == "ok" and drivers.groups:
            top = drivers.groups[0]
            if comparison.status == "ok" and top.change and parse_decimal(top.change) and pct is not None and abs(pct) >= 0.02:
                add(
                    "largest_driver",
                    f"{top.key} changed most by {drivers.property_name.lower()}",
                    ("−" if top.change.startswith("-") else "+") + shown(_readable(top.change.lstrip("-"))),
                    f"From {shown(_readable(top.previous))} to {shown(_readable(top.current))}",
                    _group_query(query, drivers.property_id, top.key),
                    top.key,
                )
            lead = max((item for item in drivers.groups if item.share_of_total is not None), key=lambda item: item.share_of_total, default=None)
            if lead and len(drivers.groups) >= 3 and lead.share_of_total >= CONCENTRATION_SHARE:
                add(
                    "concentration",
                    f"{lead.key} holds {lead.share_of_total:.0%} of {name.lower()}",
                    shown(_readable(lead.current)),
                    f"Share of {len(drivers.groups)} groups by {drivers.property_name.lower()}",
                    _group_query(query, drivers.property_id, lead.key),
                    lead.key,
                )
        expected = _overlap(period)
        if result.recorded_days is not None and expected > result.recorded_days and (result.recorded_share or 0) >= DAILY_SOURCE_SHARE:
            gap = expected - result.recorded_days
            add(
                "reporting_gap",
                f"{gap} of {expected} days {'has' if gap == 1 else 'have'} no records behind {name.lower()}",
                "",
                f"{_date(max(period.date_from, period.data_from))} to {_date(min(period.date_to, period.data_through))}",
                query,
                limits=["A day without records is unknown, not zero."],
            )
            found[-1].observed = f"{result.recorded_days} of {expected} days recorded"
        return found


def _day(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def _date(value: date) -> str:
    return f"{value.day} {value:%b %Y}"


def _label(value: str) -> str:
    """Day labels are ISO dates; week, month and category labels already read as text."""
    try:
        return _date(date.fromisoformat(value))
    except ValueError:
        return value


def _overlap(period: Period) -> int:
    """Days of the period that the source covers at all."""
    if not (period.date_from and period.date_to and period.data_from and period.data_through):
        return 0
    return max(0, (min(period.date_to, period.data_through) - max(period.date_from, period.data_from)).days + 1)


def _year_before(value: date) -> date:
    try:
        return value.replace(year=value.year - 1)
    except ValueError:  # 29 February
        return value.replace(year=value.year - 1, day=28)


def _shown(value: Optional[Decimal], result: AnalyticalResult) -> Optional[str]:
    return format_value(value, aggregation=result.aggregation or "sum", monetary=bool(result.currency))


def _readable(value: Optional[str]) -> str:
    """Short enough for a sentence. The exact value is in the result itself."""
    parsed = parse_decimal(value)
    return "no records" if parsed is None else _plain(float(parsed))


def _plain(value: float) -> str:
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.2f}".rstrip("0").rstrip(".")


def _with_unit(text: str, result: AnalyticalResult) -> str:
    symbol = {"EUR": "€", "USD": "$", "GBP": "£"}.get(result.currency or result.unit or "")
    if symbol and text[:1].isdigit():
        return symbol + text
    unit = result.currency or result.unit
    if not unit or text == "no records":
        return text
    return f"{text}%" if unit == "%" else f"{text} {unit}"


def _rounded(values: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    return values and {key: round(value, 4) if isinstance(value, float) else value for key, value in values.items()}


def _bounds(key: str, unit: str) -> tuple[date, date]:
    if unit == "day":
        return date.fromisoformat(key), date.fromisoformat(key)
    if unit == "week":
        start = date.fromisocalendar(int(key[:4]), int(key[6:]), 1)
        return start, start + timedelta(days=6)
    start = date.fromisoformat(f"{key}-01")
    return start, (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def _buckets(first: str, last: str, unit: str) -> list[str]:
    """Every bucket between two keys, so a missing one stays visible as missing."""
    keys, at, end = [], _bounds(first, unit)[0], _bounds(last, unit)[0]
    while at <= end:
        keys.append(time_bucket(at, unit)[0])
        at = _bounds(keys[-1], unit)[1] + timedelta(days=1)
    return keys


def _narrow(query: AnalyticalQuery, first: str, last: str) -> AnalyticalQuery:
    start, end = _bounds(first, query.time_granularity or "day")[0], _bounds(last, query.time_granularity or "day")[1]
    return query.model_copy(update={"date_from": start, "date_to": end, "time_granularity": None, "split_by_property_id": None})


def _group_query(query: AnalyticalQuery, property_id: str, key: str) -> AnalyticalQuery:
    condition = {"property_id": property_id, "operator": "is_null"} if key == "(null)" else {"property_id": property_id, "operator": "eq", "value": key}
    return AnalyticalQuery.model_validate(
        {
            **query.model_dump(),
            "filters": [*[item.model_dump() for item in query.filters][:15], condition],
            "group_by_property_ids": [],
            "split_by_property_id": None,
            "time_granularity": None,
        }
    )

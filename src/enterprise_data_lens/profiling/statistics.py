"""Simple descriptive statistics by detected column type."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
from statistics import mean, median
from typing import Any

from enterprise_data_lens.models import Issue
from enterprise_data_lens.values import cell_text, is_empty


def _to_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = cell_text(value).replace(" ", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _to_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = cell_text(value)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc).date()
        except ValueError:
            continue
    return None


def analyze_statistics(
    *,
    table_id: str,
    column_names: list[str],
    data_rows: list[list[Any]],
    type_profiles: list[dict[str, Any]],
    completeness: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[Issue]]:
    issues: list[Issue] = []
    stats_by_column: list[dict[str, Any]] = []
    completeness_by_name = {item["name"]: item for item in completeness}
    type_by_name = {item["name"]: item for item in type_profiles}

    for col_index, name in enumerate(column_names):
        detected_type = type_by_name.get(name, {}).get("detected_type", "text")
        values = [
            row[col_index] if col_index < len(row) else None for row in data_rows
        ]
        non_empty = [value for value in values if not is_empty(value)]
        statistics: dict[str, Any] = {}

        if detected_type == "number":
            numbers = [
                number
                for value in non_empty
                if (number := _to_number(value)) is not None
            ]
            if numbers:
                statistics = {
                    "min": min(numbers),
                    "max": max(numbers),
                    "mean": round(mean(numbers), 6),
                    "median": round(median(numbers), 6),
                }
        elif detected_type == "date":
            dates = [
                parsed
                for value in non_empty
                if (parsed := _to_date(value)) is not None
            ]
            if dates:
                statistics = {
                    "min": min(dates).isoformat(),
                    "max": max(dates).isoformat(),
                }
        else:
            labels = [cell_text(value) for value in non_empty]
            counts = Counter(labels)
            top_values = [
                {"value": value, "count": count}
                for value, count in counts.most_common(5)
            ]
            statistics = {
                "cardinality": len(counts),
                "top_values": top_values,
            }

        empty_ratio = completeness_by_name.get(name, {}).get("empty_ratio", 0.0)
        is_constant = False
        if non_empty:
            labels = [cell_text(value) for value in non_empty]
            is_constant = len(set(labels)) == 1
        is_nearly_empty = empty_ratio >= 0.8

        if is_constant and non_empty:
            issues.append(
                Issue(
                    type="constant_column",
                    severity="info",
                    table_id=table_id,
                    column=name,
                    observed={"value": cell_text(non_empty[0])},
                    description=f"Column {name} is constant.",
                )
            )
        if is_nearly_empty:
            issues.append(
                Issue(
                    type="nearly_empty_column",
                    severity="warning",
                    table_id=table_id,
                    column=name,
                    observed={"empty_ratio": empty_ratio},
                    description=(
                        f"Column {name} is nearly empty "
                        f"({round(empty_ratio * 100, 2)}% empty)."
                    ),
                )
            )

        stats_by_column.append(
            {
                "name": name,
                "statistics": statistics,
                "is_constant": is_constant,
                "is_nearly_empty": is_nearly_empty,
            }
        )

    return stats_by_column, issues

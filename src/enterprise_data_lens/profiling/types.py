"""Diagnostic type inference for columns (never mutates values)."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from enterprise_data_lens.models import Issue
from enterprise_data_lens.values import cell_text, is_empty

_NUMBER_PATTERN = re.compile(r"^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)$")
_DATE_PATTERNS = (
    re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    re.compile(r"^\d{2}/\d{2}/\d{4}$"),
    re.compile(r"^\d{2}-\d{2}-\d{4}$"),
)


def _is_number_like(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    text = cell_text(value)
    if not text:
        return False
    return bool(_NUMBER_PATTERN.match(text.replace(" ", "")))


def _is_date_like(value: Any) -> bool:
    if isinstance(value, (datetime, date)):
        return True
    text = cell_text(value)
    if not text:
        return False
    return any(pattern.match(text) for pattern in _DATE_PATTERNS)


def _classify_value(value: Any) -> str:
    if is_empty(value):
        return "empty"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (datetime, date)):
        return "date"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        if _is_date_like(value):
            return "date_as_text"
        if _is_number_like(value):
            return "number_as_text"
        return "text"
    return "other"


def _majority_type(type_counts: dict[str, int]) -> str:
    preferred_order = [
        "number",
        "date",
        "boolean",
        "number_as_text",
        "date_as_text",
        "text",
        "other",
    ]
    non_empty = {key: count for key, count in type_counts.items() if key != "empty"}
    if not non_empty:
        return "empty"
    best = max(non_empty.values())
    candidates = [key for key, count in non_empty.items() if count == best]
    for preferred in preferred_order:
        if preferred in candidates:
            if preferred == "number_as_text":
                return "number"
            if preferred == "date_as_text":
                return "date"
            return preferred
    return candidates[0]


def analyze_types(
    *,
    table_id: str,
    column_names: list[str],
    data_rows: list[list[Any]],
) -> tuple[list[dict[str, Any]], list[Issue]]:
    issues: list[Issue] = []
    profiles: list[dict[str, Any]] = []

    for col_index, name in enumerate(column_names):
        type_counts: dict[str, int] = {}
        incompatible: list[Any] = []
        numbers_as_text = 0
        dates_as_text = 0
        filled = 0
        for row in data_rows:
            value = row[col_index] if col_index < len(row) else None
            kind = _classify_value(value)
            type_counts[kind] = type_counts.get(kind, 0) + 1
            if kind == "empty":
                continue
            filled += 1
            if kind == "number_as_text":
                numbers_as_text += 1
            if kind == "date_as_text":
                dates_as_text += 1

        detected_type = _majority_type(type_counts)
        compatible = 0
        for row in data_rows:
            value = row[col_index] if col_index < len(row) else None
            kind = _classify_value(value)
            if kind == "empty":
                continue
            is_compatible = (
                (detected_type == "number" and kind in {"number", "number_as_text"})
                or (detected_type == "date" and kind in {"date", "date_as_text"})
                or detected_type == kind
                or detected_type == "text"
            )
            if is_compatible:
                compatible += 1
            else:
                if len(incompatible) < 20:
                    incompatible.append(cell_text(value))

        consistency = (compatible / filled) if filled else 1.0
        profiles.append(
            {
                "name": name,
                "detected_type": detected_type,
                "type_consistency_ratio": round(consistency, 6),
                "incompatible_values": incompatible,
                "numbers_as_text_count": numbers_as_text,
                "dates_as_text_count": dates_as_text,
            }
        )

        if incompatible:
            issues.append(
                Issue(
                    type="type_inconsistency",
                    severity="warning",
                    table_id=table_id,
                    column=name,
                    observed={
                        "detected_type": detected_type,
                        "incompatible_values": incompatible,
                        "type_consistency_ratio": round(consistency, 6),
                    },
                    description=(
                        f"Column {name} has values incompatible with detected type "
                        f"{detected_type}."
                    ),
                )
            )
        if numbers_as_text:
            issues.append(
                Issue(
                    type="number_as_text",
                    severity="info",
                    table_id=table_id,
                    column=name,
                    observed={"count": numbers_as_text},
                    description=(
                        f"Column {name} contains {numbers_as_text} numbers stored as text."
                    ),
                )
            )
        if dates_as_text:
            issues.append(
                Issue(
                    type="date_as_text",
                    severity="info",
                    table_id=table_id,
                    column=name,
                    observed={"count": dates_as_text},
                    description=(
                        f"Column {name} contains {dates_as_text} dates stored as text."
                    ),
                )
            )

    return profiles, issues

"""Deterministic detection of suspicious rows (totals, separators, etc.)."""

from __future__ import annotations

import re
from typing import Any

from enterprise_data_lens.models import Issue
from enterprise_data_lens.values import cell_text, is_empty

_TOTAL_PATTERN = re.compile(r"\b(total|totaux|sous[- ]?total|subtotal)\b", re.IGNORECASE)


def _is_separator_row(row: list[Any]) -> bool:
    non_empty = [cell_text(value) for value in row if not is_empty(value)]
    if not non_empty:
        return True
    return all(set(text) <= {"-", "—", "=", "_", "."} for text in non_empty)


def _row_has_total_label(row: list[Any]) -> bool:
    return any(_TOTAL_PATTERN.search(cell_text(value)) for value in row if not is_empty(value))


def _numeric_values(row: list[Any]) -> list[tuple[int, float]]:
    numbers: list[tuple[int, float]] = []
    for index, value in enumerate(row):
        if is_empty(value):
            continue
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            numbers.append((index, float(value)))
            continue
        text = cell_text(value).replace(" ", "").replace(",", ".")
        try:
            numbers.append((index, float(text)))
        except ValueError:
            continue
    return numbers


def _verify_total(
    candidate_row: list[Any],
    preceding_rows: list[list[Any]],
) -> bool | None:
    candidate_numbers = dict(_numeric_values(candidate_row))
    if not candidate_numbers or not preceding_rows:
        return None
    verified_any = False
    for col_index, total_value in candidate_numbers.items():
        column_sum = 0.0
        saw_number = False
        for row in preceding_rows:
            if col_index >= len(row) or is_empty(row[col_index]):
                continue
            value = row[col_index]
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                column_sum += float(value)
                saw_number = True
                continue
            text = cell_text(value).replace(" ", "").replace(",", ".")
            try:
                column_sum += float(text)
                saw_number = True
            except ValueError:
                continue
        if saw_number and abs(column_sum - total_value) < 1e-6:
            verified_any = True
        elif saw_number:
            return False
    return verified_any if verified_any else None


def analyze_suspicious_rows(
    *,
    table_id: str,
    column_names: list[str],
    data_rows: list[list[Any]],
    row_numbers: list[int],
    structure: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[Issue]]:
    issues: list[Issue] = []
    suspicious: list[dict[str, Any]] = []
    header_labels = [name.lower() for name in column_names]

    for index, row in enumerate(data_rows):
        row_number = row_numbers[index]
        labels = [cell_text(value).lower() for value in row]
        reasons: list[str] = []
        math_verified: bool | None = None

        if labels == header_labels and any(labels):
            reasons.append("repeated_header")
        if _is_separator_row(row):
            reasons.append("separator")
        if _row_has_total_label(row):
            kind = "subtotal" if any(
                re.search(r"sous[- ]?total|subtotal", cell_text(value), re.IGNORECASE)
                for value in row
                if not is_empty(value)
            ) else "total"
            reasons.append(kind)
            math_verified = _verify_total(row, data_rows[:index])

        # Atypical first/last sparse rows.
        filled = sum(1 for value in row if not is_empty(value))
        if index in {0, len(data_rows) - 1} and 0 < filled <= max(1, len(column_names) // 3):
            reasons.append("atypical_edge_row")

        if not reasons:
            continue

        entry = {
            "row": row_number,
            "reasons": reasons,
            "math_verified": math_verified,
        }
        suspicious.append(entry)
        severity = "warning"
        issue_type = reasons[0]
        description = f"Suspicious row {row_number}: {', '.join(reasons)}."
        if math_verified is True:
            description += " Numeric total matches the sum of preceding values."
        elif math_verified is False:
            description += " Numeric total does not match the sum of preceding values."
            severity = "error"
        issues.append(
            Issue(
                type=issue_type,
                severity=severity,
                table_id=table_id,
                row=row_number,
                observed=entry,
                description=description,
            )
        )

    # Ensure structure-detected repeated headers are represented even if already added.
    for row_number in structure.get("repeated_header_rows", []):
        if any(item["row"] == row_number for item in suspicious):
            continue
        entry = {
            "row": row_number,
            "reasons": ["repeated_header"],
            "math_verified": None,
        }
        suspicious.append(entry)
        issues.append(
            Issue(
                type="repeated_header",
                severity="warning",
                table_id=table_id,
                row=row_number,
                observed=entry,
                description=f"Suspicious row {row_number}: repeated_header.",
            )
        )

    suspicious.sort(key=lambda item: item["row"])
    return suspicious, issues

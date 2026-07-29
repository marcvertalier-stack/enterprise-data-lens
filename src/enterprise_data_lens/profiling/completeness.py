"""Completeness checks for a detected table."""

from __future__ import annotations

from typing import Any

from enterprise_data_lens.models import Issue
from enterprise_data_lens.values import is_empty


def analyze_completeness(
    *,
    table_id: str,
    column_names: list[str],
    data_rows: list[list[Any]],
    row_numbers: list[int],
) -> tuple[list[dict[str, Any]], list[int], list[Issue]]:
    issues: list[Issue] = []
    row_count = len(data_rows)
    column_stats: list[dict[str, Any]] = []

    for col_index, name in enumerate(column_names):
        empty_count = 0
        for row in data_rows:
            value = row[col_index] if col_index < len(row) else None
            if is_empty(value):
                empty_count += 1
        filled_count = row_count - empty_count
        empty_ratio = (empty_count / row_count) if row_count else 0.0
        column_stats.append(
            {
                "name": name,
                "empty_count": empty_count,
                "empty_ratio": round(empty_ratio, 6),
                "filled_count": filled_count,
            }
        )
        if empty_count > 0:
            issues.append(
                Issue(
                    type="missing_values",
                    severity="info" if empty_ratio < 0.5 else "warning",
                    table_id=table_id,
                    column=name,
                    observed={
                        "empty_count": empty_count,
                        "empty_ratio": round(empty_ratio, 6),
                        "filled_count": filled_count,
                    },
                    description=(
                        f"Column {name} has {empty_count} empty values "
                        f"({round(empty_ratio * 100, 2)}%)."
                    ),
                )
            )

    incomplete_rows: list[int] = []
    if column_names:
        for index, row in enumerate(data_rows):
            empty_cells = sum(
                1
                for col_index in range(len(column_names))
                if is_empty(row[col_index] if col_index < len(row) else None)
            )
            empty_ratio = empty_cells / len(column_names)
            if 0.5 <= empty_ratio < 1.0:
                incomplete_rows.append(row_numbers[index])
                issues.append(
                    Issue(
                        type="incomplete_row",
                        severity="warning",
                        table_id=table_id,
                        row=row_numbers[index],
                        observed={
                            "row": row_numbers[index],
                            "empty_ratio": round(empty_ratio, 6),
                        },
                        description=(
                            f"Row {row_numbers[index]} is abnormally incomplete "
                            f"({round(empty_ratio * 100, 2)}% empty)."
                        ),
                    )
                )

    return column_stats, incomplete_rows, issues

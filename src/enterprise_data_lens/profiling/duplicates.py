"""Strict duplicate row detection."""

from __future__ import annotations

from typing import Any

from enterprise_data_lens.models import DuplicateRowsResult, Issue
from enterprise_data_lens.values import cell_text, is_empty


def analyze_duplicates(
    *,
    table_id: str,
    data_rows: list[list[Any]],
    row_numbers: list[int],
) -> tuple[DuplicateRowsResult, list[Issue]]:
    signature_to_rows: dict[tuple[Any, ...], list[int]] = {}
    for index, row in enumerate(data_rows):
        signature = tuple(
            None if is_empty(value) else cell_text(value) for value in row
        )
        signature_to_rows.setdefault(signature, []).append(row_numbers[index])

    duplicate_rows = sorted(
        row
        for rows in signature_to_rows.values()
        if len(rows) > 1
        for row in rows
    )
    duplicate_count = sum(max(0, len(rows) - 1) for rows in signature_to_rows.values())
    total = len(data_rows)
    proportion = (duplicate_count / total) if total else 0.0
    result = DuplicateRowsResult(
        duplicate_count=duplicate_count,
        proportion=round(proportion, 6),
        rows=duplicate_rows,
    )
    issues: list[Issue] = []
    if duplicate_count:
        issues.append(
            Issue(
                type="duplicate_rows",
                severity="warning",
                table_id=table_id,
                observed=result.to_dict(),
                description=(
                    f"Found {duplicate_count} duplicate row occurrences "
                    f"({round(proportion * 100, 2)}%)."
                ),
            )
        )
    return result, issues

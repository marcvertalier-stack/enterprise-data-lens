"""Structure checks for a detected table."""

from __future__ import annotations

from collections import Counter
from typing import Any

from enterprise_data_lens.models import Issue
from enterprise_data_lens.values import cell_text, is_empty


def analyze_structure(
    *,
    table_id: str,
    column_names: list[str],
    data_rows: list[list[Any]],
    row_numbers: list[int],
) -> tuple[dict[str, Any], list[Issue]]:
    issues: list[Issue] = []
    unnamed_columns = [
        name for name in column_names if name.startswith("unnamed_") or name.strip() == ""
    ]
    name_counts = Counter(column_names)
    duplicated_columns = sorted(
        name for name, count in name_counts.items() if count > 1 and not name.startswith("unnamed_")
    )
    # Also flag duplicated unnamed placeholders if they collide after naming.
    duplicated_any = sorted(name for name, count in name_counts.items() if count > 1)

    empty_rows = [
        row_numbers[index]
        for index, row in enumerate(data_rows)
        if all(is_empty(value) for value in row)
    ]
    empty_columns: list[str] = []
    for col_index, name in enumerate(column_names):
        if all(
            col_index >= len(row) or is_empty(row[col_index]) for row in data_rows
        ):
            empty_columns.append(name)

    header_labels = [cell_text(name).lower() for name in column_names]
    repeated_header_rows: list[int] = []
    for index, row in enumerate(data_rows):
        labels = [cell_text(value).lower() for value in row]
        if labels == header_labels and any(label for label in labels):
            repeated_header_rows.append(row_numbers[index])

    for name in unnamed_columns:
        issues.append(
            Issue(
                type="unnamed_column",
                severity="warning",
                table_id=table_id,
                column=name,
                observed={"column": name},
                description=f"Column without a usable header name: {name}.",
            )
        )
    for name in duplicated_any:
        issues.append(
            Issue(
                type="duplicate_column_name",
                severity="warning",
                table_id=table_id,
                column=name,
                observed={"column": name, "count": name_counts[name]},
                description=f"Duplicate column name detected: {name}.",
            )
        )
    for row_number in empty_rows:
        issues.append(
            Issue(
                type="empty_row",
                severity="info",
                table_id=table_id,
                row=row_number,
                observed={"row": row_number},
                description=f"Fully empty data row at spreadsheet row {row_number}.",
            )
        )
    for name in empty_columns:
        issues.append(
            Issue(
                type="empty_column",
                severity="warning",
                table_id=table_id,
                column=name,
                observed={"column": name},
                description=f"Fully empty column: {name}.",
            )
        )
    for row_number in repeated_header_rows:
        issues.append(
            Issue(
                type="repeated_header",
                severity="warning",
                table_id=table_id,
                row=row_number,
                observed={"row": row_number},
                description=f"Header labels repeated in data at spreadsheet row {row_number}.",
            )
        )

    structure = {
        "row_count": len(data_rows),
        "column_count": len(column_names),
        "unnamed_columns": unnamed_columns,
        "duplicated_columns": duplicated_columns or duplicated_any,
        "empty_rows": empty_rows,
        "empty_columns": empty_columns,
        "repeated_header_rows": repeated_header_rows,
    }
    return structure, issues

"""Primary key validation and candidate key suggestions."""

from __future__ import annotations

from typing import Any

from enterprise_data_lens.models import CandidateKey, Issue, PrimaryKeyResult
from enterprise_data_lens.values import cell_text, is_empty


def _column_index(column_names: list[str], column: str) -> int | None:
    try:
        return column_names.index(column)
    except ValueError:
        return None


def _row_key(
    row: list[Any],
    column_indexes: list[int],
) -> tuple[Any, ...] | None:
    values: list[Any] = []
    for col_index in column_indexes:
        value = row[col_index] if col_index < len(row) else None
        if is_empty(value):
            return None
        values.append(cell_text(value))
    return tuple(values)


def analyze_primary_key(
    *,
    table_id: str,
    column_names: list[str],
    data_rows: list[list[Any]],
    row_numbers: list[int],
    declared_columns: list[str],
) -> tuple[PrimaryKeyResult | None, list[CandidateKey], list[Issue]]:
    issues: list[Issue] = []
    primary_key: PrimaryKeyResult | None = None

    if declared_columns:
        missing = [column for column in declared_columns if column not in column_names]
        for column in missing:
            issues.append(
                Issue(
                    type="primary_key_missing_column",
                    severity="error",
                    table_id=table_id,
                    column=column,
                    observed={"column": column},
                    description=f"Declared primary key column not found: {column}.",
                )
            )
        column_indexes = [
            index
            for column in declared_columns
            if (index := _column_index(column_names, column)) is not None
        ]
        null_rows: list[int] = []
        key_to_rows: dict[tuple[Any, ...], list[int]] = {}
        for index, row in enumerate(data_rows):
            key = _row_key(row, column_indexes) if column_indexes else None
            if key is None:
                null_rows.append(row_numbers[index])
                continue
            key_to_rows.setdefault(key, []).append(row_numbers[index])

        duplicate_rows = sorted(
            row
            for rows in key_to_rows.values()
            if len(rows) > 1
            for row in rows
        )
        duplicate_count = sum(max(0, len(rows) - 1) for rows in key_to_rows.values())
        distinct_count = len(key_to_rows)
        unique = duplicate_count == 0
        valid = not missing and len(null_rows) == 0 and unique and bool(column_indexes)
        primary_key = PrimaryKeyResult(
            columns=declared_columns,
            declared=True,
            null_count=len(null_rows),
            distinct_count=distinct_count,
            unique=unique,
            duplicate_count=duplicate_count,
            duplicate_rows=duplicate_rows,
            valid=valid,
            description=(
                "Declared primary key is valid."
                if valid
                else "Declared primary key is not valid."
            ),
        )
        if null_rows:
            issues.append(
                Issue(
                    type="primary_key_null",
                    severity="error",
                    table_id=table_id,
                    observed={"rows": null_rows, "count": len(null_rows)},
                    description=(
                        f"Primary key has {len(null_rows)} rows with null/empty values."
                    ),
                )
            )
        if duplicate_count:
            issues.append(
                Issue(
                    type="primary_key_duplicate",
                    severity="error",
                    table_id=table_id,
                    observed={
                        "duplicate_count": duplicate_count,
                        "rows": duplicate_rows,
                    },
                    description=(
                        f"Primary key has {duplicate_count} duplicate key occurrences."
                    ),
                )
            )
        if not valid:
            issues.append(
                Issue(
                    type="primary_key_invalid",
                    severity="error",
                    table_id=table_id,
                    observed=primary_key.to_dict(),
                    description="Declared primary key failed validation.",
                )
            )

    candidate_keys: list[CandidateKey] = []
    for col_index, name in enumerate(column_names):
        values: list[str] = []
        has_empty = False
        for row in data_rows:
            value = row[col_index] if col_index < len(row) else None
            if is_empty(value):
                has_empty = True
                break
            values.append(cell_text(value))
        if has_empty or not values:
            continue
        if len(set(values)) == len(values):
            candidate_keys.append(
                CandidateKey(
                    columns=[name],
                    distinct_count=len(values),
                )
            )

    # Suggest simple composite of first two fully filled unique-together columns when useful.
    filled_unique_singles = {key.columns[0] for key in candidate_keys}
    filled_columns = []
    for col_index, name in enumerate(column_names):
        if name in filled_unique_singles:
            continue
        if all(
            not is_empty(row[col_index] if col_index < len(row) else None)
            for row in data_rows
        ):
            filled_columns.append((name, col_index))
    if len(filled_columns) >= 2 and not candidate_keys:
        left_name, left_index = filled_columns[0]
        right_name, right_index = filled_columns[1]
        pairs = [
            (
                cell_text(row[left_index] if left_index < len(row) else None),
                cell_text(row[right_index] if right_index < len(row) else None),
            )
            for row in data_rows
        ]
        if len(set(pairs)) == len(pairs) and pairs:
            candidate_keys.append(
                CandidateKey(
                    columns=[left_name, right_name],
                    distinct_count=len(pairs),
                )
            )

    candidate_keys.sort(key=lambda item: (len(item.columns), item.columns))
    return primary_key, candidate_keys, issues

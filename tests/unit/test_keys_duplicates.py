"""Unit tests for primary key and duplicate checks."""

from enterprise_data_lens.profiling.duplicates import analyze_duplicates
from enterprise_data_lens.profiling.keys import analyze_primary_key


def test_invalid_primary_key_reports_nulls_and_duplicates():
    column_names = ["store_id", "date", "amount"]
    data_rows = [
        ["S1", "2024-01-01", 10],
        [None, "2024-01-02", 20],
        ["S1", "2024-01-01", 40],
    ]
    row_numbers = [2, 3, 4]
    primary_key, _, issues = analyze_primary_key(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
        declared_columns=["store_id"],
    )
    assert primary_key is not None
    assert primary_key.valid is False
    assert primary_key.null_count == 1
    assert primary_key.duplicate_count >= 1
    issue_types = {issue.type for issue in issues}
    assert "primary_key_invalid" in issue_types


def test_composite_primary_key_valid():
    column_names = ["store_id", "date", "amount"]
    data_rows = [
        ["S1", "2024-01-01", 10],
        ["S1", "2024-01-02", 20],
        ["S2", "2024-01-01", 30],
    ]
    row_numbers = [2, 3, 4]
    primary_key, _, issues = analyze_primary_key(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
        declared_columns=["store_id", "date"],
    )
    assert primary_key is not None
    assert primary_key.valid is True
    assert not any(issue.type == "primary_key_invalid" for issue in issues)


def test_candidate_keys_from_unique_filled_columns():
    column_names = ["id", "label"]
    data_rows = [[1, "a"], [2, "b"], [3, "c"]]
    _, candidates, _ = analyze_primary_key(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=[2, 3, 4],
        declared_columns=[],
    )
    assert ["id"] in [item.columns for item in candidates]


def test_strict_duplicate_rows():
    data_rows = [
        ["S1", "2024-01-01", 10],
        ["S2", "2024-01-02", 20],
        ["S1", "2024-01-01", 10],
    ]
    result, issues = analyze_duplicates(
        table_id="table_1",
        data_rows=data_rows,
        row_numbers=[2, 3, 4],
    )
    assert result.duplicate_count == 1
    assert result.rows == [2, 4]
    assert any(issue.type == "duplicate_rows" for issue in issues)

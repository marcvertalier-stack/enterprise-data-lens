"""Integration tests for end-to-end file inspection."""

from enterprise_data_lens import inspect_file
from tests.conftest import fixture_path


def test_inspect_clean_csv():
    report = inspect_file(fixture_path("csv", "clean.csv"))
    assert report.file.format == "csv"
    assert len(report.tables) == 1
    table = report.tables[0]
    assert table.column_names == ["store_id", "date", "amount"]
    assert table.location.row_count == 3
    assert table.location.column_count == 3
    payload = report.to_dict()
    assert set(payload) == {"file", "sheets", "tables", "issues", "summary"}


def test_inspect_clean_xlsx():
    report = inspect_file(fixture_path("xlsx", "clean_single_table.xlsx"))
    assert report.file.format == "xlsx"
    assert len(report.tables) == 1
    table = report.tables[0]
    assert table.location.sheet == "Sales"
    assert table.location.header_row == 1
    assert table.column_names == ["store_id", "date", "amount"]


def test_inspect_title_before_table():
    report = inspect_file(fixture_path("xlsx", "title_before_table.xlsx"))
    assert len(report.tables) == 1
    table = report.tables[0]
    assert table.column_names == ["store_id", "date", "amount"]
    assert table.location.header_row >= 2


def test_inspect_multiple_tables():
    report = inspect_file(fixture_path("xlsx", "multiple_tables.xlsx"))
    assert len(report.tables) >= 2


def test_inspect_missing_values_and_empty_structure():
    report = inspect_file(fixture_path("xlsx", "missing_values.xlsx"))
    issue_types = {issue.type for issue in report.issues}
    assert "missing_values" in issue_types

    sparse = inspect_file(fixture_path("xlsx", "empty_rows_cols.xlsx"))
    sparse_types = {issue.type for issue in sparse.issues}
    assert "empty_row" in sparse_types or "empty_column" in sparse_types


def test_inspect_inconsistent_types():
    report = inspect_file(fixture_path("xlsx", "inconsistent_types.xlsx"))
    issue_types = {issue.type for issue in report.issues}
    assert "type_inconsistency" in issue_types or "number_as_text" in issue_types


def test_inspect_duplicates():
    report = inspect_file(fixture_path("xlsx", "duplicate_rows.xlsx"))
    assert report.tables[0].duplicate_rows.duplicate_count >= 1
    assert any(issue.type == "duplicate_rows" for issue in report.issues)


def test_inspect_invalid_and_composite_primary_keys():
    invalid = inspect_file(
        fixture_path("xlsx", "invalid_primary_key.xlsx"),
        config=fixture_path("configs", "invalid_pk.yaml"),
    )
    assert invalid.tables[0].primary_key is not None
    assert invalid.tables[0].primary_key.valid is False
    assert any(issue.type == "primary_key_invalid" for issue in invalid.issues)

    composite = inspect_file(
        fixture_path("xlsx", "composite_primary_key.xlsx"),
        config=fixture_path("configs", "composite_pk.yaml"),
    )
    assert composite.tables[0].primary_key is not None
    assert composite.tables[0].primary_key.valid is True
    assert composite.tables[0].primary_key.columns == ["store_id", "date"]


def test_inspect_total_and_repeated_header():
    total = inspect_file(fixture_path("xlsx", "total_row.xlsx"))
    assert any(
        "total" in item["reasons"] for item in total.tables[0].suspicious_rows
    )

    repeated = inspect_file(fixture_path("xlsx", "repeated_header.xlsx"))
    assert any(issue.type == "repeated_header" for issue in repeated.issues)


def test_inspect_unnamed_duplicate_columns():
    report = inspect_file(fixture_path("xlsx", "unnamed_duplicate_columns.xlsx"))
    issue_types = {issue.type for issue in report.issues}
    assert "duplicate_column_name" in issue_types
    assert "unnamed_column" in issue_types

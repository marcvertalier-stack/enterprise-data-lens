"""Integration tests for end-to-end file inspection."""

from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from enterprise_data_lens import inspect_file
from tests.conftest import copy_xlsx_with_invalid_stylesheet, fixture_path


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
    assert any("total" in item["reasons"] for item in total.tables[0].suspicious_rows)

    repeated = inspect_file(fixture_path("xlsx", "repeated_header.xlsx"))
    assert any(issue.type == "repeated_header" for issue in repeated.issues)


def test_inspect_unnamed_duplicate_columns():
    report = inspect_file(fixture_path("xlsx", "unnamed_duplicate_columns.xlsx"))
    issue_types = {issue.type for issue in report.issues}
    assert "duplicate_column_name" in issue_types
    assert "unnamed_column" in issue_types


def test_inspect_xlsx_restricts_to_declared_columns():
    unrestricted = inspect_file(fixture_path("xlsx", "clean_single_table.xlsx"))
    assert unrestricted.tables[0].column_names == ["store_id", "date", "amount"]

    report = inspect_file(
        fixture_path("xlsx", "clean_single_table.xlsx"),
        columns_config=fixture_path("configs", "sales_amount_columns.yaml"),
    )
    assert len(report.tables) == 1
    assert report.tables[0].column_names == ["store_id", "amount"]
    assert report.tables[0].location.column_count == 2
    assert not any(column.name == "date" for column in report.tables[0].columns)
    assert not any(issue.column == "date" for issue in report.issues)


def test_inspect_finds_header_by_declared_column_names(tmp_path):
    path = tmp_path / "banner.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sales"
    sheet.append(["Report"])
    sheet.append(["Group", None, "Sales"])
    sheet.append([2026, 2026, 2026])
    sheet.append(["store_id", "date", "amount"])
    sheet.append(["S1", "2024-01-01", 10])
    workbook.save(path)

    columns_config = tmp_path / "columns.yaml"
    columns_config.write_text(
        "sheets:\n  Sales:\n    columns:\n      - store_id\n      - amount\n",
        encoding="utf-8",
    )

    report = inspect_file(path, columns_config=columns_config)
    assert len(report.tables) == 1
    assert report.tables[0].location.header_row == 4
    assert report.tables[0].column_names == ["store_id", "amount"]


def test_inspect_csv_restricts_to_declared_columns():
    report = inspect_file(
        fixture_path("csv", "clean.csv"),
        columns_config=fixture_path("configs", "csv_amount_columns.yaml"),
    )
    assert report.tables[0].column_names == ["store_id", "amount"]


def test_inspect_skips_sheets_outside_columns_config():
    report = inspect_file(
        fixture_path("xlsx", "clean_single_table.xlsx"),
        columns_config=fixture_path("configs", "glob_period_columns.yaml"),
    )
    assert report.tables == []
    assert "Sales" not in [sheet.name for sheet in report.sheets]


def test_inspect_reports_missing_declared_column():
    report = inspect_file(
        fixture_path("xlsx", "clean_single_table.xlsx"),
        columns_config=fixture_path("configs", "sales_missing_column.yaml"),
    )
    assert report.tables[0].column_names == ["store_id", "amount"]
    missing = [
        issue
        for issue in report.issues
        if issue.type == "declared_column_missing" and issue.column == "missing_kpi"
    ]
    assert missing
    assert missing[0].severity == "error"


def test_inspect_xlsx_with_invalid_stylesheet(tmp_path: Path):
    broken = copy_xlsx_with_invalid_stylesheet(
        fixture_path("xlsx", "clean_single_table.xlsx"),
        tmp_path / "invalid_stylesheet.xlsx",
    )
    with pytest.raises(ValueError, match="stylesheet"):
        load_workbook(broken, data_only=True, read_only=False)

    report = inspect_file(broken)
    assert report.tables[0].location.sheet == "Sales"
    assert report.tables[0].column_names == ["store_id", "date", "amount"]

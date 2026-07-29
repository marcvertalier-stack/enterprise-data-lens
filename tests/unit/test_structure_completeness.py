"""Unit tests for structure and completeness checks."""

from enterprise_data_lens.profiling.completeness import analyze_completeness
from enterprise_data_lens.profiling.structure import analyze_structure


def test_structure_detects_unnamed_duplicate_empty_and_repeated_header():
    column_names = ["id", "value", "value", "unnamed_4"]
    data_rows = [
        [1, 10, 11, 12],
        ["id", "value", "value", "unnamed_4"],
        [None, None, None, None],
        [2, None, None, None],
    ]
    row_numbers = [2, 3, 4, 5]
    structure, issues = analyze_structure(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
    )
    issue_types = {issue.type for issue in issues}
    assert "duplicate_column_name" in issue_types
    assert "unnamed_column" in issue_types
    assert "empty_row" in issue_types
    assert "repeated_header" in issue_types
    assert structure["repeated_header_rows"] == [3]


def test_completeness_reports_missing_values_and_incomplete_rows():
    column_names = ["id", "name", "value"]
    data_rows = [
        [1, "Alice", 10],
        [2, None, None],
        [3, "Carol", None],
    ]
    row_numbers = [2, 3, 4]
    completeness, incomplete_rows, issues = analyze_completeness(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
    )
    by_name = {item["name"]: item for item in completeness}
    assert by_name["name"]["empty_count"] == 1
    assert by_name["value"]["empty_count"] == 2
    assert 3 in incomplete_rows
    assert any(issue.type == "missing_values" for issue in issues)

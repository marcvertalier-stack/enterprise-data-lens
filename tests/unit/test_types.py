"""Unit tests for type inference diagnostics."""

from enterprise_data_lens.profiling.types import analyze_types


def test_detects_incompatible_and_text_encoded_types():
    column_names = ["id", "amount", "event_date"]
    data_rows = [
        [1, 10, "2024-01-01"],
        [2, "20", "2024-01-02"],
        [3, "N/A", "01/03/2024"],
    ]
    profiles, issues = analyze_types(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
    )
    by_name = {item["name"]: item for item in profiles}
    assert by_name["amount"]["detected_type"] == "number"
    assert by_name["amount"]["numbers_as_text_count"] >= 1
    assert "N/A" in by_name["amount"]["incompatible_values"]
    assert by_name["event_date"]["detected_type"] == "date"
    issue_types = {issue.type for issue in issues}
    assert "type_inconsistency" in issue_types
    assert "number_as_text" in issue_types

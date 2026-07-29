"""Unit tests for statistics and suspicious rows."""

from enterprise_data_lens.profiling.statistics import analyze_statistics
from enterprise_data_lens.profiling.suspicious_rows import analyze_suspicious_rows


def test_numeric_and_categorical_statistics():
    column_names = ["amount", "region"]
    data_rows = [
        [10, "North"],
        [20, "South"],
        [30, "North"],
    ]
    type_profiles = [
        {"name": "amount", "detected_type": "number"},
        {"name": "region", "detected_type": "text"},
    ]
    completeness = [
        {"name": "amount", "empty_ratio": 0.0},
        {"name": "region", "empty_ratio": 0.0},
    ]
    stats, _ = analyze_statistics(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        type_profiles=type_profiles,
        completeness=completeness,
    )
    by_name = {item["name"]: item for item in stats}
    assert by_name["amount"]["statistics"]["min"] == 10
    assert by_name["amount"]["statistics"]["max"] == 30
    assert by_name["region"]["statistics"]["cardinality"] == 2


def test_total_row_math_verification():
    column_names = ["label", "amount"]
    data_rows = [
        ["A", 10],
        ["B", 20],
        ["C", 30],
        ["TOTAL", 60],
    ]
    suspicious, issues = analyze_suspicious_rows(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=[2, 3, 4, 5],
        structure={"repeated_header_rows": []},
    )
    assert any(item["row"] == 5 and "total" in item["reasons"] for item in suspicious)
    total = next(item for item in suspicious if item["row"] == 5)
    assert total["math_verified"] is True
    assert any(issue.type == "total" for issue in issues)


def test_repeated_header_suspicious():
    column_names = ["store_id", "date"]
    data_rows = [
        ["S1", "2024-01-01"],
        ["store_id", "date"],
    ]
    suspicious, issues = analyze_suspicious_rows(
        table_id="table_1",
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=[2, 3],
        structure={"repeated_header_rows": [3]},
    )
    assert any(item["row"] == 3 for item in suspicious)
    assert any(issue.type == "repeated_header" for issue in issues)

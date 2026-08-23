"""Unit tests for table detection heuristics."""

from enterprise_data_lens.detection.tables import (
    detect_header_row,
    detect_tables_in_grid,
    extract_table_frame,
)


def test_detects_title_before_table():
    grid = [
        ["Monthly sales report", None, None],
        [None, None, None],
        ["store_id", "date", "amount"],
        ["S1", "2024-01-01", 10],
        ["S2", "2024-01-02", 20],
    ]
    tables = detect_tables_in_grid(grid, sheet_name="Sales")
    assert len(tables) == 1
    table = tables[0]
    assert table.header_row == 3
    assert table.min_row >= 3
    names, rows, _ = extract_table_frame(grid, table)
    assert names == ["store_id", "date", "amount"]
    assert len(rows) == 2


def test_detect_header_row_first_line():
    grid = [
        ["Code Magasin", "CA HT"],
        ["M1", 10],
    ]
    assert detect_header_row(grid, ["Code Magasin", "CA HT"]) == 0


def test_detect_header_row_below_banner_rows():
    grid = [["titre"]] * 5 + [["Code Magasin", "CA HT"], ["M1", 10]]
    assert detect_header_row(grid, ["Code Magasin", "CA HT"]) == 5


def test_detect_header_row_missing_returns_none():
    grid = [
        ["foo", "bar"],
        ["M1", 10],
    ]
    assert detect_header_row(grid, ["Code Magasin", "CA HT"]) is None


def test_detect_header_row_partial_match_returns_none():
    grid = [
        ["Code Magasin", "Autre"],
        ["M1", 10],
    ]
    assert detect_header_row(grid, ["Code Magasin", "CA HT"]) is None


def test_detect_header_row_first_match_wins():
    grid = [
        ["Code Magasin", "CA HT"],
        ["Code Magasin", "CA HT"],
        ["M1", 10],
    ]
    assert detect_header_row(grid, ["Code Magasin", "CA HT"]) == 0


def test_detects_multiple_side_by_side_tables():
    grid = [
        ["store_id", "amount", None, "product", "qty"],
        ["S1", 10, None, "P1", 3],
        ["S2", 20, None, "P2", 5],
    ]
    tables = detect_tables_in_grid(grid, sheet_name="Multi")
    assert len(tables) >= 2
    ranges = {(table.min_col, table.max_col) for table in tables}
    assert (1, 2) in ranges
    assert (4, 5) in ranges


def test_excel_table_source_gets_high_confidence():
    grid = [
        ["id", "name"],
        [1, "Ada"],
        [2, "Bob"],
    ]
    tables = detect_tables_in_grid(
        grid,
        sheet_name="Native",
        excel_tables=[{"name": "People", "ref": "A1:B3"}],
    )
    assert len(tables) == 1
    assert tables[0].source == "excel_table"
    assert tables[0].confidence >= 0.9

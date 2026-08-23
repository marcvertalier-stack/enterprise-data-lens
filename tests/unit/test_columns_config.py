"""Unit tests for the dedicated columns-scope configuration."""

from pathlib import Path

import pytest

from enterprise_data_lens.columns_config import (
    columns_for_sheet,
    load_columns_config,
    restrict_table_columns,
)
from tests.conftest import fixture_path


def test_load_columns_config_none_means_no_restriction():
    assert load_columns_config(None) is None


def test_load_columns_config_reads_sheet_patterns_and_columns():
    config = load_columns_config(fixture_path("configs", "sales_amount_columns.yaml"))
    assert config is not None
    assert columns_for_sheet(config, "Sales") == ["store_id", "amount"]
    assert columns_for_sheet(config, "Other") is None


def test_load_columns_config_matches_sheet_glob():
    config = load_columns_config(fixture_path("configs", "glob_period_columns.yaml"))
    assert columns_for_sheet(config, "06-2026") == ["store_id", "amount"]
    assert columns_for_sheet(config, "Cumul 12 mois glissants") is None


def test_load_columns_config_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_columns_config(Path("/tmp/does-not-exist-columns.yaml"))


def test_restrict_table_columns_keeps_declared_order_and_drops_others():
    kept_names, kept_rows, missing = restrict_table_columns(
        column_names=["store_id", "date", "amount"],
        data_rows=[["S1", "2024-01-01", 10], ["S2", "2024-01-02", 20]],
        declared_columns=["amount", "store_id"],
    )
    assert kept_names == ["amount", "store_id"]
    assert kept_rows == [[10, "S1"], [20, "S2"]]
    assert missing == []


def test_restrict_table_columns_reports_missing_declared_columns():
    kept_names, kept_rows, missing = restrict_table_columns(
        column_names=["store_id", "amount"],
        data_rows=[["S1", 10]],
        declared_columns=["store_id", "missing_kpi"],
    )
    assert kept_names == ["store_id"]
    assert kept_rows == [["S1"]]
    assert missing == ["missing_kpi"]

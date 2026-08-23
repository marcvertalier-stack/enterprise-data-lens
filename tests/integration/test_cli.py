"""CLI integration tests."""

import json
import subprocess
import sys
from pathlib import Path

from tests.conftest import fixture_path


def test_cli_inspect_writes_json_and_summary(tmp_path: Path):
    output = tmp_path / "report.json"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "enterprise_data_lens.cli",
            "inspect",
            str(fixture_path("csv", "clean.csv")),
            "--output",
            str(output),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert "Tables:" in completed.stdout
    assert output.exists()
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert set(payload) == {"file", "sheets", "tables", "issues", "summary"}
    assert payload["summary"]["table_count"] == 1


def test_cli_inspect_accepts_columns_config(tmp_path: Path):
    output = tmp_path / "report.json"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "enterprise_data_lens.cli",
            "inspect",
            str(fixture_path("xlsx", "clean_single_table.xlsx")),
            "--columns-config",
            str(fixture_path("configs", "sales_amount_columns.yaml")),
            "--output",
            str(output),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["tables"][0]["column_names"] == ["store_id", "amount"]
